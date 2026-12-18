"""Tamanho da base no Postgres (US2 cenário 1; FR-004): por tabela, dados, índices e total, mais as linhas."""

from __future__ import annotations

import os

import psycopg

from pecas.copiar_base import TABELAS, conexao_pg

MB = 1024 * 1024


def medir() -> dict:
    with psycopg.connect(conexao_pg(os.environ["POSTGRES_SENHA"])) as pg:
        tabelas = {}
        for tabela in [*TABELAS, "series_anuais"]:
            dados, indices, total = pg.execute(
                "select pg_relation_size(%s), pg_indexes_size(%s), pg_total_relation_size(%s)", [tabela] * 3
            ).fetchone()
            linhas = pg.execute(f"select count(*) from {tabela}").fetchone()[0]
            tabelas[tabela] = {"linhas": linhas, "dados_mb": round(dados / MB, 2), "indices_mb": round(indices / MB, 2),
                               "total_mb": round(total / MB, 2)}
        bancos = {
            nome: round(tamanho / MB, 1)
            for nome, tamanho in pg.execute(
                "select datname, pg_database_size(datname) from pg_database where datname in ('produto', 'keycloak')"
            ).fetchall()
        }
        versao = pg.execute("show server_version").fetchone()[0]
    return {
        "tabelas": tabelas,
        "soma_tabelas_mb": round(sum(t["total_mb"] for t in tabelas.values()), 1),
        "soma_dados_mb": round(sum(t["dados_mb"] for t in tabelas.values()), 1),
        "soma_indices_mb": round(sum(t["indices_mb"] for t in tabelas.values()), 1),
        "linhas": sum(t["linhas"] for t in tabelas.values()),
        "bancos_mb": bancos,
        "postgres": versao,
        "metodo": "pg_relation_size (dados com TOAST não incluso), pg_indexes_size, pg_total_relation_size e "
                  "pg_database_size, depois de VACUUM ANALYZE",
    }
