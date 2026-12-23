"""Orçamento do R0 (research R6): o gasto medido acumulado em `orcamento.json`, o teto total e o teto da rodada.

- Teto total (US$ 2,00): uma rodada nova é recusada se o gasto mais a estimativa dela passar do teto.
- Teto da rodada (US$ 0,50): antes de cada chamada, o gasto da rodada mais a estimativa da chamada não pode passar
  do teto; se passaria, a rodada para ali e fica incompleta. A estimativa usa o pior caso da chamada.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

ARQUIVO = Path("orcamento.json")
TETO_TOTAL_USD = 2.00
FONTES = ("provedor", "estimado", "nenhum")


def reais(valor: float) -> str:
    """Dólares com vírgula; abaixo de um centavo, com as casas que o valor pede (até 6), para não virar "0,00"."""
    if valor == 0 or abs(valor) >= 0.01:
        return f"US$ {valor:.2f}".replace(".", ",")
    texto = f"{valor:.6f}".rstrip("0")
    return f"US$ {texto}".replace(".", ",")


class ErroOrcamento(Exception):
    saida = 3


class TetoAtingido(Exception):
    pass


@dataclass(frozen=True)
class Custo:
    usd: float
    tokens_entrada: int
    tokens_saida: int
    fonte: str

    def __post_init__(self) -> None:
        if self.fonte not in FONTES:
            raise ValueError(f"fonte do custo inválida: {self.fonte!r}")
        if self.usd < 0:
            raise ValueError("custo negativo")

    def mais(self, outro: Custo) -> Custo:
        if self.fonte == "nenhum":
            fonte = outro.fonte
        elif "estimado" in (self.fonte, outro.fonte):
            fonte = "estimado"
        else:
            fonte = self.fonte
        return Custo(
            usd=self.usd + outro.usd,
            tokens_entrada=self.tokens_entrada + outro.tokens_entrada,
            tokens_saida=self.tokens_saida + outro.tokens_saida,
            fonte=fonte,
        )


NENHUM = Custo(usd=0.0, tokens_entrada=0, tokens_saida=0, fonte="nenhum")


@dataclass
class Orcamento:
    caminho: Path
    teto_total_usd: float = TETO_TOTAL_USD
    lancamentos: list[dict] = field(default_factory=list)

    @property
    def gasto_usd(self) -> float:
        return sum(l["custo_usd"] for l in self.lancamentos)

    @classmethod
    def carregar(cls, caminho: Path = ARQUIVO) -> Orcamento:
        if not caminho.is_file():
            return cls(caminho=caminho)
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        return cls(caminho=caminho, teto_total_usd=dados["teto_total_usd"], lancamentos=list(dados["lancamentos"]))

    def verificar(self, estimativa_usd: float) -> None:
        if self.gasto_usd + estimativa_usd > self.teto_total_usd + 1e-12:
            raise ErroOrcamento(
                f"gasto {reais(self.gasto_usd)} + estimativa {reais(estimativa_usd)} passa do teto {reais(self.teto_total_usd)}"
            )

    def lancar(self, rodada: str, custo: Custo) -> None:
        self.lancamentos.append(
            {
                "rodada": rodada,
                "custo_usd": custo.usd,
                "tokens_entrada": custo.tokens_entrada,
                "tokens_saida": custo.tokens_saida,
                "fonte": custo.fonte,
            }
        )
        self._gravar()

    def _gravar(self) -> None:
        dados = {"teto_total_usd": self.teto_total_usd, "gasto_usd": round(self.gasto_usd, 6), "lancamentos": self.lancamentos}
        provisorio = self.caminho.with_suffix(".parcial")
        provisorio.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        provisorio.replace(self.caminho)


class TetoDaRodada:
    def __init__(self, teto_usd: float) -> None:
        self.teto_usd = teto_usd
        self.gasto = NENHUM

    def antes(self, estimativa_usd: float) -> None:
        if self.gasto.usd + estimativa_usd > self.teto_usd + 1e-12:
            raise TetoAtingido(
                f"teto da rodada {reais(self.teto_usd)}: gasto {reais(self.gasto.usd)} + "
                f"próxima chamada até {reais(estimativa_usd)}"
            )

    def registrar(self, custo: Custo) -> None:
        self.gasto = self.gasto.mais(custo)
