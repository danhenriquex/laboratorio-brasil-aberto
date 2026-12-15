"""Leitura da base (DuckDB, só leitura), o ponteiro para a base atual e a troca (research.md R6; data-model.md).

A base atual é o arquivo cujo nome está em `dados/base/atual`. Toda consulta é SQL parametrizado. Cada pedido usa
a base dentro de `usar()`: depois de uma troca, os pedidos novos vão para a base nova, e a anterior só é fechada
quando o último pedido que a usava termina. Ficam no disco as duas últimas bases.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC
from pathlib import Path

import duckdb

from indicadores_cvm import catalogo

PONTEIRO = "atual"
BASES_NO_DISCO = 2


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
        self.em_uso = 0  # pedidos em curso nesta base (protegido pela trava do gerenciador)
        self.aposentada = False  # já não é a atual; fecha quando em_uso chegar a zero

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

    def construcao(self) -> dict | None:
        """A forma de transformação e o instante da troca, gravados pela carga."""
        try:
            linhas = self._linhas("select transformacao, carregada_em from construcao")
        except duckdb.CatalogException:
            return None
        if not linhas:
            return None
        return {"transformacao": linhas[0]["transformacao"], "carregada_em": _utc(linhas[0]["carregada_em"])}

    def verificacoes(self) -> list[dict]:
        return self._linhas("select teste, severidade, falhas from verificacoes order by teste")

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
    """Abre a base apontada por `dados/base/atual`, conta os pedidos em cada base e faz a troca."""

    def __init__(self, dados: Path) -> None:
        self._pasta = pasta_das_bases(dados)
        self._dados = dados
        self._trava = threading.Lock()
        self._nome: str | None = None
        self._base: Base | None = None

    def _nome_atual(self) -> str | None:
        try:
            return (self._pasta / PONTEIRO).read_text(encoding="utf-8").strip() or None
        except FileNotFoundError:
            return None

    def _aposentar(self, base: Base | None) -> None:
        if base is None:
            return
        base.aposentada = True
        if base.em_uso == 0:
            base.fechar()

    def atual(self) -> Base | None:
        nome = self._nome_atual()
        with self._trava:
            if nome != self._nome:
                anterior = self._base
                self._base = Base.abrir(self._pasta / nome) if nome is not None else None
                self._nome = nome
                self._aposentar(anterior)
            return self._base

    @contextmanager
    def usar(self) -> Iterator[Base | None]:
        """A base atual durante um pedido. Uma troca no meio não a fecha: o pedido termina nela."""
        base = self.atual()
        with self._trava:
            if base is not None:
                base.em_uso += 1
        try:
            yield base
        finally:
            if base is not None:
                with self._trava:
                    base.em_uso -= 1
                    if base.aposentada and base.em_uso == 0:
                        base.fechar()

    def trocar(self, caminho: Path) -> None:
        """Publica `caminho` como a base atual e apaga as bases mais velhas que as duas últimas."""
        publicar(self._dados, caminho)
        self.atual()
        bases = sorted(self._pasta.glob("base-*.duckdb"), key=lambda p: p.stat().st_mtime_ns, reverse=True)
        manter = {caminho, *bases[:BASES_NO_DISCO]}
        for antiga in bases:
            if antiga not in manter:
                antiga.unlink(missing_ok=True)
                antiga.with_name(antiga.name + ".wal").unlink(missing_ok=True)

    def fechar(self) -> None:
        with self._trava:
            if self._base is not None:
                self._base.fechar()
            self._base, self._nome = None, None
