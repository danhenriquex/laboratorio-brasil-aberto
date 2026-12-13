"""Adaptador HTTP (FastAPI): rotas v1, erros em problem+json, correlação e operação.

Adaptado do E1 (research.md, R2). O contrato é o arquivo escrito à mão em contracts/series-bcb/openapi.yaml; o
OpenAPI automático do FastAPI fica desligado para não existirem dois contratos (ADR 0001).
"""

from __future__ import annotations

import re
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from series_bcb import catalogo
from series_bcb.cache import CacheComValidade
from series_bcb.config import Configuracao
from series_bcb.dominio import validar_codigo
from series_bcb.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado
from series_bcb.fonte_expectativas import ClienteExpectativas
from series_bcb.fonte_sgs import ClienteSGS
from series_bcb.relogio import RelogioSistema
from series_bcb.saida_json import RespostaJSON
from series_bcb.servico import Resultado, ServicoExpectativas, ServicoSeries

CABECALHO_CORRELACAO = "X-Correlation-Id"
_CORRELACAO_VALIDA = re.compile(r"[A-Za-z0-9._-]{1,64}", re.ASCII)


def correlacao_de(valor: str | None) -> str:
    if valor and _CORRELACAO_VALIDA.fullmatch(valor):
        return valor
    return str(uuid.uuid4())


def problema(erro: ErroDominio, correlacao_id: str) -> JSONResponse:
    return JSONResponse(
        status_code=erro.status,
        media_type="application/problem+json",
        content={
            "type": erro.urn,
            "title": erro.titulo,
            "status": erro.status,
            "detail": erro.detalhe,
            "correlacao_id": correlacao_id,
        },
        headers={CABECALHO_CORRELACAO: correlacao_id},
    )


def envelope(resultado: Resultado, request: Request) -> RespostaJSON:
    request.state.caches = resultado.caches
    return RespostaJSON({"dados": resultado.dados, "meta": resultado.meta()})


def meta_catalogo() -> dict:
    """O catálogo não consulta a fonte: o meta diz quando ele foi conferido (data-model, MetaCatalogo)."""
    return {
        "fonte": catalogo.FONTE,
        "url_documentacao": catalogo.URL_DOCUMENTACAO,
        "licenca": catalogo.LICENCA,
        "verificado_em": catalogo.VERIFICADO_EM,
    }


def _correlacao(request: Request) -> str:
    return getattr(request.state, "correlacao_id", None) or correlacao_de(request.headers.get(CABECALHO_CORRELACAO))


def criar_app(
    config: Configuracao,
    *,
    cliente_sgs: ClienteSGS | None = None,
    cliente_expectativas: ClienteExpectativas | None = None,
    relogio=None,
) -> FastAPI:
    relogio = relogio or RelogioSistema()

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI):
        yield
        await app.state.cliente_sgs.fechar()
        await app.state.cliente_expectativas.fechar()

    app = FastAPI(
        title="Serviço de séries do Banco Central",
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
        lifespan=ciclo_de_vida,
    )
    app.state.config = config
    app.state.cliente_sgs = cliente_sgs or ClienteSGS(config)
    cache = CacheComValidade(relogio, config.validade_s)
    app.state.cliente_expectativas = cliente_expectativas or ClienteExpectativas(config)
    servico = ServicoSeries(app.state.cliente_sgs, relogio, config, cache)
    expectativas = ServicoExpectativas(app.state.cliente_expectativas, relogio, config, cache)

    @app.middleware("http")
    async def correlacao(request: Request, call_next):
        request.state.correlacao_id = correlacao_de(request.headers.get(CABECALHO_CORRELACAO))
        try:
            resposta = await call_next(request)
        except Exception:  # falha não tratada vira 500 sem detalhes internos (FR-013)
            resposta = problema(ErroInterno("erro interno do serviço"), request.state.correlacao_id)
        resposta.headers[CABECALHO_CORRELACAO] = request.state.correlacao_id
        return resposta

    @app.exception_handler(ErroDominio)
    async def _erro_dominio(request: Request, erro: ErroDominio):
        return problema(erro, _correlacao(request))

    @app.exception_handler(RequestValidationError)
    async def _validacao(request: Request, erro: RequestValidationError):
        return problema(EntradaInvalida("pedido inválido"), _correlacao(request))

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, erro: StarletteHTTPException):
        if erro.status_code in (404, 405):
            return problema(NaoEncontrado(f"a rota {request.method} {request.url.path} não existe"), _correlacao(request))
        return problema(ErroInterno("erro interno do serviço"), _correlacao(request))

    @app.get("/v1/indicadores/atuais")
    async def indicadores_atuais(request: Request):
        return envelope(await servico.indicadores_atuais(), request)

    @app.get("/v1/series")
    async def listar_series():
        return RespostaJSON({"dados": [s.completa() for s in catalogo.SERIES], "meta": meta_catalogo()})

    @app.get("/v1/series/{codigo}")
    async def obter_serie(codigo: str):
        serie = catalogo.buscar(validar_codigo(codigo))
        return RespostaJSON({"dados": serie.completa(), "meta": meta_catalogo()})

    @app.get("/v1/series/{codigo}/observacoes")
    async def observacoes(codigo: str, request: Request):
        # inicio e fim lidos crus da query: o erro sai como entrada-invalida do domínio, não do FastAPI
        q = request.query_params
        return envelope(await servico.observacoes(codigo, q.get("inicio"), q.get("fim")), request)

    @app.get("/v1/expectativas")
    async def expectativas_recentes(request: Request):
        return envelope(await expectativas.recentes(), request)

    @app.get("/v1/expectativas/{indicador}")
    async def expectativas_do_indicador(indicador: str, request: Request):
        return envelope(await expectativas.recentes(indicador), request)

    @app.get("/health")
    async def saude():
        return {"status": "ok"}

    return app
