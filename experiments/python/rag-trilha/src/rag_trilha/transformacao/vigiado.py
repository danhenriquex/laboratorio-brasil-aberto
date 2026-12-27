"""O modelo das transformações com o teto e a nova tentativa (FR-011 e edge cases do R5).

Antes de cada chamada, o gasto até aqui mais o pior caso da chamada não pode passar do limite (o que resta do teto da
configuração e do orçamento). Um erro passageiro do provedor (limite de taxa, servidor fora, prazo) é repetido com
espera, até 3 tentativas; um erro do pedido para na hora. As mensagens já vêm sem a chave do adaptador do R0.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from rag_trilha.modelos import ErroModelo, RespostaModelo
from rag_trilha.orcamento import NENHUM, Custo, TetoAtingido, reais

ESPERAS = (2.0, 8.0)  # segundos antes da 2ª e da 3ª tentativa, como no rerank do R4
PASSAGEIROS = ("RateLimitError", "ServiceUnavailableError", "InternalServerError", "Timeout", "APIConnectionError",
               "BadGatewayError", "429", "502", "503", "504")


def _passageiro(erro: ErroModelo) -> bool:
    texto = str(erro)
    return any(marca in texto for marca in PASSAGEIROS)


class ModeloVigiado:
    def __init__(self, modelo, *, limite_usd: float | None = None, esperas: tuple[float, ...] | None = None,
                 esperar: Callable[[float], None] = time.sleep) -> None:
        self.modelo = modelo
        self.nome = modelo.nome
        self.limite_usd = limite_usd
        self.esperas = ESPERAS if esperas is None else esperas
        self.esperar = esperar
        self.gasto: Custo = NENHUM

    def estimar(self, mensagens: list[dict], *, max_tokens: int) -> float:
        return self.modelo.estimar(mensagens, max_tokens=max_tokens)

    def completar(self, mensagens: list[dict], *, max_tokens: int) -> RespostaModelo:
        tentativas = len(self.esperas) + 1
        for tentativa in range(tentativas):
            if self.limite_usd is not None:
                pior = self.modelo.estimar(mensagens, max_tokens=max_tokens)
                if self.gasto.usd + pior > self.limite_usd + 1e-12:
                    raise TetoAtingido(f"o teto de {reais(self.limite_usd)} não cabe mais uma chamada "
                                       f"(gasto {reais(self.gasto.usd)} + até {reais(pior)})")
            try:
                resposta = self.modelo.completar(mensagens, max_tokens=max_tokens)
            except ErroModelo as erro:
                if erro.custo is not None:
                    self.gasto = self.gasto.mais(erro.custo)
                if not _passageiro(erro):
                    raise
                if tentativa == tentativas - 1:
                    raise ErroModelo(f"depois de {tentativas} tentativas: {erro}") from None
                self.esperar(self.esperas[tentativa])
                continue
            self.gasto = self.gasto.mais(resposta.custo)
            return resposta
        raise AssertionError("inalcançável")


__all__ = ["ESPERAS", "ModeloVigiado"]
