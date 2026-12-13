"""Adaptador HTTP (FastAPI): rotas v1, erros em problem+json, correlação e operação.

Adaptado do E2 (research.md, R2). O contrato é o arquivo escrito à mão em contracts/proposicoes-camara/openapi.yaml;
o OpenAPI automático do FastAPI fica desligado para não existirem dois contratos (ADR 0001).
"""

from __future__ import annotations

import re
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match

from proposicoes_camara import registro
from proposicoes_camara.cache import CacheComValidade
from proposicoes_camara.config import Configuracao
from proposicoes_camara.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado
from proposicoes_camara.fonte_camara import CONSULTAS, ClienteCamara
from proposicoes_camara.metricas import Metricas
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
    metricas = Metricas()
    registro.configurar()
    app.state.config = config
    app.state.metricas = metricas
    app.state.cliente = cliente or ClienteCamara(
        config, ao_medir=metricas.observar_fonte, ao_evento=registro.registrar_evento
    )
    cache = CacheComValidade(relogio, config.validade_s)
    app.state.cache = cache
    proposicoes = ServicoProposicoes(app.state.cliente, relogio, config, cache)
    votacoes = ServicoVotacoes(app.state.cliente, relogio, config, cache)
    busca = ServicoBusca(app.state.cliente, relogio, config, cache)

    def modelo_da_rota(request: Request) -> str:
        """Modelo da rota (/v1/votacoes/{id}), para não multiplicar séries de métricas."""
        for rota in app.router.routes:
            correspondencia, _ = rota.matches(request.scope)
            if correspondencia == Match.FULL:
                return getattr(rota, "path", "nao-encontrado")
        return "nao-encontrado"

    @app.middleware("http")
    async def correlacao_e_medicao(request: Request, call_next):
        inicio = time.monotonic()
        request.state.correlacao_id = correlacao_de(request.headers.get(CABECALHO_CORRELACAO))
        marcador_correlacao = registro.CORRELACAO.set(request.state.correlacao_id)
        consultas: list[str] = []
        marcador_consultas = CONSULTAS.set(consultas)
        try:
            resposta = await call_next(request)
        except Exception:  # falha não tratada vira 500 sem detalhes internos (FR-025)
            request.state.erro_tipo = ErroInterno.tipo
            resposta = problema(ErroInterno("erro interno do serviço"), request.state.correlacao_id)
        finally:
            CONSULTAS.reset(marcador_consultas)
            registro.CORRELACAO.reset(marcador_correlacao)
        resposta.headers[CABECALHO_CORRELACAO] = request.state.correlacao_id

        rota = modelo_da_rota(request)
        caches = getattr(request.state, "caches", ())
        metricas.registrar_pedido(
            rota, resposta.status_code, getattr(request.state, "erro_tipo", None), caches, len(consultas)
        )
        registro.registrar_pedido(
            correlacao_id=request.state.correlacao_id,
            metodo=request.method,
            rota=rota,
            status=resposta.status_code,
            duracao_ms=(time.monotonic() - inicio) * 1000,
            caches=caches,
            consultas=len(consultas),
        )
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

    @app.get("/metrics")
    async def exportar_metricas():
        conteudo, tipo = metricas.exportar()
        return Response(content=conteudo, media_type=tipo)

    return app
