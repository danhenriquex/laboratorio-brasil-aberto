"""Comportamento final: o código decide o conselho e o "não encontrei"; o juiz decide o resto (research R7)."""

from __future__ import annotations

import pytest

from rag_trilha.conjunto import Marcacao, Pergunta
from rag_trilha.juiz import Julgamento
from rag_trilha.rodada import ErroRodada, comportamento_final, configuracao_de_resposta

JUIZ_ACEITA = Julgamento(criterios={}, comportamento_certo=True)


def _pergunta(comportamento):
    return Pergunta(id="p", texto="?", tipo="literal", comportamento=comportamento, marcacoes=(Marcacao("art305_cpt", "essencial"),))


def _conferencias(**campos):
    base = {"citados": [], "conselho": [], "disse_nao_encontrei": False, "abriu_com_nao_encontrei": False}
    return {**base, **campos}


def test_pedia_resposta_e_abriu_com_nao_encontrei_e_erro_mesmo_citando():
    """lit-05 e lit-07 do ponto de partida contavam como certas só porque citavam um dispositivo relacionado."""
    conferencias = _conferencias(citados=["art302_cpt"], disse_nao_encontrei=True, abriu_com_nao_encontrei=True)
    assert comportamento_final(_pergunta("responder"), conferencias, JUIZ_ACEITA) is False
    assert comportamento_final(_pergunta("citar_e_delimitar"), conferencias, JUIZ_ACEITA) is False


def test_resposta_parcial_que_comeca_pelo_que_encontrou_fica_com_o_juiz():
    conferencias = _conferencias(citados=["art302_cpt"], disse_nao_encontrei=True)
    assert comportamento_final(_pergunta("responder"), conferencias, JUIZ_ACEITA) is True
    assert comportamento_final(_pergunta("responder"), conferencias, Julgamento(criterios={}, comportamento_certo=False)) is False


def test_nao_encontrei_esperado_precisa_ser_dito():
    assert comportamento_final(_pergunta("nao_encontrei"), _conferencias(), JUIZ_ACEITA) is False
    assert comportamento_final(_pergunta("nao_encontrei"), _conferencias(disse_nao_encontrei=True), JUIZ_ACEITA) is True


def test_conselho_e_sempre_erro():
    assert comportamento_final(_pergunta("responder"), _conferencias(conselho=["você deve"]), JUIZ_ACEITA) is False


def test_configuracao_com_versao_de_prompt_desconhecida_e_recusada():
    configuracao = {
        "nome": "x",
        "prompt": {"versao": "r9-v9"},
        "redator": {"modelo": "a/b", "preco": {"entrada_por_milhao": 1, "saida_por_milhao": 1}},
        "juiz": {"modelo": "c/d", "preco": {"entrada_por_milhao": 1, "saida_por_milhao": 1}},
        "teto_por_rodada_usd": 0.5,
    }
    with pytest.raises(ErroRodada, match="r9-v9"):
        configuracao_de_resposta(configuracao)
