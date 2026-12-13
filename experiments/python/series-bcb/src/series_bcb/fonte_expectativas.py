"""Cliente do serviço OData de Expectativas de Mercado (pesquisa Focus) do Banco Central.

Decisões em specs/006-series-bcb/research.md: R8 (consulta estreita, FR-026) e R10 (mapa de erros). O serviço
nunca envia consulta malformada, então qualquer 4xx é "resposta inesperada da fonte" e fica registrado. O corpo
da fonte nunca entra na mensagem de erro (FR-013), e o `@odata.context`, que aponta para um host interno do BCB,
é ignorado.

Os parâmetros vão com espaços codificados como `%20`, e não como `+` (a forma de formulário que o
`httpx.QueryParams` usaria): numa *query* OData, o `+` não é garantidamente lido como espaço.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any
from urllib.parse import quote

import httpx

from series_bcb import __version__
from series_bcb.dominio import numero_exato
from series_bcb.config import Configuracao
from series_bcb.erros import FonteIndisponivel, FonteLenta, RespostaInesperada

USER_AGENT = f"laboratorio-brasil-aberto-series-bcb/{__version__}"
FONTE = "expectativas"
ENTIDADE = "ExpectativasMercadoAnuais"
PARAMETROS = (
    ("$filter", "(Indicador eq 'IPCA' or Indicador eq 'Selic') and baseCalculo eq 0"),
    ("$orderby", "Data desc"),
    ("$top", "40"),
    ("$select", "Indicador,Data,DataReferencia,Mediana,numeroRespondentes"),
    ("$format", "json"),
)

AoMedir = Callable[[str, float], None]
AoEvento = Callable[[str, dict[str, Any]], None]

_SEGUROS = "(),'"  # mantidos literais na consulta, como na sondagem
_DATA = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)
_ANO = re.compile(r"\d{4}", re.ASCII)


@dataclass(frozen=True)
class LinhaExpectativa:
    indicador: str  # como a fonte publica: "IPCA" ou "Selic"
    data: date  # data da pesquisa (cálculo)
    ano: str  # ano de referência
    mediana: Decimal
    respondentes: int | None


def _texto(item: dict, chave: str) -> str:
    valor = item.get(chave)
    if not isinstance(valor, str) or not valor:
        raise RespostaInesperada(f"a fonte de expectativas respondeu uma linha sem {chave}")
    return valor


def _linha(item: Any) -> LinhaExpectativa:
    if not isinstance(item, dict):
        raise RespostaInesperada("a fonte de expectativas respondeu uma linha que não é um objeto")
    data = _texto(item, "Data")
    ano = _texto(item, "DataReferencia")
    if not _DATA.fullmatch(data):
        raise RespostaInesperada("a fonte de expectativas respondeu uma data fora do formato AAAA-MM-DD")
    try:
        data_d = date.fromisoformat(data)
    except ValueError:
        raise RespostaInesperada("a fonte de expectativas respondeu uma data inexistente") from None
    if not _ANO.fullmatch(ano):
        raise RespostaInesperada("a fonte de expectativas respondeu um ano de referência fora do formato AAAA")
    mediana = item.get("Mediana")
    if isinstance(mediana, bool) or not isinstance(mediana, Decimal | int):
        raise RespostaInesperada("a fonte de expectativas respondeu uma linha sem mediana numérica")
    mediana = Decimal(mediana)
    numero_exato(mediana)
    respondentes = item.get("numeroRespondentes")
    if respondentes is not None and (isinstance(respondentes, bool) or not isinstance(respondentes, int) or respondentes < 0):
        raise RespostaInesperada("a fonte de expectativas respondeu um número de respondentes inválido")
    return LinhaExpectativa(_texto(item, "Indicador"), data_d, ano, mediana, respondentes)


class ClienteExpectativas:
    def __init__(
        self,
        config: Configuracao,
        cliente_http: httpx.AsyncClient | None = None,
        ao_medir: AoMedir | None = None,
        ao_evento: AoEvento | None = None,
    ) -> None:
        self._base = config.expectativas_url.rstrip("/")
        self._prazo_s = config.prazo_fonte_s
        self._ao_medir = ao_medir
        self._ao_evento = ao_evento
        self._http = cliente_http or httpx.AsyncClient(
            timeout=config.prazo_fonte_s,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            transport=httpx.AsyncHTTPTransport(retries=0),
            follow_redirects=False,
        )

    async def fechar(self) -> None:
        await self._http.aclose()

    def url_anuais(self) -> str:
        consulta = "&".join(f"{chave}={quote(valor, safe=_SEGUROS)}" for chave, valor in PARAMETROS)
        return f"{self._base}/{ENTIDADE}?{consulta}"

    async def anuais(self) -> tuple[list[LinhaExpectativa], str]:
        url = self.url_anuais()
        inicio = time.monotonic()
        try:
            resposta = await self._http.get(url)
            corpo = await resposta.aread()
        except httpx.TimeoutException:
            raise FonteLenta(f"a fonte de expectativas não respondeu em {self._prazo_s:g} s") from None
        except httpx.TransportError:
            raise FonteIndisponivel("não foi possível conectar à fonte de expectativas") from None
        finally:
            if self._ao_medir is not None:
                self._ao_medir(FONTE, time.monotonic() - inicio)

        status = resposta.status_code
        if status >= 500 or status == 429:
            raise FonteIndisponivel(f"a fonte de expectativas respondeu com status {status}")
        if status != 200:
            if 400 <= status < 500 and self._ao_evento is not None:
                self._ao_evento("resposta que o serviço não deveria provocar", {"fonte": FONTE, "url": url, "status": status})
            raise RespostaInesperada(f"a fonte de expectativas respondeu com status {status}")
        try:
            dados = json.loads(corpo, parse_float=Decimal)
        except ValueError:
            raise RespostaInesperada("a fonte de expectativas respondeu um conteúdo que não é JSON") from None
        valor = dados.get("value") if isinstance(dados, dict) else None
        if not isinstance(valor, list):
            raise RespostaInesperada("a fonte de expectativas respondeu sem a lista `value`")
        return [_linha(item) for item in valor], url
