"""Renovação forçada da cópia e métricas de cópia e de anotações."""

import httpx

from tests.conftest import NORMAS, fixture_json, ler_fixture
from tests.contrato import validar_resposta

UUID = "1bc08fd5-cf68-4863-a4f6-dfd07874aad1"
ROTA = "/v1/operacao/atualizar"


def test_atualizar_renovada_mesma_versao_e_falha(cliente, mock_fonte):
    metadados = mock_fonte.get(f"{NORMAS}/normas").mock(
        return_value=httpx.Response(200, json=fixture_json("metadados-maior-detalhe.json"))
    )
    texto = mock_fonte.get(f"{NORMAS}/binario/{UUID}/texto").mock(
        return_value=httpx.Response(
            200, content=ler_fixture("compilacao-extrato.html"), headers={"Content-Type": "text/html"}
        )
    )
    resultados = []
    for _ in range(2):
        r = cliente.post(ROTA)
        validar_resposta("POST", ROTA, r)
        resultados.append(r.json()["resultado"])
    metadados.mock(side_effect=httpx.ConnectError("recusada"))
    r = cliente.post(ROTA)
    validar_resposta("POST", ROTA, r)
    resultados.append(r.json()["resultado"])

    assert resultados == ["renovada", "mesma_versao", "falhou_mantida_anterior"]
    assert r.json()["meta"]["desatualizado"] is True
    assert r.json()["detalhe"]
    assert texto.calls.call_count == 1


def test_atualizar_sem_copia_e_fonte_fora(cliente, mock_fonte):
    mock_fonte.get(f"{NORMAS}/normas").mock(side_effect=httpx.ConnectError("recusada"))
    r = cliente.post(ROTA)
    validar_resposta("POST", ROTA, r)
    assert r.status_code == 502


def test_metricas_de_copia_e_anotacoes(cliente, mock_fonte):
    mock_fonte.get(f"{NORMAS}/normas").mock(
        return_value=httpx.Response(200, json=fixture_json("metadados-maior-detalhe.json"))
    )
    mock_fonte.get(f"{NORMAS}/binario/{UUID}/texto").mock(
        return_value=httpx.Response(
            200, content=ler_fixture("compilacao-extrato.html"), headers={"Content-Type": "text/html"}
        )
    )
    cliente.get("/v1/normas/ctb/dispositivo?artigo=176")
    cliente.get("/v1/normas/ctb/dispositivo?artigo=1")
    metricas = cliente.get("/metrics").text
    assert 'normas_transito_copia_total{resultado="renovada"} 1.0' in metricas
    assert 'normas_transito_copia_total{resultado="acerto"} 1.0' in metricas
    assert 'normas_transito_leitura_anotacoes{tipo="redacao_dada"}' in metricas
    assert 'normas_transito_leitura_anotacoes{tipo="outro"}' in metricas
    assert 'normas_transito_fonte_duracao_segundos_count{recurso="metadados"} 1.0' in metricas
