"""Adaptador HTTP (FastAPI): rotas v1, erros em problem+json, correlação e operação.

Adaptado do E2 (research.md, R2). O contrato é o arquivo escrito à mão em contracts/proposicoes-camara/openapi.yaml;
o OpenAPI automático do FastAPI fica desligado para não existirem dois contratos (ADR 0001).
"""

from __future__ import annotations

import re
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from proposicoes_camara.cache import CacheComValidade
from proposicoes_camara.config import Configuracao
from proposicoes_camara.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado
from proposicoes_camara.fonte_camara import ClienteCamara
from proposicoes_camara.relogio import RelogioSistema
from proposicoes_camara.servico import Resultado, ServicoBusca, ServicoProposicoes, ServicoVotacoes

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


def envelope(resultado: Resultado, request: Request) -> JSONResponse:
    request.state.caches = resultado.caches
    corpo = {"dados": resultado.dados}
    if resultado.paginacao is not None:
        corpo["paginacao"] = resultado.paginacao
    corpo["meta"] = resultado.meta()
    return JSONResponse(corpo)


def _correlacao(request: Request) -> str:
    return getattr(request.state, "correlacao_id", None) or correlacao_de(request.headers.get(CABECALHO_CORRELACAO))


def _problema_do_pedido(request: Request, erro: ErroDominio) -> JSONResponse:
    request.state.erro_tipo = erro.tipo
    return problema(erro, _correlacao(request))


def criar_app(config: Configuracao, *, cliente: ClienteCamara | None = None, relogio=None) -> FastAPI:
    relogio = relogio or RelogioSistema()

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI):
        yield
        await app.state.cliente.fechar()

    app = FastAPI(
        title="Serviço de proposições da Câmara dos Deputados",
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
        lifespan=ciclo_de_vida,
    )
    app.state.config = config
    app.state.cliente = cliente or ClienteCamara(config)
    cache = CacheComValidade(relogio, config.validade_s)
    app.state.cache = cache
    proposicoes = ServicoProposicoes(app.state.cliente, relogio, config, cache)
    votacoes = ServicoVotacoes(app.state.cliente, relogio, config, cache)
    busca = ServicoBusca(app.state.cliente, relogio, config, cache)

    @app.middleware("http")
    async def correlacao(request: Request, call_next):
        request.state.correlacao_id = correlacao_de(request.headers.get(CABECALHO_CORRELACAO))
        try:
            resposta = await call_next(request)
        except Exception:  # falha não tratada vira 500 sem detalhes internos (FR-025)
            request.state.erro_tipo = ErroInterno.tipo
            resposta = problema(ErroInterno("erro interno do serviço"), request.state.correlacao_id)
        resposta.headers[CABECALHO_CORRELACAO] = request.state.correlacao_id
        return resposta

    @app.exception_handler(ErroDominio)
    async def _erro_dominio(request: Request, erro: ErroDominio):
        return _problema_do_pedido(request, erro)

    @app.exception_handler(RequestValidationError)
    async def _validacao(request: Request, erro: RequestValidationError):
        return _problema_do_pedido(request, EntradaInvalida("pedido inválido"))

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, erro: StarletteHTTPException):
        if erro.status_code in (404, 405):
            return _problema_do_pedido(request, NaoEncontrado(f"a rota {request.method} {request.url.path} não existe"))
        return _problema_do_pedido(request, ErroInterno("erro interno do serviço"))

    # --- US3 ---

    @app.get("/v1/proposicoes")
    async def buscar(request: Request):
        # parâmetros crus da query: a validação é do domínio (FR-024), não do FastAPI
        return envelope(await busca.buscar(request.query_params), request)

    # --- US1 ---

    @app.get("/v1/proposicoes/{id}")
    async def obter_proposicao(id: str, request: Request):
        # o id é lido cru do caminho: o erro sai como entrada-invalida do domínio, não do FastAPI
        return envelope(await proposicoes.proposicao(id), request)

    @app.get("/v1/proposicoes/{id}/tramitacao")
    async def tramitacao(id: str, request: Request):
        return envelope(await proposicoes.tramitacao(id), request)

    # --- US2 ---

    @app.get("/v1/proposicoes/{id}/votacoes")
    async def votacoes_da_proposicao(id: str, request: Request):
        return envelope(await votacoes.da_proposicao(id), request)

    @app.get("/v1/votacoes/{id}")
    async def obter_votacao(id: str, request: Request):
        return envelope(await votacoes.votacao(id), request)

    # --- US5 ---

    @app.get("/v1/votacoes/{id}/votos")
    async def votos_da_votacao(id: str, request: Request):
        return envelope(await votacoes.votos(id), request)

    @app.get("/health")
    async def saude():
        return {"status": "ok"}

    return app
