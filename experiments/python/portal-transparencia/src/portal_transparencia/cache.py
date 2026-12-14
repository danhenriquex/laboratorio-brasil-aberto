"""Cópia guardada com validade, consulta única por chave e cópia vencida quando a fonte falha (research.md, R11).

Copiado do E3 (R2). Mudança: uma entrada guarda **várias** consultas (as páginas de um mês), e não uma só. Estados
de uma entrada: ausente → válida → vencida. Erros nunca entram na cópia.

Consulta única: pedidos simultâneos pela mesma chave, interativos ou de tarefa, aguardam a **mesma** busca e recebem
o mesmo resultado, inclusive a falha (FR-035). A busca roda numa tarefa própria, protegida por `shield`: um pedido
que desiste não cancela a busca dos outros.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Any

from portal_transparencia.dominio import Consulta
from portal_transparencia.erros import ERROS_DE_FONTE

Buscar = Callable[[], Awaitable[tuple[Any, tuple[Consulta, ...]]]]


@dataclass(frozen=True)
class Entrada:
    dados: Any
    consultas: tuple[Consulta, ...]
    resultado: str = "falta"  # acerto | falta | desatualizado


@dataclass(frozen=True)
class _Guardada:
    dados: Any
    consultas: tuple[Consulta, ...]
    expira_em: float  # relógio monotônico


class CacheComValidade:
    def __init__(self, relogio, validade_s: float, observador=None) -> None:
        self._relogio = relogio
        self._validade_s = validade_s
        self._observador = observador
        self._guardadas: dict[str, _Guardada] = {}
        self._em_andamento: dict[str, asyncio.Future[Entrada]] = {}

    def _valida(self, chave: str) -> _Guardada | None:
        guardada = self._guardadas.get(chave)
        if guardada is not None and self._relogio.monotonic() < guardada.expira_em:
            return guardada
        return None

    def valida(self, chave: str) -> bool:
        """Se há cópia válida da chave (sem consultar a fonte)."""
        return self._valida(chave) is not None

    def guardada(self, chave: str) -> Any:
        """Os dados guardados da chave, válidos ou vencidos; None se não houver."""
        guardada = self._guardadas.get(chave)
        return None if guardada is None else guardada.dados

    def copia(self, chave: str) -> Entrada | None:
        """A cópia guardada como está: válida (acerto) ou vencida (desatualizado); None se não houver."""
        if (guardada := self._valida(chave)) is not None:
            return Entrada(guardada.dados, guardada.consultas, resultado="acerto")
        return self.vencida(chave)

    def vencida(self, chave: str) -> Entrada | None:
        """A cópia guardada da chave, marcada como desatualizada, ou None se não houver."""
        guardada = self._guardadas.get(chave)
        if guardada is None:
            return None
        consultas = tuple(replace(c, desatualizado=True) for c in guardada.consultas)
        return Entrada(guardada.dados, consultas, resultado="desatualizado")

    def _anotar(self, chave: str, resultado: str) -> Entrada | None:
        if self._observador is not None:
            self._observador.cache(chave.split(":", 1)[0], resultado)
        return None

    async def _consultar(self, chave: str, buscar: Buscar, validade_s: float | None) -> Entrada:
        dados, consultas = await buscar()
        expira_em = self._relogio.monotonic() + (self._validade_s if validade_s is None else validade_s)
        self._guardadas[chave] = _Guardada(dados, tuple(consultas), expira_em=expira_em)
        return Entrada(dados, tuple(consultas), resultado="falta")

    async def obter(self, chave: str, buscar: Buscar, validade_s: float | None = None) -> Entrada:
        if (guardada := self._valida(chave)) is not None:
            self._anotar(chave, "acerto")
            return Entrada(guardada.dados, guardada.consultas, resultado="acerto")

        tarefa = self._em_andamento.get(chave)
        iniciou = tarefa is None
        if tarefa is None:
            tarefa = asyncio.ensure_future(self._consultar(chave, buscar, validade_s))
            self._em_andamento[chave] = tarefa

            def _liberar(concluida: asyncio.Future, chave: str = chave) -> None:
                if self._em_andamento.get(chave) is concluida:
                    del self._em_andamento[chave]
                if not concluida.cancelled():
                    concluida.exception()  # marca a exceção como lida, mesmo sem ninguém esperando

            tarefa.add_done_callback(_liberar)

        try:
            entrada = await asyncio.shield(tarefa)
        except ERROS_DE_FONTE:
            if (vencida := self.vencida(chave)) is None:
                raise
            self._anotar(chave, "desatualizado")
            return vencida
        resultado = "falta" if iniciou else "acerto"
        self._anotar(chave, resultado)
        return replace(entrada, resultado=resultado)
