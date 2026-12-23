"""Formato de pergunta e de trecho por modelo (T002; research R3; data-model "Configuração")."""

from __future__ import annotations

import pytest

from rag_trilha.embeddings import Formato


def test_sem_formato_vale_o_texto_puro():
    formato = Formato.da_configuracao(None)
    assert formato.na_pergunta("Posso ir embora?") == "Posso ir embora?"
    assert formato.no_trecho("Art. 305. Afastar-se") == "Art. 305. Afastar-se"
    assert Formato.da_configuracao({}) == formato


def test_prefixos_do_e5():
    formato = Formato.da_configuracao({"pergunta": "query: {texto}", "trecho": "passage: {texto}"})
    assert formato.na_pergunta("Posso ir embora?") == "query: Posso ir embora?"
    assert formato.no_trecho("Art. 305.") == "passage: Art. 305."


def test_so_texto_e_trocado_e_nada_mais_e_interpretado():
    formato = Formato.da_configuracao({"pergunta": "query: {texto}", "trecho": "{texto}"})
    assert formato.na_pergunta("chaves {x} e {texto} na pergunta") == "query: chaves {x} e {texto} na pergunta"
    assert formato.no_trecho("100% {0}") == "100% {0}"


def test_formato_com_quebra_de_linha():
    formato = Formato.da_configuracao({"pergunta": "Instruct: tarefa\nQuery:{texto}", "trecho": "{texto}"})
    assert formato.na_pergunta("p") == "Instruct: tarefa\nQuery:p"


@pytest.mark.parametrize(("bloco", "parte"), [({"pergunta": "query: "}, "pergunta"), ({"trecho": "passage:"}, "trecho")])
def test_formato_sem_texto_e_recusado(bloco, parte):
    with pytest.raises(ValueError, match=rf"o formato de {parte} precisa ter {{texto}}"):
        Formato.da_configuracao(bloco)


def test_formato_vira_dicionario_para_o_indice():
    bloco = {"pergunta": "query: {texto}", "trecho": "{texto}"}
    assert Formato.da_configuracao(bloco).como_dict() == bloco
