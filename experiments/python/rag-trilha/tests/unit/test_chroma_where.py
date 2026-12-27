"""A configuração, os metadados e o `where` do adaptador do ChromaDB, sem banco e sem cliente (T009 do S1; research R5 e R7)."""

from __future__ import annotations

import sys

import pytest

from rag_trilha.banco import ler_banco
from rag_trilha.banco.chroma import (
    configuracao_colecao,
    criar,
    metadado,
    nota,
    where_alteracoes,
)

HNSW = ler_banco({"nome": "chroma", "indice": "hnsw"})
HNSW_EF200 = ler_banco({"nome": "chroma", "indice": "hnsw", "parametros": {"ef_search": 200}})


def test_a_colecao_em_cosseno_com_os_padroes():
    # T003: o padrão é l2; com vetores de norma 1 a ordem seria a mesma, mas a coleção é criada em cosseno
    assert configuracao_colecao(HNSW) == {"hnsw": {"space": "cosine"}}


def test_o_ef_search_so_quando_a_configuracao_pede():
    assert configuracao_colecao(HNSW_EF200) == {"hnsw": {"space": "cosine", "ef_search": 200}}


def test_cada_lei_vira_uma_chave_booleana():
    assert metadado({"artigo": "art305", "ordem": 7}) == {"artigo": "art305", "ordem": 7}
    assert metadado({"artigo": "art165", "ordem": 3, "alteracoes": ["lei-14071", "lei-13281"]}) == {
        "artigo": "art165", "ordem": 3, "altera_lei-14071": True, "altera_lei-13281": True,
    }


def test_o_where_sobre_a_chave_da_lei():
    assert where_alteracoes("lei-14071") == {"altera_lei-14071": True}


def test_a_nota_e_o_cosseno():
    assert nota(0.0) == 1.0
    assert nota(0.25) == pytest.approx(0.75)


def test_criar_o_adaptador_nao_importa_o_chromadb():
    banco = criar(HNSW)
    assert banco.nome == "chroma" and banco.config == HNSW
    assert "chromadb" not in sys.modules


def test_a_consulta_filtrada_do_chroma_e_o_texto_do_where():
    from rag_trilha.banco.chroma import texto_da_consulta_filtrada

    assert texto_da_consulta_filtrada("lei-14071") == 'collection.query(query_embeddings=[…], n_results=30, where={"altera_lei-14071": true})'
