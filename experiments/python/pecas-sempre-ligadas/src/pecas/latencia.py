"""Latência da pergunta 6 no Postgres (US2 cenários 3 e 4; research R9; SC-003).

Um "pedido" são as leituras de `sql/pergunta6.sql` para uma empresa e o período de 2010 a 2025, com a conexão já
aberta (como num pool). O tempo inclui ler todas as linhas no cliente, que é o que o backend faria antes de montar a
resposta. 20 empresas variadas, 10 aquecimentos descartados, 200 execuções em ordem aleatória. À parte: o plano de
execução de cada consulta e uma execução com o cache frio (Postgres reiniciado).
"""

from __future__ import annotations

import os
import random
import subprocess
import time

import psycopg

from pecas.copiar_base import conexao_pg
from pecas.estatistica import percentil
from pecas.keycloak import RAIZ

INICIO, FIM = 2010, 2025
AQUECIMENTOS, EXECUCOES, SEMENTE = 10, 200, 6


def consultas() -> list[str]:
    texto = "\n".join(l for l in (RAIZ / "sql" / "pergunta6.sql").read_text().splitlines() if not l.startswith("--"))
    return [c.strip() for c in texto.split(";") if c.strip()]


def escolher_empresas(pg: psycopg.Connection, quantidade: int = 20) -> tuple[list[str], str]:
    """Metade das maiores receitas de 2024, metade sorteada entre as que têm motivo de vazio: grandes e pequenas."""
    grandes = [l[0] for l in pg.execute(
        "select codigo_cvm from resultados where ano = 2024 and receita_liquida is not null "
        "order by receita_liquida desc limit %s", [quantidade // 2]
    ).fetchall()]
    com_motivo = [l[0] for l in pg.execute(
        "select distinct codigo_cvm from motivos where codigo_cvm <> all(%s) order by codigo_cvm", [grandes]
    ).fetchall()]
    escolhidas = grandes + random.Random(SEMENTE).sample(com_motivo, quantidade - len(grandes))
    criterio = (f"{len(grandes)} maiores receitas líquidas de 2024 e {quantidade - len(grandes)} sorteadas (semente "
                f"{SEMENTE}) entre as empresas com algum motivo de vazio")
    return escolhidas, criterio


def um_pedido(pg: psycopg.Connection, codigo: str, sql: list[str]) -> float:
    parametros = {"codigo": codigo, "inicio": INICIO, "fim": FIM}
    inicio = time.perf_counter()
    for consulta in sql:
        pg.execute(consulta, parametros).fetchall()
    return (time.perf_counter() - inicio) * 1000


def medir() -> dict:
    sql = consultas()
    with psycopg.connect(conexao_pg(os.environ["POSTGRES_SENHA"])) as pg:
        empresas, criterio = escolher_empresas(pg)
        sorteio = random.Random(SEMENTE)
        for _ in range(AQUECIMENTOS):
            um_pedido(pg, sorteio.choice(empresas), sql)
        tempos = [um_pedido(pg, sorteio.choice(empresas), sql) for _ in range(EXECUCOES)]
        planos = []
        for consulta in sql:
            plano = pg.execute("explain (analyze, buffers) " + consulta,
                               {"codigo": empresas[0], "inicio": INICIO, "fim": FIM}).fetchall()
            planos.append(consulta + "\n" + "\n".join(l[0] for l in plano))
    return {
        "empresas": empresas, "criterio": criterio, "periodo": [INICIO, FIM], "aquecimentos": AQUECIMENTOS,
        "execucoes": EXECUCOES, "consultas_por_pedido": len(sql),
        "p50_ms": round(percentil(tempos, 50), 2), "p95_ms": round(percentil(tempos, 95), 2),
        "p99_ms": round(percentil(tempos, 99), 2), "max_ms": round(max(tempos), 2),
        "meta_p95_ms": 300, "cumpre_meta": percentil(tempos, 95) < 300,
        "tempos_ms": [round(t, 3) for t in tempos], "planos": planos,
        "metodo": "cliente psycopg na mesma máquina, conexão aberta, leitura de todas as linhas; sem rede até o Cloud SQL",
    }


def cache_frio(codigo: str) -> float:
    """Reinicia o Postgres (cache do banco vazio; o do sistema de arquivos do Docker pode sobrar) e mede um pedido."""
    subprocess.run(["docker", "compose", "restart", "postgres"], cwd=RAIZ, check=True, capture_output=True)
    for _ in range(60):
        try:
            with psycopg.connect(conexao_pg(os.environ["POSTGRES_SENHA"])) as pg:
                return round(um_pedido(pg, codigo, consultas()), 2)
        except psycopg.OperationalError:
            time.sleep(1)
    raise RuntimeError("o Postgres não voltou em 60 s")
