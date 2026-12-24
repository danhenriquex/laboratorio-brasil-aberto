"""Métricas sobre os dispositivos cobertos pelos trechos (T003; research R3 do R2), com rankings feitos à mão."""

from __future__ import annotations

import math
import random

import pytest

from rag_trilha.metricas import (
    ORCAMENTOS,
    agregar_contexto,
    citacao,
    entregue,
    metricas_da_cobertura,
    metricas_da_pergunta,
    posicoes,
    recall_no_orcamento,
    sancoes_e_outros_da_cobertura,
    trechos_no_orcamento,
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


# --- US2: orçamento de contexto, texto entregue e citação (T011 do R2; research R4 e R5) ----------------------------

def test_os_orcamentos_sao_2000_4000_e_8000():
    assert ORCAMENTOS == (2000, 4000, 8000)


def test_trechos_entram_na_ordem_enquanto_cabem_e_o_primeiro_que_nao_cabe_encerra():
    assert trechos_no_orcamento([300, 500, 2000, 10], 1000) == 2  # o de 10 não entra: não se pula o de 2.000
    assert trechos_no_orcamento([300, 700], 1000) == 2  # cabe exatamente
    assert trechos_no_orcamento([], 1000) == 0


def test_trecho_maior_que_o_orcamento_na_primeira_posicao_entrega_nada():
    assert trechos_no_orcamento([6225, 100], 4000) == 0
    assert recall_no_orcamento([["e1"], ["e2"]], [6225, 100], {"e1", "e2"}, 4000) == (0.0, 0)


def test_recall_no_orcamento_conta_os_essenciais_do_que_entrou():
    cobertos = [["x"], ["e1", "y"], ["e2"]]
    assert recall_no_orcamento(cobertos, [500, 800, 900], {"e1", "e2"}, 2000) == (0.5, 2)
    assert recall_no_orcamento(cobertos, [500, 800, 900], {"e1", "e2"}, 4000) == (1.0, 3)


def test_o_orcamento_olha_alem_dos_30_primeiros():
    cobertos = [[f"d{i}"] for i in range(100)]
    recall, n = recall_no_orcamento(cobertos, [130] * 100, {"d50"}, 8000)
    assert n == 61 and recall == 1.0  # 61 × 130 = 7.930


def test_texto_entregue_nos_30_primeiros():
    assert entregue([100] * 40) == 3000
    assert entregue([700, 50]) == 750


def test_citacao_exata_quando_o_primeiro_trecho_e_so_o_essencial_inteiro():
    trechos = [
        [("a_cpt", True), ("a_inc1", True), ("a_dpg1", True)],  # artigo: cita o artigo, não o dispositivo
        [("e1", True)],  # o dispositivo sozinho: exata
        [("e2", False)],  # só um pedaço do dispositivo: não é exata
        [("a_dpg1", True)],  # o a_dpg1 já veio no artigo: vale o primeiro
    ]
    resultado = citacao(trechos, {"a_dpg1", "e1", "e2", "fora"})
    assert resultado == {"achados": 3, "exatos": 1, "dispositivos": [3, 1, 1], "em_parte": 1}


def test_citacao_so_nos_30_primeiros():
    trechos = [[("x", True)]] * 30 + [[("e1", True)]]
    assert citacao(trechos, {"e1"}) == {"achados": 0, "exatos": 0, "dispositivos": [], "em_parte": 0}


def test_por_dispositivo_a_citacao_e_sempre_exata():
    trechos = [[(f"d{i}", True)] for i in range(30)]
    resultado = citacao(trechos, {"d3", "d7"})
    assert resultado["exatos"] == resultado["achados"] == 2


def test_em_parte_so_quando_nenhum_trecho_dos_30_cobre_o_essencial_inteiro():
    trechos = [
        [("e1", False)],  # um pedaço do e1
        [("e1", False), ("e2", False)],  # outro pedaço do e1 e um do e2
        [("e2", True)],  # o e2 inteiro, mais adiante: não conta como pedaço
        [("e3", False)],
    ]
    resultado = citacao(trechos, {"e1", "e2", "e3"})
    assert resultado["achados"] == 3 and resultado["em_parte"] == 2  # e1 e e3


def test_o_pedaco_inteiro_depois_dos_30_nao_salva():
    trechos = [[("e1", False)]] + [[("x", True)]] * 29 + [[("e1", True)]]
    assert citacao(trechos, {"e1"})["em_parte"] == 1


def test_agregar_soma_os_achados_em_parte():
    linhas = [
        ("literal", _contexto(1, 1, 1, 100, 2, 0, [3, 3], em_parte=1)),
        ("parafrase", _contexto(1, 1, 1, 100, 3, 0, [2, 2, 2], em_parte=2)),
    ]
    agregado = agregar_contexto(linhas)
    assert agregado["total"]["achados_em_parte"] == {"achados": 5, "em_parte": 3}
    assert agregado["por_tipo"]["literal"]["achados_em_parte"] == {"achados": 2, "em_parte": 1}


def _contexto(r2000, r4000, r8000, chars, achados, exatos, dispositivos, em_parte=0):
    return {
        "orcamento": {
            "2000": {"recall": r2000, "trechos": 10},
            "4000": {"recall": r4000, "trechos": 20},
            "8000": {"recall": r8000, "trechos": 40},
        },
        "entregue_30_chars": chars,
        "citacao": {"achados": achados, "exatos": exatos, "dispositivos": dispositivos, "em_parte": em_parte},
    }


def test_agregar_o_contexto_por_tipo_e_no_total():
    linhas = [
        ("literal", _contexto(0.5, 1.0, 1.0, 3000, 2, 2, [1, 1])),
        ("literal", _contexto(0.0, 0.5, 1.0, 5000, 1, 0, [4])),
        ("parafrase", _contexto(1.0, 1.0, 1.0, 1000, 1, 1, [1])),
    ]
    agregado = agregar_contexto(linhas)
    total = agregado["total"]
    assert total["orcamento"] == {"2000": pytest.approx(0.5), "4000": pytest.approx(2.5 / 3), "8000": 1.0}
    assert total["trechos_no_orcamento"] == {"2000": 10, "4000": 20, "8000": 40}
    assert total["entregue_30_chars"] == pytest.approx(3000)
    assert total["citacao_exata"] == pytest.approx(3 / 4)  # somando os achados de todas as perguntas
    assert total["dispositivos_por_achado"] == pytest.approx(7 / 4)
    assert agregado["por_tipo"]["literal"]["orcamento"]["4000"] == pytest.approx(0.75)
    assert agregado["por_tipo"]["parafrase"]["citacao_exata"] == 1.0


def test_sem_achados_a_citacao_fica_nula():
    agregado = agregar_contexto([("literal", _contexto(0, 0, 0, 100, 0, 0, []))])
    assert agregado["total"]["citacao_exata"] is None and agregado["total"]["dispositivos_por_achado"] is None
