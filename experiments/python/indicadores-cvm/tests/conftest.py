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


# --- base de fixtures ---

COLETADO_EM = datetime(2026, 12, 15, 14, 0, 0, tzinfo=UTC)


def extrair_fixture(nome_zip: str, ano: int, pasta: Path) -> Path:
    """Os 7 membros de um zip das fixtures, extraídos como a carga faria (`dados/brutos/{ano}/...`)."""
    import zipfile

    destino = pasta / "brutos" / str(ano) / nome_zip.removesuffix(".zip")
    destino.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(caminho_fixture(nome_zip)) as z:
        z.extractall(destino)
    return destino


def arquivo_fixture(ano: int, nome_zip: str):
    """Os metadados de download de um zip das fixtures, com valores fixos."""
    import hashlib

    from indicadores_cvm.fonte_cvm import Arquivo

    caminho = caminho_fixture(nome_zip)
    return Arquivo(
        ano=ano,
        url=f"{CVM}/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip",
        caminho=caminho,
        sha256=hashlib.sha256(caminho.read_bytes()).hexdigest(),
        etag=f'"fixture-{ano}"',
        data_arquivo=datetime(2026, 12, 13, 10, 27, 24, tzinfo=UTC),
        coletado_em=COLETADO_EM + timedelta(minutes=ano - 2023),
    )


def construir_base(destino: Path, pasta: Path, zips: dict[int, str], forma: str = "pandas") -> Path:
    """Constrói uma base a partir dos zips das fixtures, com o cadastro das fixtures."""
    from indicadores_cvm.transformacao import construir

    brutos = {ano: extrair_fixture(nome, ano, pasta) for ano, nome in zips.items()}
    arquivos = {ano: arquivo_fixture(ano, nome) for ano, nome in zips.items()}
    construir(forma, brutos, caminho_fixture("cad_cia_aberta.csv"), arquivos, destino)
    return destino


ZIPS_REAIS = {2023: "dfp_cia_aberta_2023.zip", 2024: "dfp_cia_aberta_2024.zip"}


def zip_modificado(destino: Path, nome_zip: str, membro: str, trocar) -> Path:
    """Uma cópia de um zip das fixtures com um membro alterado por `trocar(texto) -> texto` (latin-1)."""
    import zipfile

    with zipfile.ZipFile(caminho_fixture(nome_zip)) as origem, zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for nome in origem.namelist():
            conteudo = origem.read(nome)
            if nome == membro:
                conteudo = trocar(conteudo.decode("latin-1")).encode("latin-1")
            z.writestr(nome, conteudo)
    return destino


def servir_cvm(roteador, zips: dict[int, object], cadastro: bytes | None = None):
    """A CVM simulada: cada ano serve o zip (nome de fixture, bytes ou `httpx.Response`), e o cadastro das fixtures."""
    import httpx

    rotas = {}
    for ano, zip_ in zips.items():
        if isinstance(zip_, httpx.Response):
            resposta = zip_
        else:
            conteudo = ler_fixture(zip_) if isinstance(zip_, str) else zip_
            resposta = httpx.Response(200, content=conteudo, headers={"etag": f'"e-{ano}"',
                                                                       "last-modified": "Sun, 13 Dec 2026 10:27:24 GMT"})
        rotas[ano] = roteador.get(f"{CVM}/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip").mock(return_value=resposta)
    rotas["cadastro"] = roteador.get(f"{CVM}/CAD/DADOS/cad_cia_aberta.csv").respond(
        200, content=cadastro if cadastro is not None else ler_fixture("cad_cia_aberta.csv")
    )
    return rotas
