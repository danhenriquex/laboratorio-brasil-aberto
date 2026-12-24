"""Teste do sinal e bootstrap pareado para comparar dois modelos pergunta a pergunta (T006; research R7)."""

from __future__ import annotations

import numpy as np
import pytest

from rag_trilha import estatistica
from rag_trilha.estatistica import bootstrap_pareado

_sinal = estatistica.teste_do_sinal  # com outro nome: "teste_do_sinal" começa com "test" e o pytest o coletaria


# --- teste do sinal ----------------------------------------------------------------------------------------------
# À mão: com n = ganhos + perdas e p = 0,5, o p bilateral é 2 · P(X ≤ min(ganhos, perdas)), limitado a 1.
# 8 e 2: 2 · (1 + 10 + 45) / 1024 = 0,1094.  9 e 1: 2 · (1 + 10) / 1024 = 0,0215.


def test_oito_ganhos_e_duas_perdas_nao_passa_do_acaso():
    r = _sinal(ganhou=8, perdeu=2, empatou=49)
    assert r["p"] == pytest.approx(112 / 1024)
    assert round(r["p"], 3) == 0.109
    assert r["passa_do_acaso"] is False
    assert (r["ganhou"], r["perdeu"], r["empatou"]) == (8, 2, 49)


def test_nove_ganhos_e_uma_perda_passa_do_acaso():
    r = _sinal(ganhou=9, perdeu=1)
    assert r["p"] == pytest.approx(22 / 1024)
    assert round(r["p"], 3) == 0.021
    assert r["passa_do_acaso"] is True


def test_e_bilateral_perder_conta_igual_a_ganhar():
    assert _sinal(ganhou=1, perdeu=9)["p"] == _sinal(ganhou=9, perdeu=1)["p"]


def test_empates_nao_contam():
    assert _sinal(ganhou=8, perdeu=2, empatou=0)["p"] == _sinal(ganhou=8, perdeu=2, empatou=500)["p"]


def test_sem_ganhos_nem_perdas_p_1():
    r = _sinal(ganhou=0, perdeu=0, empatou=59)
    assert r["p"] == 1.0 and r["passa_do_acaso"] is False


def test_equilibrio_nao_passa_de_1():
    assert _sinal(ganhou=3, perdeu=3)["p"] == 1.0


# --- bootstrap pareado -------------------------------------------------------------------------------------------


def test_bootstrap_e_deterministico_pela_semente():
    diferencas = np.random.default_rng(0).normal(0.1, 0.3, size=59)
    a = bootstrap_pareado(diferencas)
    b = bootstrap_pareado(diferencas)
    assert a == b
    assert a["reamostragens"] == 10_000 and a["semente"] == 14
    assert bootstrap_pareado(diferencas, semente=15)["ic95"] != a["ic95"]


def test_o_intervalo_contem_a_diferenca_media():
    diferencas = np.random.default_rng(1).normal(0.2, 0.3, size=59)
    r = bootstrap_pareado(diferencas)
    assert r["diferenca_media"] == pytest.approx(float(np.mean(diferencas)))
    inferior, superior = r["ic95"]
    assert inferior < r["diferenca_media"] < superior
    assert inferior > 0  # com média 0,2 e 59 perguntas, o intervalo não chega a zero


def test_diferenca_zero_da_intervalo_em_torno_de_zero():
    r = bootstrap_pareado([-1.0, 1.0] * 30)
    inferior, superior = r["ic95"]
    assert r["diferenca_media"] == 0.0 and inferior < 0 < superior
    assert bootstrap_pareado([0.0] * 59)["ic95"] == [0.0, 0.0]


def test_bootstrap_sem_perguntas():
    r = bootstrap_pareado([])
    assert r["diferenca_media"] is None and r["ic95"] is None
