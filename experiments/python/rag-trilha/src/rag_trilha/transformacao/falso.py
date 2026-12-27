"""O modelo falso dos testes: uma transformação fixa por técnica, reconhecida pelo prompt, sem rede."""

from __future__ import annotations

from rag_trilha.modelos import RespostaModelo
from rag_trilha.orcamento import Custo


class ModeloFalso:
    """`formato_ruim` é quantas das primeiras chamadas devolvem uma linha só, para testar o formato refeito."""

    def __init__(self, nome: str = "falso", formato_ruim: int = 0) -> None:
        self.nome = nome
        self.formato_ruim = formato_ruim
        self.chamadas: list[str] = []

    def estimar(self, mensagens: list[dict], *, max_tokens: int) -> float:
        return 0.0

    def completar(self, mensagens: list[dict], *, max_tokens: int) -> RespostaModelo:
        conteudo = mensagens[-1]["content"]
        pergunta = conteudo.rsplit("Pergunta: ", 1)[-1]
        self.chamadas.append(conteudo)
        if len(self.chamadas) <= self.formato_ruim:
            texto = pergunta
        elif "três formulações" in conteudo:
            texto = f"{pergunta} segundo a lei\nnúcleo de {pergunta.split()[0]}\ninfração de {pergunta}"
        elif "trecho curto" in conteudo:
            texto = f"**Art. [X]** É infração de trânsito: {pergunta}."
        else:
            texto = f"{pergunta}, conforme o Código de Trânsito?"
        custo = Custo(usd=0.0, tokens_entrada=len(conteudo.split()), tokens_saida=len(texto.split()), fonte="nenhum")
        return RespostaModelo(texto=texto, custo=custo)


__all__ = ["ModeloFalso"]
