"""Cliente da API de dados do Portal da Transparência.

Decisões em specs/009-portal-transparencia/research.md: R3 (endereços e páginas de 15), R5 (valores), R10 (a chave)
e R13 (mapa de erros).

- A chave só sai de `Chave` aqui, no cabeçalho `chave-api-dados`. As URLs, que entram na procedência, nunca a
  levam. Sem chave, nenhuma consulta é feita (`ServicoNaoConfigurado`).
- Um mês de transferências é lido página a página, em sequência, até a primeira página com menos de 15 itens. A
  falha de qualquer página falha o mês inteiro (FR-036).
- Toda consulta passa pelo `porteiro` (por padrão, nenhum). A US3 liga ali o limitador e o backoff (R7, R8), de
  modo que cada página e cada nova tentativa paguem a cota.
- As mensagens de erro nunca carregam o corpo devolvido pela fonte nem a chave (FR-031).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from decimal import Decimal
from typing import Any, Protocol

import httpx

from portal_transparencia import __version__
from portal_transparencia.config import Configuracao
from portal_transparencia.dominio import Consulta
from portal_transparencia.erros import (
    CredenciaisRecusadas,
    ErroDominio,
    FonteIndisponivel,
    FonteLenta,
    RespostaInesperada,
    ServicoNaoConfigurado,
)

USER_AGENT = f"laboratorio-brasil-aberto-portal-transparencia/{__version__}"
TAMANHO_DA_PAGINA = 15
MAXIMO_DE_PAGINAS = 200
CABECALHO_DA_CHAVE = "chave-api-dados"
SEM_CHAVE = "a chave da API do Portal da Transparência não está configurada (TRANSPARENCIA_API_KEY)"

# O httpx registra URLs e, em DEBUG, cabeçalhos: o registro dele fica só em WARNING (R10).
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


class Observador(Protocol):
    def consulta(self, recurso: str, resultado: str, segundos: float) -> None: ...


Chamar = Callable[[], Awaitable[Any]]


async def sem_porteiro(chamar: Chamar, *, classe: str, limite: float | None, recurso: str) -> Any:
    return await chamar()


def _retry_after(resposta: httpx.Response) -> int | None:
    valor = resposta.headers.get("Retry-After", "").strip()
    return int(valor) if valor.isdigit() else None


def _mes(mes_fonte: str) -> str:
    return f"{mes_fonte[:4]}-{mes_fonte[4:]}"


class ClienteTransparencia:
    def __init__(
        self,
        config: Configuracao,
        relogio,
        cliente_http: httpx.AsyncClient | None = None,
        observador: Observador | None = None,
        porteiro=None,
    ) -> None:
        self._base = config.url.rstrip("/")
        self._chave = config.chave
        self._relogio = relogio
        self._observador = observador
        self.porteiro = porteiro or sem_porteiro
        self._semaforo = asyncio.Semaphore(config.consultas_paralelas)
        self._paralelas = config.consultas_paralelas
        self._http = cliente_http or httpx.AsyncClient(
            timeout=config.prazo_s,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            transport=httpx.AsyncHTTPTransport(retries=0),
            follow_redirects=False,
        )

    @property
    def base(self) -> str:
        return self._base

    @property
    def chave_configurada(self) -> bool:
        return self._chave is not None

    async def fechar(self) -> None:
        await self._http.aclose()

    # --- consultas ---

    async def tipos(self, *, classe: str = "interativa", limite: float | None = None) -> tuple[list, tuple[Consulta, ...]]:
        url = f"{self._base}/despesas/tipo-transferencia"
        dados, consulta = await self._lista("tipos", url, classe, limite, parte="catálogo de tipos de transferência")
        return dados, (consulta,)

    async def transferencias(
        self, ibge: str, mes_fonte: str, *, classe: str = "interativa", limite: float | None = None
    ) -> tuple[list, tuple[Consulta, ...]]:
        """O mês inteiro, lido em ondas de páginas paralelas que crescem (1, 2, 4… até `consultas_paralelas`).

        A fonte não informa o total, então o mês acaba na primeira página com menos de 15 itens. As páginas pedidas
        além dela são descartadas: não entram nos itens nem em `consultas`, e uma falha nelas é ignorada. Ondas que
        crescem mantêm 1 consulta para o mês vazio ou de 1 página e cortam o tempo de um mês grande (research.md,
        "Decisões da implementação").
        """
        itens: list = []
        consultas: list[Consulta] = []
        proxima, tamanho = 1, 1
        while proxima <= MAXIMO_DE_PAGINAS:
            paginas = range(proxima, min(proxima + tamanho, MAXIMO_DE_PAGINAS + 1))
            respostas = await asyncio.gather(
                *(self._pagina(ibge, mes_fonte, p, classe, limite) for p in paginas), return_exceptions=True
            )
            for resposta in respostas:
                if isinstance(resposta, BaseException):
                    raise resposta  # a primeira falha antes do fim do mês, na ordem das páginas
                lote, consulta = resposta
                itens += lote
                consultas.append(consulta)
                if len(lote) < TAMANHO_DA_PAGINA:
                    return itens, tuple(consultas)
            proxima += len(paginas)
            tamanho = min(tamanho * 2, self._paralelas)
        raise RespostaInesperada(f"mais de {MAXIMO_DE_PAGINAS} páginas", parte=f"transferências de {ibge} em {_mes(mes_fonte)}")

    async def _pagina(
        self, ibge: str, mes_fonte: str, pagina: int, classe: str, limite: float | None
    ) -> tuple[list, Consulta]:
        url = f"{self._base}/despesas/transferencias?mesAno={mes_fonte}&codigoIbge={ibge}&pagina={pagina}"
        parte = f"transferências de {ibge} em {_mes(mes_fonte)}, página {pagina}"
        return await self._lista("transferencias", url, classe, limite, parte=parte)

    async def beneficio(
        self, rota: str, ibge: str, mes_fonte: str, *, classe: str = "interativa", limite: float | None = None
    ) -> tuple[list, tuple[Consulta, ...]]:
        """Só a página 1: a resposta é uma linha por município (research.md, R6)."""
        url = f"{self._base}{rota}?mesAno={mes_fonte}&codigoIbge={ibge}&pagina=1"
        parte = f"benefício {rota.strip('/')} de {ibge} em {_mes(mes_fonte)}"
        dados, consulta = await self._lista("beneficio", url, classe, limite, parte=parte, decimal=True)
        return dados, (consulta,)

    # --- chamada comum ---

    async def _lista(
        self, recurso: str, url: str, classe: str, limite: float | None, *, parte: str, decimal: bool = False
    ) -> tuple[list, Consulta]:
        if self._chave is None:
            raise ServicoNaoConfigurado(SEM_CHAVE)

        async def chamar() -> tuple[list, Consulta]:
            return await self._uma_consulta(recurso, url, decimal)

        try:
            return await self.porteiro(chamar, classe=classe, limite=limite, recurso=recurso)
        except ErroDominio as erro:
            raise erro.da_parte(parte) from None

    async def _uma_consulta(self, recurso: str, url: str, decimal: bool) -> tuple[list, Consulta]:
        async with self._semaforo:
            coletado_em = self._relogio.agora()
            inicio = time.monotonic()
            resultado = "ok"
            try:
                dados = await self._pedir(url, decimal)
            except ErroDominio as erro:
                resultado = erro.motivo or erro.tipo
                raise
            finally:
                if self._observador is not None:
                    self._observador.consulta(recurso, resultado, time.monotonic() - inicio)
        return dados, Consulta(url_fonte=url, coletado_em=coletado_em)

    async def _pedir(self, url: str, decimal: bool) -> list:
        try:
            resposta = await self._http.get(url, headers={CABECALHO_DA_CHAVE: self._chave.valor()})
        except httpx.TimeoutException:
            raise FonteLenta("a fonte não respondeu a tempo", motivo="tempo") from None
        except httpx.HTTPError:
            raise FonteIndisponivel("não foi possível conectar à fonte", motivo="conexao") from None

        status = resposta.status_code
        if status in (401, 403):
            raise CredenciaisRecusadas(f"a fonte recusou a chave do serviço (HTTP {status})")
        if status == 429:
            raise FonteIndisponivel(
                "a fonte respondeu limite excedido (HTTP 429)", motivo="limite", retry_after=_retry_after(resposta)
            )
        if status >= 500:
            raise FonteIndisponivel(f"a fonte falhou (HTTP {status})", motivo="5xx", retry_after=_retry_after(resposta))
        if status != 200:
            raise RespostaInesperada(f"a fonte respondeu HTTP {status} a um pedido que o serviço validou")

        try:
            dados = json.loads(resposta.content, parse_float=Decimal) if decimal else json.loads(resposta.content)
        except ValueError:
            raise RespostaInesperada("a fonte respondeu algo que não é JSON") from None
        if not isinstance(dados, list) or not all(isinstance(item, dict) for item in dados):
            raise RespostaInesperada("a fonte respondeu algo que não é uma lista de registros")
        return dados
