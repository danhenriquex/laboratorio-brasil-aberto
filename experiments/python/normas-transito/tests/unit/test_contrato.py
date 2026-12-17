"""O contrato é válido e as rotas de operação seguem o contrato."""

from fastapi.testclient import TestClient

from normas_transito.api import criar_app
from normas_transito.config import Configuracao
from tests.contrato import validar_contrato, validar_resposta


def test_contrato_valido():
    validar_contrato()


def test_health_e_metrics(tmp_path):
    with TestClient(criar_app(Configuracao(dir_dados=tmp_path))) as c:
        r = c.get("/health")
        validar_resposta("GET", "/health", r)
        assert r.json() == {"status": "ok"}
        m = c.get("/metrics")
        validar_resposta("GET", "/metrics", m)
        assert "normas_transito_pedidos_total" in m.text
