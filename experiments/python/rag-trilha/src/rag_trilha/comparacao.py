"""Comparação de duas rodadas pergunta a pergunta (research R9). Lê só os arquivos gravados: nenhum modelo, nenhum vetor.

A rodada B é a nova: "ganhou" quer dizer que B foi melhor que A naquela pergunta.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from rag_trilha.metricas import NOMES

CRITERIOS = ("recall_30", "recall_10")
TOLERANCIA = 1e-9


@dataclass(frozen=True)
class Mudanca:
    pergunta: str
    tipo: str
    entraram: list[str]
    sairam: list[str]
    recall_30: tuple[float | None, float | None]
    recall_10: tuple[float | None, float | None]


@dataclass
class Comparacao:
    a: str
    b: str
    contagem: dict[str, dict[str, dict[str, int]]] = field(default_factory=dict)
    medias: dict[str, dict[str, tuple[float, float]]] = field(default_factory=dict)
    mudaram: list[Mudanca] = field(default_factory=list)
    grupos: dict[str, dict[str, tuple[bool | None, bool | None]]] = field(default_factory=dict)
    so_em_uma: list[str] = field(default_factory=list)


class ErroComparacao(Exception):
    saida = 2


def ler_linhas(pasta: Path) -> dict[str, dict]:
    arquivo = pasta / "perguntas.jsonl"
    if not arquivo.is_file():
        raise ErroComparacao(f"rodada {pasta} não encontrada (sem perguntas.jsonl)")
    linhas = {}
    for texto in arquivo.read_text(encoding="utf-8").splitlines():
        if texto.strip():
            linha = json.loads(texto)
            linhas[linha["pergunta"]] = linha
    return linhas


def _ids(linha: dict) -> list[str]:
    return [d["id"] for d in linha["devolvidos"]]


def _resultado(a: float, b: float) -> str:
    if b > a + TOLERANCIA:
        return "ganhou"
    if b < a - TOLERANCIA:
        return "perdeu"
    return "empatou"


def comparar(pasta_a: Path, pasta_b: Path) -> Comparacao:
    linhas_a, linhas_b = ler_linhas(Path(pasta_a)), ler_linhas(Path(pasta_b))
    comparacao = Comparacao(a=Path(pasta_a).name, b=Path(pasta_b).name)
    comparacao.so_em_uma = sorted(set(linhas_a) ^ set(linhas_b))
    valores: dict[str, dict[str, list[tuple[float, float]]]] = {}

    for pergunta, la in linhas_a.items():
        lb = linhas_b.get(pergunta)
        if lb is None:
            continue
        ma, mb = la.get("metricas"), lb.get("metricas")
        if ma and mb:
            for chave in (la["tipo"], "total"):
                contagem = comparacao.contagem.setdefault(
                    chave, {c: {"ganhou": 0, "perdeu": 0, "empatou": 0} for c in CRITERIOS}
                )
                for criterio in CRITERIOS:
                    contagem[criterio][_resultado(ma[criterio], mb[criterio])] += 1
                for nome in NOMES:
                    valores.setdefault(chave, {}).setdefault(nome, []).append((ma[nome], mb[nome]))

        ids_a, ids_b = _ids(la), _ids(lb)
        if ids_a != ids_b:
            comparacao.mudaram.append(
                Mudanca(
                    pergunta=pergunta,
                    tipo=la["tipo"],
                    entraram=[i for i in ids_b if i not in ids_a],
                    sairam=[i for i in ids_a if i not in ids_b],
                    recall_30=((ma or {}).get("recall_30"), (mb or {}).get("recall_30")),
                    recall_10=((ma or {}).get("recall_10"), (mb or {}).get("recall_10")),
                )
            )
        if la.get("grupo"):
            comparacao.grupos.setdefault(la["grupo"], {})[pergunta] = (
                la.get("essenciais_nos_30"),
                lb.get("essenciais_nos_30"),
            )

    comparacao.medias = {
        chave: {nome: (sum(a for a, _ in pares) / len(pares), sum(b for _, b in pares) / len(pares)) for nome, pares in por_nome.items()}
        for chave, por_nome in valores.items()
    }
    return comparacao


def _num(valor: float | None) -> str:
    return "—" if valor is None else f"{valor:.3f}"


def formatar(c: Comparacao) -> str:
    linhas = [f"A = {c.a}", f"B = {c.b}", "", "Por tipo (B contra A, pergunta a pergunta):"]
    chaves = [k for k in c.contagem if k != "total"] + (["total"] if "total" in c.contagem else [])
    for chave in chaves:
        medias = c.medias[chave]
        partes = []
        for criterio, rotulo in (("recall_30", "recall@30"), ("recall_10", "recall@10")):
            n = c.contagem[chave][criterio]
            a, b = medias[criterio]
            partes.append(f"{rotulo} {_num(a)} → {_num(b)} (ganhou {n['ganhou']}, perdeu {n['perdeu']}, empatou {n['empatou']})")
        a, b = medias["ndcg_10"]
        linhas.append(f"  {chave}: " + "; ".join(partes) + f"; nDCG@10 {_num(a)} → {_num(b)}")
    linhas += ["", f"Perguntas cuja lista mudou: {len(c.mudaram)}"]
    for m in c.mudaram:
        linhas.append(
            f"  {m.pergunta} ({m.tipo}): recall@30 {_num(m.recall_30[0])} → {_num(m.recall_30[1])}; "
            f"entraram {', '.join(m.entraram) or '—'}; saíram {', '.join(m.sairam) or '—'}"
        )
    if c.grupos:
        linhas += ["", "Grupos de variação (essenciais nos 30, A → B):"]
        for grupo, perguntas in c.grupos.items():
            linhas.append(f"  {grupo}: " + "; ".join(f"{p} {a} → {b}" for p, (a, b) in perguntas.items()))
    if c.so_em_uma:
        linhas += ["", f"Perguntas em só uma das rodadas (fora da comparação): {', '.join(c.so_em_uma)}"]
    return "\n".join(linhas)
