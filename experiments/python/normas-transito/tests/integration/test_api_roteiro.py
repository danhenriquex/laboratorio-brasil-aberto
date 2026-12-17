"""Rota do roteiro "acidente de trânsito" (US3)."""

import httpx
import pytest

from normas_transito import textos
from tests.conftest import NORMAS, fixture_json, ler_fixture
from tests.integration.conftest import assert_problema

UUID = "1bc08fd5-cf68-4863-a4f6-dfd07874aad1"
MODELO = "/v1/roteiros/{tema}"


@pytest.fixture(autouse=True)
def fonte_com_extrato(mock_fonte):
    mock_fonte.get(f"{NORMAS}/normas").mock(
        return_value=httpx.Response(200, json=fixture_json("metadados-maior-detalhe.json"))
    )
    mock_fonte.get(f"{NORMAS}/binario/{UUID}/texto").mock(
        return_value=httpx.Response(
            200, content=ler_fixture("compilacao-extrato.html"), headers={"Content-Type": "text/html"}
        )
    )
    return mock_fonte


def test_roteiro_acidente(pedir):
    r = pedir("/v1/roteiros/acidente-de-transito", MODELO)
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["tema"] == "acidente-de-transito"
    assert corpo["aviso"] == textos.AVISO
    assert corpo["meta"]["versao"] == UUID and corpo["meta"]["desatualizado"] is False
    assert "Lei nº 14.599" in corpo["nota_terminologia"]
    rotulos = [i["citacao"]["dispositivo"] for a in corpo["assuntos"] for i in a["itens"]]
    assert "art. 176" in rotulos and "art. 312-A" in rotulos
    assert all(i["motivo"] for a in corpo["assuntos"] for i in a["itens"])


@pytest.mark.parametrize("tema", ["acidentes", "multa", "vou-ser-multado"])
def test_tema_desconhecido(cliente, tema, fonte_com_extrato):
    r = cliente.get(f"/v1/roteiros/{tema}")
    corpo = assert_problema(r, 404, "nao-encontrado")
    assert corpo["detail"] == textos.NAO_ENCONTREI_TEMA.format(tema=tema)
    assert corpo["cobertura"] == textos.COBERTURA
    assert fonte_com_extrato.calls.call_count == 0  # tema fora da cobertura não consulta a fonte
