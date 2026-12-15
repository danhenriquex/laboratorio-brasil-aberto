"""Palavras de juízo de valor que nenhum texto do serviço pode conter (FR-017, Constituição VIII)."""

import re

PALAVRAS_PROIBIDAS = (
    "bom",
    "boa",
    "ruim",
    "atrativ",
    "recomend",
    "compr",
    "vend",
    "barat",
    "car[ao]",
    "excelente",
    "fraco",
    "forte",
    "acima do esperado",
    "abaixo do esperado",
)

_PADRAO = re.compile(r"\b(" + "|".join(PALAVRAS_PROIBIDAS) + r")", re.IGNORECASE)


def palavras_proibidas_em(texto: str) -> list[str]:
    """As ocorrências, contadas no começo de palavra (`compr` pega "comprar", não "descomprimir")."""
    return _PADRAO.findall(texto)
