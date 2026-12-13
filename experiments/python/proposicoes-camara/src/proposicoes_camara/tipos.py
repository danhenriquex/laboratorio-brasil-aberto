"""Catálogo fixo dos tipos de proposição oferecidos (research.md, R6; data-model.md)."""

from __future__ import annotations

from proposicoes_camara.erros import EntradaInvalida

TIPOS: dict[str, str] = {
    "PL": "Projeto de Lei",
    "PLP": "Projeto de Lei Complementar",
    "PEC": "Proposta de Emenda à Constituição",
    "MPV": "Medida Provisória",
    "PDL": "Projeto de Decreto Legislativo",
    "PDC": "Projeto de Decreto Legislativo (sigla anterior a 2019)",
    "PLV": "Projeto de Lei de Conversão",
}


def validar_tipo(sigla: str) -> str:
    """A sigla em maiúsculas, se estiver no catálogo; senão, entrada inválida (antes de consultar a fonte)."""
    normalizada = sigla.strip().upper()
    if normalizada not in TIPOS:
        raise EntradaInvalida(f"tipo {sigla!r} não é oferecido; use um destes: {', '.join(TIPOS)}")
    return normalizada
