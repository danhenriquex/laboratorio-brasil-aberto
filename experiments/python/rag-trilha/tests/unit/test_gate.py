"""O gate de abstenção do R7 (gate.py): a configuração e a conferência das notas (T002), e a separação (T004)."""

from __future__ import annotations

import numpy as np
import pytest
import yaml

from rag_trilha.gate import (
    ConfigGate,
    ErroGate,
    auc,
    auc_ic95,
    conferir_notas,
    distribuicao,
    indices_estratificados,
    maior_nota,
)
from tests.conftest import PROJETO

CORPUS = "corpus-x"


def _configuracao(**gate) -> dict:
    bloco = {"notas": "r4-voyage-artigo", "nota": "maior", "limiar": "youden-loo", "reamostragens": 100, "semente": 14}
    return {"nome": "r7-teste", "gate": bloco | gate}


def _notas(ids=("a", "b"), *, estado="completa", corpus=CORPUS, conjunto=1) -> dict:
    return {
        "estado": estado,
        "versao_corpus": corpus,
        "versao_conjunto": conjunto,
        "perguntas": [{"pergunta": i, "pares": [{"id": "x", "artigo": "art1", "nota": 0.5, "cortado": False}]} for i in ids],
    }


# --- configuração -----------------------------------------------------------------------------------------------


def test_le_a_configuracao_versionada():
    dados = yaml.safe_load((PROJETO / "configuracoes" / "r7-gate-voyage.yaml").read_text(encoding="utf-8"))
    config = ConfigGate.da_configuracao(dados)
    assert config == ConfigGate(notas="r4-voyage-artigo", nota="maior", limiar="youden-loo", reamostragens=10_000, semente=14)


def test_configuracao_sem_bloco_gate():
    with pytest.raises(ErroGate, match="a configuração r4-voyage-artigo não tem o bloco gate"):
        ConfigGate.da_configuracao({"nome": "r4-voyage-artigo", "busca": "densa_exata"})


@pytest.mark.parametrize("campo", [{"nota": "margem"}, {"limiar": "fixo"}])
def test_so_uma_regra(campo):
    with pytest.raises(ErroGate, match="o R7 mede só nota: maior e limiar: youden-loo"):
        ConfigGate.da_configuracao(_configuracao(**campo))


def test_campo_desconhecido():
    with pytest.raises(ErroGate, match="campo desconhecido no bloco gate: peso"):
        ConfigGate.da_configuracao(_configuracao(peso=2))


@pytest.mark.parametrize("campo", ["notas", "reamostragens", "semente"])
def test_campo_faltando(campo):
    dados = _configuracao()
    del dados["gate"][campo]
    with pytest.raises(ErroGate, match=f"falta {campo} no bloco gate"):
        ConfigGate.da_configuracao(dados)


def test_reamostragens_positivas():
    with pytest.raises(ErroGate, match="reamostragens precisa ser um inteiro positivo"):
        ConfigGate.da_configuracao(_configuracao(reamostragens=0))


# --- conferência das notas --------------------------------------------------------------------------------------


def test_notas_que_servem():
    conferir_notas(_notas(), nome="n", versao_corpus=CORPUS, versao_conjunto=1, ids=["a", "b"])


def test_notas_incompletas():
    with pytest.raises(ErroGate, match="as notas n não estão completas; o gate não mede com perguntas faltando"):
        conferir_notas(_notas(estado="incompleta"), nome="n", versao_corpus=CORPUS, versao_conjunto=1, ids=["a"])


@pytest.mark.parametrize(("corpus", "conjunto"), [("outro", 1), (CORPUS, 2)])
def test_notas_de_outra_versao(corpus, conjunto):
    with pytest.raises(ErroGate, match="as notas n são de outra versão do corpus ou do conjunto"):
        conferir_notas(_notas(corpus=corpus, conjunto=conjunto), nome="n", versao_corpus=CORPUS, versao_conjunto=1, ids=["a"])


def test_versao_do_conjunto_como_texto():
    conferir_notas(_notas(conjunto="1"), nome="n", versao_corpus=CORPUS, versao_conjunto=1, ids=["a"])


def test_faltam_perguntas():
    with pytest.raises(ErroGate, match="faltam notas para: c, d"):
        conferir_notas(_notas(), nome="n", versao_corpus=CORPUS, versao_conjunto=1, ids=["a", "b", "c", "d"])


def test_pergunta_sem_pares():
    notas = _notas()
    notas["perguntas"][1]["pares"] = []
    with pytest.raises(ErroGate, match="faltam notas para: b"):
        conferir_notas(notas, nome="n", versao_corpus=CORPUS, versao_conjunto=1, ids=["a", "b"])


# --- a maior nota (US1) -----------------------------------------------------------------------------------------


def test_maior_nota_com_o_artigo_e_o_corte():
    pergunta = {"pergunta": "a", "pares": [
        {"id": "1", "artigo": "art1", "nota": 0.20, "cortado": False},
        {"id": "2", "artigo": "art2", "nota": 0.71, "cortado": True},
        {"id": "3", "artigo": "art3", "nota": 0.40, "cortado": False},
    ]}
    assert maior_nota(pergunta) == {"nota": 0.71, "artigo": "art2", "cortado": True}


def test_maior_nota_empatada_fica_com_o_primeiro_par():
    pergunta = {"pergunta": "a", "pares": [
        {"id": "1", "artigo": "art9", "nota": 0.5, "cortado": False},
        {"id": "2", "artigo": "art1", "nota": 0.5, "cortado": False},
    ]}
    assert maior_nota(pergunta)["artigo"] == "art9"


# --- a AUC (US1) ------------------------------------------------------------------------------------------------


def test_auc_com_separacao_perfeita():
    assert auc([0.1, 0.2], [0.5, 0.6, 0.9]) == 1.0


def test_auc_ao_contrario():
    assert auc([0.8, 0.9], [0.1, 0.2]) == 0.0


def test_auc_com_notas_iguais():
    assert auc([0.5, 0.5], [0.5, 0.5, 0.5]) == 0.5


def test_auc_conta_empate_como_meio():
    # pares (fora, resposta): (0,2 × 0,2) empate = 0,5; (0,2 × 0,6) = 1; (0,7 × 0,2) = 0; (0,7 × 0,6) = 0
    assert auc([0.2, 0.7], [0.2, 0.6]) == pytest.approx(1.5 / 4)


def test_auc_sem_um_dos_grupos():
    with pytest.raises(ErroGate, match="a AUC precisa dos dois grupos"):
        auc([], [0.1])


def test_reamostragem_estratificada_mantem_cada_grupo():
    fora, resposta = indices_estratificados(3, 7, reamostragens=50, semente=14)
    assert fora.shape == (50, 3) and resposta.shape == (50, 7)
    assert fora.min() >= 0 and fora.max() < 3
    assert resposta.min() >= 0 and resposta.max() < 7


def test_reamostragem_com_a_mesma_semente_repete():
    a = indices_estratificados(3, 7, reamostragens=20, semente=14)
    b = indices_estratificados(3, 7, reamostragens=20, semente=14)
    assert all(np.array_equal(x, y) for x, y in zip(a, b, strict=True))


def test_intervalo_da_auc():
    fora, resposta = [0.1, 0.3, 0.55], [0.2, 0.5, 0.6, 0.7, 0.9]
    baixo, alto = auc_ic95(fora, resposta, reamostragens=2_000, semente=14)
    assert 0.0 <= baixo <= auc(fora, resposta) <= alto <= 1.0
    assert auc_ic95(fora, resposta, reamostragens=2_000, semente=14) == [baixo, alto]


def test_intervalo_da_auc_com_separacao_perfeita_e_um_ponto():
    assert auc_ic95([0.1, 0.2], [0.5, 0.6], reamostragens=200, semente=14) == [1.0, 1.0]


# --- a distribuição (US1) ---------------------------------------------------------------------------------------


def test_distribuicao_por_grupo():
    linhas = [
        {"tipo": "literal", "nota": 0.9}, {"tipo": "literal", "nota": 0.7}, {"tipo": "literal", "nota": 0.8},
        {"tipo": "fora_do_escopo", "nota": 0.2}, {"tipo": "fora_do_escopo", "nota": 0.4},
    ]
    assert distribuicao(linhas, "tipo") == {
        "fora_do_escopo": {"n": 2, "minimo": 0.2, "mediana": pytest.approx(0.3), "maximo": 0.4},
        "literal": {"n": 3, "minimo": 0.7, "mediana": 0.8, "maximo": 0.9},
    }
