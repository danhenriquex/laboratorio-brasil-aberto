"""Tradução da paginação do consumidor para a da fonte (research.md, R5).

A fonte serve páginas de no máximo 100 itens. Uma página do consumidor, com `itens` de 1 a 100, cobre as posições
`[(pagina − 1) · itens, pagina · itens)`, que caem em no máximo 2 páginas da fonte.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

ITENS_DA_FONTE = 100


def _intervalo(pagina: int, itens: int) -> tuple[int, int]:
    inicio = (pagina - 1) * itens
    return inicio, inicio + itens


def paginas_da_fonte(pagina: int, itens: int) -> list[int]:
    """Páginas da fonte (a partir de 1) que cobrem a página pedida pelo consumidor."""
    inicio, fim = _intervalo(pagina, itens)
    primeira = inicio // ITENS_DA_FONTE + 1
    ultima = (fim - 1) // ITENS_DA_FONTE + 1
    return list(range(primeira, ultima + 1))


def recortar(paginas_obtidas: Sequence[Sequence[Any]], primeira: int, pagina: int, itens: int) -> list[Any]:
    """Junta as páginas da fonte (a primeira é `primeira`) e devolve só as posições da página do consumidor."""
    juntas = [item for pagina_fonte in paginas_obtidas for item in pagina_fonte]
    inicio, fim = _intervalo(pagina, itens)
    deslocamento = (primeira - 1) * ITENS_DA_FONTE
    return juntas[inicio - deslocamento : fim - deslocamento]


def paginacao(pagina: int, itens: int, total: int) -> dict[str, int]:
    return {"pagina": pagina, "itens": itens, "total": total, "paginas": math.ceil(total / itens)}
