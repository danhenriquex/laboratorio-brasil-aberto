"""Apoio dos testes de integração: app com relógio falso, pasta de dados vazia e validação do contrato."""

import pytest
from fastapi.testclient import TestClient

from indicadores_cvm.api import criar_app
from indicadores_cvm.config import Configuracao
from tests.contrato import schema_do_componente, validar_corpo, validar_resposta


def assert_problema(r, status: int, tipo: str) -> dict:
    assert r.status_code == status, r.text
    assert r.headers["content-type"].startswith("application/problem+json")
    corpo = r.json()
    validar_corpo(schema_do_componente("Problema"), corpo)
    assert corpo["type"] == f"urn:brasil-aberto:problema:{tipo}"
    assert corpo["status"] == status
    assert corpo["correlacao_id"] == r.headers["X-Correlation-Id"]
    return corpo


@pytest.fixture
def config(pasta_dados):
    return Configuracao(dados=pasta_dados)


@pytest.fixture
def cliente(config, relogio):
    with TestClient(criar_app(config, relogio=relogio)) as c:
        yield c


@pytest.fixture
def pedir(cliente):
    """Pede e valida a resposta contra o contrato, pelo modelo da rota."""

    def _pedir(metodo: str, caminho: str, modelo: str | None = None, **kwargs):
        r = cliente.request(metodo, caminho, **kwargs)
        validar_resposta(metodo, modelo or caminho, r)
        return r

    return _pedir
