"""Novas tentativas nas falhas passageiras da fonte (research.md, R8; FR-015 a FR-017).

- Só as falhas passageiras voltam a ser tentadas: limite (429), 5xx, conexão e tempo. Credenciais recusadas,
  resposta fora do formato e falta de configuração não mudam tentando de novo.
- Espera com variação total ("full jitter"): aleatória entre 0 e min(30 s, 1 s × 2^n), e pelo menos o
  `Retry-After` da fonte.
- Se a próxima espera passar do prazo, desiste já, sem dormir, com o último erro.
- Cada tentativa, inclusive a primeira, passa pelo limitador: nova tentativa também gasta cota.
"""

from __future__ import annotations

import random
from collections.abc import Awaitable, Callable
from typing import Any, Protocol, TypeVar

from portal_transparencia.erros import ERROS_PASSAGEIROS

T = TypeVar("T")
ESPERA_MAXIMA_S = 30.0
ESPERA_BASE_S = 1.0


class Observador(Protocol):
    def nova_tentativa(self, motivo: str) -> None: ...


def espera_maxima(n: int) -> float:
    return min(ESPERA_MAXIMA_S, ESPERA_BASE_S * 2**n)


async def com_novas_tentativas(
    chamar: Callable[[], Awaitable[T]],
    *,
    tentativas: int,
    limite: float | None,
    relogio,
    aleatorio: Callable[[], float] = random.random,
    limitador: Any = None,
    classe: str = "interativa",
    observador: Observador | None = None,
) -> T:
    n = 0
    while True:
        if limitador is not None:
            await limitador.aguardar(classe, limite)
        try:
            return await chamar()
        except ERROS_PASSAGEIROS as erro:
            if n >= tentativas:
                raise
            espera = aleatorio() * espera_maxima(n)
            if erro.retry_after is not None:
                espera = max(espera, float(erro.retry_after))
            if limite is not None and relogio.monotonic() + espera > limite:
                raise
            if observador is not None:
                observador.nova_tentativa(erro.motivo or erro.tipo)
            await relogio.dormir(espera)
            n += 1
