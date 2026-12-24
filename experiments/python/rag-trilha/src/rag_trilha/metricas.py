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


# --- R2: métricas sobre os dispositivos cobertos pelos trechos (research R3 do R2) ------------------------------------
# Cada trecho devolvido é a lista dos dispositivos que ele cobre. Um dispositivo fica na posição, em trechos, do
# primeiro trecho que o cobre, e conta uma vez só. Na divisão por dispositivo, tudo dá o mesmo que acima.


def posicoes(cobertos: Iterable[Sequence[str]]) -> dict[str, int]:
    """Dispositivo → posição (a partir de 1) do primeiro trecho que o cobre."""
    resultado: dict[str, int] = {}
    for posicao, dispositivos in enumerate(cobertos, start=1):
        for dispositivo in dispositivos:
            resultado.setdefault(dispositivo, posicao)
    return resultado


def _recall_coberto(onde: Mapping[str, int], essenciais: set[str], k: int) -> float:
    return sum(onde.get(e, k + 1) <= k for e in essenciais) / len(essenciais)


def _ndcg_coberto(cobertos: Sequence[Sequence[str]], ganhos: Mapping[str, int], k: int) -> float:
    ideal = _dcg(sorted(ganhos.values(), reverse=True)[:k])
    if ideal == 0:
        return 0.0
    vistos: set[str] = set()
    por_trecho = []
    for dispositivos in cobertos[:k]:
        novos = [d for d in dispositivos if d not in vistos]
        vistos.update(dispositivos)
        por_trecho.append(max((ganhos.get(d, 0) for d in novos), default=0))
    return _dcg(por_trecho) / ideal


def metricas_da_cobertura(
    cobertos: Sequence[Sequence[str]], *, essenciais: set[str], ganhos: Mapping[str, int]
) -> ResultadoDaPergunta:
    if not essenciais:
        return ResultadoDaPergunta(None, MOTIVO_SEM_ESSENCIAIS)
    onde = posicoes(cobertos[:K_LARGO])
    primeira = min((onde[e] for e in essenciais if e in onde), default=None)
    return ResultadoDaPergunta(
        {
            "recall_5": _recall_coberto(onde, essenciais, 5),
            "recall_10": _recall_coberto(onde, essenciais, 10),
            "recall_30": _recall_coberto(onde, essenciais, 30),
            "mrr": 1 / primeira if primeira else 0.0,
            "ndcg_10": _ndcg_coberto(cobertos, ganhos, 10),
        }
    )


def sancoes_e_outros_da_cobertura(perguntas: Iterable[tuple[Sequence[Sequence[str]], set[str]]], k: int = K_LARGO) -> dict:
    """De (trechos devolvidos com os dispositivos cobertos, essenciais) para o recall@k das sanções e dos demais."""
    return sancoes_e_outros(((list(posicoes(cobertos[:k])), essenciais) for cobertos, essenciais in perguntas), k=10**9)


# --- R2, US2: orçamento de contexto, texto entregue e citação (research R4 e R5 do R2) --------------------------------
# O recall@k favorece trechos grandes: 30 artigos entregam 5 vezes mais texto que 30 dispositivos. Com um orçamento de
# caracteres, os trechos entram na ordem da busca enquanto cabem; o primeiro que não cabe encerra a entrega.

ORCAMENTOS = (2000, 4000, 8000)


def trechos_no_orcamento(tamanhos: Sequence[int], orcamento: int) -> int:
    """Quantos trechos, na ordem, cabem inteiros no orçamento; não se pula para um menor depois do que não coube."""
    soma = 0
    for n, tamanho in enumerate(tamanhos):
        if soma + tamanho > orcamento:
            return n
        soma += tamanho
    return len(tamanhos)


def recall_no_orcamento(
    cobertos: Sequence[Sequence[str]], tamanhos: Sequence[int], essenciais: set[str], orcamento: int
) -> tuple[float, int]:
    n = trechos_no_orcamento(tamanhos, orcamento)
    achados = {d for dispositivos in cobertos[:n] for d in dispositivos}
    return len(essenciais & achados) / len(essenciais), n


def entregue(tamanhos: Sequence[int], k: int = K_LARGO) -> int:
    return sum(tamanhos[:k])


def citacao(trechos: Sequence[Sequence[tuple[str, bool]]], essenciais: set[str], k: int = K_LARGO) -> dict:
    """Para cada essencial nos k primeiros, quantos dispositivos tem o primeiro trecho que o trouxe.

    A citação é exata quando esse trecho é só o essencial, inteiro. `em_parte` conta os essenciais achados que nenhum
    dos k primeiros cobre inteiro: só um pedaço deles chegou, como no corte por tamanho fixo.
    """
    vistos: set[str] = set()
    inteiros: set[str] = set()
    dispositivos, exatos = [], 0
    for cobre in trechos[:k]:
        for dispositivo, inteiro in cobre:
            if dispositivo in essenciais and dispositivo not in vistos:
                dispositivos.append(len(cobre))
                exatos += len(cobre) == 1 and cobre[0][1]
            if inteiro:
                inteiros.add(dispositivo)
        vistos.update(d for d, _ in cobre)
    em_parte = len((vistos & essenciais) - inteiros)
    return {"achados": len(dispositivos), "exatos": exatos, "dispositivos": dispositivos, "em_parte": em_parte}


def _agregar_um(contextos: list[dict]) -> dict:
    achados = sum(c["citacao"]["achados"] for c in contextos)
    return {
        "orcamento": {str(o): sum(c["orcamento"][str(o)]["recall"] for c in contextos) / len(contextos) for o in ORCAMENTOS},
        "trechos_no_orcamento": {
            str(o): sum(c["orcamento"][str(o)]["trechos"] for c in contextos) / len(contextos) for o in ORCAMENTOS
        },
        "entregue_30_chars": sum(c["entregue_30_chars"] for c in contextos) / len(contextos),
        "citacao_exata": sum(c["citacao"]["exatos"] for c in contextos) / achados if achados else None,
        "dispositivos_por_achado": sum(sum(c["citacao"]["dispositivos"]) for c in contextos) / achados if achados else None,
        "achados_em_parte": {"achados": achados, "em_parte": sum(c["citacao"]["em_parte"] for c in contextos)},
    }


def agregar_contexto(linhas: Iterable[tuple[str, dict]]) -> dict:
    """De (tipo, contexto da pergunta) para as médias do orçamento e do texto entregue e a citação somada, por tipo e no total."""
    por_tipo: dict[str, list[dict]] = {}
    todas: list[dict] = []
    for tipo, contexto in linhas:
        por_tipo.setdefault(tipo, []).append(contexto)
        todas.append(contexto)
    if not todas:
        return {"total": {}, "por_tipo": {}}
    return {"total": _agregar_um(todas), "por_tipo": {tipo: _agregar_um(lista) for tipo, lista in por_tipo.items()}}
