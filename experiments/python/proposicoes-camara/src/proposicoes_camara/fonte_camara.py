"""Cliente da API de dados abertos da Câmara dos Deputados.

Decisões em specs/007-proposicoes-camara/research.md: R3 (endereços), R5 (busca, `X-Total-Count` e codificação),
R7 (votos sem dados pessoais), R10 (prazo e semáforo) e R12 (mapa de erros).

Uma chamada por consulta, sem nova tentativa. As mensagens de erro nunca carregam o corpo devolvido pela fonte
(FR-025). O prazo é do pedido (R10) e fica no serviço; o `timeout` do httpx, igual ao prazo, é só uma rede de
segurança para a consulta compartilhada que continua depois que um pedido desiste dela. Toda chamada passa por um
semáforo de `consultas_paralelas` (FR-031).
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable
from contextvars import ContextVar
from typing import Any
from urllib.parse import quote, urlsplit

import httpx

from proposicoes_camara import __version__
from proposicoes_camara.config import Configuracao
from proposicoes_camara.dominio import Filtros
from proposicoes_camara.erros import FonteIndisponivel, FonteLenta, NaoEncontrado, RespostaInesperada

USER_AGENT = f"laboratorio-brasil-aberto-proposicoes-camara/{__version__}"
ITENS_DA_FONTE = 100

AoMedir = Callable[[str, float], None]
AoEvento = Callable[[str, dict[str, Any]], None]

# Consultas feitas à fonte pelo pedido em curso (US6). O middleware põe uma lista nova em cada pedido; a consulta
# compartilhada herda o contexto da tarefa que a criou, então conta para o pedido que de fato a disparou.
CONSULTAS: ContextVar[list[str] | None] = ContextVar("consultas", default=None)

# Campos do deputado mantidos nos votos (FR-022). O resto (email, urlFoto, uri, uriPartido, idLegislatura) sai já
# na leitura e nunca entra na cópia guardada.
_CAMPOS_DO_DEPUTADO = ("id", "nome", "siglaPartido", "siglaUf")


def _parametros(pares: list[tuple[str, object]]) -> str:
    """Query com UTF-8 e espaço como %20 (R5; a lição do OData no E2)."""
    return "&".join(f"{nome}={quote(str(valor), safe='')}" for nome, valor in pares)


def _nao_encontrado(corpo: bytes) -> bool:
    """404 da Câmara para recurso inexistente: {"status": 404, "title": "Recurso não encontrado", "code": 6}."""
    try:
        dados = json.loads(corpo)
    except ValueError:
        return False
    return isinstance(dados, dict) and dados.get("code") == 6


class ClienteCamara:
    def __init__(
        self,
        config: Configuracao,
        cliente_http: httpx.AsyncClient | None = None,
        ao_medir: AoMedir | None = None,
        ao_evento: AoEvento | None = None,
    ) -> None:
        self._base = config.url.rstrip("/")
        self._prazo_s = config.prazo_fonte_s
        self._prazo_autor_s = config.prazo_busca_autor_s
        self._ao_medir = ao_medir
        self._ao_evento = ao_evento
        self._semaforo = asyncio.Semaphore(config.consultas_paralelas)
        self._http = cliente_http or httpx.AsyncClient(
            timeout=config.prazo_fonte_s,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            transport=httpx.AsyncHTTPTransport(retries=0),
            follow_redirects=False,
        )

    def prazo_da_busca(self, filtros: Filtros) -> float:
        """A busca por autor tem prazo próprio, maior; as demais usam o prazo comum (research.md, R14)."""
        return self._prazo_autor_s if filtros.autor is not None else self._prazo_s

    @property
    def base(self) -> str:
        return self._base

    async def fechar(self) -> None:
        await self._http.aclose()

    # --- URLs ---

    def url_busca(self, filtros: Filtros, pagina: int, itens: int) -> str:
        pares: list[tuple[str, object]] = []
        for nome, valor in (
            ("siglaTipo", filtros.tipo),
            ("numero", filtros.numero),
            ("ano", filtros.ano),
            ("keywords", filtros.palavra_chave),
            ("autor", filtros.autor),
        ):
            if valor is not None:
                pares.append((nome, valor))
        pares += [("pagina", pagina), ("itens", itens), ("ordem", "DESC"), ("ordenarPor", "id")]
        return f"{self._base}/proposicoes?{_parametros(pares)}"

    # --- chamada comum ---

    def _evento(self, recurso: str, url: str, status: int) -> None:
        """Só o caminho entra no registro: a query pode ter o nome de um autor (FR-022)."""
        if self._ao_evento is not None:
            self._ao_evento(
                "resposta que o serviço não deveria provocar",
                {"recurso": recurso, "caminho": urlsplit(url).path, "status": status},
            )

    async def _buscar(self, recurso: str, url: str, prazo_s: float | None = None) -> tuple[httpx.Response, bytes]:
        prazo_s = prazo_s or self._prazo_s
        async with self._semaforo:
            if (consultas := CONSULTAS.get()) is not None:
                consultas.append(recurso)
            inicio = time.monotonic()
            try:
                resposta = await self._http.get(url, timeout=prazo_s)
                corpo = await resposta.aread()
            except httpx.TimeoutException:
                raise FonteLenta(f"a Câmara não respondeu em {prazo_s:g} s") from None
            except httpx.TransportError:
                raise FonteIndisponivel("não foi possível conectar à Câmara") from None
            finally:
                if self._ao_medir is not None:
                    self._ao_medir(recurso, time.monotonic() - inicio)
        return resposta, corpo

    async def _dados(self, recurso: str, url: str, prazo_s: float | None = None) -> tuple[Any, httpx.Response]:
        resposta, corpo = await self._buscar(recurso, url, prazo_s)
        status = resposta.status_code
        if status >= 500 or status == 429:
            raise FonteIndisponivel(f"a Câmara respondeu com status {status}")
        if status == 404 and _nao_encontrado(corpo):
            raise NaoEncontrado("o recurso pedido não existe na Câmara")
        if status != 200:
            self._evento(recurso, url, status)
            raise RespostaInesperada(f"a Câmara respondeu com status {status}")
        try:
            envelope = json.loads(corpo)
        except ValueError:
            raise RespostaInesperada("a Câmara respondeu um conteúdo que não é JSON") from None
        if not isinstance(envelope, dict) or "dados" not in envelope:
            raise RespostaInesperada("a Câmara respondeu sem o envelope de dados esperado")
        return envelope["dados"], resposta

    async def _lista(self, recurso: str, url: str) -> tuple[list[Any], str]:
        dados, _ = await self._dados(recurso, url)
        if not isinstance(dados, list):
            raise RespostaInesperada("a Câmara respondeu algo que não é uma lista")
        return dados, url

    async def _objeto(self, recurso: str, url: str) -> tuple[dict[str, Any], str]:
        dados, _ = await self._dados(recurso, url)
        if not isinstance(dados, dict):
            raise RespostaInesperada("a Câmara respondeu algo que não é um objeto")
        return dados, url

    # --- recursos ---

    async def buscar(self, filtros: Filtros, pagina: int, itens: int = ITENS_DA_FONTE) -> tuple[tuple[list, int], str]:
        """Uma página da busca e o total (cabeçalho `X-Total-Count`, R5)."""
        url = self.url_busca(filtros, pagina, itens)
        dados, resposta = await self._dados("busca", url, self.prazo_da_busca(filtros))
        if not isinstance(dados, list):
            raise RespostaInesperada("a busca da Câmara respondeu algo que não é uma lista")
        total = resposta.headers.get("X-Total-Count", "")
        if not total.isascii() or not total.isdigit():
            raise RespostaInesperada("a busca da Câmara respondeu sem o total de resultados")
        return (dados, int(total)), url

    async def proposicao(self, id_: int) -> tuple[dict[str, Any], str]:
        return await self._objeto("proposicao", f"{self._base}/proposicoes/{id_}")

    async def autores(self, id_: int) -> tuple[list[Any], str]:
        return await self._lista("autores", f"{self._base}/proposicoes/{id_}/autores")

    async def tramitacoes(self, id_: int) -> tuple[list[Any], str]:
        return await self._lista("tramitacao", f"{self._base}/proposicoes/{id_}/tramitacoes")

    async def votacoes_da_proposicao(self, id_: int) -> tuple[list[Any], str]:
        return await self._lista("votacoes", f"{self._base}/proposicoes/{id_}/votacoes")

    async def votacao(self, id_: str) -> tuple[dict[str, Any], str]:
        return await self._objeto("votacao", f"{self._base}/votacoes/{id_}")

    async def votos(self, id_: str) -> tuple[list[Any], str]:
        votos, url = await self._lista("votos", f"{self._base}/votacoes/{id_}/votos")
        minimos = []
        for voto in votos:
            deputado = voto.get("deputado_") if isinstance(voto, dict) else None
            if not isinstance(deputado, dict):
                raise RespostaInesperada("um voto veio sem o deputado")
            minimos.append(
                {"tipoVoto": voto.get("tipoVoto"), "deputado_": {c: deputado.get(c) for c in _CAMPOS_DO_DEPUTADO}}
            )
        return minimos, url

    async def orientacoes(self, id_: str) -> tuple[list[Any], str]:
        return await self._lista("orientacoes", f"{self._base}/votacoes/{id_}/orientacoes")

    async def orgao(self, id_: int) -> tuple[dict[str, Any], str]:
        return await self._objeto("orgao", f"{self._base}/orgaos/{id_}")
