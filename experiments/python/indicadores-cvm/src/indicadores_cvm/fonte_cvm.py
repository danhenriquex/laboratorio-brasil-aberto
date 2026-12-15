"""Download e extração dos arquivos da CVM (research.md, R5).

O download é em fluxo, para um nome temporário renomeado ao terminar. O tamanho é conferido contra o
`content-length` e o zip é validado (membros e CRC) antes de virar o arquivo final. Três tentativas, com esperas de 2
e 4 s, em falha de conexão ou 5xx; 404 de um ano é "ano não publicado" e não tenta de novo. Do zip só se extraem os 7
membros usados: o `parecer` e as outras demonstrações nunca são lidos (R11).

Quando o ano já está na base e o zip continua no disco, o pedido é condicional (`If-None-Match` com o ETag guardado e
`If-Modified-Since` com a data do arquivo). A CVM responde 304 sem corpo se nada mudou, e o arquivo anterior vale de
novo: a carga inalterada não baixa os zips inteiros só para comparar o SHA-256 (SC-005).
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import os
import shutil
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from dataclasses import replace
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path

import httpx

from indicadores_cvm.config import Configuracao
from indicadores_cvm.erros import AnoNaoPublicado, FonteIndisponivel, FonteLenta, RespostaInesperada

INDICE = "dfp_cia_aberta_{ano}.csv"
MEMBROS = (
    INDICE,
    "dfp_cia_aberta_BPA_con_{ano}.csv",
    "dfp_cia_aberta_BPA_ind_{ano}.csv",
    "dfp_cia_aberta_BPP_con_{ano}.csv",
    "dfp_cia_aberta_BPP_ind_{ano}.csv",
    "dfp_cia_aberta_DRE_con_{ano}.csv",
    "dfp_cia_aberta_DRE_ind_{ano}.csv",
)
TENTATIVAS = 3
ESPERA_INICIAL_S = 2
TAMANHO_DO_PEDACO = 1 << 16


@dataclass(frozen=True)
class Arquivo:
    ano: int | None  # None no cadastro
    url: str
    caminho: Path
    sha256: str
    etag: str | None
    data_arquivo: datetime | None  # last-modified, em UTC
    coletado_em: datetime  # fim do download


class _Passageira(Exception):
    """Falha que vale tentar de novo (5xx ou conexão)."""


def _instante(cabecalho: str | None) -> datetime | None:
    if not cabecalho:
        return None
    try:
        return parsedate_to_datetime(cabecalho).astimezone(UTC)
    except (TypeError, ValueError):
        return None


def _sha256(caminho: Path) -> str:
    resumo = hashlib.sha256()
    with caminho.open("rb") as entrada:
        for pedaco in iter(lambda: entrada.read(1 << 20), b""):
            resumo.update(pedaco)
    return resumo.hexdigest()


def _condicionais(anterior: Arquivo | None) -> dict[str, str]:
    """Cabeçalhos do pedido condicional, só se o arquivo anterior ainda está no disco, íntegro."""
    if anterior is None or (anterior.etag is None and anterior.data_arquivo is None):
        return {}
    if not anterior.caminho.exists() or _sha256(anterior.caminho) != anterior.sha256:
        return {}
    cabecalhos = {}
    if anterior.etag:
        cabecalhos["If-None-Match"] = anterior.etag
    if anterior.data_arquivo is not None:
        cabecalhos["If-Modified-Since"] = format_datetime(anterior.data_arquivo.astimezone(UTC), usegmt=True)
    return cabecalhos


def validar_zip(caminho: Path, ano: int) -> None:
    """O zip abre, os CRC conferem e o índice do ano está lá."""
    try:
        with zipfile.ZipFile(caminho) as z:
            ruim = z.testzip()
            nomes = set(z.namelist())
    except (zipfile.BadZipFile, OSError, EOFError) as erro:
        raise RespostaInesperada(f"o arquivo de {ano} não é um zip válido: {erro}") from None
    if ruim is not None:
        raise RespostaInesperada(f"o membro {ruim} do arquivo de {ano} está corrompido")
    indice = INDICE.format(ano=ano)
    if indice not in nomes:
        raise RespostaInesperada(f"o arquivo de {ano} não traz o índice {indice}")


class FonteCVM:
    def __init__(self, config: Configuracao, relogio, transporte: httpx.AsyncBaseTransport | None = None) -> None:
        self._config = config
        self._relogio = relogio
        self._transporte = transporte

    @property
    def pasta_arquivos(self) -> Path:
        return self._config.dados / "arquivos"

    def url_do_ano(self, ano: int) -> str:
        return f"{self._config.url_cvm}/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip"

    @property
    def url_do_cadastro(self) -> str:
        return f"{self._config.url_cvm}/CAD/DADOS/cad_cia_aberta.csv"

    async def baixar_ano(self, ano: int, anterior: Arquivo | None = None) -> Arquivo:
        """Baixa o zip do ano; com `anterior` (o arquivo da base atual), o pedido é condicional."""
        destino = self.pasta_arquivos / f"dfp_cia_aberta_{ano}.zip"
        return await self._baixar(ano, self.url_do_ano(ano), destino, lambda p: validar_zip(p, ano), anterior)

    async def baixar_cadastro(self) -> Arquivo:
        destino = self.pasta_arquivos / "cad_cia_aberta.csv"
        return await self._baixar(None, self.url_do_cadastro, destino, lambda p: None)

    async def _baixar(self, ano: int | None, url: str, destino: Path, validar, anterior: Arquivo | None = None) -> Arquivo:
        espera = ESPERA_INICIAL_S
        for tentativa in range(1, TENTATIVAS + 1):
            try:
                return await self._baixar_uma_vez(ano, url, destino, validar, anterior)
            except _Passageira as erro:
                if tentativa == TENTATIVAS:
                    raise FonteIndisponivel(f"{url}: {erro} (depois de {TENTATIVAS} tentativas)") from None
                await self._relogio.dormir(espera)
                espera *= 2
        raise AssertionError("inalcançável")

    async def _baixar_uma_vez(self, ano: int | None, url: str, destino: Path, validar, anterior: Arquivo | None) -> Arquivo:
        condicionais = _condicionais(anterior) if anterior is not None and anterior.caminho == destino else {}
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporario = destino.with_name(destino.name + ".parcial")
        prazo = self._config.prazo_download_s
        try:
            async with asyncio.timeout(prazo), httpx.AsyncClient(timeout=prazo, transport=self._transporte) as cliente:
                async with cliente.stream("GET", url, headers=condicionais) as resposta:
                    if resposta.status_code == 304 and condicionais:
                        # nada mudou: vale o arquivo anterior, confirmado agora
                        return replace(anterior, coletado_em=self._relogio.agora())
                    if resposta.status_code == 404 and ano is not None:
                        raise AnoNaoPublicado(f"a CVM não publicou o arquivo de {ano} ({url})")
                    if resposta.status_code >= 500:
                        raise _Passageira(f"status {resposta.status_code}")
                    if resposta.status_code != 200:
                        raise RespostaInesperada(f"{url}: status {resposta.status_code}")
                    resumo = hashlib.sha256()
                    tamanho = 0
                    with temporario.open("wb") as saida:
                        async for pedaco in resposta.aiter_bytes(TAMANHO_DO_PEDACO):
                            saida.write(pedaco)
                            resumo.update(pedaco)
                            tamanho += len(pedaco)
                    # Com compressão no transporte, o content-length conta os bytes comprimidos.
                    esperado = resposta.headers.get("content-length")
                    comprimido = resposta.headers.get("content-encoding", "identity") != "identity"
                    if not comprimido and esperado is not None and esperado.isdigit() and int(esperado) != tamanho:
                        raise RespostaInesperada(f"{url}: recebi {tamanho} bytes, o content-length diz {esperado}")
                    etag = resposta.headers.get("etag")
                    data_arquivo = _instante(resposta.headers.get("last-modified"))
            validar(temporario)
            os.replace(temporario, destino)
        except (httpx.TimeoutException, TimeoutError):
            raise FonteLenta(f"{url}: passou do prazo de {prazo:g} s") from None
        except httpx.TransportError as erro:
            raise _Passageira(f"falha de conexão: {type(erro).__name__}") from None
        finally:
            with contextlib.suppress(FileNotFoundError):
                temporario.unlink()
        return Arquivo(ano, url, destino, resumo.hexdigest(), etag, data_arquivo, self._relogio.agora())

    def extrair(self, caminho: Path, ano: int, sha256: str) -> Path:
        """Extrai os 7 membros para `dados/brutos/{ano}/{sha256}/`, substituindo uma extração anterior."""
        pasta = self._config.dados / "brutos" / str(ano) / sha256
        temporaria = pasta.with_name(pasta.name + ".parcial")
        shutil.rmtree(temporaria, ignore_errors=True)
        temporaria.mkdir(parents=True)
        try:
            with zipfile.ZipFile(caminho) as z:
                nomes = set(z.namelist())
                for modelo in MEMBROS:
                    nome = modelo.format(ano=ano)
                    if nome in nomes:
                        with z.open(nome) as origem, (temporaria / nome).open("wb") as saida:
                            shutil.copyfileobj(origem, saida)
            shutil.rmtree(pasta, ignore_errors=True)
            os.replace(temporaria, pasta)
        finally:
            shutil.rmtree(temporaria, ignore_errors=True)
        return pasta
