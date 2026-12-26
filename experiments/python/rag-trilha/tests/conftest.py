"""Infraestrutura comum dos testes: sem rede externa e fixtures da compilação. Adaptado do E10."""

from __future__ import annotations

import socket
from pathlib import Path

import pytest

_LOOPBACK = {"127.0.0.1", "::1", "localhost"}

FIXTURES = Path(__file__).resolve().parent / "fixtures"
PROJETO = Path(__file__).resolve().parents[1]
SPEC = PROJETO.parents[2] / "specs" / "014-rag-conjunto-avaliacao"


def ler_fixture(nome: str) -> bytes:
    return (FIXTURES / nome).read_bytes()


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


@pytest.fixture(autouse=True)
def _sem_chave_real(monkeypatch):
    """Nenhum teste vê a chave real do OpenRouter que estiver no ambiente de quem roda."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)


@pytest.fixture(autouse=True)
def _sem_env_real(monkeypatch):
    """Nenhum teste lê o .env real da raiz do laboratório, onde pode estar a chave verdadeira."""
    from rag_trilha import config

    monkeypatch.setattr(config, "raiz_do_laboratorio", lambda inicio=None: None)


# SC-008: nenhum teste carrega o adaptador real do embedding, do LLM ou dos clientes dos bancos (S1). Se algum carregar, a sessão falha.
_ADAPTADORES_REAIS = (
    "litellm",
    "sentence_transformers",
    "torch",
    "psycopg",
    "qdrant_client",
    "chromadb",
)


def pytest_sessionfinish(session, exitstatus):
    import sys

    carregados = [m for m in _ADAPTADORES_REAIS if m in sys.modules]
    if carregados:
        print(f"\nSC-008: os testes carregaram adaptadores reais: {', '.join(carregados)}")
        session.exitstatus = 1
