"""Casos de uso do serviço. Não importa FastAPI (portas e adaptadores).

Todas as consultas de um pedido correm dentro de um único prazo (research.md, R10), em uma ou duas etapas (a
segunda depende de um identificador que só a primeira traz, como o órgão da situação). Quando o prazo estoura, uma
chave com cópia vencida é servida como desatualizada; as demais viram "fonte lenta". Adaptado do E2.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from proposicoes_camara.cache import CacheComValidade, Entrada, Validade
from proposicoes_camara.config import Configuracao
from proposicoes_camara.dominio import (
    FONTE,
    LICENCA,
    URL_DOCUMENTACAO,
    Filtros,
    Procedencia,
    chave_filtros,
    deputado_id_da_uri,
    id_da_uri,
    inteiro_obrigatorio,
    ler_data,
    ler_data_hora,
    ler_resultado,
    texto_obrigatorio,
    texto_ou_nulo,
    validar_id_proposicao,
    validar_filtros,
    validar_id_votacao,
)
from proposicoes_camara.erros import ErroDominio, FonteLenta, NaoEncontrado, RespostaInesperada
from proposicoes_camara.paginas import paginacao, paginas_da_fonte, recortar
from proposicoes_camara.resumo import resumir, votos_individuais

Buscar = Callable[[], Awaitable[tuple[Any, str]]]


def formatar_momento(momento: datetime) -> str:
    momento = momento.astimezone(UTC)
    return momento.strftime("%Y-%m-%dT%H:%M:%S.") + f"{momento.microsecond // 1000:03d}Z"


@dataclass(frozen=True)
class Pedido:
    """Uma chave da cópia guardada a obter, com o recurso (para as métricas) e a parte (para os erros, FR-030)."""

    chave: str
    buscar: Buscar
    recurso: str
    parte: str
    validade_s: Validade = None


@dataclass(frozen=True)
class Resultado:
    dados: Any
    procedencia: Procedencia
    caches: tuple[tuple[str, str], ...] = field(default=())  # (recurso, acerto | falta | desatualizado)
    paginacao: dict[str, int] | None = None

    def meta(self) -> dict[str, Any]:
        p = self.procedencia
        return {
            "fonte": FONTE,
            "url_fonte": p.url_fonte,
            "url_documentacao": URL_DOCUMENTACAO,
            "licenca": LICENCA,
            "coletado_em": formatar_momento(p.coletado_em),
            "desatualizado": p.desatualizado,
            "consultas": [
                {
                    "url_fonte": c.url_fonte,
                    "coletado_em": formatar_momento(c.coletado_em),
                    "desatualizado": c.desatualizado,
                }
                for c in p.consultas
            ],
        }


def _combinar(erros: Sequence[BaseException]) -> BaseException:
    """Um "não encontrado" vale sozinho; senão, o tipo da primeira falha, com o detalhe de todas (E2)."""
    for erro in erros:
        if not isinstance(erro, ErroDominio):
            return erro
    for erro in erros:
        if isinstance(erro, NaoEncontrado):
            return erro
    if len(erros) == 1:
        return erros[0]
    primeiro = erros[0]
    return type(primeiro)("; ".join(e.detalhe for e in erros))  # type: ignore[union-attr]


async def obter_no_prazo(
    cache: CacheComValidade, pedidos: Sequence[Pedido], limite: float, prazo_s: float
) -> list[Entrada]:
    """Obtém as chaves em paralelo, até o `limite` do pedido (tempo do laço). Uma falha cita a parte."""

    async def um(pedido: Pedido) -> Entrada:
        erro: ErroDominio
        try:
            async with asyncio.timeout_at(limite):
                return await cache.obter(pedido.chave, pedido.buscar, pedido.validade_s)
        except TimeoutError:
            if (vencida := cache.vencida(pedido.chave)) is not None:
                return vencida
            erro = FonteLenta(f"a Câmara não respondeu dentro do prazo de {prazo_s:g} s")
        except ErroDominio as e:
            erro = e
        raise erro.da_parte(pedido.parte)

    resultados = await asyncio.gather(*(um(p) for p in pedidos), return_exceptions=True)
    erros = [r for r in resultados if isinstance(r, BaseException)]
    if erros:
        raise _combinar(erros)
    return list(resultados)  # type: ignore[arg-type]


def montar(parte: str, funcao: Callable[..., Any], *args: Any) -> Any:
    """Monta uma parte da resposta a partir dos dados da fonte; um campo fora do formato cita a parte."""
    try:
        return funcao(*args)
    except ErroDominio as erro:
        raise erro.da_parte(parte) from None
    except (KeyError, TypeError, AttributeError, ValueError):
        raise RespostaInesperada("a Câmara respondeu num formato inesperado", parte=parte) from None


class _Servico:
    def __init__(self, cliente, relogio, config: Configuracao, cache: CacheComValidade) -> None:
        self._cliente = cliente
        self._relogio = relogio
        self._config = config
        self._cache = cache

    def _limite(self, prazo_s: float | None = None) -> float:
        return asyncio.get_running_loop().time() + (prazo_s or self._config.prazo_fonte_s)

    async def _obter(self, pedidos: Sequence[Pedido], limite: float, prazo_s: float | None = None) -> list[Entrada]:
        return await obter_no_prazo(self._cache, pedidos, limite, prazo_s or self._config.prazo_fonte_s)

    def _resultado(self, dados: Any, entradas: Sequence[Entrada], pedidos: Sequence[Pedido], **extra: Any) -> Resultado:
        return Resultado(
            dados=dados,
            procedencia=Procedencia.de([e.consulta for e in entradas], url_base=self._cliente.base),
            caches=tuple((p.recurso, e.resultado) for p, e in zip(pedidos, entradas, strict=True)),
            **extra,
        )

    def _pedido_orgao(self, id_orgao: int) -> Pedido:
        return Pedido(
            f"orgao:{id_orgao}",
            lambda: self._cliente.orgao(id_orgao),
            "orgao",
            f"órgão {id_orgao}",
            self._config.validade_longa_s,
        )


# --- montagem (data-model.md) ---


def _orgao(dados: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": inteiro_obrigatorio(dados, "id"),
        "sigla": texto_obrigatorio(dados, "sigla"),
        "nome": texto_obrigatorio(dados, "nome"),
    }


def _proposicao_resumo(dados: Mapping[str, Any]) -> dict[str, Any]:
    tipo = texto_obrigatorio(dados, "siglaTipo")
    numero = inteiro_obrigatorio(dados, "numero")
    ano = inteiro_obrigatorio(dados, "ano")
    return {
        "id": inteiro_obrigatorio(dados, "id"),
        "tipo": tipo,
        "numero": numero,
        "ano": ano,
        "identificacao": f"{tipo} {numero}/{ano}",
        "ementa": texto_obrigatorio(dados, "ementa"),
        "data_apresentacao": ler_data_hora(dados.get("dataApresentacao")),
    }


def _status(dados: Mapping[str, Any]) -> Mapping[str, Any]:
    status = dados.get("statusProposicao")
    if not isinstance(status, dict):
        raise RespostaInesperada("a proposição veio sem a situação atual")
    return status


def _autores(autores: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    def ordem(autor: Mapping[str, Any]) -> float:
        valor = autor.get("ordemAssinatura")
        return valor if isinstance(valor, int) else float("inf")

    return [
        {
            "nome": texto_obrigatorio(autor, "nome"),
            "tipo": texto_obrigatorio(autor, "tipo"),
            "deputado_id": deputado_id_da_uri(autor.get("uri")),
            "proponente": autor.get("proponente") == 1,
        }
        for autor in sorted(autores, key=ordem)
    ]


def _situacao(status: Mapping[str, Any], orgao: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "descricao": texto_ou_nulo(status.get("descricaoSituacao")),
        "orgao": _orgao(orgao),
        "ultimo_andamento": texto_obrigatorio(status, "descricaoTramitacao"),
        "despacho": texto_ou_nulo(status.get("despacho")),
        "data_hora": ler_data_hora(status.get("dataHora")),
        "regime": texto_ou_nulo(status.get("regime")),
        "apreciacao": texto_ou_nulo(status.get("apreciacao")),
    }


def _andamentos(itens: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    # `sequencia` não é única na fonte: a PEC 45/2019 tem 5 pares de andamentos distintos com a mesma sequência
    # (verificação real de 2026-12-13). Todos entram, como publicados; no empate, vale a ordem da Câmara.
    andamentos = [
        {
            "sequencia": inteiro_obrigatorio(item, "sequencia"),
            "data_hora": ler_data_hora(item.get("dataHora")),
            "orgao_sigla": texto_obrigatorio(item, "siglaOrgao"),
            "descricao": texto_obrigatorio(item, "descricaoTramitacao"),
            "situacao": texto_ou_nulo(item.get("descricaoSituacao")),
            "despacho": texto_ou_nulo(item.get("despacho")),
        }
        for item in itens
    ]
    return sorted(andamentos, key=lambda a: (a["data_hora"], a["sequencia"]))


# --- US1 ---


class ServicoProposicoes(_Servico):
    async def proposicao(self, id_texto: str) -> Resultado:
        """Proposição e autores em paralelo; depois o órgão da situação atual (research.md, R8)."""
        id_ = validar_id_proposicao(id_texto)
        limite = self._limite()
        pedidos = [
            Pedido(f"proposicao:{id_}", lambda: self._cliente.proposicao(id_), "proposicao", f"proposição {id_}"),
            Pedido(f"autores:{id_}", lambda: self._cliente.autores(id_), "autores", f"autores da proposição {id_}"),
        ]
        entradas = await self._obter(pedidos, limite)
        dados, autores = entradas[0].dados, entradas[1].dados

        parte = f"proposição {id_}"
        status = montar(parte, _status, dados)
        id_orgao = montar(parte, id_da_uri, status.get("uriOrgao"))
        pedido_orgao = self._pedido_orgao(id_orgao)
        (entrada_orgao,) = await self._obter([pedido_orgao], limite)

        proposicao = montar(parte, _proposicao_resumo, dados)
        proposicao["tipo_nome"] = montar(parte, texto_obrigatorio, dados, "descricaoTipo")
        proposicao["ementa_detalhada"] = montar(parte, texto_ou_nulo, dados.get("ementaDetalhada"))
        proposicao["autores"] = montar(f"autores da proposição {id_}", _autores, autores)
        proposicao["situacao"] = montar(parte, _situacao, status, entrada_orgao.dados)
        return self._resultado(proposicao, [*entradas, entrada_orgao], [*pedidos, pedido_orgao])

    async def tramitacao(self, id_texto: str) -> Resultado:
        id_ = validar_id_proposicao(id_texto)
        parte = f"tramitação da proposição {id_}"
        pedido = Pedido(f"tramitacao:{id_}", lambda: self._cliente.tramitacoes(id_), "tramitacao", parte)
        entradas = await self._obter([pedido], self._limite())
        return self._resultado(montar(parte, _andamentos, entradas[0].dados), entradas, [pedido])


# --- US3 ---


class ServicoBusca(_Servico):
    def _pedido_pagina(self, filtros: Filtros, numero: int) -> Pedido:
        return Pedido(
            f"busca:{chave_filtros(filtros)}:{numero}",
            lambda: self._cliente.buscar(filtros, numero),
            "busca",
            f"busca, página {numero} da Câmara",
        )

    async def buscar(self, params: Mapping[str, str]) -> Resultado:
        """Valida antes de consultar (FR-024); páginas da fonte em paralelo, cada uma com sua cópia (R5)."""
        filtros = validar_filtros(params, self._relogio.hoje_sp())
        prazo_s = self._cliente.prazo_da_busca(filtros)
        limite = self._limite(prazo_s)
        numeros = paginas_da_fonte(filtros.pagina, filtros.itens)
        pedidos = [self._pedido_pagina(filtros, n) for n in numeros]
        entradas = await self._obter(pedidos, limite, prazo_s)
        paginas_obtidas = [montar(p.parte, _pagina_da_busca, e.dados) for p, e in zip(pedidos, entradas, strict=True)]
        itens_fonte = recortar([itens for itens, _ in paginas_obtidas], numeros[0], filtros.pagina, filtros.itens)
        total = paginas_obtidas[0][1]

        if total == 0 and not paginas_obtidas[0][0] and numeros[0] > 1:
            # Além do fim a fonte diz total 0; o total real vem de uma página de 1 item (R5).
            pedido_total = Pedido(
                f"busca-total:{chave_filtros(filtros)}",
                lambda: self._cliente.buscar(filtros, 1, 1),
                "busca",
                "total da busca",
            )
            (entrada_total,) = await self._obter([pedido_total], limite, prazo_s)
            total = montar(pedido_total.parte, _pagina_da_busca, entrada_total.dados)[1]
            pedidos, entradas = [*pedidos, pedido_total], [*entradas, entrada_total]

        dados = [montar("busca", _proposicao_resumo, item) for item in itens_fonte]
        return self._resultado(
            dados, entradas, pedidos, paginacao=paginacao(filtros.pagina, filtros.itens, total)
        )


def _pagina_da_busca(dados: Any) -> tuple[list[Mapping[str, Any]], int]:
    itens, total = dados
    if not isinstance(itens, list) or not all(isinstance(i, dict) for i in itens):
        raise RespostaInesperada("a busca da Câmara trouxe itens fora do formato")
    return itens, total


# --- US2 ---


def _votacao_resumo(item: Mapping[str, Any]) -> dict[str, Any]:
    registro = item.get("dataHoraRegistro")
    return {
        "id": validar_id_votacao_da_fonte(item.get("id")),
        "data": ler_data(item.get("data")),
        "data_hora_registro": None if registro is None else ler_data_hora(registro),
        "orgao_sigla": texto_obrigatorio(item, "siglaOrgao"),
        "descricao": texto_ou_nulo(item.get("descricao")) or "",
        "resultado": ler_resultado(item.get("aprovacao")),
        # O detalhe de uma votação (/votacoes/{id}) não traz `proposicaoObjeto`; só a lista da proposição traz.
        "objeto": texto_ou_nulo(item.get("proposicaoObjeto")),
    }


def validar_id_votacao_da_fonte(valor: Any) -> str:
    if not isinstance(valor, str):
        raise RespostaInesperada("uma votação veio sem identificador")
    try:
        return validar_id_votacao(valor)
    except ErroDominio:
        raise RespostaInesperada("uma votação veio com identificador fora do formato") from None


def _votacoes(itens: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    votacoes = [_votacao_resumo(item) for item in itens]
    return sorted(votacoes, key=lambda v: (v["data"], v["data_hora_registro"] or "", v["id"]))


def _id_do_orgao(votacao: Mapping[str, Any]) -> int:
    id_orgao = votacao.get("idOrgao")
    if isinstance(id_orgao, int) and not isinstance(id_orgao, bool) and id_orgao > 0:
        return id_orgao
    return id_da_uri(votacao.get("uriOrgao"))


class ServicoVotacoes(_Servico):
    def _validade_da_votacao(self, data: Any) -> float:
        """Votação encerrada (data anterior a hoje) não muda: validade longa (research.md, R10)."""
        hoje = self._relogio.hoje_sp().isoformat()
        encerrada = isinstance(data, str) and data < hoje
        return self._config.validade_longa_s if encerrada else self._config.validade_s

    def _pedido_votos(self, id_: str, validade: float) -> Pedido:
        return Pedido(f"votos:{id_}", lambda: self._cliente.votos(id_), "votos", f"votos da votação {id_}", validade)

    async def da_proposicao(self, id_texto: str) -> Resultado:
        id_ = validar_id_proposicao(id_texto)
        parte = f"votações da proposição {id_}"
        pedido = Pedido(f"votacoes:{id_}", lambda: self._cliente.votacoes_da_proposicao(id_), "votacoes", parte)
        entradas = await self._obter([pedido], self._limite())
        return self._resultado(montar(parte, _votacoes, entradas[0].dados), entradas, [pedido])

    async def votacao(self, id_texto: str) -> Resultado:
        """A votação primeiro (a data decide a validade); depois votos, orientações e órgão em paralelo."""
        id_ = validar_id_votacao(id_texto)
        limite = self._limite()
        parte = f"votação {id_}"
        pedido_votacao = Pedido(
            f"votacao:{id_}",
            lambda: self._cliente.votacao(id_),
            "votacao",
            parte,
            lambda dados: self._validade_da_votacao(dados.get("data") if isinstance(dados, dict) else None),
        )
        (entrada_votacao,) = await self._obter([pedido_votacao], limite)
        dados = entrada_votacao.dados
        validade = self._validade_da_votacao(dados.get("data"))
        id_orgao = montar(parte, _id_do_orgao, dados)
        pedidos = [
            self._pedido_votos(id_, validade),
            Pedido(
                f"orientacoes:{id_}",
                lambda: self._cliente.orientacoes(id_),
                "orientacoes",
                f"orientações da votação {id_}",
                validade,
            ),
            self._pedido_orgao(id_orgao),
        ]
        votos, orientacoes, orgao = await self._obter(pedidos, limite)

        votacao = montar(parte, _votacao_resumo, dados)
        votacao["orgao"] = montar(parte, _orgao, orgao.dados)
        resumo = montar(f"votos da votação {id_}", resumir, votos.dados, orientacoes.dados)
        votacao.update(resumo)
        return self._resultado(votacao, [entrada_votacao, votos, orientacoes, orgao], [pedido_votacao, *pedidos])

    async def votos(self, id_texto: str) -> Resultado:
        """Reaproveita a cópia `votos:{id}` do detalhe. A validade longa só vale se a votação já estiver guardada
        (é ela que traz a data); senão, 1 h, sem uma consulta a mais só para decidir a validade."""
        id_ = validar_id_votacao(id_texto)
        votacao = self._cache.guardada(f"votacao:{id_}")
        validade = self._validade_da_votacao(votacao.get("data") if isinstance(votacao, dict) else None)
        pedido = self._pedido_votos(id_, validade)
        entradas = await self._obter([pedido], self._limite())
        votos = montar(pedido.parte, votos_individuais, entradas[0].dados)
        return self._resultado({"votacao_id": id_, "nominal": bool(votos), "votos": votos}, entradas, [pedido])
