"""Adaptador HTTP (FastAPI): rotas v1, erros em problem+json, correlação e operação. Adaptado do E3.

O contrato é o arquivo escrito à mão em contracts/normas-transito/openapi.yaml; o OpenAPI automático do FastAPI fica
desligado para não existirem dois contratos (ADR 0001).
"""

from __future__ import annotations

import re
import time
import uuid
from contextlib import asynccontextmanager
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match

from normas_transito import dispositivos, orientacoes, registro, roteiro, textos
from normas_transito.config import Configuracao
from normas_transito.copia import CopiaGuardada, Estado, instante
from normas_transito.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado
from normas_transito.fonte_normas import ClienteNormas
from normas_transito.metricas import Metricas
from normas_transito.relogio import RelogioSistema

CABECALHO_CORRELACAO = "X-Correlation-Id"
_CORRELACAO_VALIDA = re.compile(r"[A-Za-z0-9._-]{1,64}", re.ASCII)
_SAO_PAULO = ZoneInfo("America/Sao_Paulo")
_PARAMETROS_DO_DISPOSITIVO = ("artigo", "paragrafo", "inciso", "alinea", "item")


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


def meta(estado: Estado) -> dict:
    """Procedência da compilação servida (Constituição II)."""
    info = estado.info
    return {
        "fonte": textos.FONTE,
        "url_fonte": info.url,
        "url_metadados": info.url_metadados,
        "licenca": textos.LICENCA,
        "versao": info.uuid,
        "sha256": info.sha256,
        "coletado_em": instante(info.coletado_em),
        "desatualizado": estado.desatualizado,
    }


def criar_app(config: Configuracao, *, relogio=None) -> FastAPI:
    relogio = relogio or RelogioSistema()
    metricas = Metricas()
    cliente = ClienteNormas(config, ao_medir=metricas.observar_fonte)
    copia = CopiaGuardada(config, cliente, relogio, metricas)

    @asynccontextmanager
    async def ciclo(_app: FastAPI):
        try:
            yield
        finally:
            await cliente.fechar()

    app = FastAPI(
        title="Serviço de normas de trânsito", openapi_url=None, docs_url=None, redoc_url=None, lifespan=ciclo
    )
    registro.configurar()
    app.state.config = config
    app.state.metricas = metricas
    app.state.relogio = relogio
    app.state.copia = copia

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

    @app.get("/v1/normas/{norma}/dispositivo")
    async def obter_dispositivo(norma: str, request: Request):
        parametros = {k: v for k, v in request.query_params.items() if k in _PARAMETROS_DO_DISPOSITIVO}
        alvo = dispositivos.pedido(norma, parametros)  # entrada inválida não consulta a fonte
        estado = await copia.obter()
        request.state.copia = estado.resultado
        no = dispositivos.buscar(estado.compilacao, alvo)
        coleta = estado.info.coletado_em.astimezone(_SAO_PAULO).date()
        return {
            "dados": dispositivos.serializar(no, coleta),
            "citacao": dispositivos.citacao(no, estado.info.url, instante(estado.info.coletado_em)),
            "contexto": no.contexto,
            "aviso": textos.AVISO,
            "meta": meta(estado),
        }

    roteiros = {tema: roteiro.carregar_roteiro(arquivo) for tema, arquivo in roteiro.TEMAS.items()}

    @app.get("/v1/roteiros/{tema}")
    async def obter_roteiro(tema: str, request: Request):
        curadoria = roteiros.get(tema)
        if curadoria is None:  # tema fora da cobertura não consulta a fonte
            raise NaoEncontrado(textos.NAO_ENCONTREI_TEMA.format(tema=tema), cobertura=textos.COBERTURA)
        estado = await copia.obter()
        request.state.copia = estado.resultado
        coleta = estado.info.coletado_em.astimezone(_SAO_PAULO).date()
        corpo = roteiro.montar_roteiro(
            curadoria, estado.compilacao, coleta, estado.info.url, instante(estado.info.coletado_em)
        )
        return {**corpo, "aviso": textos.AVISO, "meta": meta(estado)}

    curadorias = {tema: orientacoes.carregar_orientacoes(arquivo) for tema, arquivo in orientacoes.TEMAS.items()}

    @app.get("/v1/roteiros/{tema}/orientacoes")
    async def obter_orientacoes(tema: str, request: Request):
        curadoria = curadorias.get(tema)
        if curadoria is None:  # tema sem orientações não consulta a fonte
            raise NaoEncontrado(textos.NAO_ENCONTREI_ORIENTACOES.format(tema=tema), cobertura=textos.COBERTURA)
        estado = await copia.obter()
        request.state.copia = estado.resultado
        coleta = estado.info.coletado_em.astimezone(_SAO_PAULO).date()
        lista = orientacoes.montar_orientacoes(
            curadoria, estado.compilacao, coleta, estado.info.url, instante(estado.info.coletado_em)
        )
        return {"tema": curadoria["tema"], "orientacoes": lista, "aviso": textos.AVISO, "meta": meta(estado)}

    @app.post("/v1/operacao/atualizar")
    async def atualizar_copia(request: Request):
        resultado = await copia.atualizar()
        estado = copia.estado_atual()
        request.state.copia = resultado
        corpo = {"resultado": resultado, "meta": meta(estado)}
        if resultado == "falhou_mantida_anterior" and copia.ultimo_erro:
            corpo["detalhe"] = copia.ultimo_erro
        return corpo

    @app.get("/health")
    async def saude():
        return {"status": "ok"}

    @app.get("/metrics")
    async def exportar_metricas():
        conteudo, tipo = metricas.exportar()
        return Response(content=conteudo, media_type=tipo)

    return app
