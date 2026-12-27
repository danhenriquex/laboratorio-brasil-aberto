"""O bloco `reranker` da configuração (data-model do R4)."""

from __future__ import annotations

import pytest

from rag_trilha.reranker import ConfigReranker, ErroReranker

LOCAL = {"modelo": "BAAI/bge-reranker-v2-m3", "fornecedor": "local", "leitura": "artigo", "candidatos": 30, "limite_tokens": 1024}
COMERCIAL = {
    "modelo": "cohere/rerank-5-pro", "fornecedor": "openrouter", "leitura": "dispositivo", "candidatos": 30,
    "limite_tokens": 32768, "preco": {"por_milhao": 0.05}, "teto_usd": 0.10,
}


def test_sem_bloco():
    assert ConfigReranker.da_configuracao(None) is None


def test_local():
    c = ConfigReranker.da_configuracao(LOCAL)
    assert (c.modelo, c.fornecedor, c.leitura, c.candidatos, c.limite_tokens) == ("BAAI/bge-reranker-v2-m3", "local", "artigo", 30, 1024)
    assert c.preco_por_milhao is None and c.teto_usd is None


def test_comercial():
    c = ConfigReranker.da_configuracao(COMERCIAL)
    assert c.preco_por_milhao == 0.05 and c.teto_usd == 0.10
    assert c.como_dict()["leitura"] == "dispositivo"


@pytest.mark.parametrize(
    ("mudanca", "mensagem"),
    [
        ({"fornecedor": "nuvem"}, "fornecedor"),
        ({"leitura": "paragrafo"}, "leitura"),
        ({"candidatos": 0}, "candidatos"),
        ({"candidatos": 101}, "candidatos"),
        ({"candidatos": "30"}, "candidatos"),
        ({"limite_tokens": 0}, "limite_tokens"),
        ({"modelo": ""}, "modelo"),
    ],
)
def test_campos_invalidos(mudanca, mensagem):
    with pytest.raises(ErroReranker, match=mensagem):
        ConfigReranker.da_configuracao({**LOCAL, **mudanca})


@pytest.mark.parametrize("modelo", ["qwen/qwen3-reranker-8b", "Qwen/Qwen3-Reranker-0.6B"])
def test_qwen_fica_fora(modelo):
    with pytest.raises(ErroReranker, match="Qwen"):
        ConfigReranker.da_configuracao({**LOCAL, "modelo": modelo})


@pytest.mark.parametrize("falta", ["preco", "teto_usd"])
def test_comercial_sem_preco_ou_teto(falta):
    bloco = {k: v for k, v in COMERCIAL.items() if k != falta}
    with pytest.raises(ErroReranker, match=falta):
        ConfigReranker.da_configuracao(bloco)


def test_arquitetura_colbert_so_na_maquina():
    c = ConfigReranker.da_configuracao({**LOCAL, "modelo": "BAAI/bge-m3", "arquitetura": "colbert"})
    assert c.arquitetura == "colbert" and c.como_dict()["arquitetura"] == "colbert"
    assert ConfigReranker.da_configuracao(LOCAL).arquitetura is None
    with pytest.raises(ErroReranker, match="arquitetura"):
        ConfigReranker.da_configuracao({**LOCAL, "arquitetura": "bi_encoder"})
    with pytest.raises(ErroReranker, match="colbert"):
        ConfigReranker.da_configuracao({**COMERCIAL, "arquitetura": "colbert"})


def test_pergunta_lida_e_reaproveitar_r5():
    base = {"modelo": "falso", "fornecedor": "falso", "leitura": "artigo", "candidatos": 3, "limite_tokens": 512}
    config = ConfigReranker.da_configuracao(base)
    assert config.pergunta == "original" and config.reaproveitar is None
    config = ConfigReranker.da_configuracao({**base, "pergunta": "transformada", "reaproveitar": "r4-voyage-artigo"})
    assert config.pergunta == "transformada" and config.reaproveitar == "r4-voyage-artigo"
    with pytest.raises(ErroReranker, match="pergunta"):
        ConfigReranker.da_configuracao({**base, "pergunta": "as duas"})
