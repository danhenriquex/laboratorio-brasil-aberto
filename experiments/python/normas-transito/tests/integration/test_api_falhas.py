"""Fonte fora do ar, lenta ou estranha, com e sem cópia guardada (FR-011, SC-006)."""

import httpx
import pytest

from tests.conftest import NORMAS, fixture_json, ler_fixture
from tests.contrato import validar_resposta
from tests.integration.conftest import assert_problema

UUID = "1bc08fd5-cf68-4863-a4f6-dfd07874aad1"
MODELO = "/v1/normas/{norma}/dispositivo"
CAMINHO = "/v1/normas/ctb/dispositivo?artigo=176"


def servir_extrato(mock_fonte):
    metadados = mock_fonte.get(f"{NORMAS}/normas").mock(
        return_value=httpx.Response(200, json=fixture_json("metadados-maior-detalhe.json"))
    )
    mock_fonte.get(f"{NORMAS}/binario/{UUID}/texto").mock(
        return_value=httpx.Response(
            200, content=ler_fixture("compilacao-extrato.html"), headers={"Content-Type": "text/html"}
        )
    )
    return metadados


@pytest.mark.parametrize(
    ("efeito", "status", "tipo"),
    [
        (httpx.Response(503), 502, "fonte-indisponivel"),
        (httpx.ConnectError("recusada"), 502, "fonte-indisponivel"),
        (httpx.ReadTimeout("lenta"), 504, "fonte-lenta"),
        (httpx.Response(200, text="não é json"), 502, "resposta-inesperada-da-fonte"),
    ],
)
def test_sem_copia_a_falha_vira_problema(cliente, mock_fonte, efeito, status, tipo):
    mock_fonte.get(f"{NORMAS}/normas").mock(side_effect=[efeito])
    r = cliente.get(CAMINHO)
    validar_resposta("GET", MODELO, r)
    corpo = assert_problema(r, status, tipo)
    assert corpo["detail"].startswith("Não encontrei")


def test_texto_com_estrutura_quebrada_sem_copia(cliente, mock_fonte):
    mock_fonte.get(f"{NORMAS}/normas").mock(
        return_value=httpx.Response(200, json=fixture_json("metadados-maior-detalhe.json"))
    )
    mock_fonte.get(f"{NORMAS}/binario/{UUID}/texto").mock(
        return_value=httpx.Response(
            200, content=ler_fixture("quebrado-fora-de-ordem.html"), headers={"Content-Type": "text/html"}
        )
    )
    corpo = assert_problema(cliente.get(CAMINHO), 502, "resposta-inesperada-da-fonte")
    assert corpo["detail"].startswith("Não encontrei")


def test_com_copia_vencida_e_fonte_fora_serve_desatualizado(cliente, mock_fonte, relogio):
    metadados = servir_extrato(mock_fonte)
    assert cliente.get(CAMINHO).json()["meta"]["desatualizado"] is False
    metadados.mock(side_effect=httpx.ConnectError("recusada"))
    relogio.avancar(25 * 3600)
    r = cliente.get(CAMINHO)
    validar_resposta("GET", MODELO, r)
    assert r.status_code == 200
    assert r.json()["meta"]["desatualizado"] is True
    assert r.json()["meta"]["coletado_em"] == "2026-12-16T12:00:00.123Z"


def test_entrada_invalida_nao_consulta_a_fonte_fora(cliente, mock_fonte):
    rota = mock_fonte.get(f"{NORMAS}/normas").mock(side_effect=httpx.ConnectError("recusada"))
    assert_problema(cliente.get("/v1/normas/ctb/dispositivo?artigo=abc"), 400, "entrada-invalida")
    assert rota.calls.call_count == 0
