"""O bloco `banco` da busca densa (T004 do S1; data-model "A configuração do banco"; contracts/cli.md do S1)."""

from __future__ import annotations

import pytest
import yaml

from rag_trilha.banco import (
    ENDERECOS,
    ConfigBanco,
    ErroBanco,
    ler_banco,
    mensagem_desligado,
)
from rag_trilha.busca_config import Busca, ErroBusca, ler_busca
from rag_trilha.rodada import ErroRodada, ler_configuracao


def test_o_bloco_lido_com_nome_indice_precisao_parametros_e_vizinhos():
    banco = ler_banco({"nome": "pgvector", "indice": "hnsw", "precisao": "halfvec", "parametros": {"ef_search": 100}, "vizinhos": 100})
    assert banco == ConfigBanco(nome="pgvector", indice="hnsw", precisao="halfvec", parametros={"ef_search": 100}, vizinhos=100)


def test_os_padroes_do_bloco():
    # sem parâmetros: os padrões da versão instalada; 100 vizinhos (research R1); o pgvector guarda vector, os outros float32
    assert ler_banco({"nome": "pgvector", "indice": "exato"}) == ConfigBanco("pgvector", "exato", "vector", {}, 100)
    assert ler_banco({"nome": "qdrant", "indice": "padrao"}) == ConfigBanco("qdrant", "padrao", "float32", {}, 100)
    assert ler_banco({"nome": "chroma", "indice": "hnsw"}) == ConfigBanco("chroma", "hnsw", "float32", {}, 100)


def test_a_densa_ganha_o_banco_e_sem_o_bloco_continua_em_numpy():
    busca = ler_busca({"tipo": "densa", "banco": {"nome": "qdrant", "indice": "exato"}})
    assert busca.tipo == "densa" and busca.banco == ConfigBanco("qdrant", "exato", "float32", {}, 100)
    assert ler_busca({"tipo": "densa"}).banco is None
    assert ler_busca("densa_exata") == Busca("densa")


@pytest.mark.parametrize(
    ("bloco", "mensagem"),
    [
        ({"nome": "milvus", "indice": "hnsw"}, "banco desconhecido: milvus"),
        ({"indice": "hnsw"}, "banco desconhecido: None"),
        ({"nome": "qdrant", "indice": "ivfflat"}, "índice desconhecido: ivfflat"),
        ({"nome": "qdrant", "indice": "hnsw", "parametros": {"ef_search": 100}}, "o banco qdrant não conhece o parâmetro ef_search"),
        ({"nome": "pgvector", "indice": "hnsw", "precisao": "halfvec", "parametros": {"hnsw_ef": 100}}, "o banco pgvector não conhece o parâmetro hnsw_ef"),
        ({"nome": "chroma", "indice": "hnsw", "parametros": {"m": 32}}, "o banco chroma não conhece o parâmetro m"),
        ({"nome": "pgvector", "indice": "hnsw", "precisao": "halfvec", "parametros": {"ef_search": 0}}, "o parâmetro ef_search precisa ser inteiro maior que 0"),
        ({"nome": "pgvector", "indice": "exato", "parametros": {"ef_search": 100}}, "o parâmetro ef_search só vale num índice aproximado"),
        ({"nome": "qdrant", "indice": "hnsw", "precisao": "halfvec"}, "a precisão halfvec só existe no pgvector"),
        ({"nome": "chroma", "indice": "hnsw", "precisao": "vector"}, "a precisão vector só existe no pgvector"),
        ({"nome": "pgvector", "indice": "exato", "precisao": "float32"}, "o pgvector guarda vector ou halfvec"),
        ({"nome": "pgvector", "indice": "hnsw"}, "o hnsw do pgvector só indexa 3072 dimensões em halfvec"),
        ({"nome": "pgvector", "indice": "hnsw", "precisao": "vector"}, "o hnsw do pgvector só indexa 3072 dimensões em halfvec"),
        ({"nome": "pgvector", "indice": "padrao"}, "o índice padrao só existe no qdrant"),
        ({"nome": "chroma", "indice": "padrao"}, "o índice padrao só existe no qdrant"),
        ({"nome": "chroma", "indice": "exato"}, "o chroma não tem busca exata"),
        ({"nome": "qdrant", "indice": "exato", "vizinhos": 0}, "o banco precisa de vizinhos inteiro maior que 0"),
        ({"nome": "qdrant", "indice": "exato", "vizinhos": "cem"}, "o banco precisa de vizinhos inteiro maior que 0"),
    ],
)
def test_recusas_do_contrato(bloco, mensagem):
    with pytest.raises(ErroBanco, match=mensagem) as erro:
        ler_banco(bloco)
    assert erro.value.saida == 2


def test_a_recusa_chega_pela_busca():
    with pytest.raises(ErroBusca, match="banco desconhecido: milvus"):
        ler_busca({"tipo": "densa", "banco": {"nome": "milvus", "indice": "hnsw"}})


@pytest.mark.parametrize("busca", [{"tipo": "esparsa"}, {"tipo": "hibrida", "esparsa": {"divisao": "artigo"}}])
def test_o_banco_so_guarda_a_busca_densa(busca):
    with pytest.raises(ErroBusca, match="o banco só guarda os vetores da busca densa"):
        ler_busca({**busca, "banco": {"nome": "qdrant", "indice": "exato"}})


def test_a_mensagem_do_banco_desligado_diz_como_subir():
    assert ENDERECOS == {"pgvector": "127.0.0.1:5433", "qdrant": "127.0.0.1:6333", "chroma": "127.0.0.1:8000"}
    assert mensagem_desligado("pgvector") == (
        "banco pgvector não responde em 127.0.0.1:5433; suba com docker compose -f bancos/compose.yaml --profile pgvector up -d"
    )


def test_a_configuracao_recusa_o_banco_invalido(tmp_path):
    dados = {"nome": "ruim", "embedding": {"modelo": "falso"}, "trecho": "dispositivo",
             "busca": {"tipo": "densa", "banco": {"nome": "pgvector", "indice": "hnsw"}}}
    (tmp_path / "ruim.yaml").write_text(yaml.safe_dump(dados), encoding="utf-8")
    with pytest.raises(ErroRodada, match="o hnsw do pgvector só indexa 3072 dimensões em halfvec"):
        ler_configuracao("ruim", tmp_path)
