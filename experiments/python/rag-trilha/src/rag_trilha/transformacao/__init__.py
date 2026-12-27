"""A transformação da pergunta do R5: a configuração e o erro (specs/020-rag-transformar-pergunta).

Três técnicas reescrevem a pergunta antes da busca densa: a reescrita (uma versão com os termos da lei), as múltiplas
consultas (três versões, fundidas pela RRF com a original) e o HyDE (um trecho hipotético, cujo vetor substitui o da
pergunta). O modelo é chamado uma vez por pergunta pelo comando `transformar`; as rodadas só leem o que foi guardado.
"""

from __future__ import annotations

from dataclasses import dataclass

TECNICAS = ("reescrita", "multiplas", "hyde")
VERSOES_MULTIPLAS = 3


class ErroTransformacao(Exception):
    def __init__(self, mensagem: str, saida: int = 2) -> None:
        super().__init__(mensagem)
        self.saida = saida


def _inteiro(valor) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


@dataclass(frozen=True)
class ConfigTransformacao:
    tecnica: str
    prompt: str
    modelo: str
    versoes: int
    inclui_hyde: bool = False
    k_rrf: int | None = None
    max_tokens: int = 300
    raciocinio: dict | None = None
    preco: dict | None = None
    teto_usd: float | None = None

    @property
    def nome(self) -> str:
        """O nome do arquivo de transformações: as configurações da mesma técnica dividem o mesmo arquivo."""
        hyde = "-hyde" if self.inclui_hyde else ""
        return f"{self.tecnica}{hyde}-{self.prompt}-{self.modelo.split('/')[-1]}"

    def definicao(self) -> dict:
        """O que a fábrica do modelo (a do redator e do juiz, `criar_modelo`) recebe."""
        definicao = {"modelo": self.modelo}
        if self.raciocinio is not None:
            definicao["raciocinio"] = self.raciocinio
        if self.preco is not None:
            definicao["preco"] = self.preco
        return definicao

    @classmethod
    def da_configuracao(cls, bloco: dict | None) -> ConfigTransformacao | None:
        """O bloco `transformacao`; `None` sem ele (as rodadas do R0 ao R4)."""
        if bloco is None:
            return None
        if not isinstance(bloco, dict):
            raise ErroTransformacao("o bloco transformacao precisa ser um mapa")
        tecnica = bloco.get("tecnica")
        if tecnica not in TECNICAS:
            raise ErroTransformacao(f"transformacao.tecnica precisa ser uma de {', '.join(TECNICAS)}")
        prompt = bloco.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ErroTransformacao("transformacao.prompt é obrigatório (a versão dos prompts, como r5-v1)")
        modelo = bloco.get("modelo")
        if not isinstance(modelo, str) or not modelo.strip():
            raise ErroTransformacao("transformacao.modelo é obrigatório")
        if "qwen" in modelo.lower():
            raise ErroTransformacao("modelos Qwen ficam fora da trilha")
        versoes = bloco.get("versoes", 1)
        esperado = VERSOES_MULTIPLAS if tecnica == "multiplas" else 1
        if versoes != esperado:
            raise ErroTransformacao(f"transformacao.versoes precisa ser {esperado} em {tecnica}")
        inclui_hyde = bloco.get("inclui_hyde", False)
        if not isinstance(inclui_hyde, bool) or (inclui_hyde and tecnica != "multiplas"):
            raise ErroTransformacao("transformacao.inclui_hyde só vale nas múltiplas consultas")
        k_rrf = bloco.get("k_rrf")
        if tecnica == "multiplas" and (not _inteiro(k_rrf) or k_rrf < 1):
            raise ErroTransformacao("transformacao.k_rrf é obrigatório nas múltiplas consultas (o do R3 é 60)")
        if tecnica != "multiplas" and k_rrf is not None:
            raise ErroTransformacao("transformacao.k_rrf só vale nas múltiplas consultas")
        max_tokens = bloco.get("max_tokens", 300)
        if not _inteiro(max_tokens) or max_tokens < 1:
            raise ErroTransformacao("transformacao.max_tokens precisa ser um inteiro maior que zero")
        teto = bloco.get("teto_usd")
        return cls(
            tecnica=tecnica, prompt=prompt, modelo=modelo, versoes=versoes, inclui_hyde=inclui_hyde, k_rrf=k_rrf,
            max_tokens=max_tokens, raciocinio=bloco.get("raciocinio"), preco=bloco.get("preco"),
            teto_usd=float(teto) if teto is not None else None,
        )


def conferir_configuracao(configuracao: dict) -> ConfigTransformacao | None:
    """O bloco e o que ele exige do resto da configuração."""
    config = ConfigTransformacao.da_configuracao(configuracao.get("transformacao"))
    reranker = configuracao.get("reranker") or {}
    if reranker.get("pergunta") == "transformada" and config is None:
        raise ErroTransformacao(f"a configuração {configuracao['nome']} tem reranker.pergunta: transformada sem o bloco transformacao")
    if config is not None and config.tecnica == "multiplas":
        trecho = configuracao.get("trecho")
        if not isinstance(trecho, dict) or trecho.get("entrega") != "artigo":
            raise ErroTransformacao("as múltiplas consultas fundem artigos: a configuração precisa de entrega: artigo")
    return config


__all__ = ["TECNICAS", "ConfigTransformacao", "ErroTransformacao", "conferir_configuracao"]
