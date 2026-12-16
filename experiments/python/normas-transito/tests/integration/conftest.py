import re

import pytest
import respx
from fastapi.testclient import TestClient

from normas_transito.api import criar_app
from normas_transito.config import Configuracao
from tests.contrato import validar_resposta

INSTANTE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")


def assert_problema(r, status: int, tipo: str) -> dict:
    assert r.status_code == status, r.text
    assert r.headers["content-type"].startswith("application/problem+json")
    corpo = r.json()
    assert corpo["type"] == f"urn:brasil-aberto:problema:{tipo}"
    assert corpo["status"] == status
    assert corpo["detail"]
    assert corpo["correlacao_id"] == r.headers["X-Correlation-Id"]
    return corpo


@pytest.fixture
def mock_fonte():
    with respx.mock(assert_all_called=False, assert_all_mocked=True) as roteador:
        yield roteador


@pytest.fixture
def criar_cliente(relogio, mock_fonte, tmp_path):
    def _criar(**config) -> TestClient:
        config.setdefault("dir_dados", tmp_path / "dados")
        config.setdefault("minimo_artigos", 0)
        return TestClient(criar_app(Configuracao(**config), relogio=relogio), raise_server_exceptions=False)

    return _criar


@pytest.fixture
def cliente(criar_cliente):
    with criar_cliente() as c:
        yield c


@pytest.fixture
def pedir(cliente):
    """GET validado contra o contrato: `pedir("/v1/normas/ctb/dispositivo?artigo=1", "/v1/normas/{norma}/dispositivo")`."""

    def _pedir(caminho: str, modelo: str | None = None, **kwargs):
        r = cliente.get(caminho, **kwargs)
        validar_resposta("GET", modelo or caminho.split("?")[0], r)
        return r

    return _pedir
