"""Cliente do serviço de séries do Banco Central do laboratório, o E2 (research.md R10; FR-015, FR-016).

Duas consultas por intervalo de anos, uma por série: a 4390 (Selic acumulada no mês) e a 13522 (IPCA acumulado em
12 meses). A Selic do ano é `∏(1 + x/100) − 1` sobre as 12 observações do ano; o IPCA do ano é a observação de
dezembro da 13522. Um ano sem as 12 observações ou sem dezembro não fechou. A cópia vale 24 h por série e
intervalo, e pedidos simultâneos fazem uma consulta só. Com o E2 fora, usa a cópia vencida (desatualizada); sem
cópia, `e2-indisponivel`. Uma resposta fora do contrato do E2 nunca vira um valor adivinhado.
"""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

import httpx

from indicadores_cvm.config import Configuracao
from indicadores_cvm.metricas import SemMetricas

SELIC, IPCA = "4390", "13522"
FONTE = "Banco Central do Brasil — SGS, pelo serviço de séries do laboratório (E2)"
_DATA = re.compile(r"\d{4}-\d{2}-\d{2}")
_INSTANTE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z")
CEM = Decimal(100)
LOGGER = logging.getLogger("indicadores_cvm.eventos")


def _tipo_de_falha(erro: BaseException) -> str:
    """Para a métrica: `lenta` (prazo), `inesperada` (status ou corpo fora do contrato) ou `falha` (conexão)."""
    if isinstance(erro, (TimeoutError, httpx.TimeoutException)):
        return "lenta"
    if isinstance(erro, (httpx.HTTPStatusError, ValueError, _ForaDoContrato)):
        return "inesperada"
    return "falha"


class _ForaDoContrato(Exception):
    pass


@dataclass(frozen=True)
class Serie:
    observacoes: dict[str, Decimal]  # data (AAAA-MM-DD) → valor
    coletado_em: str
    desatualizado: bool


@dataclass(frozen=True)
class AnoE2:
    selic_ano: Decimal  # % no ano
    ipca_ano: Decimal  # % em 12 meses, em dezembro


@dataclass
class ResultadoE2:
    anos: dict[int, AnoE2] = field(default_factory=dict)
    meta: dict | None = None
    motivo: str | None = None  # e2-indisponivel quando nada pôde ser lido

    def motivo_do_ano(self, ano: int) -> str | None:
        if self.motivo is not None:
            return self.motivo
        return None if ano in self.anos else "ano-nao-fechado"


@dataclass
class _Copia:
    serie: Serie
    guardada_em: float


def _ler(corpo: object) -> Serie:
    """As observações de uma resposta do E2, conferindo o formato do contrato dele."""
    try:
        dados, meta = corpo["dados"], corpo["meta"]
        itens = dados["observacoes"]
        coletado_em, desatualizado = meta["coletado_em"], meta["desatualizado"]
    except (KeyError, TypeError) as erro:
        raise _ForaDoContrato(f"campo ausente: {erro}") from None
    if not isinstance(itens, list) or not isinstance(coletado_em, str) or not _INSTANTE.fullmatch(coletado_em):
        raise _ForaDoContrato("observacoes ou coletado_em fora do formato")
    if not isinstance(desatualizado, bool):
        raise _ForaDoContrato("desatualizado não é booleano")
    observacoes = {}
    for item in itens:
        data, valor = (item.get("data"), item.get("valor")) if isinstance(item, dict) else (None, None)
        if not isinstance(data, str) or not _DATA.fullmatch(data):
            raise _ForaDoContrato(f"data fora do formato: {data!r}")
        if isinstance(valor, bool) or not isinstance(valor, int | float):
            raise _ForaDoContrato(f"valor não numérico: {valor!r}")
        observacoes[data] = Decimal(repr(valor))
    return Serie(observacoes, coletado_em, desatualizado)


def selic_do_ano(serie: Serie, ano: int) -> Decimal | None:
    meses = [serie.observacoes.get(f"{ano}-{mes:02d}-01") for mes in range(1, 13)]
    if any(m is None for m in meses):
        return None
    produto = Decimal(1)
    for taxa in meses:
        produto *= 1 + taxa / CEM
    return (produto - 1) * CEM


def ipca_do_ano(serie: Serie, ano: int) -> Decimal | None:
    return serie.observacoes.get(f"{ano}-12-01")


class ClienteE2:
    def __init__(
        self, config: Configuracao, relogio, transporte: httpx.AsyncBaseTransport | None = None, metricas=None
    ) -> None:
        self._config = config
        self._relogio = relogio
        self._transporte = transporte
        self._metricas = metricas or SemMetricas()
        self._copias: dict[tuple[str, int, int], _Copia] = {}
        self._em_curso: dict[tuple[str, int, int], asyncio.Future] = {}

    async def series_do_intervalo(self, inicio: int, fim: int, correlacao_id: str | None = None) -> ResultadoE2:
        selic, ipca = await asyncio.gather(
            self._serie(SELIC, inicio, fim, correlacao_id), self._serie(IPCA, inicio, fim, correlacao_id)
        )
        if selic is None or ipca is None:
            return ResultadoE2(motivo="e2-indisponivel")
        resultado = ResultadoE2(meta={
            "fonte": FONTE,
            "series": [SELIC, IPCA],
            "coletado_em": min(selic.coletado_em, ipca.coletado_em),
            "desatualizado": selic.desatualizado or ipca.desatualizado,
        })
        for ano in range(inicio, fim + 1):
            selic_ano, ipca_ano = selic_do_ano(selic, ano), ipca_do_ano(ipca, ano)
            if selic_ano is not None and ipca_ano is not None:
                resultado.anos[ano] = AnoE2(selic_ano, ipca_ano)
        return resultado

    async def _serie(self, codigo: str, inicio: int, fim: int, correlacao_id: str | None) -> Serie | None:
        chave = (codigo, inicio, fim)
        copia = self._copias.get(chave)
        if copia is not None and self._relogio.monotonic() - copia.guardada_em < self._config.validade_e2_s:
            self._metricas.registrar_e2(copia="acerto")
            return copia.serie
        if chave in self._em_curso:
            return await asyncio.shield(self._em_curso[chave])
        futuro = asyncio.get_running_loop().create_future()
        self._em_curso[chave] = futuro
        self._metricas.registrar_e2(copia="falta")
        try:
            serie = await self._consultar(codigo, inicio, fim, correlacao_id)
            self._copias[chave] = _Copia(serie, self._relogio.monotonic())
            self._metricas.registrar_e2(consulta="ok")
        except (httpx.HTTPError, _ForaDoContrato, ValueError, TimeoutError) as erro:
            self._metricas.registrar_e2(consulta=_tipo_de_falha(erro), copia=None if copia is None else "vencida_servida")
            LOGGER.warning("e2", extra={"campos": {
                "evento": "e2", "serie": codigo, "resultado": "falha", "erro": f"{type(erro).__name__}: {erro}",
                "correlacao_id": correlacao_id,
            }})
            serie = None if copia is None else Serie(copia.serie.observacoes, copia.serie.coletado_em, True)
        finally:
            self._em_curso.pop(chave, None)
        futuro.set_result(serie)
        return serie

    async def _consultar(self, codigo: str, inicio: int, fim: int, correlacao_id: str | None) -> Serie:
        cabecalhos = {"X-Correlation-Id": correlacao_id} if correlacao_id else {}
        prazo = self._config.prazo_e2_s
        # o timeout do httpx vale por fase (conexão, leitura de cada pedaço); o prazo é para a consulta inteira
        async with asyncio.timeout(prazo), httpx.AsyncClient(timeout=prazo, transport=self._transporte) as cliente:
            resposta = await cliente.get(
                f"{self._config.url_e2}/v1/series/{codigo}/observacoes",
                params={"inicio": f"{inicio}-01-01", "fim": f"{fim}-12-31"},
                headers=cabecalhos,
            )
        resposta.raise_for_status()
        return _ler(resposta.json())
