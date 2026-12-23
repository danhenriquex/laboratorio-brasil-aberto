"""Orçamento: gasto acumulado em orcamento.json, teto total e teto da rodada (T027; research R6)."""

from __future__ import annotations

import json

import pytest

from rag_trilha.orcamento import Custo, ErroOrcamento, Orcamento, TetoAtingido, TetoDaRodada


def test_orcamento_novo_comeca_zerado(tmp_path):
    orcamento = Orcamento.carregar(tmp_path / "orcamento.json")
    assert orcamento.teto_total_usd == 2.00
    assert orcamento.gasto_usd == 0
    assert orcamento.lancamentos == []


def test_lancamentos_acumulam_e_sao_gravados(tmp_path):
    caminho = tmp_path / "orcamento.json"
    orcamento = Orcamento.carregar(caminho)
    orcamento.lancar("rodada-1", Custo(usd=0.12, tokens_entrada=1000, tokens_saida=200, fonte="provedor"))
    orcamento.lancar("rodada-2", Custo(usd=0.05, tokens_entrada=400, tokens_saida=90, fonte="estimado"))

    relido = Orcamento.carregar(caminho)
    assert relido.gasto_usd == pytest.approx(0.17)
    gravado = json.loads(caminho.read_text(encoding="utf-8"))
    assert gravado["teto_total_usd"] == 2.0
    assert gravado["lancamentos"][0] == {
        "rodada": "rodada-1", "custo_usd": 0.12, "tokens_entrada": 1000, "tokens_saida": 200, "fonte": "provedor",
    }
    assert gravado["lancamentos"][1]["fonte"] == "estimado"


def test_rodada_recusada_quando_passaria_do_teto_total(tmp_path):
    orcamento = Orcamento.carregar(tmp_path / "orcamento.json")
    orcamento.lancar("r1", Custo(usd=1.80, tokens_entrada=1, tokens_saida=1, fonte="provedor"))
    with pytest.raises(ErroOrcamento) as erro:
        orcamento.verificar(estimativa_usd=0.30)
    assert erro.value.saida == 3
    assert str(erro.value) == "gasto US$ 1,80 + estimativa US$ 0,30 passa do teto US$ 2,00"
    orcamento.verificar(estimativa_usd=0.20)  # no limite exato passa


def test_fonte_do_custo_e_validada():
    with pytest.raises(ValueError):
        Custo(usd=0.1, tokens_entrada=1, tokens_saida=1, fonte="chute")
    with pytest.raises(ValueError):
        Custo(usd=-0.1, tokens_entrada=1, tokens_saida=1, fonte="provedor")


def test_teto_da_rodada_para_antes_de_passar():
    teto = TetoDaRodada(0.50)
    for _ in range(4):
        teto.antes(estimativa_usd=0.10)
        teto.registrar(Custo(usd=0.11, tokens_entrada=100, tokens_saida=10, fonte="provedor"))
    assert teto.gasto.usd == pytest.approx(0.44)
    with pytest.raises(TetoAtingido) as erro:
        teto.antes(estimativa_usd=0.10)  # 0,44 + 0,10 passaria de 0,50
    assert "teto da rodada US$ 0,50" in str(erro.value)
    assert teto.gasto.tokens_entrada == 400 and teto.gasto.tokens_saida == 40


def test_gasto_da_rodada_marca_estimado_se_alguma_chamada_foi_estimada():
    teto = TetoDaRodada(0.50)
    teto.registrar(Custo(usd=0.01, tokens_entrada=1, tokens_saida=1, fonte="provedor"))
    assert teto.gasto.fonte == "provedor"
    teto.registrar(Custo(usd=0.01, tokens_entrada=1, tokens_saida=1, fonte="estimado"))
    assert teto.gasto.fonte == "estimado"


def test_rodada_sem_chamadas_tem_custo_nenhum():
    assert TetoDaRodada(0.50).gasto == Custo(usd=0.0, tokens_entrada=0, tokens_saida=0, fonte="nenhum")


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(2.0, "US$ 2,00"), (0.19, "US$ 0,19"), (0.0684, "US$ 0,07"), (0.00042, "US$ 0,00042"), (0.00001, "US$ 0,00001"), (0.0, "US$ 0,00")],
)
def test_valores_pequenos_nao_somem_no_arredondamento(valor, esperado):
    """Na prova da trava, o teto de US$ 0,00001 aparecia como "US$ 0,00"."""
    from rag_trilha.orcamento import reais

    assert reais(valor) == esperado
