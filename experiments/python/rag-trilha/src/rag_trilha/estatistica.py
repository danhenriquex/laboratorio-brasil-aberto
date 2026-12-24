"""Comparar dois modelos pergunta a pergunta (research R7 do R1): o teste do sinal e o bootstrap pareado.

- **Teste do sinal**, exato e bilateral: entre as perguntas que mudaram, ganhos e perdas seriam meio a meio se os
  modelos fossem iguais. O p é a chance de um desequilíbrio pelo menos tão grande, com a binomial de p = 0,5; os
  empates não contam. "Passa do acaso" quando p < 0,05.
- **Bootstrap pareado:** reamostra as perguntas com reposição e recalcula a diferença média; o intervalo de 95% são
  os percentis 2,5 e 97,5. Mostra o tamanho da diferença, não só se ela existe.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import comb

import numpy as np

LIMIAR = 0.05
REAMOSTRAGENS = 10_000
SEMENTE = 14


def teste_do_sinal(*, ganhou: int, perdeu: int, empatou: int = 0) -> dict:
    n = ganhou + perdeu
    if n == 0:
        p = 1.0
    else:
        cauda = sum(comb(n, i) for i in range(min(ganhou, perdeu) + 1)) / 2**n
        p = min(1.0, 2 * cauda)
    return {"ganhou": ganhou, "perdeu": perdeu, "empatou": empatou, "p": p, "passa_do_acaso": p < LIMIAR}


def bootstrap_pareado(diferencas: Sequence[float], *, reamostragens: int = REAMOSTRAGENS, semente: int = SEMENTE) -> dict:
    """`diferencas` é B − A por pergunta."""
    valores = np.asarray(list(diferencas), dtype=float)
    resultado = {"diferenca_media": None, "ic95": None, "reamostragens": reamostragens, "semente": semente}
    if valores.size == 0:
        return resultado
    rng = np.random.default_rng(semente)
    indices = rng.integers(0, valores.size, size=(reamostragens, valores.size))
    medias = valores[indices].mean(axis=1)
    resultado["diferenca_media"] = float(valores.mean())
    resultado["ic95"] = [float(np.percentile(medias, 2.5)), float(np.percentile(medias, 97.5))]
    return resultado
