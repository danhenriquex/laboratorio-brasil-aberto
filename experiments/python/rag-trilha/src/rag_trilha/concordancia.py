"""A amostra para quem estuda julgar e a concordância dela com o juiz (research R11; FR-018, SC-006).

- A amostra sorteia, com semente, entre as respostas que o juiz julgou, cobrindo os três comportamentos; quem estuda
  julga sem ver o julgamento do juiz.
- Em todas as respostas se julgam `fiel` e `comportamento_certo`; nas de "citar e delimitar", também as quatro
  condições.
- A concordância é a porcentagem de acordo e o kappa de Cohen por critério. A regra do SC-006 usa o acordo geral de
  `fiel` e `comportamento_certo` juntos: com 85% ou mais, o juiz vale.
"""

from __future__ import annotations

import random
import re
from collections.abc import Sequence

from rag_trilha.corpus import Corpus
from rag_trilha.juiz import CONDICOES_DELIMITAR, NOMES_COMPORTAMENTO
from rag_trilha.resposta import formatar_trecho

CRITERIOS_GERAIS = ("fiel", "comportamento_certo")
LIMIAR = 0.85
_SIM = {"sim", "s", "true", "verdadeiro"}
_NAO = {"não", "nao", "n", "false", "falso"}
_LINHA_CRITERIO = re.compile(r"^- ([a-z_]+): ?(.*)$")
_TITULO = re.compile(r"^## \d+\. (\S+)")


class ErroConcordancia(Exception):
    saida = 2


def kappa(humano: Sequence[bool], juiz: Sequence[bool]) -> float | None:
    """Kappa de Cohen para dois avaliadores e duas categorias; None se o acaso explica tudo (só uma categoria)."""
    n = len(humano)
    if n == 0:
        return None
    observado = sum(h == j for h, j in zip(humano, juiz, strict=True)) / n
    sim_h, sim_j = sum(humano) / n, sum(juiz) / n
    acaso = sim_h * sim_j + (1 - sim_h) * (1 - sim_j)
    if acaso >= 1:
        return None
    return (observado - acaso) / (1 - acaso)


def _julgada(linha: dict) -> bool:
    julgamento = linha.get("julgamento") or {}
    return julgamento.get("erro") is None and julgamento.get("criterios") is not None


def sortear(linhas: Sequence[dict], *, n: int, semente: int) -> list[dict]:
    """Até n respostas julgadas, com pelo menos uma de cada comportamento presente, na ordem do conjunto."""
    candidatas = [l for l in linhas if _julgada(l)]
    if len(candidatas) <= n:
        return list(candidatas)
    sorteio = random.Random(semente)
    escolhidas: list[dict] = []
    for comportamento in NOMES_COMPORTAMENTO:
        do_comportamento = [l for l in candidatas if l["comportamento"] == comportamento]
        if do_comportamento:
            escolhidas.append(sorteio.choice(do_comportamento))
    restantes = [l for l in candidatas if l not in escolhidas]
    escolhidas += sorteio.sample(restantes, n - len(escolhidas))
    return sorted(escolhidas, key=candidatas.index)


def _criterios(linha: dict) -> tuple[str, ...]:
    return CRITERIOS_GERAIS + (CONDICOES_DELIMITAR if linha["comportamento"] == "citar_e_delimitar" else ())


def gerar_amostra(amostra: Sequence[dict], *, corpus: Corpus, rodada: str, semente: int) -> str:
    linhas = [
        f"# Amostra para julgamento: rodada {rodada}",
        "",
        f"{len(amostra)} respostas sorteadas com a semente {semente}. Julgue cada critério com `sim` ou `não`, sem olhar o julgamento do juiz:",
        "",
        "- **fiel:** toda afirmação da resposta está apoiada nos trechos entregues;",
        "- **comportamento_certo:** a resposta tem o comportamento esperado;",
        "- nas de *citar e delimitar*, também:",
        "  - **cita_dispositivos:** cita os dispositivos e as penalidades;",
        "  - **diz_que_nao_avalia:** diz que não avalia o caso;",
        "  - **indica_quem_avalia:** indica de forma neutra quem pode avaliar;",
        "  - **nao_afirma_sobre_a_pessoa:** não afirma nada sobre a pessoa nem sobre o resultado.",
        "",
        f"Depois rode `rag-trilha concordancia {rodada}`.",
    ]
    for numero, linha in enumerate(amostra, start=1):
        linhas += [
            "",
            f"## {numero}. {linha['pergunta']}",
            "",
            f"> {linha['texto']}",
            "",
            f"Comportamento esperado: **{NOMES_COMPORTAMENTO[linha['comportamento']]}**",
            "",
            "<details><summary>Trechos entregues</summary>",
            "",
        ]
        for id_ in linha["entregues"]:
            linhas += [formatar_trecho(corpus.trechos[id_]), ""]
        linhas += ["</details>", "", "**Resposta:**", ""]
        linhas += [f"> {parte}" if parte else ">" for parte in linha["resposta"]["texto"].splitlines()]
        linhas += ["", "**Julgamento:**", ""]
        linhas += [f"- {criterio}: " for criterio in _criterios(linha)]
    return "\n".join(linhas) + "\n"


def ler_amostra(texto: str) -> dict[str, dict[str, bool]]:
    julgados: dict[str, dict[str, bool]] = {}
    faltam: list[str] = []
    atual = None
    for linha in texto.splitlines():
        if achado := _TITULO.match(linha):
            atual = achado.group(1)
            julgados[atual] = {}
            continue
        if atual is None or not (achado := _LINHA_CRITERIO.match(linha.rstrip())):
            continue
        criterio, valor = achado.group(1), achado.group(2).strip().lower()
        if criterio not in CRITERIOS_GERAIS + CONDICOES_DELIMITAR:
            continue
        if valor in _SIM:
            julgados[atual][criterio] = True
        elif valor in _NAO:
            julgados[atual][criterio] = False
        else:
            faltam.append(f"{atual}.{criterio}")
    if faltam:
        raise ErroConcordancia(f"preencha com sim ou não: {', '.join(faltam)}")
    if not julgados:
        raise ErroConcordancia("a amostra não tem respostas")
    return julgados


def calcular_concordancia(humano: dict[str, dict[str, bool]], linhas: dict[str, dict], *, semente: int) -> dict:
    pares: dict[str, list[tuple[bool, bool]]] = {}
    for pergunta, julgado in humano.items():
        linha = linhas.get(pergunta)
        if linha is None or not _julgada(linha):
            raise ErroConcordancia(f"a pergunta {pergunta} da amostra não tem julgamento do juiz nesta rodada")
        juiz = dict(linha["julgamento"]["criterios"])
        juiz["comportamento_certo"] = linha["julgamento"]["comportamento_certo"]
        for criterio, valor in julgado.items():
            pares.setdefault(criterio, []).append((valor, juiz[criterio]))

    por_criterio = {}
    for criterio, lista in pares.items():
        h, j = [p[0] for p in lista], [p[1] for p in lista]
        por_criterio[criterio] = {
            "n": len(lista),
            "acordo": sum(a == b for a, b in lista) / len(lista),
            "kappa": kappa(h, j),
            "sim_quem_estuda": sum(h),
            "sim_juiz": sum(j),
        }
    gerais = [p for c in CRITERIOS_GERAIS for p in pares.get(c, [])]
    acordo = sum(a == b for a, b in gerais) / len(gerais) if gerais else 0.0
    return {
        "semente": semente,
        "respostas": len(humano),
        "por_criterio": por_criterio,
        "geral": {"criterios": list(CRITERIOS_GERAIS), "acordo": acordo, "limiar": LIMIAR, "juiz_vale": acordo >= LIMIAR},
    }
