"""Adaptador HTTP (FastAPI): rotas v1, erros em problem+json, correlação e operação. Adaptado do E6.

O contrato é o arquivo escrito à mão em contracts/indicadores-cvm/openapi.yaml; o OpenAPI automático do FastAPI fica
desligado para não existirem dois contratos (ADR 0001). O serviço (`servico.py`) não importa FastAPI.
"""

from __future__ import annotations

import re
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match

from indicadores_cvm import registro
from indicadores_cvm.config import Configuracao
from indicadores_cvm.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado
from indicadores_cvm.relogio import RelogioSistema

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
        content=erro.problema(correlacao_id),
        headers={CABECALHO_CORRELACAO: correlacao_id, **erro.cabecalhos()},
    )


def _problema_do_pedido(request: Request, erro: ErroDominio) -> JSONResponse:
    request.state.erro_tipo = erro.tipo
    correlacao = getattr(request.state, "correlacao_id", None) or correlacao_de(
        request.headers.get(CABECALHO_CORRELACAO)
    )
    return problema(erro, correlacao)


def criar_app(config: Configuracao, *, servico=None, relogio=None) -> FastAPI:
    relogio = relogio or RelogioSistema()
    app = FastAPI(
        title="Serviço de indicadores de empresas abertas (CVM)",
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
    )
    app.state.config = config
    app.state.relogio = relogio
    app.state.servico = servico
    registro.configurar()

    def modelo_da_rota(request: Request) -> str:
        """O modelo da rota (/v1/cargas/{id}), para não registrar valores."""
        for rota in app.router.routes:
            correspondencia, _ = rota.matches(request.scope)
            if correspondencia == Match.FULL:
                return getattr(rota, "path", "nao-encontrado")
        return "nao-encontrado"

    @app.middleware("http")
    async def correlacao_e_medicao(request: Request, call_next):
        inicio = time.monotonic()
        request.state.correlacao_id = correlacao_de(request.headers.get(CABECALHO_CORRELACAO))
        try:
            resposta = await call_next(request)
        except Exception:  # falha não tratada vira 500 sem detalhes internos
            request.state.erro_tipo = ErroInterno.tipo
            resposta = problema(ErroInterno("erro interno do serviço"), request.state.correlacao_id)
        resposta.headers[CABECALHO_CORRELACAO] = request.state.correlacao_id
        registro.registrar_pedido(
            correlacao_id=request.state.correlacao_id,
            metodo=request.method,
            rota=modelo_da_rota(request),
            status=resposta.status_code,
            duracao_ms=(time.monotonic() - inicio) * 1000,
        )
        return resposta

    @app.exception_handler(ErroDominio)
    async def _erro_dominio(request: Request, erro: ErroDominio):
        return _problema_do_pedido(request, erro)

    @app.exception_handler(RequestValidationError)
    async def _validacao(request: Request, erro: RequestValidationError):
        return _problema_do_pedido(request, EntradaInvalida("pedido", "pedido inválido"))

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, erro: StarletteHTTPException):
        if erro.status_code in (404, 405):
            return _problema_do_pedido(request, NaoEncontrado(f"a rota {request.method} {request.url.path} não existe"))
        if erro.status_code == 400:
            return _problema_do_pedido(request, EntradaInvalida("pedido", "pedido mal formado"))
        return _problema_do_pedido(request, ErroInterno("erro interno do serviço"))

    @app.get("/health")
    async def saude():
        carregada = bool(servico is not None and servico.base_carregada())
        return {"status": "ok", "base_carregada": carregada}

    return app
