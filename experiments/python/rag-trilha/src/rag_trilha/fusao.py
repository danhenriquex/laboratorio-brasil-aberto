"""A fusão pela posição (RRF) do R3, sobre os artigos entregues (research R4), e a de N listas do R5.

Cada busca vira primeiro a lista de artigos na ordem do primeiro achado, a entrega do pequeno→grande do R2. A nota de
um artigo é a soma de `1 / (k + posição)` nas listas em que ele aparece, com a posição contada a partir de 1. Só a
posição conta: a nota do cosseno e a do BM25, de escalas diferentes, nunca se comparam.
"""

from __future__ import annotations

from collections.abc import Mapping

from rag_trilha.busca import Achado
from rag_trilha.divisao import artigo_de


def artigos_na_ordem(achados: list[Achado]) -> list[Achado]:
    """Os artigos na ordem do primeiro achado de cada um, com a nota desse achado; uma lista de artigos fica igual."""
    vistos: dict[str, Achado] = {}
    for achado in achados:
        artigo = artigo_de(achado.id)
        vistos.setdefault(artigo, Achado(artigo, achado.score))
    return list(vistos.values())


def rrf(densa: list[Achado], esparsa: list[Achado], *, k: int, ordem: Mapping[str, int]) -> list[Achado]:
    """A densa inteira e, da esparsa, só os artigos com nota maior que zero; o empate vai para a ordem no corpus."""
    notas: dict[str, float] = {}
    for lista in (densa, [a for a in esparsa if a.score > 0]):
        for posicao, achado in enumerate(lista, start=1):
            notas[achado.id] = notas.get(achado.id, 0.0) + 1 / (k + posicao)
    return [Achado(i, nota) for i, nota in sorted(notas.items(), key=lambda par: (-par[1], ordem[par[0]]))]


def rrf_varias(listas: list[list[Achado]], *, k: int, ordem: Mapping[str, int]) -> list[Achado]:
    """A RRF de N listas inteiras (as múltiplas consultas do R5); com duas, é a `rrf` sem o filtro da esparsa."""
    notas: dict[str, float] = {}
    for lista in listas:
        for posicao, achado in enumerate(lista, start=1):
            notas[achado.id] = notas.get(achado.id, 0.0) + 1 / (k + posicao)
    return [Achado(i, nota) for i, nota in sorted(notas.items(), key=lambda par: (-par[1], ordem[par[0]]))]
