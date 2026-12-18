"""Mediana e percentis por interpolação linear.

É o método padrão do numpy (`method="linear"`): a posição é `(n - 1) * p / 100` sobre os valores ordenados, com
interpolação entre os dois vizinhos. Escrito à mão para não trazer o numpy só por isso.
"""

from __future__ import annotations

from collections.abc import Iterable


def percentil(valores: Iterable[float], p: float) -> float:
    ordenados = sorted(valores)
    if not ordenados:
        raise ValueError("percentil de lista vazia")
    if not 0 <= p <= 100:
        raise ValueError(f"percentil fora de 0 a 100: {p}")
    posicao = (len(ordenados) - 1) * p / 100
    abaixo = int(posicao)
    acima = min(abaixo + 1, len(ordenados) - 1)
    fracao = posicao - abaixo
    return ordenados[abaixo] + (ordenados[acima] - ordenados[abaixo]) * fracao


def mediana(valores: Iterable[float]) -> float:
    return percentil(valores, 50)
