"""Os prompts do R5 e a leitura da resposta do modelo (research R2).

Os prompts recebem só a pergunta e o nome da lei, nada do gabarito nem do corpus. Ficam com versão: uma mudança vira
versão nova e refaz as transformações da técnica. A resposta passa por uma limpeza determinística (os marcadores de
Markdown, que o HyDE usou na verificação real) antes de ser guardada; o prompt não muda por causa dela.
"""

from __future__ import annotations

import re

LEI = "Código de Trânsito Brasileiro (Lei nº 9.503/1997)"
PROMPTS = {
    "r5-v1": {
        "reescrita": (
            f"Reescreva a pergunta abaixo com os termos que o {LEI} usaria para tratar do assunto, sem responder e sem "
            "acrescentar fatos. Devolva só a pergunta reescrita, em uma linha."
        ),
        "multiplas": (
            f"Escreva três formulações diferentes da pergunta abaixo, para buscar no {LEI}: uma com os termos da lei, uma "
            "mais curta, só com o núcleo do assunto, e uma que nomeie a conduta ou a infração em jogo. Sem responder. Uma "
            "por linha, sem numeração."
        ),
        "hyde": (
            f"Escreva um trecho curto, no estilo de um artigo do {LEI}, que trataria do que a pergunta abaixo pede. Não "
            "invente número de artigo, de inciso nem valor de multa. No máximo 80 palavras."
        ),
    },
}
_MARCADORES = re.compile(r"[*_#`]")
_ESPACOS = re.compile(r"\s+")
_ITEM = re.compile(r"^\s*(?:[-•*]|\d+[.)])\s+")


class ErroFormato(Exception):
    """A resposta não veio no formato pedido; a pergunta é transformada de novo uma vez."""


def mensagens(tecnica: str, versao: str, pergunta: str) -> list[dict]:
    if versao not in PROMPTS:
        raise ValueError(f"versão de prompt desconhecida: {versao} (conhecidas: {', '.join(PROMPTS)})")
    return [{"role": "user", "content": f"{PROMPTS[versao][tecnica]}\n\nPergunta: {pergunta}"}]


def limpar(texto: str) -> str:
    """Tira os marcadores de Markdown e junta os espaços; o texto continua o mesmo."""
    return _ESPACOS.sub(" ", _MARCADORES.sub("", texto)).strip()


def ler_resposta(tecnica: str, texto: str, versoes: int) -> list[str]:
    """Os textos para a busca: um na reescrita e no HyDE, `versoes` nas múltiplas (uma por linha)."""
    if tecnica == "multiplas":
        linhas = [limpar(_ITEM.sub("", linha)) for linha in texto.splitlines()]
        linhas = [linha for linha in linhas if linha]
        if len(linhas) != versoes:
            raise ErroFormato(f"vieram {len(linhas)} versões, e não {versoes}")
        return linhas
    limpo = limpar(texto)
    if not limpo:
        raise ErroFormato("a resposta veio vazia")
    return [limpo]


__all__ = ["LEI", "PROMPTS", "ErroFormato", "ler_resposta", "limpar", "mensagens"]
