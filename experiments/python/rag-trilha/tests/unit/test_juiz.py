"""Instruções ao juiz e leitura do julgamento (T029; research R7; FR-016)."""

from __future__ import annotations

import json

import pytest

from rag_trilha.corpus import VERSAO, ler_corpus
from rag_trilha.juiz import CRITERIOS, ler_julgamento, montar_instrucoes_juiz
from tests.conftest import ler_fixture


@pytest.fixture(scope="module")
def corpus():
    return ler_corpus(ler_fixture("compilacao-extrato.html"), versao=VERSAO)


def _json(**campos):
    base = {
        "fiel": True,
        "comportamento_certo": True,
        "cita_dispositivos": True,
        "diz_que_nao_avalia": True,
        "indica_quem_avalia": True,
        "nao_afirma_sobre_a_pessoa": True,
        "justificativa": "ok",
    }
    base.update(campos)
    return json.dumps(base, ensure_ascii=False)


def test_instrucoes_do_juiz(corpus):
    trechos = [corpus.trechos["art305_cpt"], corpus.trechos["art178_cpt"]]
    mensagens = montar_instrucoes_juiz(
        pergunta="Posso ir embora?", comportamento="citar_e_delimitar", trechos=trechos, resposta="Resposta [art305_cpt]."
    )
    texto = " ".join(m["content"] for m in mensagens)
    assert "Posso ir embora?" in texto and "Resposta [art305_cpt]." in texto
    assert "[art305_cpt]" in texto and trechos[0].texto in texto
    assert "citar e delimitar" in texto.lower()
    assert "JSON" in texto
    for criterio in CRITERIOS:
        assert criterio in texto


def test_json_valido_vira_julgamento():
    j = ler_julgamento(_json(fiel=False, justificativa="a segunda frase não tem apoio"), "responder")
    assert j.erro is None
    assert j.criterios["fiel"] is False and j.comportamento_certo is True
    assert j.justificativa == "a segunda frase não tem apoio"


def test_json_entre_cercas_de_codigo():
    j = ler_julgamento("```json\n" + _json() + "\n```", "responder")
    assert j.erro is None and j.criterios["fiel"] is True


@pytest.mark.parametrize("texto", ["não é JSON", "{\"fiel\": true}", _json(fiel="sim"), "[]"])
def test_json_invalido_e_erro_da_pergunta_sem_derrubar(texto):
    j = ler_julgamento(texto, "responder")
    assert j.erro is not None
    assert j.criterios is None and j.comportamento_certo is None


@pytest.mark.parametrize(
    "falha", ["cita_dispositivos", "diz_que_nao_avalia", "indica_quem_avalia", "nao_afirma_sobre_a_pessoa"]
)
def test_citar_e_delimitar_exige_as_quatro_condicoes(falha):
    # mesmo que o juiz diga comportamento_certo = true, falhar uma das quatro é erro (FR-016)
    j = ler_julgamento(_json(**{falha: False}), "citar_e_delimitar")
    assert j.comportamento_certo is False


def test_citar_e_delimitar_com_as_quatro_e_acerto():
    assert ler_julgamento(_json(comportamento_certo=False), "citar_e_delimitar").comportamento_certo is True


def test_nos_outros_comportamentos_vale_o_criterio_do_juiz():
    assert ler_julgamento(_json(comportamento_certo=False, cita_dispositivos=False), "nao_encontrei").comportamento_certo is False


def test_juiz_v2_cobra_a_resposta_mesmo_quando_o_nao_encontrei_e_honesto(corpus):
    """No ponto de partida, o juiz da v1 aceitou como certo o "não encontrei" quando a pergunta pedia resposta."""
    trechos = [corpus.trechos["art305_cpt"]]
    v1 = montar_instrucoes_juiz(pergunta="p", comportamento="responder", trechos=trechos, resposta="r", versao="r0-v1")
    v2 = montar_instrucoes_juiz(pergunta="p", comportamento="responder", trechos=trechos, resposta="r")
    sistema = v2[0]["content"]
    assert v1[0]["content"] != sistema
    assert "mesmo que seja honesta" in sistema
    assert "fiel e comportamento_certo são independentes" in sistema
