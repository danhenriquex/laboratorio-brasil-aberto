"""Métricas sobre os dispositivos cobertos pelos trechos (T003; research R3 do R2), com rankings feitos à mão."""

from __future__ import annotations

import math
import random

import pytest

from rag_trilha.metricas import (
    metricas_da_cobertura,
    metricas_da_pergunta,
    posicoes,
    sancoes_e_outros_da_cobertura,
)

# cada trecho devolvido é a lista dos dispositivos que ele cobre, na ordem
ARTIGO_A = ["a_cpt", "a_inc1", "a_dpg1"]
ARTIGO_B = ["b_cpt", "b_par1"]


def test_cada_dispositivo_fica_na_posicao_do_primeiro_trecho_que_o_cobre():
    assert posicoes([["x"], ARTIGO_A, ["a_inc1", "y"]]) == {"x": 1, "a_cpt": 2, "a_inc1": 2, "a_dpg1": 2, "y": 3}


def test_sobreposicao_conta_uma_vez_so():
    # a janela 2 repete o fim da janela 1: o dispositivo d2 conta na posição 1, uma vez
    resultado = metricas_da_cobertura([["d1", "d2"], ["d2", "d3"]], essenciais={"d2", "d3"}, ganhos={"d2": 3, "d3": 3})
    assert resultado.metricas["recall_5"] == 1.0
    assert resultado.metricas["mrr"] == 1.0


def test_recall_conta_os_essenciais_cobertos_pelos_k_primeiros_trechos():
    devolvidos = [["x"]] * 4 + [ARTIGO_A] + [["y"]] * 20 + [ARTIGO_B]
    resultado = metricas_da_cobertura(devolvidos, essenciais={"a_dpg1", "b_par1", "c_cpt"}, ganhos={})
    m = resultado.metricas
    assert m["recall_5"] == pytest.approx(1 / 3)
    assert m["recall_10"] == pytest.approx(1 / 3)
    assert m["recall_30"] == pytest.approx(2 / 3)


def test_mrr_pela_posicao_em_trechos():
    resultado = metricas_da_cobertura([["x"], ["y"], ARTIGO_A], essenciais={"a_inc1"}, ganhos={"a_inc1": 3})
    assert resultado.metricas["mrr"] == pytest.approx(1 / 3)


def test_ndcg_usa_o_maior_nivel_coberto_pela_primeira_vez_e_nao_passa_de_1():
    ganhos = {"a_cpt": 3, "a_inc1": 3, "a_dpg1": 2}
    resultado = metricas_da_cobertura([ARTIGO_A], essenciais={"a_cpt"}, ganhos=ganhos)
    ideal = 3 / math.log2(2) + 3 / math.log2(3) + 2 / math.log2(4)
    assert resultado.metricas["ndcg_10"] == pytest.approx(3 / ideal)
    assert resultado.metricas["ndcg_10"] <= 1.0


def test_ndcg_nao_conta_de_novo_quem_ja_apareceu():
    ganhos = {"d1": 3, "d2": 1}
    # o trecho 2 só repete d1: ganho zero; o trecho 3 traz d2
    resultado = metricas_da_cobertura([["d1"], ["d1"], ["d2"]], essenciais={"d1"}, ganhos=ganhos)
    ideal = 3 / math.log2(2) + 1 / math.log2(3)
    assert resultado.metricas["ndcg_10"] == pytest.approx((3 / math.log2(2) + 1 / math.log2(4)) / ideal)


def test_sem_essenciais_fica_fora():
    resultado = metricas_da_cobertura([["x"]], essenciais=set(), ganhos={})
    assert resultado.metricas is None and resultado.motivo_exclusao


@pytest.mark.parametrize("semente", range(5))
def test_na_divisao_por_dispositivo_da_exatamente_o_do_r0(semente):
    sorteio = random.Random(semente)
    ids = [f"d{i}" for i in range(60)]
    sorteio.shuffle(ids)
    essenciais = set(sorteio.sample(ids, 4))
    ganhos = {i: 3 for i in essenciais} | {i: sorteio.choice([1, 2]) for i in sorteio.sample(ids, 5) if i not in essenciais}
    r0 = metricas_da_pergunta(ids, essenciais=essenciais, ganhos=ganhos).metricas
    r2 = metricas_da_cobertura([[i] for i in ids], essenciais=essenciais, ganhos=ganhos).metricas
    assert r2 == pytest.approx(r0)


def test_sancoes_e_demais_sobre_a_cobertura():
    perguntas = [
        ([ARTIGO_A], {"a_dpg1", "a_cpt"}),  # a sanção vem junto do artigo
        ([["x"]] * 30 + [["b_dpg1"]], {"b_dpg1"}),  # a sanção só no 31º trecho
    ]
    assert sancoes_e_outros_da_cobertura(perguntas) == {
        "sancoes": {"essenciais": 2, "nos_30": 1, "recall_30": 0.5},
        "outros": {"essenciais": 1, "nos_30": 1, "recall_30": 1.0},
    }
