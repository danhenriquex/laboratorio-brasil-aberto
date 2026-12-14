"""A chave da API de dados do Portal: um segredo mascarado (research.md, R10; Constituição IX).

O texto só sai daqui por `valor()`, no momento de montar o cabeçalho `chave-api-dados`. Toda representação
(`repr`, `str`, `format`) é `***`, então um traceback, um log ou o `repr` de uma configuração não a mostram.
A chave também não pode ser serializada com `pickle`.
"""

from __future__ import annotations

MASCARA = "***"


class Chave:
    __slots__ = ("_valor",)

    def __init__(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ValueError("a chave da fonte não pode ser vazia")
        object.__setattr__(self, "_valor", valor.strip())

    def __setattr__(self, nome, valor):
        raise AttributeError("a chave é imutável")

    def valor(self) -> str:
        return self._valor

    def __repr__(self) -> str:
        return MASCARA

    __str__ = __repr__

    def __format__(self, especificacao: str) -> str:
        return MASCARA

    def __eq__(self, outra: object) -> bool:
        return isinstance(outra, Chave) and outra._valor == self._valor

    def __hash__(self) -> int:
        return hash(("Chave", self._valor))

    def __reduce__(self):
        raise TypeError("a chave da fonte não pode ser serializada")
