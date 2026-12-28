"""O gate de abstenção do R7 (gate.py): a configuração e a conferência das notas (T002)."""

from __future__ import annotations

import pytest
import yaml

from rag_trilha.gate import ConfigGate, ErroGate, conferir_notas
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
