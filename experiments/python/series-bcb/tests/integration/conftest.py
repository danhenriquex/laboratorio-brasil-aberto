import asyncio
import re

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from series_bcb.api import criar_app
from series_bcb.config import Configuracao
from tests.conftest import EXPECTATIVAS, SGS, ler_fixture
from tests.contrato import validar_resposta

INSTANTE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
COLETADO_EM = "2026-12-05T15:00:00.123Z"


def json_resp(conteudo: bytes, status: int = 200) -> httpx.Response:
    return httpx.Response(status, content=conteudo, headers={"Content-Type": "application/json; charset=utf-8"})


def fixture_resp(nome: str, status: int = 200) -> httpx.Response:
    return json_resp(ler_fixture(nome), status)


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
def mock_fontes():
    with respx.mock(assert_all_called=False, assert_all_mocked=True) as roteador:
        yield roteador


@pytest.fixture
def criar_cliente(relogio, mock_fontes):
    def _criar(**config) -> TestClient:
        return TestClient(criar_app(Configuracao(**config), relogio=relogio), raise_server_exceptions=False)

    return _criar


@pytest.fixture
def cliente(criar_cliente):
    with criar_cliente() as c:
        yield c


@pytest.fixture
def pedir(cliente):
    """GET validado contra o contrato: `pedir("/v1/series/432", "/v1/series/{codigo}")`."""

    def _pedir(caminho: str, modelo: str | None = None, **kwargs):
        r = cliente.get(caminho, **kwargs)
        validar_resposta("GET", modelo or caminho.split("?")[0], r)
        return r

    return _pedir


__all__ = ["SGS", "EXPECTATIVAS"]
