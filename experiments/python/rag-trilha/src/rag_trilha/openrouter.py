"""Embeddings comerciais pelo OpenRouter (research R2 e R6 do R1): um `POST` no formato da OpenAI, pelo `httpx`.

- Lotes de 64 textos. A resposta traz o `index` de cada vetor, e a ordem segue o `index`, não a posição na lista.
- Custo: `usage.cost` quando vem (fonte "provedor"); sem ele, `usage.prompt_tokens` × preço (fonte "estimado").
- Teto: antes de cada lote, o gasto da indexação mais o pior caso do lote (caracteres ÷ 3 × preço) não pode passar
  do `teto_por_indexacao_usd`, nem o orçamento total passar dos US$ 2,00. Se passaria, o lote não sai.
- A chave só aparece no cabeçalho da chamada; as mensagens de erro passam por `_sem_chave`, e a exceção original não
  segue junto (`from None`).
"""

from __future__ import annotations

import math

import httpx
import numpy as np

from rag_trilha.config import CHAVE, Configuracao, Segredo
from rag_trilha.embeddings import _normalizar
from rag_trilha.modelos import ErroChaveAusente, ErroModelo
from rag_trilha.orcamento import NENHUM, Custo, Orcamento, TetoAtingido, TetoDaRodada

URL = "https://openrouter.ai/api/v1/embeddings"
LOTE = 64
CARACTERES_POR_TOKEN = 3  # pior caso, como no R0


class ErroConfiguracaoComercial(Exception):
    saida = 2


class EmbeddingOpenRouter:
    fornecedor = "openrouter"

    def __init__(
        self,
        nome: str,
        *,
        chave: Segredo,
        prazo_s: float,
        preco_por_milhao: float,
        teto_usd: float,
        orcamento: Orcamento | None = None,
        limite_tokens: int | None = None,
    ) -> None:
        self.nome = nome
        self.prazo_s = prazo_s
        self.preco_por_milhao = preco_por_milhao
        self._chave = chave
        self._teto = TetoDaRodada(teto_usd)
        self._orcamento = orcamento
        self.limite_tokens = limite_tokens
        self._cortados = 0

    def __repr__(self) -> str:
        return f"EmbeddingOpenRouter({self.nome!r})"

    @property
    def gasto(self) -> Custo:
        return self._teto.gasto

    def custo(self) -> dict:
        gasto = self.gasto
        return {"usd": round(gasto.usd, 8), "tokens_entrada": gasto.tokens_entrada, "fonte": gasto.fonte}

    def medidas(self) -> dict:
        """O limite de tokens do modelo (da configuração, conferido no catálogo) e quantos textos passariam dele no
        pior caso de caracteres ÷ 3. O provedor não diz se cortou; a memória e o modelo não se aplicam (FR-006)."""
        sem_limite = self.limite_tokens is None
        return {
            "limite_tokens": self.limite_tokens,
            "trechos_cortados": None if sem_limite else self._cortados,
            "pico_memoria_bytes": None,
            "bytes_modelo": None,
        }

    def _sem_chave(self, texto: str) -> str:
        return texto.replace(self._chave.revelar(), "***")

    def estimar(self, textos: list[str]) -> float:
        tokens = math.ceil(sum(len(t) for t in textos) / CARACTERES_POR_TOKEN)
        return tokens * self.preco_por_milhao / 1e6

    def vetorizar(self, textos: list[str]) -> np.ndarray:
        if self.limite_tokens is not None:
            self._cortados += sum(math.ceil(len(t) / CARACTERES_POR_TOKEN) > self.limite_tokens for t in textos)
        partes = []
        with httpx.Client(timeout=self.prazo_s) as cliente:
            for inicio in range(0, len(textos), LOTE):
                lote = textos[inicio : inicio + LOTE]
                estimativa = self.estimar(lote)
                try:
                    self._teto.antes(estimativa)
                except TetoAtingido as erro:  # o mecanismo é o da rodada do R0; aqui o teto é o da indexação
                    raise TetoAtingido(str(erro).replace("teto da rodada", "teto da indexação")) from None
                if self._orcamento is not None:
                    self._orcamento.verificar(self.gasto.usd + estimativa)
                partes.append(self._chamar(cliente, lote))
        return _normalizar(np.concatenate(partes).astype(np.float32))

    def _chamar(self, cliente: httpx.Client, lote: list[str]) -> np.ndarray:
        try:
            resposta = cliente.post(
                URL,
                headers={"Authorization": f"Bearer {self._chave.revelar()}"},
                json={"model": self.nome, "input": lote},
            )
        except httpx.HTTPError as erro:
            raise ErroModelo(self._sem_chave(f"{self.nome}: {type(erro).__name__}: {erro}")) from None
        if resposta.status_code >= 400:
            raise ErroModelo(self._sem_chave(f"{self.nome}: HTTP {resposta.status_code}: {resposta.text[:300]}"))
        try:
            corpo = resposta.json()
            dados = sorted(corpo["data"], key=lambda item: item["index"])
            vetores = np.array([item["embedding"] for item in dados], dtype=np.float32)
        except (ValueError, KeyError, TypeError) as erro:
            raise ErroModelo(self._sem_chave(f"{self.nome}: resposta sem os vetores ({type(erro).__name__}: {erro})")) from None
        uso = corpo.get("usage") or {}
        tokens = int(uso.get("prompt_tokens") or 0)
        custo_provedor = uso.get("cost")
        if isinstance(custo_provedor, (int, float)) and not isinstance(custo_provedor, bool):
            custo = Custo(usd=float(custo_provedor), tokens_entrada=tokens, tokens_saida=0, fonte="provedor")
        else:
            custo = Custo(usd=tokens * self.preco_por_milhao / 1e6, tokens_entrada=tokens, tokens_saida=0, fonte="estimado")
        self._teto.registrar(custo)  # cobrado, mesmo que a resposta venha com outro tamanho
        if len(vetores) != len(lote):
            raise ErroModelo(f"{self.nome}: pedi {len(lote)} vetores e vieram {len(vetores)}")
        return vetores


def conferir_configuracao_comercial(configuracao: dict) -> None:
    bloco = configuracao["embedding"]
    faltam = [campo for campo in ("preco", "teto_por_indexacao_usd") if not bloco.get(campo)]
    if not faltam and not (bloco["preco"] or {}).get("entrada_por_milhao"):
        faltam = ["preco.entrada_por_milhao"]
    if faltam:
        raise ErroConfiguracaoComercial(
            f"a configuração {configuracao['nome']} não tem " + ", ".join(f"embedding.{c}" for c in faltam)
        )


def criar_embedding_openrouter(configuracao: dict, config: Configuracao, orcamento: Orcamento) -> EmbeddingOpenRouter:
    conferir_configuracao_comercial(configuracao)
    if config.chave_openrouter is None:
        raise ErroChaveAusente(f"defina {CHAVE} no .env")
    bloco = configuracao["embedding"]
    return EmbeddingOpenRouter(
        bloco["modelo"],
        chave=config.chave_openrouter,
        prazo_s=config.prazo_modelo_s,
        preco_por_milhao=float(bloco["preco"]["entrada_por_milhao"]),
        teto_usd=float(bloco["teto_por_indexacao_usd"]),
        orcamento=orcamento,
        limite_tokens=int(bloco["limite_tokens"]) if bloco.get("limite_tokens") else None,
    )


__all__ = ["LOTE", "NENHUM", "URL", "EmbeddingOpenRouter", "ErroConfiguracaoComercial", "criar_embedding_openrouter"]
