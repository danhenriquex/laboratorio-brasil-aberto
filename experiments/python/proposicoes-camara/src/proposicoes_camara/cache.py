"""Cópia guardada com validade, consulta única por chave e cópia vencida quando a fonte falha.

Copiado do E2 (experiments/python/series-bcb/src/series_bcb/cache.py; research.md, R2), com validade por chave
(research.md, R10). Estados de uma
entrada (data-model.md): ausente → válida → vencida. Erros nunca entram na cópia.

Consulta única: pedidos simultâneos pela mesma chave aguardam a **mesma** consulta em andamento e recebem o mesmo
resultado, inclusive a falha (FR-029). A consulta roda numa tarefa própria, protegida por `shield`: um pedido que
estoura o prazo deixa de esperar, mas não cancela a consulta dos outros.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Any

from proposicoes_camara.dominio import Consulta
from proposicoes_camara.erros import ERROS_DE_FONTE

Buscar = Callable[[], Awaitable[tuple[Any, str]]]
# Validade em segundos, ou uma função que a decide a partir dos dados obtidos (votações encerradas: 24 h).
Validade = float | Callable[[Any], float] | None


@dataclass(frozen=True)
class Entrada:
    dados: Any
    consulta: Consulta
    resultado: str = "falta"  # acerto | falta | desatualizado


@dataclass(frozen=True)
class _Guardada:
    dados: Any
    consulta: Consulta
    expira_em: float  # relógio monotônico


class CacheComValidade:
    def __init__(self, relogio, validade_s: float) -> None:
        self._relogio = relogio
        self._validade_s = validade_s
        self._guardadas: dict[str, _Guardada] = {}
        self._em_andamento: dict[str, asyncio.Future[Entrada]] = {}

    def _valida(self, chave: str) -> _Guardada | None:
        guardada = self._guardadas.get(chave)
        if guardada is not None and self._relogio.monotonic() < guardada.expira_em:
            return guardada
        return None

    def vencida(self, chave: str) -> Entrada | None:
        """A cópia guardada da chave, marcada como desatualizada, ou None se não houver."""
        guardada = self._guardadas.get(chave)
        if guardada is None:
            return None
        return Entrada(guardada.dados, replace(guardada.consulta, desatualizado=True), resultado="desatualizado")

    def guardada(self, chave: str) -> Any:
        """Os dados guardados da chave, válidos ou vencidos, sem consultar a fonte; None se não houver."""
        guardada = self._guardadas.get(chave)
        return None if guardada is None else guardada.dados

    def _segundos(self, validade: Validade, dados: Any) -> float:
        if validade is None:
            return self._validade_s
        return validade(dados) if callable(validade) else validade

    async def _consultar(self, chave: str, buscar: Buscar, validade: Validade) -> Entrada:
        coletado_em = self._relogio.agora()
        dados, url_fonte = await buscar()
        consulta = Consulta(url_fonte=url_fonte, coletado_em=coletado_em)
        expira_em = self._relogio.monotonic() + self._segundos(validade, dados)
        self._guardadas[chave] = _Guardada(dados, consulta, expira_em=expira_em)
        return Entrada(dados, consulta, resultado="falta")

    async def obter(self, chave: str, buscar: Buscar, validade_s: Validade = None) -> Entrada:
        if (guardada := self._valida(chave)) is not None:
            return Entrada(guardada.dados, guardada.consulta, resultado="acerto")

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
            return vencida
        return entrada if iniciou else replace(entrada, resultado="acerto")
