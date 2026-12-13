"""Infraestrutura comum dos testes: sem rede externa, relógio falso e fixtures da Câmara dos Deputados."""

from __future__ import annotations

import json
import socket
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest

CAMARA = "https://dadosabertos.camara.leg.br/api/v2"
_LOOPBACK = {"127.0.0.1", "::1", "localhost"}
_SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def _raiz_do_repositorio() -> Path:
    for pasta in Path(__file__).resolve().parents:
        if (pasta / "contracts" / "proposicoes-camara").is_dir():
            return pasta
    raise RuntimeError("raiz do repositório não encontrada")


RAIZ = _raiz_do_repositorio()
FIXTURES = RAIZ / "contracts" / "proposicoes-camara" / "fixtures-camara"
CONTRATO = RAIZ / "contracts" / "proposicoes-camara" / "openapi.yaml"


def ler_fixture(nome: str) -> bytes:
    return (FIXTURES / nome).read_bytes()


def fixture_json(nome: str):
    return json.loads(ler_fixture(nome))


def resposta_camara(nome_fixture: str, total: int | None = None, status: int = 200) -> httpx.Response:
    """Resposta da Câmara a partir de uma fixture, com o `X-Total-Count` quando `total` é dado."""
    cabecalhos = {"Content-Type": "application/json"}
    if nome_fixture.endswith(".html"):
        cabecalhos["Content-Type"] = "text/html;charset=utf-8"
    if total is not None:
        cabecalhos["X-Total-Count"] = str(total)
    return httpx.Response(status, content=ler_fixture(nome_fixture), headers=cabecalhos)


class RelogioFalso:
    def __init__(self, inicio: datetime | None = None) -> None:
        self._agora = inicio or datetime(2026, 12, 13, 15, 0, 0, 123000, tzinfo=UTC)
        self._mono = 1000.0

    def agora(self) -> datetime:
        return self._agora

    def hoje_sp(self) -> date:
        return self._agora.astimezone(_SAO_PAULO).date()

    def monotonic(self) -> float:
        return self._mono

    def avancar(self, segundos: float) -> None:
        self._agora += timedelta(seconds=segundos)
        self._mono += segundos


@pytest.fixture
def relogio() -> RelogioFalso:
    return RelogioFalso()


@pytest.fixture(autouse=True)
def _sem_rede_externa(monkeypatch):
    """Recusa qualquer conexão fora do loopback (Constituição IV)."""
    conectar_original = socket.socket.connect
    resolver_original = socket.getaddrinfo

    def _host(endereco) -> str:
        return endereco[0] if isinstance(endereco, tuple) else str(endereco)

    def conectar(self, endereco):
        if self.family in (socket.AF_INET, socket.AF_INET6) and _host(endereco) not in _LOOPBACK:
            raise ConnectionRefusedError(f"rede externa bloqueada nos testes: {_host(endereco)}")
        return conectar_original(self, endereco)

    def resolver(host, *args, **kwargs):
        if host not in _LOOPBACK:
            raise socket.gaierror(f"rede externa bloqueada nos testes: {host}")
        return resolver_original(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", conectar)
    monkeypatch.setattr(socket, "getaddrinfo", resolver)
