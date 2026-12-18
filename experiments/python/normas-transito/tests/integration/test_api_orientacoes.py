"""Rota das orientações do roteiro (US4)."""

import httpx
import pytest

from normas_transito import textos
from normas_transito.orientacoes import carregar_orientacoes
from tests.conftest import NORMAS, fixture_json, ler_fixture
from tests.integration.conftest import assert_problema

UUID = "1bc08fd5-cf68-4863-a4f6-dfd07874aad1"
MODELO = "/v1/roteiros/{tema}/orientacoes"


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


def test_orientacoes_do_acidente(pedir):
    r = pedir("/v1/roteiros/acidente-de-transito/orientacoes", MODELO)
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["tema"] == "acidente-de-transito"
    assert corpo["aviso"] == textos.AVISO and corpo["meta"]["versao"] == UUID
    curadas = carregar_orientacoes()["orientacoes"]
    assert [o["url"] for o in corpo["orientacoes"]] == [o["url"] for o in curadas]
    for orientacao, curada in zip(corpo["orientacoes"], curadas, strict=True):
        assert orientacao["tipo"] == "orientacao_orgao_publico" and orientacao["copia_guardada"] is True
        assert orientacao["trecho"] == curada["trecho"]  # literal, sem reescrita
        assert orientacao["nota_divergencia"] == curada["nota_divergencia"]


@pytest.mark.parametrize("tema", ["multa", "vou-ser-multado", "acidentes"])
def test_tema_sem_orientacoes(cliente, tema, fonte_com_extrato):
    corpo = assert_problema(cliente.get(f"/v1/roteiros/{tema}/orientacoes"), 404, "nao-encontrado")
    assert corpo["detail"] == textos.NAO_ENCONTREI_ORIENTACOES.format(tema=tema)
    assert corpo["cobertura"] == textos.COBERTURA
    assert fonte_com_extrato.calls.call_count == 0
