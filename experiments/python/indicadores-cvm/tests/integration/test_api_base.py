"""Base da API: saúde, correlação e problem+json em toda falha."""

import json
import uuid

from tests.integration.conftest import assert_problema


def test_saude_sem_base(pedir):
    r = pedir("GET", "/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "base_carregada": False}


def test_correlacao_devolvida(cliente):
    r = cliente.get("/health", headers={"X-Correlation-Id": "teste-1"})
    assert r.headers["X-Correlation-Id"] == "teste-1"


def test_correlacao_gerada_quando_ausente_ou_invalida(cliente):
    for cabecalhos in ({}, {"X-Correlation-Id": "com espaco"}, {"X-Correlation-Id": "x" * 65}):
        valor = cliente.get("/health", headers=cabecalhos).headers["X-Correlation-Id"]
        uuid.UUID(valor)


def test_rota_inexistente(cliente):
    corpo = assert_problema(cliente.get("/v1/nada", headers={"X-Correlation-Id": "c-404"}), 404, "nao-encontrado")
    assert corpo["correlacao_id"] == "c-404"


def test_metodo_nao_permitido(cliente):
    assert_problema(cliente.post("/health"), 404, "nao-encontrado")


def test_sem_openapi_automatico(cliente):
    assert cliente.get("/openapi.json").status_code == 404
    assert cliente.get("/docs").status_code == 404


def test_registro_de_pedido_sem_valores(cliente, capsys):
    cliente.get("/health", headers={"X-Correlation-Id": "reg-1"})
    linhas = [json.loads(linha) for linha in capsys.readouterr().out.splitlines() if linha.startswith("{")]
    evento = next(e for e in linhas if e.get("correlacao_id") == "reg-1")
    assert evento["evento"] == "pedido"
    assert (evento["metodo"], evento["rota"], evento["status"]) == ("GET", "/health", 200)
