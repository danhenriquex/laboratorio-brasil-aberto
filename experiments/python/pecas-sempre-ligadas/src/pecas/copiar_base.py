"""Base do E9 (DuckDB) copiada para o Postgres e conferida por amostra (US2; research R7; SC-004).

O esquema vem de `sql/esquema.sql`. As linhas entram pela extensão `postgres` do DuckDB, tabela a tabela, na mesma
ordem de colunas do E9. Os índices que não são chave primária entram depois (`sql/indices.sql`), e a base termina
com `VACUUM ANALYZE`, para o tamanho e o plano de execução serem os de uma base assentada.
"""

from __future__ import annotations

import csv
import os
import random
from decimal import Decimal
from pathlib import Path

import duckdb
import psycopg

from pecas.keycloak import RAIZ

E9_DADOS = RAIZ.parent / "indicadores-cvm" / "dados"
TABELAS = ["empresas", "nomes_anteriores", "documentos", "resultados", "motivos", "premissas_aplicadas",
           "verificacoes", "arquivos"]
AMOSTRA_EMPRESAS, AMOSTRA_ANOS, SEMENTE = 10, (2022, 2023, 2024), 12


def conexao_pg(senha: str, banco: str = "produto") -> str:
    return f"host=127.0.0.1 port=5432 dbname={banco} user=produto password={senha}"


def base_e9(dados: Path = E9_DADOS) -> Path:
    nome = (dados / "base" / "atual").read_text(encoding="utf-8").strip()
    return dados / "base" / nome


def copiar(caminho_duckdb: Path, csv_series: Path) -> dict[str, int]:
    senha = os.environ["POSTGRES_SENHA"]
    with psycopg.connect(conexao_pg(senha), autocommit=True) as pg:
        pg.execute((RAIZ / "sql" / "esquema.sql").read_text())
    linhas = {}
    # Conexão em memória que anexa os dois: o E9 só para leitura e o Postgres para escrita. Abrir o arquivo do E9 como
    # conexão principal em modo de leitura deixaria o Postgres anexado também só para leitura.
    with duckdb.connect() as ponte:
        ponte.execute("install postgres; load postgres;")
        ponte.execute(f"attach '{caminho_duckdb}' as e9 (read_only)")
        ponte.execute(f"attach '{conexao_pg(senha)}' as pg (type postgres)")
        for tabela in TABELAS:
            ponte.execute(f"insert into pg.public.{tabela} select * from e9.{tabela}")
            linhas[tabela] = ponte.execute(f"select count(*) from e9.{tabela}").fetchone()[0]
        ponte.execute("detach pg")
    with psycopg.connect(conexao_pg(senha), autocommit=True) as pg:
        with csv_series.open() as arquivo, pg.cursor().copy(
            "copy series_anuais (ano, selic_ano, ipca_ano, fonte, coletado_em) from stdin"
        ) as copia:
            for linha in csv.DictReader(arquivo):
                copia.write_row([linha["ano"], linha["selic_ano"] or None, linha["ipca_ano"] or None,
                                 linha["fonte"], linha["coletado_em"]])
        linhas["series_anuais"] = pg.execute("select count(*) from series_anuais").fetchone()[0]
        pg.execute((RAIZ / "sql" / "indices.sql").read_text())
        pg.execute("vacuum analyze")
    return linhas


def _normalizar(valor):
    return valor.normalize() if isinstance(valor, Decimal) else valor


def comparar(a: dict, b: dict) -> list[dict]:
    """Diferenças entre duas leituras {(codigo_cvm, ano): {coluna: valor}}; decimais comparados como decimais."""
    diferencas = []
    for chave, linha in a.items():
        outra = b.get(chave)
        if outra is None:
            diferencas.append({"chave": list(chave), "coluna": "(linha ausente)"})
            continue
        for coluna, valor in linha.items():
            if _normalizar(valor) != _normalizar(outra.get(coluna)):
                diferencas.append({"chave": list(chave), "coluna": coluna, "e9": str(valor), "postgres": str(outra.get(coluna))})
    return diferencas


def _ler_duckdb(caminho: Path, tabela: str, empresas: list[str]) -> dict:
    with duckdb.connect(str(caminho), read_only=True) as con:
        cursor = con.execute(
            f"select * from {tabela} where codigo_cvm in ({','.join('?' * len(empresas))}) and ano in (2022, 2023, 2024)",
            empresas,
        )
        nomes = [c[0] for c in cursor.description]
        return {(l[0], l[1]): dict(zip(nomes, l)) for l in cursor.fetchall()}


def _ler_pg(tabela: str, empresas: list[str]) -> dict:
    with psycopg.connect(conexao_pg(os.environ["POSTGRES_SENHA"])) as pg:
        cursor = pg.execute(
            f"select * from {tabela} where codigo_cvm = any(%s) and ano in (2022, 2023, 2024)", [empresas]
        )
        nomes = [c.name for c in cursor.description]
        return {(l[0], l[1]): dict(zip(nomes, l)) for l in cursor.fetchall()}


def conferir(caminho_duckdb: Path) -> dict:
    """Sorteia 10 empresas com resultado nos três anos e compara todas as colunas de resultados e documentos."""
    with duckdb.connect(str(caminho_duckdb), read_only=True) as con:
        candidatas = [l[0] for l in con.execute(
            "select codigo_cvm from resultados where ano in (2022, 2023, 2024) "
            "group by codigo_cvm having count(*) = 3 order by codigo_cvm"
        ).fetchall()]
    empresas = random.Random(SEMENTE).sample(candidatas, AMOSTRA_EMPRESAS)
    relatorio = {"empresas": empresas, "anos": list(AMOSTRA_ANOS), "semente": SEMENTE, "tabelas": {}}
    for tabela in ("resultados", "documentos"):
        a, b = _ler_duckdb(caminho_duckdb, tabela, empresas), _ler_pg(tabela, empresas)
        diferencas = comparar(a, b) + comparar(b, a)
        campos = sum(len(linha) for linha in a.values())
        relatorio["tabelas"][tabela] = {"linhas": len(a), "campos": campos, "diferencas": diferencas}
    relatorio["identica"] = all(not t["diferencas"] for t in relatorio["tabelas"].values())
    return relatorio
