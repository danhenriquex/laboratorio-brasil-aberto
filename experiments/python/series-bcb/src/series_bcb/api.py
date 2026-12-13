"""Adaptador HTTP (FastAPI): rotas v1, erros em problem+json, correlação e operação.

Adaptado do E1 (research.md, R2). O contrato é o arquivo escrito à mão em contracts/series-bcb/openapi.yaml; o
OpenAPI automático do FastAPI fica desligado para não existirem dois contratos (ADR 0001).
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

from series_bcb import catalogo, registro
from series_bcb.cache import CacheComValidade
from series_bcb.config import Configuracao
from series_bcb.dominio import validar_codigo
from series_bcb.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado
from series_bcb.fonte_expectativas import ClienteExpectativas
from series_bcb.fonte_sgs import ClienteSGS
from series_bcb.metricas import Metricas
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


def _problema_do_pedido(request: Request, erro: ErroDominio) -> JSONResponse:
    request.state.erro_tipo = erro.tipo
    return problema(erro, _correlacao(request))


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
    metricas = Metricas()
    registro.configurar()

    app.state.config = config
    app.state.metricas = metricas
    app.state.cliente_sgs = cliente_sgs or ClienteSGS(
        config, ao_medir=metricas.observar_fonte, ao_evento=registro.registrar_evento
    )
    app.state.cliente_expectativas = cliente_expectativas or ClienteExpectativas(
        config, ao_medir=metricas.observar_fonte, ao_evento=registro.registrar_evento
    )
    cache = CacheComValidade(relogio, config.validade_s)
    servico = ServicoSeries(app.state.cliente_sgs, relogio, config, cache)
    expectativas = ServicoExpectativas(app.state.cliente_expectativas, relogio, config, cache)

    def modelo_da_rota(request: Request) -> str:
        """Modelo da rota (/v1/series/{codigo}/observacoes), para não multiplicar séries de métricas."""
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
        except Exception:  # falha não tratada vira 500 sem detalhes internos (FR-013)
            request.state.erro_tipo = ErroInterno.tipo
            resposta = problema(ErroInterno("erro interno do serviço"), request.state.correlacao_id)
        finally:
            registro.CORRELACAO.reset(marcador)
        resposta.headers[CABECALHO_CORRELACAO] = request.state.correlacao_id

        rota = modelo_da_rota(request)
        caches = getattr(request.state, "caches", ())
        metricas.registrar_pedido(rota, resposta.status_code, getattr(request.state, "erro_tipo", None), caches)
        registro.registrar_pedido(
            correlacao_id=request.state.correlacao_id,
            metodo=request.method,
            rota=rota,
            status=resposta.status_code,
            duracao_ms=(time.monotonic() - inicio) * 1000,
            caches=caches,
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

    # --- US1 ---

    @app.get("/v1/indicadores/atuais")
    async def indicadores_atuais(request: Request):
        return envelope(await servico.indicadores_atuais(), request)

    # --- US4 ---

    @app.get("/v1/series")
    async def listar_series():
        return RespostaJSON({"dados": [s.completa() for s in catalogo.SERIES], "meta": meta_catalogo()})

    @app.get("/v1/series/{codigo}")
    async def obter_serie(codigo: str):
        serie = catalogo.buscar(validar_codigo(codigo))
        return RespostaJSON({"dados": serie.completa(), "meta": meta_catalogo()})

    # --- US2 ---

    @app.get("/v1/series/{codigo}/observacoes")
    async def observacoes(codigo: str, request: Request):
        # inicio e fim lidos crus da query: o erro sai como entrada-invalida do domínio, não do FastAPI
        q = request.query_params
        return envelope(await servico.observacoes(codigo, q.get("inicio"), q.get("fim")), request)

    # --- US5 ---

    @app.get("/v1/expectativas")
    async def expectativas_recentes(request: Request):
        return envelope(await expectativas.recentes(), request)

    @app.get("/v1/expectativas/{indicador}")
    async def expectativas_do_indicador(indicador: str, request: Request):
        return envelope(await expectativas.recentes(indicador), request)

    # --- US6 ---

    @app.get("/health")
    async def saude():
        return {"status": "ok"}

    @app.get("/metrics")
    async def exportar_metricas():
        conteudo, tipo = metricas.exportar()
        return Response(content=conteudo, media_type=tipo)

    return app
