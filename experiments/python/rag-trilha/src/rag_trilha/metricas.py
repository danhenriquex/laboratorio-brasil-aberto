"""Métricas da busca (research R8): recall@k dos essenciais, MRR e nDCG@k com o ganho igual ao nível.

- recall@k: essenciais entre os k primeiros ÷ total de essenciais;
- MRR: 1 ÷ a posição do primeiro essencial nos 30, ou 0;
- nDCG@k: Σ ganho ÷ log₂(posição + 1), dividido pelo mesmo cálculo na ordem ideal dos níveis marcados.

Perguntas sem essenciais ficam fora das três, com o motivo (FR-012).

No R1, o recall@30 também sai separado para as sanções (essenciais com `_dpg` no id) e para os demais, contando os
essenciais de todas as perguntas juntos (research R8 do R1).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

K_LARGO = 30
NOMES = ("recall_5", "recall_10", "recall_30", "mrr", "ndcg_10")
MOTIVO_SEM_ESSENCIAIS = "sem essenciais: fica fora das métricas de busca"


def recall(devolvidos: Sequence[str], essenciais: set[str], k: int) -> float:
    if not essenciais:
        raise ValueError("recall sem essenciais não é definido")
    return len(essenciais.intersection(devolvidos[:k])) / len(essenciais)


def mrr(devolvidos: Sequence[str], essenciais: set[str], k: int = K_LARGO) -> float:
    for posicao, id_ in enumerate(devolvidos[:k], start=1):
        if id_ in essenciais:
            return 1 / posicao
    return 0.0


def _dcg(ganhos: Iterable[int]) -> float:
    return sum(ganho / math.log2(posicao + 1) for posicao, ganho in enumerate(ganhos, start=1))


def ndcg(devolvidos: Sequence[str], ganhos: Mapping[str, int], k: int) -> float:
    ideal = _dcg(sorted(ganhos.values(), reverse=True)[:k])
    if ideal == 0:
        return 0.0
    return _dcg(ganhos.get(id_, 0) for id_ in devolvidos[:k]) / ideal


@dataclass(frozen=True)
class ResultadoDaPergunta:
    metricas: dict[str, float] | None
    motivo_exclusao: str | None = None


def metricas_da_pergunta(devolvidos: Sequence[str], *, essenciais: set[str], ganhos: Mapping[str, int]) -> ResultadoDaPergunta:
    if not essenciais:
        return ResultadoDaPergunta(None, MOTIVO_SEM_ESSENCIAIS)
    return ResultadoDaPergunta(
        {
            "recall_5": recall(devolvidos, essenciais, 5),
            "recall_10": recall(devolvidos, essenciais, 10),
            "recall_30": recall(devolvidos, essenciais, 30),
            "mrr": mrr(devolvidos, essenciais),
            "ndcg_10": ndcg(devolvidos, ganhos, 10),
        }
    )


def _media(lista: list[dict[str, float]]) -> dict:
    return {"perguntas": len(lista), **{nome: sum(m[nome] for m in lista) / len(lista) for nome in NOMES}}


def agregar(linhas: Iterable[tuple[str, str, dict | None, str | None]]) -> dict:
    """De (pergunta, tipo, métricas ou None, motivo) para o total, por tipo e as excluídas."""
    por_tipo: dict[str, list[dict]] = {}
    todas: list[dict] = []
    excluidas = []
    for pergunta, tipo, metricas, motivo in linhas:
        if metricas is None:
            excluidas.append({"pergunta": pergunta, "motivo": motivo or MOTIVO_SEM_ESSENCIAIS})
            continue
        por_tipo.setdefault(tipo, []).append(metricas)
        todas.append(metricas)
    return {
        "total": _media(todas) if todas else {"perguntas": 0},
        "por_tipo": {tipo: _media(lista) for tipo, lista in por_tipo.items()},
        "excluidas_da_busca": excluidas,
    }


def e_sancao(dispositivo: str) -> bool:
    """As penas e penalidades vêm em dispositivos gerados com `_dpg` no id (por exemplo, `art305_dpg1`)."""
    return "_dpg" in dispositivo


def sancoes_e_outros(perguntas: Iterable[tuple[Sequence[str], set[str]]], k: int = K_LARGO) -> dict:
    """De (devolvidos, essenciais) por pergunta para o recall@k agregado das sanções e dos demais essenciais."""
    contas = {"sancoes": [0, 0], "outros": [0, 0]}
    for devolvidos, essenciais in perguntas:
        primeiros = set(devolvidos[:k])
        for essencial in essenciais:
            conta = contas["sancoes" if e_sancao(essencial) else "outros"]
            conta[0] += 1
            conta[1] += essencial in primeiros
    return {
        nome: {"essenciais": total, "nos_30": achados, "recall_30": achados / total if total else None}
        for nome, (total, achados) in contas.items()
    }
