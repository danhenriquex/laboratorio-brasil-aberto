"""Compara duas bases, tabela a tabela, com igualdade exata (SC-004; research.md R9).

Usado pelo teste de paridade e pelo script de medição. Cada tabela final é comparada linha a linha, pela chave: os
`DOUBLE` pelos 8 bytes (`struct.pack("<d", x)`), os `DECIMAL` como `Decimal`, os nulos como nulos.
"""

from __future__ import annotations

import struct
from decimal import Decimal
from pathlib import Path

import duckdb

CHAVES = {
    "empresas": ["codigo_cvm"],
    "nomes_anteriores": ["codigo_cvm", "nome"],
    "documentos": ["codigo_cvm", "ano"],
    "resultados": ["codigo_cvm", "ano"],
    "motivos": ["codigo_cvm", "ano", "campo"],
    "premissas_aplicadas": ["codigo_cvm", "ano", "campo", "premissa"],
    "arquivos": ["ano"],
    "verificacoes": ["teste"],
}


def _comparavel(valor):
    if isinstance(valor, float):
        return ("double", struct.pack("<d", valor))
    if isinstance(valor, Decimal):
        return ("decimal", valor)
    return (type(valor).__name__, valor)


def colunas(conexao, tabela: str) -> list[tuple[str, str]]:
    return conexao.execute(
        "select column_name, data_type from information_schema.columns "
        "where table_schema = 'main' and table_name = ? order by ordinal_position", [tabela]
    ).fetchall()


def linhas(conexao, tabela: str) -> dict[tuple, dict]:
    ordem = ", ".join(CHAVES[tabela])
    cursor = conexao.execute(f"select * from {tabela} order by {ordem}")
    nomes = [d[0] for d in cursor.description]
    resultado = {}
    for linha in cursor.fetchall():
        registro = dict(zip(nomes, linha, strict=True))
        chave = tuple(registro[c] for c in CHAVES[tabela])
        assert chave not in resultado, f"{tabela}: chave repetida {chave}"
        resultado[chave] = registro
    return resultado


def diferencas(base_a: Path, base_b: Path) -> list[str]:
    """Todas as diferenças entre as duas bases, uma por linha de texto."""
    achadas: list[str] = []
    with duckdb.connect(str(base_a), read_only=True) as a, duckdb.connect(str(base_b), read_only=True) as b:
        tabelas_a = {t for (t,) in a.execute("select table_name from information_schema.tables where table_schema = 'main'").fetchall()}
        tabelas_b = {t for (t,) in b.execute("select table_name from information_schema.tables where table_schema = 'main'").fetchall()}
        if tabelas_a != tabelas_b:
            achadas.append(f"tabelas: {sorted(tabelas_a)} != {sorted(tabelas_b)}")
        for tabela in CHAVES:
            if colunas(a, tabela) != colunas(b, tabela):
                achadas.append(f"{tabela}: colunas {colunas(a, tabela)} != {colunas(b, tabela)}")
                continue
            linhas_a, linhas_b = linhas(a, tabela), linhas(b, tabela)
            for chave in sorted(linhas_a.keys() - linhas_b.keys(), key=str):
                achadas.append(f"{tabela} {chave}: só na primeira")
            for chave in sorted(linhas_b.keys() - linhas_a.keys(), key=str):
                achadas.append(f"{tabela} {chave}: só na segunda")
            for chave in sorted(linhas_a.keys() & linhas_b.keys(), key=str):
                for coluna, valor_a in linhas_a[chave].items():
                    valor_b = linhas_b[chave][coluna]
                    if _comparavel(valor_a) != _comparavel(valor_b):
                        achadas.append(f"{tabela} {chave} {coluna}: {valor_a!r} != {valor_b!r}")
    return achadas
