"""Comparação de duas rodadas pergunta a pergunta (research R9). Lê só os arquivos gravados: nenhum modelo, nenhum vetor.

A rodada B é a nova: "ganhou" quer dizer que B foi melhor que A naquela pergunta.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from rag_trilha.estatistica import bootstrap_pareado, teste_do_sinal
from rag_trilha.metricas import NOMES

CRITERIOS = ("recall_30", "recall_10")
# o de 2.000 é a medida principal do R3 (research R7 do R3); o de 4.000, a do R2, o que 30 dispositivos entregam
ORCAMENTOS_IGUALADOS = ("2000", "4000")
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
    teste_sinal: dict = field(default_factory=dict)
    bootstrap: dict = field(default_factory=dict)
    sancoes: dict[str, tuple[dict | None, dict | None]] = field(default_factory=dict)
    contexto_igualado: dict = field(default_factory=dict)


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
    igualado: dict[str, dict[str, list[tuple[float, float]]]] = {}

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
            if la.get("orcamento") and lb.get("orcamento"):
                for orcamento in ORCAMENTOS_IGUALADOS:
                    par = (la["orcamento"][orcamento]["recall"], lb["orcamento"][orcamento]["recall"])
                    for chave in (la["tipo"], "total"):
                        igualado.setdefault(orcamento, {}).setdefault(chave, []).append(par)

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

    contagem = comparacao.contagem.get("total", {}).get("recall_30", {"ganhou": 0, "perdeu": 0, "empatou": 0})
    comparacao.teste_sinal = teste_do_sinal(**contagem)
    comparacao.bootstrap = bootstrap_pareado([b - a for a, b in valores.get("total", {}).get("recall_30", [])])
    total_a, total_b = _total_da_rodada(Path(pasta_a)), _total_da_rodada(Path(pasta_b))
    comparacao.sancoes = {nome: (total_a.get(nome), total_b.get(nome)) for nome in ("sancoes", "outros")}

    for orcamento in ORCAMENTOS_IGUALADOS:
        if orcamento in igualado:
            comparacao.contexto_igualado[orcamento] = _igualado(int(orcamento), igualado[orcamento])

    comparacao.medias = {
        chave: {nome: (sum(a for a, _ in pares) / len(pares), sum(b for _, b in pares) / len(pares)) for nome, pares in por_nome.items()}
        for chave, por_nome in valores.items()
    }
    return comparacao


def _igualado(orcamento: int, por_chave: dict[str, list[tuple[float, float]]]) -> dict:
    pares = por_chave["total"]
    contagem = {"ganhou": 0, "perdeu": 0, "empatou": 0}
    for a, b in pares:
        contagem[_resultado(a, b)] += 1
    return {
        "orcamento": orcamento,
        "medias": {chave: (sum(a for a, _ in p) / len(p), sum(b for _, b in p) / len(p)) for chave, p in por_chave.items()},
        "teste_sinal": teste_do_sinal(**contagem),
        "bootstrap": bootstrap_pareado([b - a for a, b in pares]),
    }


def _total_da_rodada(pasta: Path) -> dict:
    """As métricas totais do `rodada.json`; as rodadas do R0 não têm as sanções separadas."""
    caminho = pasta / "rodada.json"
    if not caminho.is_file():
        return {}
    rodada = json.loads(caminho.read_text(encoding="utf-8"))
    return (rodada.get("metricas") or {}).get("total") or {}


def _num(valor: float | None) -> str:
    return "—" if valor is None else f"{valor:.3f}"


def _fracao(conta: dict | None) -> str:
    if conta is None:
        return "—"
    return f"{conta['nos_30']}/{conta['essenciais']} ({_num(conta['recall_30'])})"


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
        mrr_a, mrr_b = medias["mrr"]
        linhas.append(f"  {chave}: " + "; ".join(partes) + f"; MRR {_num(mrr_a)} → {_num(mrr_b)}; nDCG@10 {_num(a)} → {_num(b)}")
    if c.teste_sinal:
        t = c.teste_sinal
        veredito = "passa do acaso" if t["passa_do_acaso"] else "não passa do acaso"
        linhas += [
            "",
            f"teste do sinal: ganhou {t['ganhou']}, perdeu {t['perdeu']}, empatou {t['empatou']}; p = {t['p']:.3f} ({veredito})",
        ]
    if c.bootstrap.get("ic95"):
        bt = c.bootstrap
        inferior, superior = bt["ic95"]
        linhas.append(
            f"intervalo de 95% da diferença média do recall@30 (B − A): {bt['diferenca_media']:+.3f} "
            f"[{inferior:+.3f}, {superior:+.3f}], bootstrap com {bt['reamostragens']} reamostragens, semente {bt['semente']}"
        )
    for ci in c.contexto_igualado.values():
        t, bt = ci["teste_sinal"], ci["bootstrap"]
        inferior, superior = bt["ic95"]
        veredito = "passa do acaso" if t["passa_do_acaso"] else "não passa do acaso"
        por_tipo = "; ".join(f"{k} {_num(a)} → {_num(b)}" for k, (a, b) in ci["medias"].items() if k != "total")
        a, b = ci["medias"]["total"]
        milhar = f"{ci['orcamento']:,}".replace(",", ".")
        linhas += [
            "",
            f"contexto igualado, recall com {milhar} caracteres (lado a lado com o recall@30 acima): {_num(a)} → {_num(b)}",
            f"  por tipo: {por_tipo}",
            f"  teste do sinal: ganhou {t['ganhou']}, perdeu {t['perdeu']}, empatou {t['empatou']}; p = {t['p']:.3f} ({veredito})",
            f"  intervalo de 95% da diferença média (B − A): {bt['diferenca_media']:+.3f} [{inferior:+.3f}, {superior:+.3f}]",
        ]
    if c.sancoes:
        for nome, rotulo in (("sancoes", "sanções (essenciais com _dpg nos 30)"), ("outros", "demais essenciais nos 30")):
            a, b = c.sancoes[nome]
            linhas.append(f"{rotulo}: {_fracao(a)} → {_fracao(b)}")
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
