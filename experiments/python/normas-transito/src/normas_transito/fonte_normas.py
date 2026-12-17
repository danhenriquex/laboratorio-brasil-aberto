"""Cliente do normas.leg.br: metadados → versão vigente → texto compilado (research R3).

O `contentUrl` dos metadados aponta para `/api/binario/{uuid}/texto`, que responde 404; o caminho público que
funciona é `/api/public/binario/{uuid}/texto`. O cliente usa só o UUID do `contentUrl` e monta o endereço.
Uma chamada por consulta, sem nova tentativa; as mensagens de erro nunca carregam o corpo da fonte.
"""

from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from normas_transito.config import Configuracao
from normas_transito.erros import FonteIndisponivel, FonteLenta, RespostaInesperada

USER_AGENT = "laboratorio-brasil-aberto/0.1"
URN_CTB = "urn:lex:br:federal:lei:1997-09-23;9503"
URL_NORMA_CTB = f"https://normas.leg.br/?urn={URN_CTB}"
_UUID = re.compile(r"/binario/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/texto$")

AoMedir = Callable[[str, float], None]


@dataclass(frozen=True)
class VersaoVigente:
    uuid: str
    url_texto: str
    url_metadados: str
    urn: str
    url_norma: str


class ClienteNormas:
    def __init__(self, config: Configuracao, ao_medir: AoMedir | None = None) -> None:
        self._base = config.url_base.rstrip("/")
        self._prazo_s = config.prazo_fonte_s
        self._ao_medir = ao_medir
        self._http = httpx.AsyncClient(
            timeout=config.prazo_fonte_s,
            headers={"User-Agent": USER_AGENT},
            transport=httpx.AsyncHTTPTransport(retries=0),
            follow_redirects=False,
        )

    async def fechar(self) -> None:
        await self._http.aclose()

    async def _get(self, recurso: str, url: str, params: dict | None = None) -> httpx.Response:
        inicio = time.monotonic()
        try:
            resposta = await asyncio.wait_for(self._http.get(url, params=params), self._prazo_s)
        except (TimeoutError, httpx.TimeoutException) as erro:
            raise FonteLenta(f"o normas.leg.br não respondeu em {self._prazo_s:g} s ({recurso})") from erro
        except httpx.HTTPError as erro:
            raise FonteIndisponivel(f"falha de conexão com o normas.leg.br ({recurso})") from erro
        finally:
            if self._ao_medir:
                self._ao_medir(recurso, time.monotonic() - inicio)
        if resposta.status_code >= 500:
            raise FonteIndisponivel(f"o normas.leg.br respondeu {resposta.status_code} ({recurso})")
        if resposta.status_code != 200:
            raise RespostaInesperada(f"o normas.leg.br respondeu {resposta.status_code} ({recurso})")
        return resposta

    async def versao_vigente(self) -> VersaoVigente:
        resposta = await self._get(
            "metadados", f"{self._base}/normas", {"urn": URN_CTB, "tipo_documento": "maior-detalhe"}
        )
        try:
            dados = resposta.json()
        except ValueError as erro:
            raise RespostaInesperada("os metadados do normas.leg.br não são JSON") from erro
        versoes = dados.get("encoding") if isinstance(dados, dict) else None
        atual = next(
            (v for v in versoes or [] if isinstance(v, dict) and v.get("version") == "Current"),
            None,
        )
        if atual is None:
            raise RespostaInesperada("os metadados do normas.leg.br não trazem a versão vigente (Current)")
        achado = _UUID.search(str(atual.get("contentUrl") or ""))
        if not achado:
            raise RespostaInesperada("o endereço do texto vigente nos metadados não tem o formato esperado")
        url_norma = dados.get("@id")
        if not (isinstance(url_norma, str) and url_norma.startswith("https://normas.leg.br/")):
            url_norma = URL_NORMA_CTB
        uuid = achado.group(1)
        return VersaoVigente(
            uuid=uuid,
            url_texto=f"{self._base}/binario/{uuid}/texto",
            url_metadados=str(resposta.request.url),
            urn=URN_CTB,
            url_norma=url_norma,
        )

    async def baixar(self, url: str) -> bytes:
        resposta = await self._get("compilacao", url)
        if not resposta.headers.get("content-type", "").lower().startswith("text/html"):
            raise RespostaInesperada("o texto compilado do normas.leg.br não veio em HTML")
        return resposta.content
