"""Base da API: saúde, correlação e problem+json em toda falha."""

import uuid

from tests.integration.conftest import assert_problema


def test_saude_com_chave(pedir, mock_fonte):
    r = pedir("GET", "/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "chave_configurada": True}
    assert len(mock_fonte.calls) == 0


def test_saude_sem_chave(criar_cliente, pedir_em, mock_fonte):
    with criar_cliente(chave=None) as c:
        r = pedir_em(c)("GET", "/health")
    assert r.json() == {"status": "ok", "chave_configurada": False}
    assert len(mock_fonte.calls) == 0


def test_correlacao_devolvida(cliente):
    r = cliente.get("/health", headers={"X-Correlation-Id": "teste-1"})
    assert r.headers["X-Correlation-Id"] == "teste-1"


def test_correlacao_gerada_quando_ausente_ou_invalida(cliente):
    for cabecalhos in ({}, {"X-Correlation-Id": "com espaco"}, {"X-Correlation-Id": "x" * 65}):
        valor = cliente.get("/health", headers=cabecalhos).headers["X-Correlation-Id"]
        uuid.UUID(valor)


def test_rota_inexistente(cliente):
    assert_problema(cliente.get("/v1/nada"), 404, "nao-encontrado")


def test_metodo_nao_permitido(cliente):
    assert_problema(cliente.post("/health"), 404, "nao-encontrado")


def test_caminho_mal_formado_e_problem_json(cliente):
    r = cliente.get("/v1/municipios/%ZZ/transferencias/2024-10")
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.status_code in (400, 404)


def test_sem_openapi_automatico(cliente):
    assert cliente.get("/openapi.json").status_code == 404
    assert cliente.get("/docs").status_code == 404
