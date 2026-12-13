"""Casos de uso do serviço. Não importa FastAPI (portas e adaptadores).

Todas as consultas de um pedido correm em paralelo, dentro de um único prazo (research.md, R4). Quando o prazo
estoura, uma chave com cópia vencida é servida como desatualizada; as demais viram "fonte lenta".
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from series_bcb import catalogo
from series_bcb.blocos import blocos, juntar, recortar
from series_bcb.cache import CacheComValidade, Entrada
from series_bcb.catalogo import Serie
from series_bcb.config import Configuracao
from series_bcb.dominio import Consulta, Procedencia, validar_codigo, validar_periodo
from series_bcb.erros import ErroDominio, FonteLenta, NaoEncontrado, RespostaInesperada

Buscar = Callable[[], Awaitable[tuple[Any, str]]]


@dataclass(frozen=True)
class Pedido:
    """Uma chave da cópia guardada a obter, com a fonte (para as métricas) e a série (para os erros, FR-013)."""

    chave: str
    buscar: Buscar
    fonte: str
    serie: Serie | None = None


@dataclass(frozen=True)
class Resultado:
    dados: Any
    procedencia: Procedencia
    fonte: str
    url_documentacao: str
    caches: tuple[tuple[str, str], ...] = field(default=())  # (fonte, acerto | falta | desatualizado)

    def meta(self) -> dict[str, Any]:
        p = self.procedencia
        return {
            "fonte": self.fonte,
            "url_fonte": p.url_fonte,
            "url_documentacao": self.url_documentacao,
            "licenca": catalogo.LICENCA,
            "coletado_em": p.coletado_em,
            "desatualizado": p.desatualizado,
            "consultas": [
                {"url_fonte": c.url_fonte, "coletado_em": c.coletado_em, "desatualizado": c.desatualizado}
                for c in p.consultas
            ],
        }


async def obter_no_prazo(cache: CacheComValidade, pedidos: Sequence[Pedido], prazo_s: float) -> list[Entrada]:
    """Obtém as chaves em paralelo, num único prazo. Uma falha cita a série; várias falhas citam todas."""
    limite = asyncio.get_running_loop().time() + prazo_s

    async def um(pedido: Pedido) -> Entrada:
        erro: ErroDominio
        try:
            async with asyncio.timeout_at(limite):
                return await cache.obter(pedido.chave, pedido.buscar)
        except TimeoutError:
            if (vencida := cache.vencida(pedido.chave)) is not None:
                return vencida
            erro = FonteLenta(f"a fonte não respondeu dentro do prazo de {prazo_s:g} s")
        except ErroDominio as e:
            erro = e
        if pedido.serie is not None:
            erro = erro.da_serie(pedido.serie.codigo, pedido.serie.nome)
        raise erro

    resultados = await asyncio.gather(*(um(p) for p in pedidos), return_exceptions=True)
    erros = [r for r in resultados if isinstance(r, BaseException)]
    if not erros:
        return list(resultados)  # type: ignore[arg-type]
    for erro in erros:
        if not isinstance(erro, ErroDominio):
            raise erro
    if len(erros) == 1:
        raise erros[0]
    primeiro = erros[0]
    combinado = type(primeiro)("; ".join(e.detalhe for e in erros))  # type: ignore[union-attr]
    raise combinado


class ServicoSeries:
    def __init__(self, sgs, relogio, config: Configuracao, cache: CacheComValidade) -> None:
        self._sgs = sgs
        self._relogio = relogio
        self._config = config
        self._cache = cache

    def _resultado(self, dados: Any, entradas: Sequence[Entrada], url_documentacao: str) -> Resultado:
        return Resultado(
            dados=dados,
            procedencia=Procedencia.de([e.consulta for e in entradas], url_base=self._sgs.base),
            fonte=catalogo.FONTE,
            url_documentacao=url_documentacao,
            caches=tuple(("sgs", e.resultado) for e in entradas),
        )

    # --- US1 ---

    async def indicadores_atuais(self) -> Resultado:
        selic, ipca = catalogo.buscar("432"), catalogo.buscar("13522")
        pedidos = [
            Pedido(f"sgs:{s.codigo}:ultimo", lambda c=s.codigo: self._sgs.ultimo(c), "sgs", s) for s in (selic, ipca)
        ]
        entradas = await obter_no_prazo(self._cache, pedidos, self._config.prazo_fonte_s)

        def indicador(serie: Serie, entrada: Entrada) -> dict[str, Any]:
            observacao = entrada.dados
            return {"serie": serie.resumida(), "data_referencia": observacao.data, "valor": observacao.valor}

        dados = {"selic_meta": indicador(selic, entradas[0]), "ipca_12_meses": indicador(ipca, entradas[1])}
        return self._resultado(dados, entradas, catalogo.URL_DOCUMENTACAO)

    # --- US2 ---

    async def observacoes(self, codigo: str, inicio: str | None, fim: str | None) -> Resultado:
        """Valida tudo antes de consultar (FR-012); obtém os blocos em paralelo, junta e recorta (R5)."""
        validar_codigo(codigo)
        hoje = self._relogio.hoje_sp()
        inicio_d, fim_d = validar_periodo(inicio, fim, hoje, self._config.periodo_max_anos)
        serie = catalogo.buscar(codigo)
        selecionados = blocos(inicio_d, fim_d, hoje)
        pedidos = [
            Pedido(b.chave(codigo), lambda b=b: self._sgs.periodo(codigo, b.inicio, b.fim), "sgs", serie)
            for b in selecionados
        ]
        entradas = await obter_no_prazo(self._cache, pedidos, self._config.prazo_fonte_s)
        dados = {
            "serie": serie.resumida(),
            "inicio": inicio_d,
            "fim": fim_d,
            "observacoes": [
                {"data": o.data, "valor": o.valor}
                for o in recortar(juntar([e.dados for e in entradas]), inicio_d, fim_d)
            ],
        }
        if not entradas:
            # Período inteiro depois de hoje: nada a consultar (R5). O contrato pede ao menos uma consulta no meta;
            # ela informa a consulta que o período corresponderia e o momento da resposta (research.md, R5).
            consulta = Consulta(self._sgs.url_periodo(codigo, inicio_d, fim_d), self._relogio.agora())
            return Resultado(
                dados=dados,
                procedencia=Procedencia.de([consulta], url_base=self._sgs.base),
                fonte=catalogo.FONTE,
                url_documentacao=serie.url_documentacao,
            )
        return self._resultado(dados, entradas, serie.url_documentacao)


# --- US5 ---

FONTE_EXPECTATIVAS = "Banco Central do Brasil — Expectativas de Mercado (Focus)"
URL_DOCUMENTACAO_EXPECTATIVAS = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/documentacao"
BASE_CALCULO = "expectativas informadas nos 30 dias anteriores à data da pesquisa"
# Ordem do contrato e nome do indicador na fonte.
INDICADORES = {"selic": "Selic", "ipca": "IPCA"}


class ServicoExpectativas:
    """Medianas da pesquisa Focus para o ano corrente e o seguinte, sem comparação com valores realizados (FR-024)."""

    def __init__(self, cliente, relogio, config: Configuracao, cache: CacheComValidade) -> None:
        self._cliente = cliente
        self._relogio = relogio
        self._config = config
        self._cache = cache

    async def recentes(self, indicador: str | None = None) -> Resultado:
        if indicador is not None and indicador not in INDICADORES:
            raise NaoEncontrado(f"não há expectativas para {indicador!r}; os indicadores oferecidos são selic e ipca")
        pedido = Pedido("expectativas:anuais", self._cliente.anuais, "expectativas")
        try:
            (entrada,) = await obter_no_prazo(self._cache, [pedido], self._config.prazo_fonte_s)
        except ErroDominio as erro:
            raise type(erro)(f"expectativas de mercado: {erro.detalhe}") from None
        linhas = entrada.dados
        if not linhas:
            raise RespostaInesperada("expectativas de mercado: a fonte respondeu sem nenhuma linha")
        data_pesquisa = max(linha.data for linha in linhas)
        da_data = {}
        for linha in linhas:
            if linha.data != data_pesquisa:
                continue
            chave = (linha.indicador, linha.ano)
            if chave in da_data:
                raise RespostaInesperada("expectativas de mercado: a fonte repetiu um indicador e ano na mesma data")
            da_data[chave] = linha

        hoje = self._relogio.hoje_sp()
        anos = [str(hoje.year), str(hoje.year + 1)]
        expectativas, ausentes = [], []
        for nome, na_fonte in INDICADORES.items():
            if indicador is not None and nome != indicador:
                continue
            for ano in anos:
                linha = da_data.get((na_fonte, ano))
                if linha is None:
                    ausentes.append({"indicador": nome, "ano_referencia": ano})
                    continue
                expectativas.append(
                    {"indicador": nome, "ano_referencia": ano, "mediana": linha.mediana, "numero_respondentes": linha.respondentes}
                )
        dados = {"data_pesquisa": data_pesquisa, "base_calculo": BASE_CALCULO, "expectativas": expectativas, "ausentes": ausentes}
        return Resultado(
            dados=dados,
            procedencia=Procedencia.de([entrada.consulta], url_base=self._cliente.url_anuais()),
            fonte=FONTE_EXPECTATIVAS,
            url_documentacao=URL_DOCUMENTACAO_EXPECTATIVAS,
            caches=(("expectativas", entrada.resultado),),
        )
