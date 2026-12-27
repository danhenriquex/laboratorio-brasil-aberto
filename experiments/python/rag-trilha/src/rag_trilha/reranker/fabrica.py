"""A fábrica do reranker: o adaptador de cada fornecedor da configuração (os testes trocam por uma fábrica própria)."""

from __future__ import annotations

from rag_trilha.config import CHAVE, Configuracao
from rag_trilha.orcamento import Orcamento
from rag_trilha.reranker import ConfigReranker, ErroReranker, Reranker


def criar_reranker(
    config_reranker: ConfigReranker, config: Configuracao, *, orcamento: Orcamento | None = None, ja_gasto: float = 0.0
) -> Reranker:
    """`orcamento` e `ja_gasto` (o que as notas já custaram) só valem para os comerciais, que conferem o teto."""
    if config_reranker.fornecedor == "local" and config_reranker.arquitetura == "colbert":
        from rag_trilha.reranker.colbert import RerankerColbert

        return RerankerColbert(config_reranker.modelo, config.dir_dados / "modelos", limite_tokens=config_reranker.limite_tokens)
    if config_reranker.fornecedor == "local":
        from rag_trilha.reranker.cross_encoder import RerankerCrossEncoder

        return RerankerCrossEncoder(config_reranker.modelo, config.dir_dados / "modelos", limite_tokens=config_reranker.limite_tokens)
    if config_reranker.fornecedor == "falso":
        from rag_trilha.reranker.falso import RerankerFalso

        return RerankerFalso(config_reranker.modelo)
    if config_reranker.fornecedor == "openrouter":
        from rag_trilha.reranker.openrouter import RerankerOpenRouter

        if config.chave_openrouter is None:
            raise ErroReranker(f"{CHAVE} ausente no .env da raiz do laboratório")
        return RerankerOpenRouter(
            config_reranker.modelo,
            chave=config.chave_openrouter,
            prazo_s=config.prazo_modelo_s,
            preco_por_milhao=config_reranker.preco_por_milhao,
            teto_usd=config_reranker.teto_usd,
            limite_tokens=config_reranker.limite_tokens,
            orcamento=orcamento,
            ja_gasto=ja_gasto,
        )
    raise ErroReranker(f"o fornecedor {config_reranker.fornecedor} do reranker ainda não está implementado")


__all__ = ["criar_reranker"]
