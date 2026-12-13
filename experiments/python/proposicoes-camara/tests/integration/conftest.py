import asyncio
import re

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from proposicoes_camara.api import criar_app
from proposicoes_camara.config import Configuracao
from tests.conftest import CAMARA, resposta_camara
from tests.contrato import validar_resposta

INSTANTE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
COLETADO_EM = "2026-12-13T15:00:00.123Z"


def atrasada(resposta: httpx.Response, segundos: float):
    """Efeito colateral assíncrono do respx: responde depois de `segundos`."""

    async def _efeito(request):
        await asyncio.sleep(segundos)
        return resposta

    return _efeito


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
def servir(mock_fonte):
    """Atalho: `servir("/proposicoes/2256735", "proposicao-2256735.json")` responde a URL com a fixture."""

    def _servir(caminho: str, fixture: str, total: int | None = None, status: int = 200):
        return mock_fonte.get(CAMARA + caminho).mock(return_value=resposta_camara(fixture, total=total, status=status))

    return _servir


@pytest.fixture
def criar_cliente(relogio, mock_fonte):
    def _criar(**config) -> TestClient:
        return TestClient(criar_app(Configuracao(**config), relogio=relogio), raise_server_exceptions=False)

    return _criar


@pytest.fixture
def cliente(criar_cliente):
    with criar_cliente() as c:
        yield c


@pytest.fixture
def pedir(cliente):
    """GET validado contra o contrato: `pedir("/v1/proposicoes/1", "/v1/proposicoes/{id}")`."""

    def _pedir(caminho: str, modelo: str | None = None, **kwargs):
        r = cliente.get(caminho, **kwargs)
        validar_resposta("GET", modelo or caminho.split("?")[0], r)
        return r

    return _pedir


__all__ = ["CAMARA"]
