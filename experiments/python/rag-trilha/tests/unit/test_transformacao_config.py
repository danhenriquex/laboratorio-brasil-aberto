"""O bloco `transformacao` da configuração (fundação do R5)."""

from __future__ import annotations

import pytest

from rag_trilha.transformacao import (
    ConfigTransformacao,
    ErroTransformacao,
    conferir_configuracao,
)

BLOCO = {"tecnica": "reescrita", "prompt": "r5-v1", "modelo": "google/gemini-3.5-flash-lite", "versoes": 1}
MULTIPLAS = {**BLOCO, "tecnica": "multiplas", "versoes": 3, "k_rrf": 60}


def test_sem_bloco_e_none():
    assert ConfigTransformacao.da_configuracao(None) is None


def test_reescrita_com_padroes():
    config = ConfigTransformacao.da_configuracao(BLOCO)
    assert config.tecnica == "reescrita" and config.versoes == 1 and config.max_tokens == 300
    assert config.inclui_hyde is False and config.k_rrf is None
    assert config.nome == "reescrita-r5-v1-gemini-3.5-flash-lite"


def test_multiplas_com_hyde_no_nome():
    config = ConfigTransformacao.da_configuracao({**MULTIPLAS, "inclui_hyde": True})
    assert config.k_rrf == 60 and config.inclui_hyde
    assert config.nome == "multiplas-hyde-r5-v1-gemini-3.5-flash-lite"


def test_definicao_para_a_fabrica_do_modelo():
    bloco = {**BLOCO, "raciocinio": {"effort": "minimal"}, "preco": {"entrada_por_milhao": 0.3, "saida_por_milhao": 2.5}}
    definicao = ConfigTransformacao.da_configuracao(bloco).definicao()
    assert definicao == {"modelo": BLOCO["modelo"], "raciocinio": {"effort": "minimal"},
                         "preco": {"entrada_por_milhao": 0.3, "saida_por_milhao": 2.5}}


@pytest.mark.parametrize(
    ("bloco", "trecho"),
    [
        ({**BLOCO, "tecnica": "resumo"}, "transformacao.tecnica"),
        ({**BLOCO, "modelo": "qwen/qwen3-8b"}, "Qwen"),
        ({**BLOCO, "versoes": 3}, "versoes"),
        ({**MULTIPLAS, "versoes": 1}, "versoes"),
        ({**MULTIPLAS, "k_rrf": None}, "k_rrf"),
        ({**BLOCO, "k_rrf": 60}, "k_rrf"),
        ({**BLOCO, "inclui_hyde": True}, "inclui_hyde"),
        ({**BLOCO, "prompt": ""}, "transformacao.prompt"),
        ({**BLOCO, "max_tokens": 0}, "max_tokens"),
    ],
)
def test_recusa(bloco, trecho):
    with pytest.raises(ErroTransformacao, match=trecho):
        ConfigTransformacao.da_configuracao(bloco)


def test_pergunta_transformada_exige_o_bloco():
    configuracao = {"nome": "x", "reranker": {"pergunta": "transformada"}}
    with pytest.raises(ErroTransformacao, match="pergunta: transformada"):
        conferir_configuracao(configuracao)
    conferir_configuracao({**configuracao, "transformacao": BLOCO})  # com o bloco, passa


def test_multiplas_exige_entrega_do_artigo():
    with pytest.raises(ErroTransformacao, match="entrega: artigo"):
        conferir_configuracao({"nome": "x", "trecho": "dispositivo", "transformacao": MULTIPLAS})
    conferir_configuracao({"nome": "x", "trecho": {"divisao": "dispositivo", "entrega": "artigo"}, "transformacao": MULTIPLAS})
