"""Dimensionamento e custo mensal das peças sempre ligadas (US3; data-model "Peça dimensionada").

Um mês tem 730 horas (a convenção das páginas de preço do GCP). Cada opção é uma soma de itens com preço por
segundo, hora ou mês, menos o que o nível gratuito cobre. Os meses cobertos pelos créditos são o menor entre o que o
valor paga e o prazo (30 dias por mês).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

HORAS_MES = 730
POR = {"segundo": HORAS_MES * 3600, "hora": HORAS_MES, "mes": 1}


def degrau(medido: float, folga: float, degraus: list[float]) -> float:
    """O menor degrau que comporta a medida mais a folga."""
    necessario = medido * (1 + folga)
    for valor in sorted(degraus):
        if valor >= necessario:
            return valor
    raise ValueError(f"{necessario:.0f} passa do maior degrau ({max(degraus)})")


@dataclass(frozen=True)
class Item:
    descricao: str
    quantidade: float
    preco_unitario: float
    por: str  # segundo, hora ou mes

    def mensal(self) -> float:
        return self.quantidade * self.preco_unitario * POR[self.por]


@dataclass
class Opcao:
    nome: str
    itens: list[Item]
    gratuito_mensal: float = 0.0
    folga: str = ""
    perde: str = ""
    configuracao: dict = field(default_factory=dict)

    def mensal(self) -> float:
        return max(sum(i.mensal() for i in self.itens) - self.gratuito_mensal, 0.0)

    def resumo(self) -> dict:
        return {
            "opcao": self.nome, "configuracao": self.configuracao, "folga": self.folga, "perde": self.perde,
            "itens": [{**vars(i), "mensal_usd": round(i.mensal(), 2)} for i in self.itens],
            "gratuito_mensal_usd": round(self.gratuito_mensal, 2), "custo_mensal_usd": round(self.mensal(), 2),
        }


def meses_cobertos(valor_usd: float, prazo_dias: int, custo_mensal: float) -> float:
    pelo_prazo = prazo_dias / 30
    if custo_mensal <= 0:
        return pelo_prazo
    return min(valor_usd / custo_mensal, pelo_prazo)


def arredondar_gib(mb: float) -> float:
    return math.ceil(mb / 1024 * 4) / 4  # quartos de GiB
