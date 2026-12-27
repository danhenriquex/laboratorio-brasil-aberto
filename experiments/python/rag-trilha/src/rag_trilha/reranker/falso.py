"""O reranker falso dos testes: a nota é a fração das palavras da pergunta que aparecem no texto."""

from __future__ import annotations

import re

from rag_trilha.orcamento import NENHUM
from rag_trilha.reranker import Avaliacao

_PALAVRA = re.compile(r"\w+", re.UNICODE)


def _palavras(texto: str) -> set[str]:
    return {p.lower() for p in _PALAVRA.findall(texto) if len(p) > 2}


class RerankerFalso:
    def __init__(self, nome: str = "falso") -> None:
        self.nome = nome

    @property
    def versao(self) -> str | None:
        return "falso"

    def avaliar(self, pergunta: str, textos: list[str]) -> Avaliacao:
        da_pergunta = _palavras(pergunta) or {""}
        notas = [len(da_pergunta & _palavras(t)) / len(da_pergunta) for t in textos]
        return Avaliacao(notas=notas, cortados=[False] * len(textos), custo=NENHUM)


__all__ = ["RerankerFalso"]
