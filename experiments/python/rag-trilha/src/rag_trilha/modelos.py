"""Modelos de linguagem (research R5 e R6): a porta e o adaptador LiteLLM com o OpenRouter.

- A chave vem da configuração (`Segredo`) e só é revelada na chamada; mensagens de erro passam por `_sem_chave`, e a
  exceção original não segue junto (`from None`), porque pode carregar a chave.
- O custo vem do uso devolvido pelo OpenRouter (`usage.cost`, pedido com `usage: {include: true}`), marcado
  `provedor`. Sem ele, é estimado pelos tokens e pelo preço da configuração, marcado `estimado`.
- O LiteLLM é importado só na primeira chamada real, com a tabela de preços local (o import, sem isso, busca a tabela
  na rede e pode ficar parado).
"""

from __future__ import annotations

import math
import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from rag_trilha.config import CHAVE, Configuracao, Segredo
from rag_trilha.orcamento import Custo


class ErroModelo(Exception):
    """Falha do provedor ou resposta sem texto; `custo` traz o que o provedor cobrou, quando cobrou."""

    saida = 3

    def __init__(self, mensagem: str, custo: Custo | None = None) -> None:
        super().__init__(mensagem)
        self.custo = custo


class ErroChaveAusente(Exception):
    saida = 2


@dataclass(frozen=True)
class Preco:
    entrada_por_milhao: float
    saida_por_milhao: float

    def custo(self, tokens_entrada: int, tokens_saida: int) -> float:
        return tokens_entrada * self.entrada_por_milhao / 1e6 + tokens_saida * self.saida_por_milhao / 1e6


@dataclass(frozen=True)
class RespostaModelo:
    texto: str
    custo: Custo
    truncada: bool = False  # o provedor parou no max_tokens (finish_reason "length")
    modelo: str | None = None  # o modelo que o provedor devolveu, quando vem


class Modelo(Protocol):
    nome: str

    def estimar(self, mensagens: list[dict], *, max_tokens: int) -> float: ...

    def completar(self, mensagens: list[dict], *, max_tokens: int) -> RespostaModelo: ...


def _chamar_litellm(**argumentos):
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    import litellm  # importado só aqui

    return litellm.completion(**argumentos)


def _campo(objeto: Any, nome: str, padrao=None):
    if isinstance(objeto, dict):
        return objeto.get(nome, padrao)
    return getattr(objeto, nome, padrao)


class ModeloLiteLLM:
    def __init__(
        self,
        nome: str,
        *,
        chave: Segredo,
        prazo_s: float,
        preco: Preco,
        raciocinio: dict | None = None,
        chamar: Callable[..., Any] = _chamar_litellm,
    ) -> None:
        self.nome = nome
        self.prazo_s = prazo_s
        self.preco = preco
        self.raciocinio = raciocinio
        self._chave = chave
        self._chamar = chamar

    def __repr__(self) -> str:
        return f"ModeloLiteLLM({self.nome!r})"

    def _sem_chave(self, texto: str) -> str:
        return texto.replace(self._chave.revelar(), "***")

    def estimar(self, mensagens: list[dict], *, max_tokens: int) -> float:
        """Pior caso da chamada: cerca de 3 caracteres por token na entrada e o `max_tokens` inteiro na saída."""
        caracteres = sum(len(m["content"]) for m in mensagens)
        return self.preco.custo(math.ceil(caracteres / 3), max_tokens)

    def completar(self, mensagens: list[dict], *, max_tokens: int) -> RespostaModelo:
        extra: dict = {"usage": {"include": True}}
        if self.raciocinio:
            extra["reasoning"] = self.raciocinio
        try:
            resposta = self._chamar(
                model=f"openrouter/{self.nome}",
                messages=mensagens,
                temperature=0,
                max_tokens=max_tokens,
                timeout=self.prazo_s,
                api_key=self._chave.revelar(),
                extra_body=extra,
            )
        except Exception as erro:  # noqa: BLE001 — qualquer falha do provedor vira erro de domínio
            raise ErroModelo(self._sem_chave(f"{self.nome}: {type(erro).__name__}: {erro}")) from None

        escolhas = _campo(resposta, "choices") or []
        texto = _campo(_campo(escolhas[0], "message"), "content") if escolhas else None
        fim = _campo(escolhas[0], "finish_reason") if escolhas else None
        uso = _campo(resposta, "usage")
        entrada = int(_campo(uso, "prompt_tokens", 0) or 0)
        saida = int(_campo(uso, "completion_tokens", 0) or 0)
        custo_provedor = _campo(uso, "cost")
        if isinstance(custo_provedor, (int, float)) and not isinstance(custo_provedor, bool):
            custo = Custo(usd=float(custo_provedor), tokens_entrada=entrada, tokens_saida=saida, fonte="provedor")
        else:
            custo = Custo(usd=self.preco.custo(entrada, saida), tokens_entrada=entrada, tokens_saida=saida, fonte="estimado")
        if not texto or not str(texto).strip():
            # o raciocínio conta no max_tokens: se ele gasta tudo, o texto vem vazio e a chamada é cobrada assim mesmo
            raise ErroModelo(
                f"{self.nome}: resposta vazia (fim: {fim}, {saida} de {max_tokens} tokens de saída)", custo=custo
            )
        devolvido = _campo(resposta, "model")
        return RespostaModelo(texto=str(texto), custo=custo, truncada=fim == "length",
                              modelo=str(devolvido) if devolvido else None)


def criar_modelo(definicao: dict, configuracao: Configuracao, chamar: Callable[..., Any] | None = None) -> ModeloLiteLLM:
    """O modelo de uma parte da configuração (`redator` ou `juiz`)."""
    if configuracao.chave_openrouter is None:
        raise ErroChaveAusente(f"defina {CHAVE} no .env")
    preco = Preco(**definicao["preco"])
    argumentos = {"chamar": chamar} if chamar else {}
    return ModeloLiteLLM(
        definicao["modelo"],
        chave=configuracao.chave_openrouter,
        prazo_s=configuracao.prazo_modelo_s,
        preco=preco,
        raciocinio=definicao.get("raciocinio"),
        **argumentos,
    )
