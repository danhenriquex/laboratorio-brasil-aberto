"""Em que posição ficou cada essencial, antes e depois do reranker (FR-010 do R4).

Lê só a linha da pergunta em `perguntas.jsonl`: `devolvidos` (na ordem final, com o nível de cada artigo) e, nas
rodadas com reranker, `ordem_densa` (os candidatos na ordem da densa). Fora dos candidatos, o reranker não mexe, e a
posição é a mesma da densa.
"""

from __future__ import annotations


def posicoes(linha: dict) -> list[tuple[str, int, int | None]]:
    """(artigo, posição na rodada, posição na densa) de cada essencial devolvido; a da densa é `None` sem reranker."""
    ordem_densa = linha.get("ordem_densa")
    resultado = []
    for posicao, devolvido in enumerate(linha["devolvidos"], start=1):
        if devolvido.get("nivel") != "essencial":
            continue
        if ordem_densa is None:
            densa = None
        elif devolvido["id"] in ordem_densa:
            densa = ordem_densa.index(devolvido["id"]) + 1
        else:
            densa = posicao
        resultado.append((devolvido["id"], posicao, densa))
    return resultado


def formatar_posicoes(pergunta: str, rodada: str, achados: list[tuple[str, int, int | None]]) -> list[str]:
    if not achados:
        return [f"{pergunta}  {rodada}  nenhum essencial entre os devolvidos"]
    return [
        f"{pergunta}  {rodada}  essencial {artigo} na posição {posicao}" + ("" if densa is None else f" (densa: {densa})")
        for artigo, posicao, densa in achados
    ]


__all__ = ["formatar_posicoes", "posicoes"]
