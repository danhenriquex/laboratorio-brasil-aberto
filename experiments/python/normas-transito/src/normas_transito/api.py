"""Adaptador HTTP (FastAPI): rotas v1, erros em problem+json, correlação e operação. Adaptado do E3.

O contrato é o arquivo escrito à mão em contracts/normas-transito/openapi.yaml; o OpenAPI automático do FastAPI fica
desligado para não existirem dois contratos (ADR 0001).
"""

from __future__ import annotations

import re
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match

from normas_transito import registro, textos
from normas_transito.config import Configuracao
from normas_transito.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado
from normas_transito.metricas import Metricas
from normas_transito.relogio import RelogioSistema

CABECALHO_CORRELACAO = "X-Correlation-Id"
_CORRELACAO_VALIDA = re.compile(r"[A-Za-z0-9._-]{1,64}", re.ASCII)


def correlacao_de(valor: str | None) -> str:
    if valor and _CORRELACAO_VALIDA.fullmatch(valor):
        return valor
    return str(uuid.uuid4())


def problema(erro: ErroDominio, correlacao_id: str) -> JSONResponse:
    conteudo = {
        "type": erro.urn,
        "title": erro.titulo,
        "status": erro.status,
        "detail": erro.detalhe,
        "correlacao_id": correlacao_id,
    }
    if isinstance(erro, NaoEncontrado):
        conteudo["cobertura"] = erro.cobertura or textos.COBERTURA
    return JSONResponse(
        status_code=erro.status,
        media_type="application/problem+json",
        content=conteudo,
        headers={CABECALHO_CORRELACAO: correlacao_id},
    )


def _correlacao(request: Request) -> str:
    return getattr(request.state, "correlacao_id", None) or correlacao_de(request.headers.get(CABECALHO_CORRELACAO))


def _problema_do_pedido(request: Request, erro: ErroDominio) -> JSONResponse:
    request.state.erro_tipo = erro.tipo
    return problema(erro, _correlacao(request))


def criar_app(config: Configuracao, *, relogio=None) -> FastAPI:
    relogio = relogio or RelogioSistema()
    app = FastAPI(title="Serviço de normas de trânsito", openapi_url=None, docs_url=None, redoc_url=None)
    metricas = Metricas()
    registro.configurar()
    app.state.config = config
    app.state.metricas = metricas
    app.state.relogio = relogio

    def modelo_da_rota(request: Request) -> str:
        """Modelo da rota (/v1/normas/{norma}/dispositivo), para não multiplicar séries nem registrar parâmetros."""
        for rota in app.router.routes:
            correspondencia, _ = rota.matches(request.scope)
            if correspondencia == Match.FULL:
                return getattr(rota, "path", "nao-encontrado")
        return "nao-encontrado"

    @app.middleware("http")
    async def correlacao_e_medicao(request: Request, call_next):
        inicio = time.monotonic()
        request.state.correlacao_id = correlacao_de(request.headers.get(CABECALHO_CORRELACAO))
        marcador = registro.CORRELACAO.set(request.state.correlacao_id)
        try:
            resposta = await call_next(request)
        except Exception:  # falha não tratada vira 500 sem detalhes internos
            request.state.erro_tipo = ErroInterno.tipo
            resposta = problema(ErroInterno(textos.ERRO_INTERNO), request.state.correlacao_id)
        finally:
            registro.CORRELACAO.reset(marcador)
        resposta.headers[CABECALHO_CORRELACAO] = request.state.correlacao_id
        rota = modelo_da_rota(request)
        metricas.registrar_pedido(rota, resposta.status_code, getattr(request.state, "erro_tipo", None))
        registro.registrar_pedido(
            correlacao_id=request.state.correlacao_id,
            metodo=request.method,
            rota=rota,
            status=resposta.status_code,
            duracao_ms=(time.monotonic() - inicio) * 1000,
            copia=getattr(request.state, "copia", None),
        )
        return resposta

    @app.exception_handler(ErroDominio)
    async def _erro_dominio(request: Request, erro: ErroDominio):
        return _problema_do_pedido(request, erro)

    @app.exception_handler(RequestValidationError)
    async def _validacao(request: Request, erro: RequestValidationError):
        return _problema_do_pedido(request, EntradaInvalida(textos.PEDIDO_INVALIDO))

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, erro: StarletteHTTPException):
        if erro.status_code in (404, 405):
            detalhe = textos.NAO_ENCONTREI_ROTA.format(metodo=request.method, caminho=request.url.path)
            return _problema_do_pedido(request, NaoEncontrado(detalhe))
        return _problema_do_pedido(request, ErroInterno(textos.ERRO_INTERNO))

    @app.get("/health")
    async def saude():
        return {"status": "ok"}

    @app.get("/metrics")
    async def exportar_metricas():
        conteudo, tipo = metricas.exportar()
        return Response(content=conteudo, media_type=tipo)

    return app
