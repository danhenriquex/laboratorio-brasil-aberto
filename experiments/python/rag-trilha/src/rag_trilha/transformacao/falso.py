"""O modelo falso dos testes: uma transformação fixa por técnica, reconhecida pelo prompt, sem rede."""

from __future__ import annotations

from rag_trilha.modelos import ErroModelo, RespostaModelo
from rag_trilha.orcamento import Custo


class ModeloFalso:
    """`formato_ruim`: quantas das primeiras chamadas devolvem uma linha só, para testar o formato refeito.
    `usd_por_chamada`: o custo de cada chamada, como se viesse do provedor. `falhar_a_partir_de`: da N-ésima chamada em
    diante, o provedor responde com limite de taxa."""

    def __init__(self, nome: str = "falso", formato_ruim: int = 0, usd_por_chamada: float = 0.0,
                 falhar_a_partir_de: int | None = None) -> None:
        self.nome = nome
        self.formato_ruim = formato_ruim
        self.usd_por_chamada = usd_por_chamada
        self.falhar_a_partir_de = falhar_a_partir_de
        self.chamadas: list[str] = []

    def estimar(self, mensagens: list[dict], *, max_tokens: int) -> float:
        return self.usd_por_chamada

    def completar(self, mensagens: list[dict], *, max_tokens: int) -> RespostaModelo:
        conteudo = mensagens[-1]["content"]
        pergunta = conteudo.rsplit("Pergunta: ", 1)[-1]
        self.chamadas.append(conteudo)
        if self.falhar_a_partir_de is not None and len(self.chamadas) >= self.falhar_a_partir_de:
            raise ErroModelo(f"{self.nome}: RateLimitError: 429 limite de taxa")
        if len(self.chamadas) <= self.formato_ruim:
            texto = pergunta
        elif "três formulações" in conteudo:
            texto = f"{pergunta} segundo a lei\nnúcleo de {pergunta.split()[0]}\ninfração de {pergunta}"
        elif "trecho curto" in conteudo:
            texto = f"**Art. [X]** É infração de trânsito: {pergunta}."
        else:
            texto = f"{pergunta}, conforme o Código de Trânsito?"
        fonte = "provedor" if self.usd_por_chamada else "nenhum"
        custo = Custo(usd=self.usd_por_chamada, tokens_entrada=len(conteudo.split()), tokens_saida=len(texto.split()), fonte=fonte)
        return RespostaModelo(texto=texto, custo=custo, modelo=self.nome)


__all__ = ["ModeloFalso"]
