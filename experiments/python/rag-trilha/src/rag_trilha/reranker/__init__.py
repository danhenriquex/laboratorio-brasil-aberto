"""O reranker do R4: a configuração, o protocolo e o erro (specs/019-rag-reranker).

O reranker lê a pergunta e cada candidato juntos e devolve uma nota por texto. Os adaptadores reais (o `CrossEncoder`
na máquina e o rerank do OpenRouter) importam as bibliotecas só ao carregar; os testes usam o `RerankerFalso`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Protocol

from rag_trilha.orcamento import Custo

FORNECEDORES = ("local", "openrouter", "falso")
LEITURAS = ("artigo", "dispositivo")
PERGUNTAS_LIDAS = ("original", "transformada")  # R5: o que o reranker lê no lugar da pergunta
ARQUITETURAS = ("cross_encoder", "colbert")  # sem a chave, cross-encoder


class ErroReranker(Exception):
    def __init__(self, mensagem: str, saida: int = 2) -> None:
        super().__init__(mensagem)
        self.saida = saida


@dataclass(frozen=True)
class ConfigReranker:
    modelo: str
    fornecedor: str
    leitura: str
    candidatos: int
    limite_tokens: int
    preco_por_milhao: float | None = None
    teto_usd: float | None = None
    arquitetura: str | None = None  # "colbert" para o late interaction; None é o cross-encoder
    pergunta: str = "original"  # R5: a original ou o texto transformado
    reaproveitar: str | None = None  # R5: as notas de onde vêm os pares (pergunta original, artigo) já pagos

    @classmethod
    def da_configuracao(cls, bloco: dict | None) -> ConfigReranker | None:
        """O bloco `reranker` da configuração; `None` sem o bloco (a densa do R3)."""
        if bloco is None:
            return None
        if not isinstance(bloco, dict):
            raise ErroReranker("o bloco reranker precisa ser um mapa")
        modelo = bloco.get("modelo")
        if not isinstance(modelo, str) or not modelo.strip():
            raise ErroReranker("reranker.modelo é obrigatório")
        if "qwen" in modelo.lower():
            raise ErroReranker("modelos Qwen ficam fora da trilha")
        fornecedor = bloco.get("fornecedor")
        if fornecedor not in FORNECEDORES:
            raise ErroReranker(f"reranker.fornecedor precisa ser um de {', '.join(FORNECEDORES)}")
        leitura = bloco.get("leitura")
        if leitura not in LEITURAS:
            raise ErroReranker(f"reranker.leitura precisa ser {' ou '.join(LEITURAS)}")
        candidatos = bloco.get("candidatos")
        if not isinstance(candidatos, int) or isinstance(candidatos, bool) or not 1 <= candidatos <= 100:
            raise ErroReranker("reranker.candidatos precisa ser um inteiro de 1 a 100")
        limite = bloco.get("limite_tokens")
        if not isinstance(limite, int) or isinstance(limite, bool) or limite < 1:
            raise ErroReranker("reranker.limite_tokens precisa ser um inteiro maior que zero")
        preco = teto = None
        if fornecedor == "openrouter":
            preco = (bloco.get("preco") or {}).get("por_milhao")
            if not isinstance(preco, int | float) or preco < 0:
                raise ErroReranker("um reranker do openrouter precisa de preco.por_milhao, conferido no catálogo")
            teto = bloco.get("teto_usd")
            if not isinstance(teto, int | float) or teto <= 0:
                raise ErroReranker("um reranker do openrouter precisa de teto_usd maior que zero")
        arquitetura = bloco.get("arquitetura")
        if arquitetura is not None and arquitetura not in ARQUITETURAS:
            raise ErroReranker(f"reranker.arquitetura precisa ser {' ou '.join(ARQUITETURAS)}")
        if arquitetura == "colbert" and fornecedor != "local":
            raise ErroReranker("o colbert roda na máquina: use fornecedor local")
        if arquitetura == "cross_encoder":
            arquitetura = None
        pergunta = bloco.get("pergunta", "original")
        if pergunta not in PERGUNTAS_LIDAS:
            raise ErroReranker(f"reranker.pergunta precisa ser {' ou '.join(PERGUNTAS_LIDAS)}")
        reaproveitar = bloco.get("reaproveitar")
        if reaproveitar is not None and (not isinstance(reaproveitar, str) or not reaproveitar.strip()):
            raise ErroReranker("reranker.reaproveitar precisa ser o nome de uma configuração com notas")
        return cls(modelo, fornecedor, leitura, candidatos, limite, preco, teto, arquitetura, pergunta, reaproveitar)

    def como_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass(frozen=True)
class Avaliacao:
    """As notas de uma pergunta, na ordem dos textos enviados, com os cortes e o custo."""

    notas: list[float]
    cortados: list[bool]
    custo: Custo


class Reranker(Protocol):
    nome: str

    @property
    def versao(self) -> str | None:
        """A revisão do modelo aberto ou o modelo que o provedor devolveu."""
        ...

    def avaliar(self, pergunta: str, textos: list[str]) -> Avaliacao:
        """Uma nota por texto, lendo a pergunta e o texto juntos."""
        ...


__all__ = ["Avaliacao", "ConfigReranker", "ErroReranker", "Reranker"]
