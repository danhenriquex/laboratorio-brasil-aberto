"""Tarefas de período: fila, executor, estados, deduplicação, prazo e validade (research.md, R9).

Um único executor pega as tarefas em ordem de chegada; dentro de uma tarefa, os meses vão em ordem cronológica. O
gargalo é o limitador de consultas (R7), não a concorrência. Tudo vive na memória do processo: um reinício perde as
tarefas e os resultados, e o `GET` passa a responder "não encontrado" (FR-009c).

Transições (data-model.md): na_fila → em_andamento → concluida | falhou; ou, com todos os meses já guardados,
direto para concluida (FR-010).
"""

from __future__ import annotations

import asyncio
import contextlib
from contextvars import ContextVar
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from portal_transparencia.config import Configuracao
from portal_transparencia.dominio import PedidoTarefa, formatar_momento, montar_serie
from portal_transparencia.erros import EntradaInvalida, ErroDominio, ErroInterno, NaoEncontrado, ServicoNoLimite

ExecutarMes = Callable[[str, str, str, float | None], Awaitable[dict[str, Any]]]
MesGuardado = Callable[[str, str, str], bool]

NA_FILA, EM_ANDAMENTO, CONCLUIDA, FALHOU = "na_fila", "em_andamento", "concluida", "falhou"
ESTADOS = (NA_FILA, EM_ANDAMENTO, CONCLUIDA, FALHOU)
RETRY_AFTER_FILA_CHEIA_S = 60
# A tarefa em execução: as consultas e as esperas feitas dentro dela contam para ela (registro, R16).
TAREFA_EM_CURSO: ContextVar["Tarefa | None"] = ContextVar("tarefa_em_curso", default=None)


@dataclass
class Tarefa:
    id: str
    pedido: PedidoTarefa
    criada_em: datetime
    correlacao_id: str
    estado: str = NA_FILA
    meses_obtidos: int = 0
    iniciada_em: datetime | None = None
    concluida_em: datetime | None = None
    expira_em: datetime | None = None
    expira_mono: float | None = None
    resultado: dict[str, Any] | None = None
    erro: dict[str, Any] | None = None
    prontos: set[str] = field(default_factory=set)
    consultas: int = 0  # consultas à fonte feitas pela tarefa (não exposto)
    espera_s: float = 0.0  # espera somada no limitador (não exposto)

    @property
    def ativa(self) -> bool:
        return self.estado in (NA_FILA, EM_ANDAMENTO)

    def para_dict(self) -> dict[str, Any]:
        def momento(valor: datetime | None) -> str | None:
            return None if valor is None else formatar_momento(valor)

        p = self.pedido
        return {
            "id": self.id,
            "dados": p.dados,
            "codigo_ibge": p.codigo_ibge,
            "inicio": p.inicio,
            "fim": p.fim,
            "estado": self.estado,
            "meses_total": len(p.meses),
            "meses_obtidos": self.meses_obtidos,
            "criada_em": momento(self.criada_em),
            "iniciada_em": momento(self.iniciada_em),
            "concluida_em": momento(self.concluida_em),
            "expira_em": momento(self.expira_em),
            "resultado": self.resultado,
            "erro": self.erro,
        }


class GerenciadorTarefas:
    def __init__(
        self,
        config: Configuracao,
        relogio,
        executar_mes: ExecutarMes,
        mes_guardado: MesGuardado,
        observador=None,
    ) -> None:
        self._config = config
        self._relogio = relogio
        self._executar_mes = executar_mes
        self._mes_guardado = mes_guardado
        self._observador = observador
        self._tarefas: dict[str, Tarefa] = {}
        self._ativas: dict[tuple[str, str, str, str], str] = {}
        self._fila: asyncio.Queue[str] = asyncio.Queue()
        self._executor: asyncio.Task | None = None

    # --- ciclo de vida ---

    async def iniciar(self) -> None:
        if self._executor is None:
            self._executor = asyncio.create_task(self._laco())

    async def parar(self) -> None:
        if self._executor is not None:
            self._executor.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._executor
            self._executor = None

    # --- consulta ---

    def contagem(self) -> dict[str, int]:
        self._limpar()
        contagem = dict.fromkeys(ESTADOS, 0)
        for tarefa in self._tarefas.values():
            contagem[tarefa.estado] += 1
        return contagem

    def obter(self, id_: str) -> Tarefa:
        try:
            uuid.UUID(id_)
        except ValueError:
            raise EntradaInvalida(
                f"identificador de tarefa inválido: use o UUID devolvido na criação, recebi {id_[:64]!r}",
                erros=[{"campo": "id", "mensagem": "identificador de tarefa inválido"}],
            ) from None
        self._limpar()
        tarefa = self._tarefas.get(id_.lower())
        if tarefa is None:
            validade = self._config.validade_tarefa_s
            raise NaoEncontrado(
                f"tarefa não encontrada: tarefas vivem na memória do serviço, o resultado vale {validade:g} s "
                "(validade) depois de concluída, e um reinício do serviço apaga todas"
            )
        return tarefa

    # --- criação ---

    async def criar(self, pedido: PedidoTarefa, correlacao_id: str | None = None) -> tuple[Tarefa, bool]:
        self._limpar()
        if (existente := self._ativas.get(pedido.chave)) is not None:
            return self._tarefas[existente], False
        if len(self._ativas) >= self._config.tarefas_max:
            raise ServicoNoLimite(
                f"o serviço já tem {self._config.tarefas_max} tarefas na fila ou em andamento; tente de novo mais tarde",
                retry_after=RETRY_AFTER_FILA_CHEIA_S,
            )
        id_ = str(uuid.uuid4())
        tarefa = Tarefa(id=id_, pedido=pedido, criada_em=self._relogio.agora(), correlacao_id=correlacao_id or id_)
        tarefa.prontos = {m for m in pedido.meses if self._mes_guardado(pedido.dados, pedido.codigo_ibge, m)}
        tarefa.meses_obtidos = len(tarefa.prontos)
        self._tarefas[id_] = tarefa

        if len(tarefa.prontos) == len(pedido.meses):
            with contextlib.suppress(ErroDominio):  # a cópia venceu entre a conferência e a leitura: vai para a fila
                meses = [await self._executar_mes(pedido.dados, pedido.codigo_ibge, m, None) for m in pedido.meses]
                self._concluir(tarefa, meses)
                self._notificar()
                return tarefa, True

        self._ativas[pedido.chave] = id_
        self._fila.put_nowait(id_)
        self._notificar()
        return tarefa, True

    # --- execução ---

    async def _laco(self) -> None:
        while True:
            id_ = await self._fila.get()
            try:
                tarefa = self._tarefas.get(id_)
                if tarefa is not None and tarefa.estado == NA_FILA:
                    await self._executar(tarefa)
            finally:
                self._fila.task_done()

    async def _executar(self, tarefa: Tarefa) -> None:
        pedido = tarefa.pedido
        tarefa.estado = EM_ANDAMENTO
        tarefa.iniciada_em = self._relogio.agora()
        inicio = self._relogio.monotonic()
        limite = inicio + self._config.prazo_tarefa_s
        self._notificar()
        marcador = TAREFA_EM_CURSO.set(tarefa)
        try:
            meses = []
            for mes in pedido.meses:
                if self._relogio.monotonic() >= limite:
                    raise ServicoNoLimite(
                        f"a tarefa passou do prazo de {self._config.prazo_tarefa_s:g} s sem terminar",
                        retry_after=RETRY_AFTER_FILA_CHEIA_S,
                    )
                meses.append(await self._executar_mes(pedido.dados, pedido.codigo_ibge, mes, limite))
                if mes not in tarefa.prontos:
                    tarefa.prontos.add(mes)
                    tarefa.meses_obtidos += 1
            self._concluir(tarefa, meses)
        except ErroDominio as erro:
            self._falhar(tarefa, erro)
        except Exception:  # noqa: BLE001 - falha inesperada vira erro interno, sem detalhes
            self._falhar(tarefa, ErroInterno("erro interno do serviço ao executar a tarefa"))
        finally:
            TAREFA_EM_CURSO.reset(marcador)
            self._ativas.pop(pedido.chave, None)
            if self._observador is not None and tarefa.estado in (CONCLUIDA, FALHOU):
                self._observador.tarefa_terminada(tarefa, self._relogio.monotonic() - inicio)
            self._notificar()

    def _encerrar(self, tarefa: Tarefa, estado: str) -> None:
        tarefa.estado = estado
        tarefa.concluida_em = self._relogio.agora()
        tarefa.expira_em = tarefa.concluida_em + timedelta(seconds=self._config.validade_tarefa_s)
        tarefa.expira_mono = self._relogio.monotonic() + self._config.validade_tarefa_s

    def _concluir(self, tarefa: Tarefa, meses: list[dict[str, Any]]) -> None:
        tarefa.resultado = montar_serie(tarefa.pedido, meses)
        self._encerrar(tarefa, CONCLUIDA)

    def _falhar(self, tarefa: Tarefa, erro: ErroDominio) -> None:
        tarefa.erro = erro.problema(tarefa.correlacao_id)
        self._encerrar(tarefa, FALHOU)

    def _limpar(self) -> None:
        agora = self._relogio.monotonic()
        for id_ in [i for i, t in self._tarefas.items() if t.expira_mono is not None and t.expira_mono <= agora]:
            del self._tarefas[id_]

    def _notificar(self) -> None:
        if self._observador is not None:
            self._observador.tarefas(self.contagem())
