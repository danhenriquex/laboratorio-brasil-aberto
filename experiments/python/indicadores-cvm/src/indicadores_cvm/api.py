"""Adaptador HTTP (FastAPI): rotas v1, erros em problem+json, correlação e operação. Adaptado do E6.

O contrato é o arquivo escrito à mão em contracts/indicadores-cvm/openapi.yaml; o OpenAPI automático do FastAPI fica
desligado para não existirem dois contratos (ADR 0001). O serviço (`servico.py`) não importa FastAPI.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match

from indicadores_cvm import registro
from indicadores_cvm.config import Configuracao
from indicadores_cvm.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado
from indicadores_cvm.base import GerenciadorBase
from indicadores_cvm.cargas import GerenciadorCargas
from indicadores_cvm.cliente_e2 import ClienteE2
from indicadores_cvm.metricas import Metricas
from indicadores_cvm.relogio import RelogioSistema
from indicadores_cvm.servico import Servico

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


def criar_app(
    config: Configuracao, *, servico=None, relogio=None, transformar=None, fonte=None, cargas_iniciais=()
) -> FastAPI:
    """`transformar` e `fonte` substituem as peças da carga nos testes e no `--base-exemplo`."""
    relogio = relogio or RelogioSistema()
    metricas = Metricas()
    bases = None
    if servico is None:
        bases = GerenciadorBase(config.dados)
        cargas = GerenciadorCargas(config, relogio, bases, fonte=fonte, transformar=transformar, metricas=metricas)
        servico = Servico(bases, config, relogio, cargas, e2=ClienteE2(config, relogio, metricas=metricas))

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI):
        for anos in cargas_iniciais:
            await servico.cargas.criar(list(anos))
        yield
        await servico.cargas.parar()
        if bases is not None:
            bases.fechar()

    app = FastAPI(
        title="Serviço de indicadores de empresas abertas (CVM)",
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
        lifespan=ciclo_de_vida,
    )
    app.state.config = config
    app.state.relogio = relogio
    app.state.servico = servico
    app.state.metricas = metricas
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
        rota = modelo_da_rota(request)
        segundos = time.monotonic() - inicio
        registro.registrar_pedido(
            correlacao_id=request.state.correlacao_id,
            metodo=request.method,
            rota=rota,
            status=resposta.status_code,
            duracao_ms=segundos * 1000,
        )
        metricas.registrar_pedido(rota, resposta.status_code, segundos, getattr(request.state, "erro_tipo", None))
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

    # --- US1 ---

    @app.get("/v1/empresas/{codigo_cvm}/indicadores")
    async def indicadores_da_empresa(codigo_cvm: str, request: Request):
        # os parâmetros são lidos crus: a validação é do domínio, com um erro por campo
        p = request.query_params
        return JSONResponse(await servico.indicadores(
            codigo_cvm, p.get("inicio"), p.get("fim"), p.get("comparar"), request.state.correlacao_id
        ))

    @app.get("/v1/indicadores")
    def catalogo_de_indicadores():
        return JSONResponse(servico.catalogo())

    # --- US4 ---

    @app.get("/v1/empresas")
    def buscar_empresas(request: Request):
        p = request.query_params
        return JSONResponse(servico.buscar_empresas(p.get("busca"), p.get("cnpj"), p.get("pagina"), p.get("itens")))

    @app.get("/v1/empresas/{codigo_cvm}")
    def empresa(codigo_cvm: str):
        return JSONResponse(servico.empresa(codigo_cvm))

    # --- US2 ---

    @app.post("/v1/cargas")
    async def criar_carga(request: Request):
        try:
            corpo = json.loads(await request.body())
        except ValueError:
            raise EntradaInvalida("corpo", "o corpo precisa ser um objeto JSON com o campo anos") from None
        resposta, criada = await servico.criar_carga(corpo, request.state.correlacao_id)
        return JSONResponse(
            resposta,
            status_code=202 if criada else 200,
            headers={"Location": f"/v1/cargas/{resposta['dados']['id']}"},
        )

    @app.get("/v1/cargas/{id_carga}")
    def acompanhar_carga(id_carga: str):
        return JSONResponse(servico.carga(id_carga))

    @app.get("/v1/base")
    def estado_da_base():
        return JSONResponse(servico.estado_base())

    @app.get("/metrics")
    def exportar_metricas():
        conteudo, tipo = metricas.exportar(servico.anos_carregados())
        return Response(content=conteudo, media_type=tipo)

    @app.get("/health")
    def saude():
        return {"status": "ok", "base_carregada": servico.base_carregada()}

    return app
