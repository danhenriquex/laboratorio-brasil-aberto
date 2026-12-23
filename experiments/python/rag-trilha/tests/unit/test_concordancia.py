"""Amostra para quem estuda e concordância com o juiz (T033; research R11; FR-018, SC-006)."""

from __future__ import annotations

import json

import pytest

from rag_trilha.concordancia import (
    ErroConcordancia,
    calcular_concordancia,
    gerar_amostra,
    kappa,
    ler_amostra,
    sortear,
)
from rag_trilha.corpus import VERSAO, ler_corpus
from tests.conftest import ler_fixture


@pytest.fixture(scope="module")
def corpus():
    return ler_corpus(ler_fixture("compilacao-extrato.html"), versao=VERSAO)


def _linha(i, comportamento, fiel=True, certo=True):
    return {
        "pergunta": f"p-{i:02d}",
        "texto": f"Pergunta número {i}?",
        "tipo": "caso_concreto" if comportamento == "citar_e_delimitar" else "literal",
        "comportamento": comportamento,
        "entregues": ["art305_cpt", "art305_dpg1"],
        "resposta": {"texto": f"Resposta {i} [art305_cpt]."},
        "julgamento": {
            "criterios": {
                "fiel": fiel, "comportamento_certo": certo, "cita_dispositivos": True,
                "diz_que_nao_avalia": True, "indica_quem_avalia": False, "nao_afirma_sobre_a_pessoa": True,
            },
            "comportamento_certo": certo,
            "erro": None,
        },
    }


LINHAS = (
    [_linha(i, "responder") for i in range(50)]
    + [_linha(i, "citar_e_delimitar") for i in range(50, 60)]
    + [_linha(i, "nao_encontrei") for i in range(60, 65)]
)


# --- kappa e acordo, conferidos à mão ----------------------------------------------------------------------------


def test_kappa_calculado_a_mao():
    humano = [True, True, True, False, False]
    juiz = [True, True, False, False, True]
    # acordo 3/5 = 0,6; acaso = 0,6·0,6 + 0,4·0,4 = 0,52; kappa = (0,6 − 0,52) / 0,48
    assert kappa(humano, juiz) == pytest.approx(0.08 / 0.48)


def test_kappa_perfeito_e_indefinido():
    assert kappa([True, False, True], [True, False, True]) == pytest.approx(1.0)
    assert kappa([True, True], [True, True]) is None  # só uma categoria: o acaso explica tudo


# --- a amostra ---------------------------------------------------------------------------------------------------


def test_amostra_de_20_cobre_os_tres_comportamentos_e_e_repetivel():
    amostra = sortear(LINHAS, n=20, semente=14)
    assert len(amostra) == 20 and len({l["pergunta"] for l in amostra}) == 20
    assert {l["comportamento"] for l in amostra} == {"responder", "citar_e_delimitar", "nao_encontrei"}
    assert [l["pergunta"] for l in sortear(LINHAS, n=20, semente=14)] == [l["pergunta"] for l in amostra]
    assert [l["pergunta"] for l in sortear(LINHAS, n=20, semente=15)] != [l["pergunta"] for l in amostra]
    ordem = [LINHAS.index(l) for l in amostra]
    assert ordem == sorted(ordem)  # na ordem do conjunto


def test_amostra_ignora_as_que_o_juiz_nao_julgou():
    com_erro = [dict(_linha(99, "responder"), julgamento={"criterios": None, "comportamento_certo": None, "erro": "x"})]
    assert sortear(com_erro + LINHAS[:3], n=20, semente=1) == LINHAS[:3]


def test_amostra_md_tem_o_que_quem_estuda_precisa(corpus):
    texto = gerar_amostra(sortear(LINHAS, n=20, semente=14), corpus=corpus, rodada="r-1", semente=14)
    assert "semente 14" in texto and "r-1" in texto
    assert texto.count("\n## ") == 20
    assert "Pergunta número" in texto and "Resposta" in texto
    assert corpus.trechos["art305_cpt"].texto in texto
    assert "- fiel: \n" in texto and "- comportamento_certo: \n" in texto
    # as quatro condições só nas de citar e delimitar
    blocos = texto.split("\n## ")[1:]
    for bloco in blocos:
        tem_condicoes = "- diz_que_nao_avalia: " in bloco
        assert tem_condicoes == ("citar e delimitar" in bloco)
    # o julgamento do juiz não aparece, para não influenciar
    assert "True" not in texto and "False" not in texto


# --- leitura do julgamento e concordância ------------------------------------------------------------------------


def _preencher(texto: str, valor: str = "sim", trocar_fiel_em: set[int] = frozenset()) -> str:
    blocos = texto.split("\n## ")
    saida = [blocos[0]]
    for indice, bloco in enumerate(blocos[1:]):
        bloco = bloco.replace("- comportamento_certo: \n", f"- comportamento_certo: {valor}\n")
        bloco = bloco.replace("- fiel: \n", f"- fiel: {'não' if indice in trocar_fiel_em else valor}\n")
        for criterio in ("cita_dispositivos", "diz_que_nao_avalia", "indica_quem_avalia", "nao_afirma_sobre_a_pessoa"):
            bloco = bloco.replace(f"- {criterio}: \n", f"- {criterio}: sim\n")
        saida.append(bloco)
    return "\n## ".join(saida)


def test_ler_amostra_preenchida(corpus):
    amostra = sortear(LINHAS, n=20, semente=14)
    texto = _preencher(gerar_amostra(amostra, corpus=corpus, rodada="r-1", semente=14), trocar_fiel_em={0})
    lidos = ler_amostra(texto)
    assert len(lidos) == 20
    assert lidos[amostra[0]["pergunta"]]["fiel"] is False
    assert lidos[amostra[1]["pergunta"]]["comportamento_certo"] is True


def test_amostra_sem_preencher_e_recusada(corpus):
    texto = gerar_amostra(sortear(LINHAS, n=20, semente=14), corpus=corpus, rodada="r-1", semente=14)
    with pytest.raises(ErroConcordancia, match="preencha"):
        ler_amostra(texto)


def test_concordancia_por_criterio_e_a_regra_dos_85(corpus):
    amostra = sortear(LINHAS, n=20, semente=14)
    # quem estuda discorda do juiz na fidelidade de 4 das 20 respostas
    texto = _preencher(gerar_amostra(amostra, corpus=corpus, rodada="r-1", semente=14), trocar_fiel_em={0, 1, 2, 3})
    resultado = calcular_concordancia(ler_amostra(texto), {l["pergunta"]: l for l in LINHAS}, semente=14)
    assert resultado["por_criterio"]["fiel"]["n"] == 20
    assert resultado["por_criterio"]["fiel"]["acordo"] == pytest.approx(16 / 20)
    assert resultado["por_criterio"]["comportamento_certo"]["acordo"] == 1.0
    assert resultado["por_criterio"]["comportamento_certo"]["kappa"] is None  # todos "sim" dos dois lados
    assert resultado["geral"]["acordo"] == pytest.approx(36 / 40)
    assert resultado["geral"]["juiz_vale"] is True  # 90% ≥ 85%
    citar = [l for l in amostra if l["comportamento"] == "citar_e_delimitar"]
    # o juiz disse indica_quem_avalia = false e quem estuda, sim
    assert resultado["por_criterio"]["indica_quem_avalia"]["acordo"] == 0.0
    assert resultado["por_criterio"]["indica_quem_avalia"]["n"] == len(citar)
    json.dumps(resultado)  # gravável


def test_abaixo_de_85_o_juiz_nao_vale(corpus):
    amostra = sortear(LINHAS, n=20, semente=14)
    texto = _preencher(gerar_amostra(amostra, corpus=corpus, rodada="r-1", semente=14), trocar_fiel_em=set(range(8)))
    resultado = calcular_concordancia(ler_amostra(texto), {l["pergunta"]: l for l in LINHAS}, semente=14)
    assert resultado["geral"]["acordo"] == pytest.approx(32 / 40)
    assert resultado["geral"]["juiz_vale"] is False
