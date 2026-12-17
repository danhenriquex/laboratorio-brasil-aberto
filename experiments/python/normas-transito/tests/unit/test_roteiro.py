"""Roteiro "acidente de trânsito": curadoria registrada e montagem com o texto vigente (US3; data-model "Roteiro")."""

from datetime import date

import pytest

from normas_transito import textos
from normas_transito.dispositivos import pedido
from normas_transito.leitura import ler_compilacao
from normas_transito.roteiro import ARQUIVO_ROTEIRO, ErroCuradoria, carregar_roteiro, montar_roteiro
from tests.conftest import ler_fixture

COLETA = date(2026, 12, 16)
URL = "https://normas.leg.br/api/public/binario/uuid/texto"
INSTANTE = "2026-12-16T12:00:00.123Z"


@pytest.fixture(scope="module")
def roteiro():
    return carregar_roteiro()


@pytest.fixture(scope="module")
def extrato():
    return ler_compilacao(ler_fixture("compilacao-extrato.html"))


def montar(roteiro, compilacao):
    return montar_roteiro(roteiro, compilacao, COLETA, URL, INSTANTE)


def test_curadoria_carrega(roteiro):
    assert ARQUIVO_ROTEIRO.name == "roteiro-acidente.json"
    assert roteiro["tema"] == "acidente-de-transito"
    assert roteiro["titulo"] and roteiro["nota_terminologia"]
    date.fromisoformat(roteiro["revisado_em"])
    assert len(roteiro["assuntos"]) >= 3
    for assunto in roteiro["assuntos"]:
        assert assunto["nome"] and assunto["itens"]
        for item in assunto["itens"]:
            assert item["motivo"]
            pedido("ctb", item["dispositivo"])  # parâmetros válidos como no contrato


def test_nota_cita_a_lei_que_trocou_os_termos(roteiro):
    assert "Lei nº 14.599" in roteiro["nota_terminologia"]
    assert "sinistro" in roteiro["nota_terminologia"]


def test_os_assuntos_pedidos_na_tarefa(roteiro):
    citados = {item["dispositivo"]["artigo"] for a in roteiro["assuntos"] for item in a["itens"]}
    assert {"176", "177", "302", "303", "304", "305", "312", "312-A"} <= citados


def test_todo_dispositivo_citado_existe_no_extrato(roteiro, extrato):
    montado = montar(roteiro, extrato)
    itens = [item for assunto in montado["assuntos"] for item in assunto["itens"]]
    assert len(itens) == sum(len(a["itens"]) for a in roteiro["assuntos"])
    for item in itens:
        assert item["dispositivo"]["tipo"] == "texto_legal"
        assert item["citacao"]["dispositivo"] == item["dispositivo"]["rotulo"]
        assert item["citacao"]["url"] == URL and item["citacao"]["coletado_em"] == INSTANTE
        assert item["citacao"]["fonte"] == textos.FONTE


def test_item_revogado_na_fonte_sai_revogado(roteiro):
    # o artigo inteiro (caput e sanções) vira uma linha revogada, como a compilação mostra um artigo revogado
    html = ler_fixture("compilacao-extrato.html").decode("utf-8")
    inicio = html.rindex("<p", 0, html.index("Art. 177."))
    fim = html.rindex("<p", 0, html.index("Art. 178."))
    variacao = (
        html[:inicio]
        + '<p><span>Art. 177. </span><a href="https://www2.camara.leg.br/x.html"><span style="font-style:italic">'
        "(Revogado pela Lei nº 99.999, de 1º/6/2098)</span></a></p>\n"
        + html[fim:]
    )
    montado = montar(roteiro, ler_compilacao(variacao))
    art177 = next(
        item["dispositivo"]
        for assunto in montado["assuntos"]
        for item in assunto["itens"]
        if item["dispositivo"]["id"] == "art177"
    )
    assert art177["estado"] == "revogado"
    assert art177["subdispositivos"][0]["texto"] is None


def test_item_que_nao_existe_na_fonte_derruba_a_montagem(roteiro, extrato):
    quebrado = {**roteiro, "assuntos": [{"nome": "x", "itens": [{"dispositivo": {"artigo": "999"}, "motivo": "y"}]}]}
    with pytest.raises(ErroCuradoria, match=r"art\. 999"):
        montar(quebrado, extrato)
