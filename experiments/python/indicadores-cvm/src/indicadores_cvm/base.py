"""Leitura da base (DuckDB, só leitura) e o ponteiro para a base atual (research.md R6; data-model.md).

A base atual é o arquivo cujo nome está em `dados/base/atual`. Toda consulta é SQL parametrizado.
"""

from __future__ import annotations

import os
import threading
from datetime import UTC
from pathlib import Path

import duckdb

from indicadores_cvm import catalogo

PONTEIRO = "atual"


def pasta_das_bases(dados: Path) -> Path:
    return dados / "base"


def publicar(dados: Path, caminho: Path) -> None:
    """Aponta `dados/base/atual` para `caminho`, de forma atômica (escreve ao lado e renomeia)."""
    pasta = pasta_das_bases(dados)
    pasta.mkdir(parents=True, exist_ok=True)
    temporario = pasta / (PONTEIRO + ".parcial")
    temporario.write_text(caminho.name, encoding="utf-8")
    os.replace(temporario, pasta / PONTEIRO)


def _utc(instante):
    return None if instante is None else instante.replace(tzinfo=UTC)


class Base:
    def __init__(self, caminho: Path, conexao: duckdb.DuckDBPyConnection) -> None:
        self.caminho = caminho
        self._conexao = conexao

    @classmethod
    def abrir(cls, caminho: Path) -> Base:
        return cls(caminho, duckdb.connect(str(caminho), read_only=True))

    def fechar(self) -> None:
        self._conexao.close()

    def _linhas(self, sql: str, parametros: list | None = None) -> list[dict]:
        cursor = self._conexao.cursor()
        try:
            cursor.execute(sql, parametros or [])
            nomes = [d[0] for d in cursor.description]
            return [dict(zip(nomes, linha, strict=True)) for linha in cursor.fetchall()]
        finally:
            cursor.close()

    def anos_carregados(self) -> list[int]:
        return [linha["ano"] for linha in self._linhas("select ano from arquivos order by ano")]

    def empresa(self, codigo: str) -> dict | None:
        linhas = self._linhas("select * from empresas where codigo_cvm = ?", [codigo])
        if not linhas:
            return None
        empresa = linhas[0]
        empresa["nomes_anteriores"] = [
            linha["nome"] for linha in self._linhas(
                "select nome from nomes_anteriores where codigo_cvm = ? order by primeiro_ano, nome", [codigo]
            )
        ]
        empresa["anos"] = [
            linha["ano"] for linha in self._linhas(
                "select ano from documentos where codigo_cvm = ? order by ano", [codigo]
            )
        ]
        return empresa

    def documentos(self, codigo: str, inicio: int, fim: int) -> dict[int, dict]:
        linhas = self._linhas(
            "select * from documentos where codigo_cvm = ? and ano between ? and ? order by ano", [codigo, inicio, fim]
        )
        return {linha["ano"]: linha for linha in linhas}

    def resultados(self, codigo: str, inicio: int, fim: int) -> dict[int, dict]:
        """Por ano: os valores e indicadores, mais os motivos e as premissas de cada campo."""
        colunas = ", ".join([v.id for v in catalogo.VALORES] + [i.id for i in catalogo.INDICADORES])
        resultados = {
            linha.pop("ano"): linha for linha in self._linhas(
                f"select ano, {colunas} from resultados where codigo_cvm = ? and ano between ? and ?",
                [codigo, inicio, fim],
            )
        }
        motivos: dict[int, dict[str, str]] = {}
        for linha in self._linhas(
            "select ano, campo, motivo from motivos where codigo_cvm = ? and ano between ? and ?", [codigo, inicio, fim]
        ):
            motivos.setdefault(linha["ano"], {})[linha["campo"]] = linha["motivo"]
        premissas: dict[int, dict[str, list[str]]] = {}
        for linha in self._linhas(
            "select ano, campo, premissa from premissas_aplicadas where codigo_cvm = ? and ano between ? and ? "
            "order by campo, premissa",
            [codigo, inicio, fim],
        ):
            premissas.setdefault(linha["ano"], {}).setdefault(linha["campo"], []).append(linha["premissa"])
        return {
            ano: {"valores": linha, "motivos": motivos.get(ano, {}), "premissas": premissas.get(ano, {})}
            for ano, linha in resultados.items()
        }

    def arquivos(self, anos: list[int]) -> list[dict]:
        if not anos:
            return []
        linhas = self._linhas(
            "select ano, url, sha256, etag, data_arquivo, coletado_em, empresas, documentos, linhas_lidas "
            "from arquivos where list_contains(?, ano) order by ano",
            [anos],
        )
        for linha in linhas:
            linha["data_arquivo"] = _utc(linha["data_arquivo"])
            linha["coletado_em"] = _utc(linha["coletado_em"])
        return linhas


class GerenciadorBase:
    """Abre a base apontada por `dados/base/atual` e a reabre quando o ponteiro muda."""

    def __init__(self, dados: Path) -> None:
        self._pasta = pasta_das_bases(dados)
        self._trava = threading.Lock()
        self._nome: str | None = None
        self._base: Base | None = None

    def _nome_atual(self) -> str | None:
        try:
            return (self._pasta / PONTEIRO).read_text(encoding="utf-8").strip() or None
        except FileNotFoundError:
            return None

    def atual(self) -> Base | None:
        nome = self._nome_atual()
        with self._trava:
            if nome != self._nome:
                anterior = self._base
                self._base = Base.abrir(self._pasta / nome) if nome is not None else None
                self._nome = nome
                if anterior is not None:
                    anterior.fechar()
            return self._base

    def fechar(self) -> None:
        with self._trava:
            if self._base is not None:
                self._base.fechar()
            self._base, self._nome = None, None
