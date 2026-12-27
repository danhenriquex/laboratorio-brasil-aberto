"""Os prompts r5-v1 e a leitura da resposta do modelo (fundação do R5)."""

from __future__ import annotations

import pytest

from rag_trilha.transformacao.prompts import (
    PROMPTS,
    ErroFormato,
    ler_resposta,
    limpar,
    mensagens,
)

PERGUNTA = "Posso usar o celular enquanto dirijo?"


@pytest.mark.parametrize("tecnica", ["reescrita", "multiplas", "hyde"])
def test_a_mensagem_leva_so_a_instrucao_e_a_pergunta(tecnica):
    [mensagem] = mensagens(tecnica, "r5-v1", PERGUNTA)
    assert mensagem["role"] == "user"
    assert mensagem["content"] == f"{PROMPTS['r5-v1'][tecnica]}\n\nPergunta: {PERGUNTA}"
    assert "Código de Trânsito Brasileiro (Lei nº 9.503/1997)" in mensagem["content"]


def test_os_prompts_do_research():
    r5 = PROMPTS["r5-v1"]
    assert r5["reescrita"].startswith("Reescreva a pergunta abaixo")
    assert "três formulações diferentes" in r5["multiplas"] and "Uma por linha, sem numeração." in r5["multiplas"]
    assert "Não invente número de artigo, de inciso nem valor de multa." in r5["hyde"]


def test_versao_desconhecida():
    with pytest.raises(ValueError, match="r5-v9"):
        mensagens("hyde", "r5-v9", PERGUNTA)


def test_limpar_tira_o_markdown():
    assert limpar("**Art. [X]** É *proibido* `dirigir`  com # título") == "Art. [X] É proibido dirigir com título"


def test_reescrita_em_uma_linha():
    assert ler_resposta("reescrita", "É permitido conduzir\nveículo?\n", 1) == ["É permitido conduzir veículo?"]


def test_hyde_limpo_em_um_texto():
    texto = "**Art. [X]** É proibido.\n\n**Parágrafo único.** A conduta é infração."
    assert ler_resposta("hyde", texto, 1) == ["Art. [X] É proibido. Parágrafo único. A conduta é infração."]


def test_multiplas_por_linha_sem_marcadores():
    texto = "1. Usar o celular ao volante\n\n- Dirigir manuseando celular\n* Condutor segura o aparelho\n"
    assert ler_resposta("multiplas", texto, 3) == ["Usar o celular ao volante", "Dirigir manuseando celular", "Condutor segura o aparelho"]


@pytest.mark.parametrize(("tecnica", "texto", "versoes"), [("multiplas", "uma\nduas", 3), ("reescrita", "  **  ", 1), ("hyde", "", 1)])
def test_formato_invalido(tecnica, texto, versoes):
    with pytest.raises(ErroFormato):
        ler_resposta(tecnica, texto, versoes)
