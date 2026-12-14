"""Apoio dos testes de integração: app com relógio falso e chave canário, fonte simulada e validação do contrato."""

import asyncio
import inspect
import logging
import re

import pytest
import respx
from fastapi.testclient import TestClient

from portal_transparencia.api import criar_app
from portal_transparencia.chave import Chave
from portal_transparencia.config import Configuracao
from tests.conftest import CANARIO, PORTAL, fixture_json, paginas, resposta_fonte
from tests.contrato import validar_resposta

INSTANTE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
COLETADO_EM = "2026-12-13T15:00:00.123Z"
TRANSF = PORTAL + "/despesas/transferencias"
TIPOS = PORTAL + "/despesas/tipo-transferencia"


def assert_problema(r, status: int, tipo: str) -> dict:
    assert r.status_code == status, r.text
    assert r.headers["content-type"].startswith("application/problem+json")
    corpo = r.json()
    assert corpo["type"] == f"urn:brasil-aberto:problema:{tipo}"
    assert corpo["status"] == status
    assert corpo["detail"]
    assert corpo["correlacao_id"] == r.headers["X-Correlation-Id"]
    return corpo


async def presa(request):
    """Resposta que nunca chega (até o cancelamento): prende uma consulta."""
    await asyncio.Event().wait()


@pytest.fixture
def mock_fonte():
    with respx.mock(assert_all_called=False, assert_all_mocked=True) as roteador:
        yield roteador


class FonteSimulada:
    """Transferências por município e mês, servidas em páginas de 15; o resto, por rota."""

    def __init__(self, roteador, relogio):
        self.roteador = roteador
        self.relogio = relogio
        self.meses: dict[tuple[str, str], list] = {}
        self.falhas: dict[tuple[str, str, int], object] = {}
        self.instantes: list[float] = []
        roteador.get(TIPOS).mock(side_effect=self._registrar(lambda r: resposta_fonte(fixture="tipos-transferencia.json")))
        self.rota_transf = roteador.get(TRANSF).mock(side_effect=self._registrar(self._transferencias))

    def _registrar(self, responder):
        async def _efeito(request):
            self.instantes.append(self.relogio.monotonic())
            resposta = responder(request)
            if inspect.isawaitable(resposta):
                resposta = await resposta
            return resposta

        return _efeito

    def _transferencias(self, request):
        p = request.url.params
        chave = (p["codigoIbge"], p["mesAno"])
        pagina = int(p["pagina"])
        falha = self.falhas.get((*chave, pagina))
        if falha is not None:
            return falha(request) if callable(falha) else falha
        fatias = paginas(self.meses.get(chave, []))
        return resposta_fonte(fatias[pagina - 1] if pagina <= len(fatias) else [])

    def mes(self, ibge: str, mes_fonte: str, itens_ou_fixture):
        itens = fixture_json(itens_ou_fixture) if isinstance(itens_ou_fixture, str) else itens_ou_fixture
        self.meses[(ibge, mes_fonte)] = itens

    def falhar(self, ibge: str, mes_fonte: str, pagina: int, resposta):
        self.falhas[(ibge, mes_fonte, pagina)] = resposta

    def consultas_transf(self) -> int:
        return self.rota_transf.call_count


@pytest.fixture
def fonte(mock_fonte, relogio):
    return FonteSimulada(mock_fonte, relogio)


TRECHOS_DO_CANARIO = {CANARIO[i : i + 8] for i in range(len(CANARIO) - 7)}


def trechos_do_canario(texto: str) -> list[str]:
    """Os trechos de 8 caracteres da chave canário que aparecem no texto (SC-004: nem parcialmente)."""
    return sorted(t for t in TRECHOS_DO_CANARIO if t in texto)


class ClienteQueGuarda(TestClient):
    """TestClient que guarda cada resposta, para a varredura do canário no fim do teste."""

    def __init__(self, *args, vistas: list, **kwargs):
        super().__init__(*args, **kwargs)
        self._vistas = vistas

    def request(self, *args, **kwargs):
        resposta = super().request(*args, **kwargs)
        self._vistas.append(resposta)
        return resposta


@pytest.fixture
def respostas_vistas() -> list:
    return []


@pytest.fixture(autouse=True)
def _sem_vazamento_da_chave(caplog, respostas_vistas):
    """Depois de cada teste de integração: o canário não aparece em resposta nem em registro (R10, SC-004)."""
    caplog.set_level(logging.DEBUG)
    yield
    for r in respostas_vistas:
        cabecalhos = "\n".join(f"{nome}: {valor}" for nome, valor in r.headers.items())
        assert not trechos_do_canario(r.text + "\n" + cabecalhos), f"a chave vazou na resposta de {r.request.url}"
    assert not trechos_do_canario(caplog.text), "a chave vazou no registro"
    for registro in caplog.records:
        assert not trechos_do_canario(repr(registro.args)), f"a chave vazou no registro {registro.name}"


@pytest.fixture
def criar_cliente(relogio, mock_fonte, respostas_vistas):
    def _criar(**config) -> TestClient:
        config.setdefault("chave", Chave(CANARIO))
        app = criar_app(Configuracao(**config), relogio=relogio)
        return ClienteQueGuarda(app, raise_server_exceptions=False, vistas=respostas_vistas)

    return _criar


@pytest.fixture
def cliente(criar_cliente):
    with criar_cliente() as c:
        yield c


def _pedir_com(c):
    def _pedir(metodo: str, caminho: str, modelo: str | None = None, **kwargs):
        r = c.request(metodo, caminho, **kwargs)
        validar_resposta(metodo, modelo or caminho.split("?")[0], r)
        return r

    return _pedir


@pytest.fixture
def pedir(cliente):
    """Pedido validado contra o contrato: `pedir("GET", "/v1/...", "/v1/municipios/{codigo_ibge}/...")`."""
    return _pedir_com(cliente)


@pytest.fixture
def pedir_em():
    """Para um cliente criado no teste: `pedir_em(c)("GET", ...)`."""
    return _pedir_com


__all__ = ["presa", "PORTAL", "TRANSF", "TIPOS", "COLETADO_EM", "INSTANTE", "assert_problema", "resposta_fonte"]
