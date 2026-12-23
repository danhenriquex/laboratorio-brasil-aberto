"""Busca exata por cosseno em memória (research R4): compara a pergunta com todos os trechos.

Com vetores normalizados, o cosseno é o produto escalar. Os empates são desempatados pela ordem do dispositivo na
lei, para a rodada ser repetível.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

K_BUSCA = 30


@dataclass(frozen=True)
class Indice:
    ids: list[str]
    matriz: np.ndarray
    ordens: list[int]


@dataclass(frozen=True)
class Achado:
    id: str
    score: float


def buscar(indice: Indice, vetor: np.ndarray, k: int = K_BUSCA) -> list[Achado]:
    pontos = indice.matriz @ np.asarray(vetor, dtype=np.float32)
    # lexsort ordena pela última chave primeiro: score decrescente, depois a ordem do dispositivo
    ordem = np.lexsort((np.asarray(indice.ordens), -pontos))[:k]
    return [Achado(indice.ids[i], float(pontos[i])) for i in ordem]
