"""Os parâmetros e o filtro do adaptador do Qdrant, sem banco e sem cliente (T008 do S1; research R4; padrões da T003)."""

from __future__ import annotations

import sys

from rag_trilha.banco import ler_banco
from rag_trilha.banco.qdrant import (
    criar,
    filtro_alteracoes,
    parametros_busca,
    parametros_colecao,
    payload,
    pronto,
)

EXATO = ler_banco({"nome": "qdrant", "indice": "exato"})
PADRAO = ler_banco({"nome": "qdrant", "indice": "padrao"})
HNSW = ler_banco({"nome": "qdrant", "indice": "hnsw"})
HNSW_EF100 = ler_banco({"nome": "qdrant", "indice": "hnsw", "parametros": {"hnsw_ef": 100}})


def test_a_colecao_em_cosseno_com_os_padroes_na_exata_e_no_padrao():
    esperado = {"vectors": {"size": 3072, "distance": "Cosine"}}
    assert parametros_colecao(EXATO, 3072) == esperado
    assert parametros_colecao(PADRAO, 3072) == esperado


def test_o_hnsw_forcado_usa_limiar_1_e_nao_0():
    # T003: indexing_threshold 0 desliga a indexação; 1 monta o grafo nos 1.910; full_scan_threshold aceita no mínimo 10
    p = parametros_colecao(HNSW, 3072)
    assert p["optimizers_config"] == {"indexing_threshold": 1}
    assert p["hnsw_config"] == {"full_scan_threshold": 10}
    assert "m" not in p["hnsw_config"] and "ef_construct" not in p["hnsw_config"]  # os padrões da versão


def test_os_parametros_da_busca():
    assert parametros_busca(EXATO) == {"exact": True}
    assert parametros_busca(PADRAO) == {}
    assert parametros_busca(HNSW) == {}
    assert parametros_busca(HNSW_EF100) == {"hnsw_ef": 100}


def test_o_filtro_must_sobre_o_payload():
    assert filtro_alteracoes("lei-14071") == {"must": [{"key": "alteracoes", "match": {"any": ["lei-14071"]}}]}


def test_o_payload_leva_o_id_do_dispositivo():
    assert payload("art305_cpt", {"artigo": "art305", "ordem": 7}) == {
        "id": "art305_cpt", "artigo": "art305", "ordem": 7, "alteracoes": [],
    }


def _info(status="green", otimizador="ok", pontos=1910, no_grafo=0):
    return {"status": status, "optimizer_status": otimizador, "points_count": pontos, "indexed_vectors_count": no_grafo}


def test_pronto_espera_o_grafo_so_no_hnsw():
    assert pronto(_info(), 1910, PADRAO)  # o padrão pode não montar o grafo (T003)
    assert pronto(_info(), 1910, EXATO)
    assert not pronto(_info(), 1910, HNSW)
    assert pronto(_info(no_grafo=1910), 1910, HNSW)
    assert not pronto(_info(status="yellow", no_grafo=1910), 1910, HNSW)
    assert not pronto(_info(pontos=1800), 1910, PADRAO)


def test_criar_o_adaptador_nao_importa_o_cliente():
    banco = criar(HNSW)
    assert banco.nome == "qdrant" and banco.config == HNSW
    assert "qdrant_client" not in sys.modules


def test_o_tempo_dentro_do_banco_vem_do_time_da_resposta():
    from rag_trilha.banco.qdrant import corpo_da_consulta, tempo_da_resposta

    # resposta gravada do POST /collections/trechos/points/query (o time vem em segundos)
    assert tempo_da_resposta({"result": {"points": []}, "status": "ok", "time": 0.001234}) == 1.234
    assert tempo_da_resposta({"result": {}}) is None
    corpo = corpo_da_consulta([0.5, 0.5], 30, HNSW_EF100, lei="lei-14071")
    assert corpo == {"query": [0.5, 0.5], "limit": 30, "params": {"hnsw_ef": 100}, "with_payload": ["id"],
                     "filter": filtro_alteracoes("lei-14071")}
    assert "filter" not in corpo_da_consulta([0.5, 0.5], 30, EXATO)


def test_o_indice_de_payload_das_alteracoes():
    from rag_trilha.banco.qdrant import INDICE_PAYLOAD

    assert INDICE_PAYLOAD == {"field_name": "alteracoes", "field_schema": "keyword"}
