"""Adaptador HTTP (FastAPI): rotas v1, erros em problem+json, correlação e operação.

Adaptado do E3 (research.md, R2). O contrato é o arquivo escrito à mão em contracts/portal-transparencia/openapi.yaml;
o OpenAPI automático do FastAPI fica desligado para não existirem dois contratos (ADR 0001).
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

from portal_transparencia.backoff import com_novas_tentativas
from portal_transparencia.cache import CacheComValidade
from portal_transparencia.config import Configuracao
from portal_transparencia.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado, ServicoNaoConfigurado
from portal_transparencia.fonte_transparencia import SEM_CHAVE
from portal_transparencia.fonte_transparencia import ClienteTransparencia
from portal_transparencia.limitador import Limitador
from portal_transparencia.metricas import Metricas
from portal_transparencia.programas import CATALOGO
from portal_transparencia.relogio import RelogioSistema
from portal_transparencia.servico import TAREFA, Resultado, Servico
from portal_transparencia.dominio import validar_pedido_tarefa
from portal_transparencia import registro
from portal_transparencia.tarefas import TAREFA_EM_CURSO, GerenciadorTarefas, Tarefa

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


class Operacao:
    """Observador único dos componentes: alimenta as métricas e o registro (R16)."""

    def __init__(self, metricas: Metricas) -> None:
        self.metricas = metricas

    def consulta(self, recurso: str, resultado: str, segundos: float) -> None:
        self.metricas.registrar_consulta(recurso, resultado, segundos)
        if (tarefa := TAREFA_EM_CURSO.get()) is not None:
            tarefa.consultas += 1

    def cache(self, recurso: str, resultado: str) -> None:
        self.metricas.registrar_cache(recurso, resultado)

    def espera(self, classe: str, segundos: float) -> None:
        self.metricas.registrar_espera(classe, segundos)
        if (tarefa := TAREFA_EM_CURSO.get()) is not None:
            tarefa.espera_s += segundos

    def nova_tentativa(self, motivo: str) -> None:
        self.metricas.registrar_nova_tentativa(motivo)

    def tarefas(self, contagem: dict[str, int]) -> None:
        self.metricas.registrar_tarefas(contagem)

    def tarefa_terminada(self, tarefa: Tarefa, segundos: float) -> None:
        self.metricas.registrar_tarefa_terminada(segundos)
        registro.registrar_tarefa(
            tarefa_id=tarefa.id,
            correlacao_id=tarefa.correlacao_id,
            dados=tarefa.pedido.dados,
            estado=tarefa.estado,
            meses=len(tarefa.pedido.meses),
            duracao_s=segundos,
            consultas=tarefa.consultas,
            espera_s=tarefa.espera_s,
            erro=(tarefa.erro or {}).get("type"),
        )


def criar_app(config: Configuracao, *, cliente: ClienteTransparencia | None = None, relogio=None) -> FastAPI:
    relogio = relogio or RelogioSistema()

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI):
        await app.state.tarefas.iniciar()
        yield
        await app.state.tarefas.parar()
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
    metricas = Metricas()
    operacao = Operacao(metricas)
    registro.configurar()
    app.state.metricas = metricas
    app.state.limitador = Limitador(config, relogio, observador=operacao)
    metricas.ligar_janela(app.state.limitador.consultas_ultimo_minuto)

    async def porteiro(chamar, *, classe: str, limite: float | None, recurso: str):
        """Cada consulta à fonte: limitador → semáforo → pedido, com novas tentativas (R7, R8)."""
        tentativas = config.tentativas_tarefa if classe == TAREFA else config.tentativas_interativo
        return await com_novas_tentativas(
            chamar,
            tentativas=tentativas,
            limite=limite,
            relogio=relogio,
            limitador=app.state.limitador,
            classe=classe,
            observador=operacao,
        )

    app.state.cliente = cliente or ClienteTransparencia(config, relogio, porteiro=porteiro, observador=operacao)
    app.state.cache = CacheComValidade(relogio, config.validade_s, observador=operacao)
    servico = Servico(app.state.cliente, app.state.cache, relogio, config)
    app.state.servico = servico
    tarefas = GerenciadorTarefas(config, relogio, servico.mes_da_tarefa, servico.mes_guardado, observador=operacao)
    app.state.tarefas = tarefas

    def envelope(resultado: Resultado, request: Request) -> JSONResponse:
        request.state.caches = resultado.caches
        return JSONResponse(resultado.corpo())

    def modelo_da_rota(request: Request) -> str:
        """O modelo da rota (/v1/tarefas/{id}), para não multiplicar séries de métricas nem registrar valores."""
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
        except Exception:  # falha não tratada vira 500 sem detalhes internos (FR-031)
            request.state.erro_tipo = ErroInterno.tipo
            resposta = problema(ErroInterno("erro interno do serviço"), request.state.correlacao_id)
        resposta.headers[CABECALHO_CORRELACAO] = request.state.correlacao_id

        rota = modelo_da_rota(request)
        metricas.registrar_pedido(rota, resposta.status_code, getattr(request.state, "erro_tipo", None))
        registro.registrar_pedido(
            correlacao_id=request.state.correlacao_id,
            metodo=request.method,
            rota=rota,
            status=resposta.status_code,
            duracao_ms=(time.monotonic() - inicio) * 1000,
            caches=getattr(request.state, "caches", ()),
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
        if erro.status_code == 400:
            return _problema_do_pedido(request, EntradaInvalida("pedido mal formado"))
        return _problema_do_pedido(request, ErroInterno("erro interno do serviço"))

    # --- US1 ---

    @app.get("/v1/municipios/{codigo_ibge}/transferencias/{mes}")
    async def transferencias_do_mes(codigo_ibge: str, mes: str, request: Request):
        # os parâmetros são lidos crus: a validação é do domínio, com um erro por campo (FR-030)
        return envelope(await servico.mes_transferencias(codigo_ibge, mes), request)

    # --- US5 ---

    @app.get("/v1/municipios/{codigo_ibge}/beneficios/{mes}")
    async def beneficios_do_mes(codigo_ibge: str, mes: str, request: Request):
        return envelope(await servico.mes_beneficios(codigo_ibge, mes), request)

    @app.get("/v1/programas")
    async def catalogo_de_programas():
        return JSONResponse({"dados": [p.para_dict() for p in CATALOGO]})

    # --- US2 ---

    @app.post("/v1/tarefas")
    async def criar_tarefa(request: Request):
        try:
            corpo = json.loads(await request.body())
        except ValueError:
            raise EntradaInvalida(
                "o corpo precisa ser um objeto JSON com dados, codigo_ibge, inicio e fim",
                erros=[{"campo": "corpo", "mensagem": "JSON inválido"}],
            ) from None
        # validação do domínio, não do Pydantic, para o `erros` sair no formato do contrato
        pedido = validar_pedido_tarefa(corpo, relogio.hoje_sp(), config.periodo_max_meses)
        if not app.state.cliente.chave_configurada and not all(
            servico.mes_guardado(pedido.dados, pedido.codigo_ibge, mes) for mes in pedido.meses
        ):
            raise ServicoNaoConfigurado(SEM_CHAVE)
        tarefa, criada = await tarefas.criar(pedido, request.state.correlacao_id)
        return JSONResponse(
            {"dados": tarefa.para_dict()},
            status_code=202 if criada else 200,
            headers={"Location": f"/v1/tarefas/{tarefa.id}"},
        )

    @app.get("/v1/tarefas/{id}")
    async def acompanhar_tarefa(id: str):
        return JSONResponse({"dados": tarefas.obter(id).para_dict()})

    @app.get("/health")
    async def saude():
        return {"status": "ok", "chave_configurada": app.state.cliente.chave_configurada}

    @app.get("/metrics")
    async def exportar_metricas():
        conteudo, tipo = metricas.exportar()
        return Response(content=conteudo, media_type=tipo)

    return app
