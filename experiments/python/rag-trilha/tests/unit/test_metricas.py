"""Métricas da busca, com valores calculados à mão (T017; research R8)."""

from __future__ import annotations

import math

import pytest

from rag_trilha.metricas import agregar, metricas_da_pergunta, mrr, ndcg, recall

ESSENCIAIS = {"e1", "e2", "e3"}


# --- recall@k ----------------------------------------------------------------------------------------------------


def test_recall_em_cada_k():
    devolvidos = ["x1", "e1", "x2", "x3", "x4", "e2"] + [f"y{i}" for i in range(20)] + ["e3"]
    assert recall(devolvidos, ESSENCIAIS, 5) == pytest.approx(1 / 3)
    assert recall(devolvidos, ESSENCIAIS, 10) == pytest.approx(2 / 3)
    assert recall(devolvidos, ESSENCIAIS, 30) == pytest.approx(1.0)


def test_recall_sem_nenhum():
    assert recall(["x1", "x2"], ESSENCIAIS, 30) == 0.0


# --- MRR ---------------------------------------------------------------------------------------------------------


def test_mrr_pela_posicao_do_primeiro_essencial():
    assert mrr(["e2", "x"], ESSENCIAIS) == 1.0
    assert mrr(["x", "x2", "e3"], ESSENCIAIS) == pytest.approx(1 / 3)


def test_mrr_zero_quando_nenhum_essencial_nos_30():
    devolvidos = [f"x{i}" for i in range(30)] + ["e1"]
    assert mrr(devolvidos, ESSENCIAIS) == 0.0


# --- nDCG --------------------------------------------------------------------------------------------------------

# O exemplo da trilha: "bati, ninguém se machucou, posso ir embora?", com 176, 178 e 305 essenciais,
# 304 relacionado e 165 não se aplica.
GANHOS_EXEMPLO = {"176": 2, "178": 2, "305": 2, "304": 1, "165": 0}


def test_ndcg_do_exemplo_com_o_304_no_topo():
    valor = ndcg(["304", "176", "165", "178", "305"], GANHOS_EXEMPLO, 5)
    assert round(valor, 2) == 0.83
    dcg = 1 + 2 / math.log2(3) + 0 + 2 / math.log2(5) + 2 / math.log2(6)
    ideal = 2 + 2 / math.log2(3) + 2 / math.log2(4) + 1 / math.log2(5) + 0
    assert valor == pytest.approx(dcg / ideal)


def test_ndcg_do_exemplo_com_o_165_no_topo():
    assert round(ndcg(["165", "304", "176", "178", "305"], GANHOS_EXEMPLO, 5), 2) == 0.70


def test_ndcg_ordem_ideal_vale_1_e_fora_da_lista_vale_0():
    assert ndcg(["176", "178", "305", "304", "165"], GANHOS_EXEMPLO, 5) == pytest.approx(1.0)
    assert ndcg(["x", "y"], GANHOS_EXEMPLO, 5) == 0.0


def test_ndcg_o_ideal_usa_os_niveis_marcados_cortados_em_k():
    # com k = 2, o ideal são os dois primeiros essenciais: 2 + 2/log2(3)
    valor = ndcg(["176", "x"], GANHOS_EXEMPLO, 2)
    assert valor == pytest.approx(2 / (2 + 2 / math.log2(3)))


# --- por pergunta e agregadas ------------------------------------------------------------------------------------


def test_pergunta_sem_essenciais_fica_fora_com_o_motivo():
    resultado = metricas_da_pergunta(["x"], essenciais=set(), ganhos={"a": 1})
    assert resultado.metricas is None
    assert "sem essenciais" in resultado.motivo_exclusao


def test_metricas_da_pergunta():
    resultado = metricas_da_pergunta(["304", "176", "165", "178", "305"], essenciais={"176", "178", "305"}, ganhos=GANHOS_EXEMPLO)
    m = resultado.metricas
    assert m["recall_5"] == m["recall_10"] == m["recall_30"] == 1.0
    assert m["mrr"] == 0.5
    assert m["ndcg_10"] == pytest.approx(ndcg(["304", "176", "165", "178", "305"], GANHOS_EXEMPLO, 10))


def test_media_por_tipo_e_no_total():
    linhas = [
        ("a", "literal", {"recall_5": 1.0, "recall_10": 1.0, "recall_30": 1.0, "mrr": 1.0, "ndcg_10": 1.0}, None),
        ("b", "literal", {"recall_5": 0.0, "recall_10": 0.5, "recall_30": 1.0, "mrr": 0.5, "ndcg_10": 0.5}, None),
        ("c", "parafrase", {"recall_5": 0.5, "recall_10": 0.5, "recall_30": 0.5, "mrr": 0.25, "ndcg_10": 0.2}, None),
        ("d", "fora_do_escopo", None, "sem essenciais: fica fora das métricas de busca"),
    ]
    agregado = agregar(linhas)
    assert agregado["por_tipo"]["literal"] == {
        "perguntas": 2, "recall_5": 0.5, "recall_10": 0.75, "recall_30": 1.0, "mrr": 0.75, "ndcg_10": 0.75,
    }
    assert agregado["por_tipo"]["parafrase"]["perguntas"] == 1
    assert "fora_do_escopo" not in agregado["por_tipo"]
    assert agregado["total"]["perguntas"] == 3
    assert agregado["total"]["recall_30"] == pytest.approx(2.5 / 3)
    assert agregado["excluidas_da_busca"] == [{"pergunta": "d", "motivo": "sem essenciais: fica fora das métricas de busca"}]
