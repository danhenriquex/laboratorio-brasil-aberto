"""Configuração por variáveis de ambiente e pelo `.env` da raiz do laboratório (plan.md; Constituição IX).

O ambiente vale mais que o `.env`. A chave do OpenRouter fica num `Segredo`, que não aparece em `repr`, `str` nem
em registro; só `revelar()` devolve o valor, e só o adaptador do LLM o chama.
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

PREFIXO = "RAG_TRILHA_"
CHAVE = "OPENROUTER_API_KEY"


class Segredo:
    """Valor secreto que não se mostra."""

    __slots__ = ("_valor",)

    def __init__(self, valor: str) -> None:
        self._valor = valor

    def revelar(self) -> str:
        return self._valor

    def __repr__(self) -> str:
        return "Segredo(***)"

    __str__ = __repr__

    def __eq__(self, outro: object) -> bool:
        return isinstance(outro, Segredo) and outro._valor == self._valor

    def __hash__(self) -> int:
        return hash(self._valor)


def raiz_do_laboratorio(inicio: Path | None = None) -> Path | None:
    """A pasta com `.specify/` acima do projeto; None se não houver."""
    for pasta in (inicio or Path(__file__).resolve()).parents:
        if (pasta / ".specify").is_dir() and (pasta / "experiments").is_dir():
            return pasta
    return None


def ler_env(caminho: Path) -> dict[str, str]:
    """Lê `NOME=valor` por linha; ignora comentários, linhas vazias e `export `; tira aspas das pontas."""
    if not caminho.is_file():
        return {}
    valores: dict[str, str] = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        nome, valor = linha.split("=", 1)
        nome = nome.removeprefix("export ").strip()
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        if nome:
            valores[nome] = valor
    return valores


@dataclass(frozen=True)
class Configuracao:
    chave_openrouter: Segredo | None = field(default=None, repr=False)
    dir_dados: Path = Path("dados")
    dir_e10: Path = Path("../normas-transito/dados")
    prazo_modelo_s: float = 60.0

    @classmethod
    def carregar(cls, env: Mapping[str, str] | None = None, arquivo_env: Path | None = None) -> Configuracao:
        """Junta o `.env` (da raiz do laboratório, se `arquivo_env` não vier) com o ambiente, que tem precedência."""
        if arquivo_env is None:
            raiz = raiz_do_laboratorio()
            arquivo_env = raiz / ".env" if raiz else Path("/nao-existe/.env")
        juntos = {**ler_env(arquivo_env), **(os.environ if env is None else env)}
        return cls.do_ambiente(juntos)

    @classmethod
    def do_ambiente(cls, env: Mapping[str, str]) -> Configuracao:
        padrao = cls()

        def bruto(nome: str) -> str | None:
            valor = env.get(nome)
            return None if valor is None or not valor.strip() else valor.strip()

        def decimal(nome: str, valor_padrao: float) -> float:
            valor = bruto(nome)
            if valor is None:
                return valor_padrao
            try:
                numero = float(valor)
            except ValueError:
                raise ValueError(f"{nome} precisa ser um número, recebi {valor!r}") from None
            if not math.isfinite(numero) or numero <= 0:
                raise ValueError(f"{nome} precisa ser um número finito maior que zero, recebi {valor!r}")
            return numero

        chave = bruto(CHAVE)
        return cls(
            chave_openrouter=Segredo(chave) if chave else None,
            dir_dados=Path(bruto(PREFIXO + "DIR_DADOS") or padrao.dir_dados),
            dir_e10=Path(bruto(PREFIXO + "DIR_E10") or padrao.dir_e10),
            prazo_modelo_s=decimal(PREFIXO + "PRAZO_MODELO_S", padrao.prazo_modelo_s),
        )
