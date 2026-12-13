"""Cliente do SGS do Banco Central: datas dd/MM/aaaa, valor texto → Decimal e classificação de falhas.

Decisões em specs/006-series-bcb/research.md: R4 (limites e prazo), R6 (valores exatos) e R10 (mapa de erros).
Uma chamada por consulta, sem nova tentativa. As mensagens de erro nunca carregam o corpo devolvido pela fonte
(FR-013). O prazo é do pedido (R4) e fica no serviço; o `timeout` do httpx, igual ao prazo, é só uma rede de
segurança para a consulta compartilhada que continua depois que um pedido desiste dela.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import date
from typing import Any

import httpx

from series_bcb import __version__
from series_bcb.config import Configuracao
from series_bcb.dominio import Observacao, ler_data_sgs, ler_valor_sgs
from series_bcb.erros import FonteIndisponivel, FonteLenta, RespostaInesperada

USER_AGENT = f"laboratorio-brasil-aberto-series-bcb/{__version__}"
FONTE = "sgs"

AoMedir = Callable[[str, float], None]
AoEvento = Callable[[str, dict[str, Any]], None]

_SEM_VALORES = "Value(s) not found"


def _data_sgs(dia: date) -> str:
    return dia.strftime("%d/%m/%Y")


def _observacoes(dados: Any) -> list[Observacao]:
    if not isinstance(dados, list):
        raise RespostaInesperada("o SGS respondeu algo que não é uma lista de observações")
    observacoes = []
    for item in dados:
        if not isinstance(item, dict) or "data" not in item or "valor" not in item:
            raise RespostaInesperada("o SGS respondeu uma observação sem data ou sem valor")
        observacoes.append(Observacao(ler_data_sgs(item["data"]), ler_valor_sgs(item["valor"])))
    return observacoes


def _sem_valores(corpo: bytes) -> bool:
    """404 do SGS para período sem observações: {"erro": {"statusCode": 404, "detail": "...Value(s) not found"}}."""
    try:
        dados = json.loads(corpo)
    except ValueError:
        return False
    detalhe = dados.get("erro", {}).get("detail") if isinstance(dados, dict) and isinstance(dados.get("erro"), dict) else None
    return isinstance(detalhe, str) and detalhe.endswith(_SEM_VALORES)


class ClienteSGS:
    def __init__(
        self,
        config: Configuracao,
        cliente_http: httpx.AsyncClient | None = None,
        ao_medir: AoMedir | None = None,
        ao_evento: AoEvento | None = None,
    ) -> None:
        self._base = config.sgs_url.rstrip("/")
        self._prazo_s = config.prazo_fonte_s
        self._ao_medir = ao_medir
        self._ao_evento = ao_evento
        self._http = cliente_http or httpx.AsyncClient(
            timeout=config.prazo_fonte_s,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            transport=httpx.AsyncHTTPTransport(retries=0),
            follow_redirects=False,
        )

    @property
    def base(self) -> str:
        return self._base

    async def fechar(self) -> None:
        await self._http.aclose()

    def url_ultimo(self, codigo: str) -> str:
        return f"{self._base}/bcdata.sgs.{codigo}/dados/ultimos/1?formato=json"

    def url_periodo(self, codigo: str, inicio: date, fim: date) -> str:
        return (
            f"{self._base}/bcdata.sgs.{codigo}/dados?formato=json"
            f"&dataInicial={_data_sgs(inicio)}&dataFinal={_data_sgs(fim)}"
        )

    async def _buscar(self, url: str) -> tuple[int, bytes]:
        inicio = time.monotonic()
        try:
            resposta = await self._http.get(url)
            corpo = await resposta.aread()
        except httpx.TimeoutException:
            raise FonteLenta(f"o SGS não respondeu em {self._prazo_s:g} s") from None
        except httpx.TransportError:
            raise FonteIndisponivel("não foi possível conectar ao SGS") from None
        finally:
            if self._ao_medir is not None:
                self._ao_medir(FONTE, time.monotonic() - inicio)
        return resposta.status_code, corpo

    def _evento(self, url: str, status: int) -> None:
        if self._ao_evento is not None:
            self._ao_evento("resposta que o serviço não deveria provocar", {"fonte": FONTE, "url": url, "status": status})

    async def _observacoes(self, url: str) -> list[Observacao]:
        status, corpo = await self._buscar(url)
        if status >= 500 or status == 429:
            raise FonteIndisponivel(f"o SGS respondeu com status {status}")
        if status == 404 and _sem_valores(corpo):
            return []
        if status != 200:
            if status == 406:
                self._evento(url, status)
            raise RespostaInesperada(f"o SGS respondeu com status {status}")
        try:
            dados = json.loads(corpo)
        except ValueError:
            raise RespostaInesperada("o SGS respondeu um conteúdo que não é JSON") from None
        return _observacoes(dados)

    async def ultimo(self, codigo: str) -> tuple[Observacao, str]:
        url = self.url_ultimo(codigo)
        observacoes = await self._observacoes(url)
        if len(observacoes) != 1:
            raise RespostaInesperada(f"o SGS devolveu {len(observacoes)} observações ao pedir a mais recente")
        return observacoes[0], url

    async def periodo(self, codigo: str, inicio: date, fim: date) -> tuple[list[Observacao], str]:
        url = self.url_periodo(codigo, inicio, fim)
        return await self._observacoes(url), url
