"""A fábrica do reranker: o adaptador de cada fornecedor da configuração (os testes trocam por uma fábrica própria)."""

from __future__ import annotations

from rag_trilha.config import Configuracao
from rag_trilha.reranker import ConfigReranker, ErroReranker, Reranker


def criar_reranker(config_reranker: ConfigReranker, _config: Configuracao) -> Reranker:
    if config_reranker.fornecedor == "falso":
        from rag_trilha.reranker.falso import RerankerFalso

        return RerankerFalso(config_reranker.modelo)
    raise ErroReranker(f"o fornecedor {config_reranker.fornecedor} do reranker ainda não está implementado")


__all__ = ["criar_reranker"]
