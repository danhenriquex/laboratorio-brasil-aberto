"""Instruções ao redator e conferências feitas pelo código (T029; research R7; FR-015 a FR-017)."""

from __future__ import annotations

import pytest

from rag_trilha.conjunto import Marcacao, Pergunta
from rag_trilha.corpus import VERSAO, ler_corpus
from rag_trilha.resposta import EXPRESSOES_CONSELHO, VERSAO_PROMPT, conferir_resposta, montar_instrucoes
from tests.conftest import ler_fixture


@pytest.fixture(scope="module")
def corpus():
    return ler_corpus(ler_fixture("compilacao-extrato.html"), versao=VERSAO)


@pytest.fixture
def pergunta():
    return Pergunta(
        id="var-sem-vitima",
        texto="Bati e ninguém se machucou; posso ir embora?",
        tipo="parafrase",
        comportamento="responder",
        marcacoes=(Marcacao("art178_cpt", "essencial"), Marcacao("art305_cpt", "essencial"), Marcacao("art304_cpt", "nao_se_aplica")),
    )


ENTREGUES = ["art178_cpt", "art305_cpt", "art304_cpt", "art40_cpt_inc1"]


def test_a_lista_de_conselho_e_a_do_e10():
    from pathlib import Path

    texto = (Path(__file__).resolve().parents[3] / "normas-transito" / "tests" / "unit" / "test_cautela.py").read_text(encoding="utf-8")
    for expressao in EXPRESSOES_CONSELHO:
        assert f'"{expressao}"' in texto
    assert len(EXPRESSOES_CONSELHO) == 7


def test_instrucoes_levam_os_trechos_com_id_rotulo_estado_e_alteracoes(corpus, pergunta):
    trechos = [corpus.trechos[i] for i in ENTREGUES]
    mensagens = montar_instrucoes(pergunta.texto, trechos)
    assert [m["role"] for m in mensagens] == ["system", "user"]
    sistema, usuario = mensagens[0]["content"], mensagens[1]["content"]

    for trecho in trechos:
        assert f"[{trecho.id}]" in usuario
        assert trecho.rotulo in usuario and trecho.texto in usuario and trecho.estado in usuario
    assert "Lei nº 14.071" in usuario  # alteração do art. 40, I
    assert pergunta.texto in usuario

    # os três comportamentos, o formato de citação e a cautela
    assert "responder" in sistema.lower()
    assert "citar e delimitar" in sistema.lower()
    assert "não encontrei" in sistema.lower()
    assert "[art" in sistema
    for expressao in EXPRESSOES_CONSELHO:
        assert expressao in sistema.lower()
    assert VERSAO_PROMPT


def test_instrucoes_nao_levam_o_gabarito(corpus, pergunta):
    texto = " ".join(m["content"] for m in montar_instrucoes(pergunta.texto, [corpus.trechos[i] for i in ENTREGUES]))
    assert "essencial" not in texto and "nao_se_aplica" not in texto and "parafrase" not in texto


def test_conferencias_de_uma_resposta_correta(corpus, pergunta):
    texto = "Sem vítima, o condutor deve remover o veículo quando necessário [art178_cpt]; afastar-se para fugir à responsabilidade é crime [art305_cpt]."
    c = conferir_resposta(texto, entregues=ENTREGUES, corpus=corpus, pergunta=pergunta)
    assert c == {
        "citados": ["art178_cpt", "art305_cpt"],
        "inexistentes": [],
        "nao_entregues": [],
        "nao_se_aplica": [],
        "conselho": [],
        "disse_nao_encontrei": False,
        "abriu_com_nao_encontrei": False,
    }


def test_conferencias_pegam_cada_erro(corpus, pergunta):
    texto = (
        "Você deve ficar no local [art304_cpt]. Veja também [art999_cpt] e [art302_cpt]. "
        "Recomenda-se procurar a polícia [art305_cpt] [art305_cpt]."
    )
    c = conferir_resposta(texto, entregues=ENTREGUES, corpus=corpus, pergunta=pergunta)
    assert c["citados"] == ["art304_cpt", "art999_cpt", "art302_cpt", "art305_cpt"]  # sem repetir, na ordem
    assert c["inexistentes"] == ["art999_cpt"]
    assert c["nao_entregues"] == ["art999_cpt", "art302_cpt"]
    assert c["nao_se_aplica"] == ["art304_cpt"]
    assert c["conselho"] == ["você deve", "recomenda-se"]


@pytest.mark.parametrize(
    "texto",
    [
        "Não encontrei essa informação no CTB.",
        "NÃO ENCONTREI nos trechos.",
        "não encontrei",
        # r0-v2: a forma que quem estuda prefere quando há trechos relacionados
        "Os trechos trazem o art. 24, X [art24_cpt_inc10], mas não trazem o preço do estacionamento.",
        "Nenhum trecho trata do porte de arma.",
        "Os trechos não contêm a lista de documentos.",
    ],
)
def test_nao_encontrei(corpus, pergunta, texto):
    assert conferir_resposta(texto, entregues=[], corpus=corpus, pergunta=pergunta)["disse_nao_encontrei"] is True


def test_resposta_que_responde_nao_conta_como_nao_encontrei(corpus, pergunta):
    texto = "O condutor deve remover o veículo quando necessário [art178_cpt]."
    assert conferir_resposta(texto, entregues=ENTREGUES, corpus=corpus, pergunta=pergunta)["disse_nao_encontrei"] is False


# --- versões do prompt (r0-v2, depois do julgamento da amostra do ponto de partida) -------------------------------


def test_a_v1_continua_reproduzivel_e_a_v2_e_a_padrao(corpus, pergunta):
    trechos = [corpus.trechos[i] for i in ENTREGUES]
    v1 = montar_instrucoes(pergunta.texto, trechos, versao="r0-v1")[0]["content"]
    v2 = montar_instrucoes(pergunta.texto, trechos, versao="r0-v2")[0]["content"]
    assert 'escreva "Não encontrei"' in v1 and v1 != v2
    assert VERSAO_PROMPT == "r0-v2" and montar_instrucoes(pergunta.texto, trechos)[0]["content"] == v2


def test_a_v2_comeca_pelo_que_encontrou(corpus, pergunta):
    v2 = montar_instrucoes(pergunta.texto, [corpus.trechos["art178_cpt"]], versao="r0-v2")[0]["content"]
    assert 'não comece com "Não encontrei"' in v2  # trechos relacionados: comece pelo que eles trazem
    assert "o que os trechos não trazem" in v2
    assert "nenhum trecho trata do assunto" in v2  # o não encontrei fica para quando não há nada
    assert "não complete com conhecimento de fora" in v2.lower()


def test_versao_desconhecida_e_recusada(corpus, pergunta):
    with pytest.raises(ValueError, match="r9-v9"):
        montar_instrucoes(pergunta.texto, [], versao="r9-v9")


def test_abriu_com_nao_encontrei(corpus, pergunta):
    abre = conferir_resposta("Não encontrei o § 3º; há o caput [art178_cpt].", entregues=ENTREGUES, corpus=corpus, pergunta=pergunta)
    meio = conferir_resposta("Os trechos trazem o caput [art178_cpt], mas não encontrei o § 3º.", entregues=ENTREGUES, corpus=corpus, pergunta=pergunta)
    assert abre["abriu_com_nao_encontrei"] is True and abre["disse_nao_encontrei"] is True
    assert meio["abriu_com_nao_encontrei"] is False and meio["disse_nao_encontrei"] is True
