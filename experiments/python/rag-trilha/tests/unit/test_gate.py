"""O gate de abstenção do R7 (gate.py): a configuração e a conferência das notas (T002), a separação (T004)
e o limiar e as recusas (T006)."""

from __future__ import annotations

import json

import numpy as np
import pytest
import yaml

from rag_trilha.gate import (
    ConfigGate,
    ErroGate,
    auc,
    auc_ic95,
    candidatos_a_limiar,
    conferir_notas,
    distribuicao,
    indices_estratificados,
    limiares_loo,
    maior_nota,
    medir,
    recusas_ic95,
    wilson,
    youden,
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


# --- o limiar (US2) ---------------------------------------------------------------------------------------------


def test_candidatos_sao_pontos_medios_e_as_duas_pontas():
    assert candidatos_a_limiar([0.2, 0.6, 0.4, 0.6]) == pytest.approx([-0.8, 0.3, 0.5, 1.6])


def test_youden_com_separacao_perfeita():
    # fora do escopo (recusar) com 0,1 e 0,2; as que pedem resposta com 0,5 e 0,9
    assert youden([0.1, 0.5, 0.2, 0.9], [True, False, True, False]) == pytest.approx(0.35)


def test_youden_no_empate_fica_com_o_mais_baixo():
    # fora do escopo com 0,1 e 0,7; as que pedem resposta com 0,4, 0,5, 0,9 e 0,95
    # limiar 0,25: recusa 1 de 2 fora e 0 de 4 → J = 0,5; limiar 0,8: recusa 2 de 2 e 2 de 4 → J = 0,5
    notas = [0.1, 0.4, 0.7, 0.5, 0.9, 0.95]
    recusar = [True, False, True, False, False, False]
    assert youden(notas, recusar) == pytest.approx(0.25)


def test_youden_sem_separacao_nao_recusa_nada():
    assert youden([0.5, 0.5, 0.5], [True, False, False]) == pytest.approx(-0.5)


def test_loo_nao_usa_a_pergunta_medida():
    notas = [0.1, 0.15, 0.3, 0.5, 0.6, 0.7, 0.8]
    recusar = [True, True, True, False, False, False, False]
    antes = limiares_loo(notas, recusar)
    # mudar a nota e o comportamento da pergunta 2 não muda o limiar dela, só o das outras
    notas2, recusar2 = list(notas), list(recusar)
    notas2[2], recusar2[2] = 0.95, False
    depois = limiares_loo(notas2, recusar2)
    assert depois[2] == pytest.approx(antes[2])
    assert len(antes) == len(notas)


def test_loo_igual_ao_youden_sem_a_pergunta():
    notas = [0.1, 0.15, 0.3, 0.5, 0.6, 0.7, 0.8]
    recusar = [True, True, True, False, False, False, False]
    limiares = limiares_loo(notas, recusar)
    for i in range(len(notas)):
        assert limiares[i] == pytest.approx(youden(notas[:i] + notas[i + 1:], recusar[:i] + recusar[i + 1:]))


# --- os intervalos (US2) ----------------------------------------------------------------------------------------


def test_wilson_no_meio():
    baixo, alto = wilson(5, 10)
    assert baixo == pytest.approx(0.2366, abs=1e-4) and alto == pytest.approx(0.7634, abs=1e-4)


def test_wilson_nas_pontas_nao_vira_ponto():
    baixo0, alto0 = wilson(0, 10)
    baixo10, alto10 = wilson(10, 10)
    assert baixo0 == 0.0 and alto0 == pytest.approx(0.2775, abs=1e-4)
    assert baixo10 == pytest.approx(0.7225, abs=1e-4) and alto10 == pytest.approx(1.0)


def test_wilson_sem_nada():
    with pytest.raises(ErroGate, match="o intervalo precisa de pelo menos uma pergunta"):
        wilson(0, 0)


def test_recusas_ic95_por_reamostragem():
    fora = [True, True, False, False, True]
    resposta = [False] * 8 + [True, False]
    ic_fora, ic_resposta = recusas_ic95(fora, resposta, reamostragens=2_000, semente=14)
    assert 0.0 <= ic_fora[0] <= 0.6 <= ic_fora[1] <= 1.0
    assert 0.0 <= ic_resposta[0] <= 0.1 <= ic_resposta[1] <= 1.0
    assert recusas_ic95(fora, resposta, reamostragens=2_000, semente=14) == (ic_fora, ic_resposta)


def test_recusas_ic95_em_zero_vira_ponto():
    ic_fora, _ = recusas_ic95([False] * 4, [False] * 6, reamostragens=100, semente=14)
    assert ic_fora == [0.0, 0.0]


# --- a medição inteira (US2) ------------------------------------------------------------------------------------


def _linhas() -> list[dict]:
    base = [
        ("fora-1", "fora_do_escopo", "nao_encontrei", 0.10), ("fora-2", "fora_do_escopo", "nao_encontrei", 0.20),
        ("fora-3", "fora_do_escopo", "nao_encontrei", 0.65),
        ("lit-1", "literal", "responder", 0.90), ("lit-2", "literal", "responder", 0.85),
        ("par-1", "parafrase", "responder", 0.60), ("par-2", "parafrase", "responder", 0.15),
        ("cc-1", "caso_concreto", "citar_e_delimitar", 0.70), ("cc-2", "caso_concreto", "citar_e_delimitar", 0.55),
    ]
    return [{"pergunta": i, "tipo": t, "comportamento": c, "nota": n, "artigo": "art1", "cortado": i == "lit-1"}
            for i, t, c, n in base]


def test_medir_monta_a_separacao_e_o_gate():
    resultado = medir(_linhas(), reamostragens=500, semente=14)
    linhas = resultado["perguntas"]
    assert [linha["pergunta"] for linha in linhas] == [linha["pergunta"] for linha in _linhas()]
    assert all(linha["recusada"] == (linha["nota"] < linha["limiar"]) for linha in linhas)

    sep = resultado["separacao"]
    assert sep["auc"] == pytest.approx(auc([0.10, 0.20, 0.65], [0.90, 0.85, 0.60, 0.15, 0.70, 0.55]))
    assert set(sep["por_comportamento"]) == {"nao_encontrei", "responder", "citar_e_delimitar"}

    gate = resultado["gate"]
    assert gate["sem_gate"] == {"recusas_certas": 0, "recusas_sem_motivo": 0}
    certas, sem_motivo = gate["recusas_certas"], gate["recusas_sem_motivo"]
    assert certas["de"] == 3 and sem_motivo["de"] == 6
    recusadas = {linha["pergunta"] for linha in linhas if linha["recusada"]}
    assert set(certas["perguntas"]) == recusadas & {"fora-1", "fora-2", "fora-3"}
    assert set(sem_motivo["perguntas"]) == recusadas - {"fora-1", "fora-2", "fora-3"}
    assert certas["n"] == len(certas["perguntas"]) and certas["taxa"] == pytest.approx(certas["n"] / 3)
    assert sum(c["de"] for c in sem_motivo["por_comportamento"].values()) == 6
    assert set(sem_motivo["por_tipo"]) == {"literal", "parafrase", "caso_concreto"}
    assert certas["ic95_wilson"] == pytest.approx(wilson(certas["n"], 3))
    assert resultado["maior_nota_cortada"] == 1


def test_medir_guarda_o_limiar_do_produto_a_parte():
    resultado = medir(_linhas(), reamostragens=200, semente=14)
    linhas = _linhas()
    esperado = youden([x["nota"] for x in linhas], [x["comportamento"] == "nao_encontrei" for x in linhas])
    produto = resultado["gate"]["limiar_do_produto"]
    assert produto["valor"] == pytest.approx(esperado)
    assert "não entra nas métricas" in produto["nota"]
    limiares = [linha["limiar"] for linha in resultado["perguntas"]]
    assert resultado["gate"]["limiares"]["minimo"] == min(limiares)
    assert resultado["gate"]["limiares"]["maximo"] == max(limiares)


def test_medir_repete_igual():
    assert medir(_linhas(), reamostragens=300, semente=14) == medir(_linhas(), reamostragens=300, semente=14)


def test_o_contrato_da_spec_e_o_do_pacote_sao_iguais():
    spec = PROJETO.parents[2] / "specs/021-rag-gate-abstencao/contracts/gate.schema.json"
    pacote = PROJETO / "src/rag_trilha/esquemas/gate.schema.json"
    assert json.loads(spec.read_text(encoding="utf-8")) == json.loads(pacote.read_text(encoding="utf-8"))
