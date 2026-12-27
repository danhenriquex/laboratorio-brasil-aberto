"""O SQL do adaptador do pgvector, sem banco e sem psycopg (T006 do S1; research R3; padrões da T003)."""

from __future__ import annotations

import struct
import sys

import numpy as np
import pytest

from rag_trilha.banco import ConfigBanco, ErroBanco, imagem_do_compose, ler_banco
from rag_trilha.banco.pgvector import (
    criar,
    ler_metapagina,
    literal_vetor,
    sql_ajustes,
    sql_consulta,
    sql_criar_indice,
    sql_criar_tabela,
    sql_plano,
    usa_o_indice,
)
from tests.conftest import PROJETO

EXATO = ler_banco({"nome": "pgvector", "indice": "exato"})
EXATO_HALFVEC = ler_banco({"nome": "pgvector", "indice": "exato", "precisao": "halfvec"})
HNSW = ler_banco({"nome": "pgvector", "indice": "hnsw", "precisao": "halfvec"})
HNSW_EF100 = ler_banco({"nome": "pgvector", "indice": "hnsw", "precisao": "halfvec", "parametros": {"ef_search": 100}})


def test_a_tabela_guarda_o_vetor_inteiro_em_vector():
    sql = sql_criar_tabela(3072)
    assert sql.startswith("CREATE TABLE trechos (")
    for coluna in ("id text PRIMARY KEY", "artigo text NOT NULL", "ordem integer NOT NULL",
                   "alteracoes text[] NOT NULL DEFAULT '{}'", "embedding vector(3072) NOT NULL"):
        assert coluna in sql


def test_o_hnsw_fica_sobre_o_cast_para_halfvec():
    assert sql_criar_indice(HNSW, 3072) == (
        "CREATE INDEX trechos_hnsw ON trechos USING hnsw ((embedding::halfvec(3072)) halfvec_cosine_ops)"
    )
    assert sql_criar_indice(EXATO, 3072) is None
    assert sql_criar_indice(EXATO_HALFVEC, 3072) is None


def test_a_consulta_exata_em_vector_desempata_pela_ordem():
    assert sql_consulta(EXATO, 3072) == (
        "SELECT id, 1 - (embedding <=> %(vetor)s::vector(3072)) AS score FROM trechos "
        "ORDER BY embedding <=> %(vetor)s::vector(3072), ordem LIMIT %(k)s"
    )


def test_a_consulta_exata_em_halfvec_usa_o_cast_dos_dois_lados():
    sql = sql_consulta(EXATO_HALFVEC, 3072)
    assert "ORDER BY embedding::halfvec(3072) <=> %(vetor)s::halfvec(3072), ordem LIMIT %(k)s" in sql


def test_a_consulta_pelo_indice_usa_o_mesmo_cast_e_so_a_distancia():
    sql = sql_consulta(HNSW, 3072)
    assert sql.endswith("ORDER BY embedding::halfvec(3072) <=> %(vetor)s::halfvec(3072) LIMIT %(k)s")
    assert ", ordem" not in sql  # a segunda chave tiraria o índice do plano


def test_o_hnsw_forca_o_indice_e_o_ef_search_so_entra_quando_pedido():
    # T010: com 1.910 linhas o planejador prefere a varredura sequencial; no hnsw a sessão a desliga
    assert sql_ajustes(HNSW) == ["SET statement_timeout = '30s'", "SET enable_seqscan = off"]
    assert sql_ajustes(HNSW_EF100) == ["SET statement_timeout = '30s'", "SET enable_seqscan = off", "SET hnsw.ef_search = 100"]
    assert sql_ajustes(EXATO) == ["SET statement_timeout = '30s'"]
    assert sql_ajustes(EXATO_HALFVEC) == ["SET statement_timeout = '30s'"]


def test_o_plano_confere_se_o_indice_entrou():
    assert sql_plano(HNSW, 3072) == "EXPLAIN (COSTS OFF) " + sql_consulta(HNSW, 3072)
    # o plano visto na T010, sem o índice forçado
    assert not usa_o_indice(["Limit", "  ->  Sort", "        Sort Key: ...", "        ->  Seq Scan on trechos"])
    assert usa_o_indice(["Limit", "  ->  Index Scan using trechos_hnsw on trechos", "        Order By: ..."])


def test_o_literal_do_vetor_volta_igual_em_float32():
    vetor = np.array([0.1, -0.25, 1 / 3], dtype=np.float32)
    texto = literal_vetor(vetor)
    assert texto.startswith("[") and texto.endswith("]")
    lido = np.array([float(x) for x in texto[1:-1].split(",")], dtype=np.float32)
    assert np.array_equal(lido, vetor)


def test_a_metapagina_do_hnsw():
    # os bytes lidos na T003: magia, versão 1, 3072 dimensões, m 16, ef_construction 64
    dados = bytes.fromhex("53a953a901000000000c000010004000")
    assert ler_metapagina(dados) == {"dimensoes": 3072, "m": 16, "ef_construction": 64}
    assert ler_metapagina(struct.pack("<IIIHH", 0, 1, 1536, 32, 200)) == {"dimensoes": 1536, "m": 32, "ef_construction": 200}


def test_a_imagem_vem_do_compose_com_o_digest(monkeypatch):
    monkeypatch.chdir(PROJETO)
    assert imagem_do_compose("pgvector").startswith("pgvector/pgvector:1.0.0-pg18@sha256:")
    with pytest.raises(ErroBanco, match="não tem o serviço milvus"):
        imagem_do_compose("milvus")


def test_criar_o_adaptador_nao_importa_o_psycopg():
    banco = criar(HNSW)
    assert banco.nome == "pgvector" and banco.config == HNSW
    assert "psycopg" not in sys.modules
    assert isinstance(HNSW, ConfigBanco)


# --- US2 do S1: o filtro, a junção e o tempo dentro do banco (T013) -----------------------------------------------


def test_a_consulta_filtrada_usa_o_array_das_leis():
    from rag_trilha.banco.pgvector import sql_consulta_filtrada

    sql = sql_consulta_filtrada(HNSW, 3072)
    assert "WHERE alteracoes @> ARRAY[%(lei)s]::text[]" in sql
    assert sql.endswith("ORDER BY embedding::halfvec(3072) <=> %(vetor)s::halfvec(3072) LIMIT %(k)s")
    assert "WHERE alteracoes @> ARRAY[%(lei)s]::text[] ORDER BY embedding <=> %(vetor)s::vector(3072), ordem" in sql_consulta_filtrada(EXATO, 3072)


def test_o_filtro_do_hnsw_roda_com_e_sem_a_varredura_iterativa():
    from rag_trilha.banco.pgvector import sql_variante, variantes_do_filtro

    assert variantes_do_filtro(HNSW) == ["strict_order", "off"]
    assert variantes_do_filtro(EXATO) == ["padrao"]
    assert sql_variante("off") == "SET hnsw.iterative_scan = off"
    assert sql_variante("padrao") is None


def test_a_tabela_aponta_a_fonte_e_a_juncao_e_uma_consulta_so():
    from rag_trilha.banco.pgvector import sql_consulta_com_fonte, sql_criar_fonte

    assert "fonte_id integer NOT NULL DEFAULT 1" in sql_criar_tabela(3072)
    assert sql_criar_fonte() == (
        "CREATE TABLE fonte (id integer PRIMARY KEY, norma text NOT NULL, versao text NOT NULL, copiada_em timestamptz NOT NULL)"
    )
    sql = sql_consulta_com_fonte(HNSW, 3072)
    # os vizinhos numa subconsulta, para o índice continuar no plano, e a fonte juntada por fora
    assert sql.startswith("SELECT v.id, v.score, f.norma, f.versao, f.copiada_em FROM (" + sql_consulta(HNSW, 3072).replace("SELECT id,", "SELECT id, fonte_id,"))
    assert ") v JOIN fonte f ON f.id = v.fonte_id ORDER BY v.score DESC" in sql


def test_o_tempo_dentro_do_banco_vem_do_execution_time():
    from rag_trilha.banco.pgvector import tempo_do_explain

    plano = ["Limit (actual time=0.5..6.1 rows=100.00 loops=1)", "Planning Time: 0.821 ms", "Execution Time: 65.967 ms"]
    assert tempo_do_explain(plano) == 65.967
    assert tempo_do_explain(["Limit"]) is None
