"""Adaptador HTTP (FastAPI): rotas v1, erros em problem+json, correlação e operação.

Adaptado do E3 (research.md, R2). O contrato é o arquivo escrito à mão em contracts/portal-transparencia/openapi.yaml;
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

from portal_transparencia.cache import CacheComValidade
from portal_transparencia.config import Configuracao
from portal_transparencia.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado
from portal_transparencia.fonte_transparencia import ClienteTransparencia
from portal_transparencia.relogio import RelogioSistema

CABECALHO_CORRELACAO = "X-Correlation-Id"
_CORRELACAO_VALIDA = re.compile(r"[A-Za-z0-9._-]{1,64}", re.ASCII)


def correlacao_de(valor: str | None) -> str:
    if valor and _CORRELACAO_VALIDA.fullmatch(valor):
        return valor
    return str(uuid.uuid4())


def problema(erro: ErroDominio, correlacao_id: str) -> JSONResponse:
    cabecalhos = {CABECALHO_CORRELACAO: correlacao_id}
    if erro.retry_after is not None and erro.status == 503:
        cabecalhos["Retry-After"] = str(max(1, int(erro.retry_after)))
    return JSONResponse(
        status_code=erro.status,
        media_type="application/problem+json",
        content=erro.problema(correlacao_id),
        headers=cabecalhos,
    )


def _correlacao(request: Request) -> str:
    return getattr(request.state, "correlacao_id", None) or correlacao_de(request.headers.get(CABECALHO_CORRELACAO))


def _problema_do_pedido(request: Request, erro: ErroDominio) -> JSONResponse:
    request.state.erro_tipo = erro.tipo
    return problema(erro, _correlacao(request))


def criar_app(config: Configuracao, *, cliente: ClienteTransparencia | None = None, relogio=None) -> FastAPI:
    relogio = relogio or RelogioSistema()

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI):
        yield
        await app.state.cliente.fechar()

    app = FastAPI(
        title="Serviço de recursos federais por município (Portal da Transparência)",
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
        lifespan=ciclo_de_vida,
    )
    app.state.config = config
    app.state.relogio = relogio
    app.state.cliente = cliente or ClienteTransparencia(config, relogio)
    app.state.cache = CacheComValidade(relogio, config.validade_s)

    @app.middleware("http")
    async def correlacao(request: Request, call_next):
        request.state.correlacao_id = correlacao_de(request.headers.get(CABECALHO_CORRELACAO))
        try:
            resposta = await call_next(request)
        except Exception:  # falha não tratada vira 500 sem detalhes internos (FR-031)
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
        if erro.status_code == 400:
            return _problema_do_pedido(request, EntradaInvalida("pedido mal formado"))
        return _problema_do_pedido(request, ErroInterno("erro interno do serviço"))

    @app.get("/health")
    async def saude():
        return {"status": "ok", "chave_configurada": app.state.cliente.chave_configurada}

    return app
