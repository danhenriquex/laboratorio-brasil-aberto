"""As duas leituras do reranker e a ordem nova dos candidatos (research R1 e R2 do R4).

- **Candidatos:** os primeiros artigos da densa, na ordem do primeiro dispositivo achado (o pequeno→grande do R2).
- **Leitura do artigo:** um par por artigo, com o texto que a rodada entrega.
- **Leitura do dispositivo:** um par por dispositivo achado até o último candidato entrar; o artigo fica com a nota do
  melhor deles, a mesma regra que o pequeno→grande usa para pôr o artigo na lista.
- **Ordem nova:** só os candidatos são reordenados, de forma estável (o empate fica na ordem da densa); a cauda não muda.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from rag_trilha.busca import Achado
from rag_trilha.divisao import artigo_de


@dataclass(frozen=True)
class Par:
    id: str
    artigo: str
    texto: str


def candidatos(ordem: list[Achado], n: int) -> tuple[list[str], list[str]]:
    """Os `n` primeiros artigos e os dispositivos achados até o último deles entrar na lista."""
    artigos: list[str] = []
    achados: list[str] = []
    for achado in ordem:
        artigo = artigo_de(achado.id)
        if artigo not in artigos:
            artigos.append(artigo)
        achados.append(achado.id)
        if len(artigos) == n:
            break  # o último candidato acabou de entrar: o que vem depois a densa não usou para escolher os candidatos
    return artigos, achados


def pares(
    leitura: str,
    artigos: list[str],
    achados: list[str],
    texto_do_artigo: Mapping[str, str],
    texto_do_dispositivo: Mapping[str, str],
) -> list[Par]:
    if leitura == "artigo":
        return [Par(a, a, texto_do_artigo[a]) for a in artigos]
    if leitura == "dispositivo":
        return [Par(d, artigo_de(d), texto_do_dispositivo[d]) for d in achados]
    raise ValueError(f"leitura desconhecida: {leitura!r}")


def notas_dos_artigos(notas_dos_pares: Iterable[tuple[str, str, float]]) -> dict[str, float]:
    """A nota de cada artigo: a maior entre os pares dele (na leitura do artigo, há um par só)."""
    notas: dict[str, float] = {}
    for _id, artigo, nota in notas_dos_pares:
        notas[artigo] = max(nota, notas.get(artigo, float("-inf")))
    return notas


def reordenar(artigos: list[Achado], notas: Mapping[str, float], n: int) -> list[Achado]:
    """Os `n` primeiros pela nota do reranker, com o empate na ordem da densa; do `n + 1`-ésimo em diante, a densa."""
    topo = artigos[:n]
    faltam = [a.id for a in topo if a.id not in notas]
    if faltam:
        raise ValueError(f"sem nota do reranker para {', '.join(faltam)}")
    novos = sorted(topo, key=lambda a: -notas[a.id])  # sorted é estável: o empate fica na ordem da densa
    return [Achado(a.id, float(notas[a.id])) for a in novos] + artigos[n:]


__all__ = ["Par", "candidatos", "notas_dos_artigos", "pares", "reordenar"]
