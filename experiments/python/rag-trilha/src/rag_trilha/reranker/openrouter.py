"""Os rerankers comerciais pelo OpenRouter: `POST /api/v1/rerank`, pelo `httpx` (research R4, R5 e R8 do R4).

- **Ordem:** os resultados vêm ordenados pela nota, não pela ordem enviada; cada um traz o `index` do documento, e a
  nota de cada texto sai do `index` (verificação real da T002).
- **Custo:** o `usage.cost` da resposta (fonte "provedor"); sem ele, `usage.total_tokens` × preço; sem os dois, a
  estimativa pessimista de 3 caracteres por token (fonte "estimado").
- **Teto:** antes de cada chamada, o gasto das notas mais o desta sessão mais a estimativa da chamada não pode passar
  do `teto_usd` da configuração, nem o orçamento total passar de US$ 2,00. Se passaria, a chamada não sai.
- **Nova tentativa:** nos erros 429 e 5xx e na falha de rede, até 3 tentativas, com espera entre elas. Os demais
  erros (4xx) param na hora.
- **A chave** só aparece no cabeçalho; as mensagens passam por `_sem_chave`, e a exceção original não segue junto.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable

import httpx

from rag_trilha.config import Segredo
from rag_trilha.orcamento import NENHUM, Custo, Orcamento, reais
from rag_trilha.reranker import Avaliacao, ErroReranker

URL = "https://openrouter.ai/api/v1/rerank"
CARACTERES_POR_TOKEN = 3  # pior caso para o português, como no R0 e no R1
ESPERAS = (2.0, 8.0)  # segundos antes da 2ª e da 3ª tentativa
_PASSAGEIROS = (429, 500, 502, 503, 504)


def estimar(pergunta: str, textos: list[str], preco_por_milhao: float) -> tuple[int, float]:
    """Os tokens e o custo, no pior caso, de uma chamada: a pergunta conta uma vez em cada par."""
    caracteres = len(pergunta) * len(textos) + sum(len(t) for t in textos)
    tokens = math.ceil(caracteres / CARACTERES_POR_TOKEN)
    return tokens, tokens * preco_por_milhao / 1e6


class RerankerOpenRouter:
    fornecedor = "openrouter"

    def __init__(
        self,
        modelo: str,
        *,
        chave: Segredo,
        prazo_s: float,
        preco_por_milhao: float,
        teto_usd: float,
        limite_tokens: int,
        orcamento: Orcamento | None = None,
        ja_gasto: float = 0.0,
        esperar: Callable[[float], None] = time.sleep,
    ) -> None:
        self.nome = modelo
        self.prazo_s = prazo_s
        self.preco_por_milhao = preco_por_milhao
        self.teto_usd = teto_usd
        self.limite_tokens = limite_tokens
        self._chave = chave
        self._orcamento = orcamento
        self._ja_gasto = ja_gasto
        self._esperar = esperar
        self._versao: str | None = None
        self.gasto = NENHUM
        self._cliente: httpx.Client | None = None

    def __repr__(self) -> str:
        return f"RerankerOpenRouter({self.nome!r})"

    @property
    def versao(self) -> str | None:
        """O modelo que o provedor diz ter usado (ex.: `rerank-v5.0-pro`), depois da primeira chamada."""
        return self._versao

    def _sem_chave(self, texto: str) -> str:
        return texto.replace(self._chave.revelar(), "***")

    def _conferir_teto(self, estimativa: float) -> None:
        gasto = self._ja_gasto + self.gasto.usd
        if gasto + estimativa > self.teto_usd + 1e-12:
            raise ErroReranker(
                f"teto da configuração {reais(self.teto_usd)}: gasto {reais(gasto)} + próxima chamada até {reais(estimativa)}; "
                "a chamada não saiu"
            )
        if self._orcamento is not None:
            self._orcamento.verificar(self.gasto.usd + estimativa)

    def avaliar(self, pergunta: str, textos: list[str]) -> Avaliacao:
        tokens_estimados, estimativa = estimar(pergunta, textos, self.preco_por_milhao)
        self._conferir_teto(estimativa)
        cortados = [
            math.ceil((len(pergunta) + len(t)) / CARACTERES_POR_TOKEN) > self.limite_tokens for t in textos
        ]
        corpo = self._chamar({"model": self.nome, "query": pergunta, "documents": textos, "top_n": len(textos)})
        custo = self._custo(corpo.get("usage") or {}, tokens_estimados, estimativa)
        self.gasto = self.gasto.mais(custo)  # cobrado, mesmo que a resposta venha incompleta
        if isinstance(corpo.get("model"), str):
            self._versao = corpo["model"]
        notas: dict[int, float] = {}
        try:
            for resultado in corpo["results"]:
                notas[int(resultado["index"])] = float(resultado["relevance_score"])
        except (KeyError, TypeError, ValueError) as erro:
            raise ErroReranker(f"{self.nome}: resposta sem as notas ({type(erro).__name__}: {erro})", saida=3) from None
        if sorted(notas) != list(range(len(textos))):
            raise ErroReranker(f"{self.nome}: vieram {len(notas)} notas para {len(textos)} textos", saida=3)
        return Avaliacao(notas=[notas[i] for i in range(len(textos))], cortados=cortados, custo=custo)

    def _custo(self, uso: dict, tokens_estimados: int, estimativa: float) -> Custo:
        tokens = uso.get("total_tokens")
        tokens = int(tokens) if isinstance(tokens, int | float) and not isinstance(tokens, bool) else None
        cobrado = uso.get("cost")
        if isinstance(cobrado, int | float) and not isinstance(cobrado, bool):
            return Custo(usd=float(cobrado), tokens_entrada=tokens or 0, tokens_saida=0, fonte="provedor")
        if tokens is not None:
            return Custo(usd=tokens * self.preco_por_milhao / 1e6, tokens_entrada=tokens, tokens_saida=0, fonte="estimado")
        return Custo(usd=estimativa, tokens_entrada=tokens_estimados, tokens_saida=0, fonte="estimado")

    def _chamar(self, corpo: dict) -> dict:
        tentativas = len(ESPERAS) + 1
        motivo = ""
        if self._cliente is None:
            self._cliente = httpx.Client(timeout=self.prazo_s)
        for tentativa in range(tentativas):
            if tentativa:
                self._esperar(ESPERAS[tentativa - 1])
            try:
                resposta = self._cliente.post(URL, headers={"Authorization": f"Bearer {self._chave.revelar()}"}, json=corpo)
            except httpx.HTTPError as erro:
                motivo = f"{type(erro).__name__}: {erro}"
                continue
            if resposta.status_code in _PASSAGEIROS:
                motivo = f"HTTP {resposta.status_code}"
                continue
            if resposta.status_code >= 400:
                raise ErroReranker(self._sem_chave(f"{self.nome}: HTTP {resposta.status_code}: {resposta.text[:300]}"), saida=3)
            try:
                return resposta.json()
            except ValueError:
                raise ErroReranker(f"{self.nome}: a resposta não é JSON", saida=3) from None
        raise ErroReranker(self._sem_chave(f"{self.nome}: depois de {tentativas} tentativas: {motivo}"), saida=3)


__all__ = ["CARACTERES_POR_TOKEN", "ESPERAS", "URL", "RerankerOpenRouter", "estimar"]
