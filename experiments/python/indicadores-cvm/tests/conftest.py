"""Infraestrutura comum dos testes: sem rede externa, relógio falso, pastas de dados e fixtures da CVM."""

from __future__ import annotations

import asyncio
import heapq
import itertools
import socket
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

CVM = "https://dados.cvm.gov.br/dados/CIA_ABERTA"
E2 = "http://127.0.0.1:8002"
_LOOPBACK = {"127.0.0.1", "::1", "localhost"}
_SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def _raiz_do_repositorio() -> Path:
    for pasta in Path(__file__).resolve().parents:
        if (pasta / "contracts" / "indicadores-cvm").is_dir():
            return pasta
    raise RuntimeError("raiz do repositório não encontrada")


RAIZ = _raiz_do_repositorio()
FIXTURES = RAIZ / "contracts" / "indicadores-cvm" / "fixtures-cvm"
CONTRATO = RAIZ / "contracts" / "indicadores-cvm" / "openapi.yaml"


def caminho_fixture(nome: str) -> Path:
    return FIXTURES / nome


def ler_fixture(nome: str) -> bytes:
    return caminho_fixture(nome).read_bytes()


class RelogioFalso:
    """Relógio com tempo virtual (do E6).

    `dormir(s)` não espera de verdade: agenda o despertar em tempo virtual e cede a vez. Quando as outras tarefas
    não têm mais o que fazer, o relógio salta para o despertar mais próximo.
    """

    VOLTAS_OCIOSAS = 30

    def __init__(self, inicio: datetime | None = None) -> None:
        self._agora = inicio or datetime(2026, 12, 15, 15, 0, 0, 123000, tzinfo=UTC)
        self._mono = 1000.0
        self._despertares: list[tuple[float, int]] = []
        self._sequencia = itertools.count()
        self.dormidas: list[float] = []

    def agora(self) -> datetime:
        return self._agora

    def agora_sp(self) -> datetime:
        return self._agora.astimezone(_SAO_PAULO)

    def hoje_sp(self) -> date:
        return self.agora_sp().date()

    def monotonic(self) -> float:
        return self._mono

    def avancar(self, segundos: float) -> None:
        self._agora += timedelta(seconds=segundos)
        self._mono += segundos

    async def dormir(self, segundos: float) -> None:
        self.dormidas.append(segundos)
        if segundos <= 0:
            await asyncio.sleep(0)
            return
        alvo = (self._mono + segundos, next(self._sequencia))
        heapq.heappush(self._despertares, alvo)
        try:
            while True:
                for _ in range(self.VOLTAS_OCIOSAS):
                    await asyncio.sleep(0)
                if self._despertares and self._despertares[0] == alvo:
                    heapq.heappop(self._despertares)
                    if alvo[0] > self._mono:
                        self.avancar(alvo[0] - self._mono)
                    return
        except BaseException:
            if alvo in self._despertares:
                self._despertares.remove(alvo)
                heapq.heapify(self._despertares)
            raise


@pytest.fixture
def relogio() -> RelogioFalso:
    return RelogioFalso()


@pytest.fixture
def pasta_dados(tmp_path) -> Path:
    """Uma pasta `INDICADORES_DADOS` vazia por teste."""
    pasta = tmp_path / "dados"
    pasta.mkdir()
    return pasta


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
