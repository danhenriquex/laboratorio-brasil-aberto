"""O filtro pelas leis que alteraram o dispositivo (research R7 do S1; data-model "A consulta com filtro").

As leis saem das anotações do corpus ("Parágrafo acrescido pela Lei nº 14.071, de 13/10/2020…"). Elas fazem o papel do
filtro por vigência, que o produto vai pedir e o corpus não tem. Os dois filtros são escolhidos pela contagem, antes de
medir:
- **amplo:** a lei que alterou mais dispositivos;
- **seletivo:** a lei com a contagem mais perto de 1% dos dispositivos. No empate vale a mais recente (o maior número) e
  depois o nome.

Para cada pergunta, o banco devolve os vizinhos dentro do filtro, e a busca exata em NumPy ordena o mesmo subconjunto.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence

import numpy as np

from rag_trilha.busca import Indice, buscar

K_FILTRO = 30
FRACAO_SELETIVO = 0.01
_NORMA = re.compile(r"(Lei Complementar|Medida Provisória|Decreto-Lei|Lei|Decreto)\s+n[ºo°]\.?\s*([\d.]*\d)")
_PREFIXO = {"Lei": "lei", "Lei Complementar": "lc", "Medida Provisória": "mp", "Decreto-Lei": "decreto-lei", "Decreto": "decreto"}


def leis_da_anotacao(anotacao: str) -> list[str]:
    """As normas citadas numa anotação, na ordem, como `lei-14071`, `mp-1153` ou `lc-207`."""
    return [f"{_PREFIXO[tipo]}-{numero.replace('.', '')}" for tipo, numero in _NORMA.findall(anotacao)]


def leis_do_dispositivo(anotacoes: Iterable[str]) -> list[str]:
    return sorted({lei for anotacao in anotacoes for lei in leis_da_anotacao(anotacao)})


def contar_leis(leis_por_dispositivo: Mapping[str, Sequence[str]]) -> Counter:
    """Quantos dispositivos cada lei alterou (um dispositivo conta uma vez por lei)."""
    return Counter(lei for leis in leis_por_dispositivo.values() for lei in set(leis))


def _numero(lei: str) -> int:
    return int(lei.rsplit("-", 1)[1])


def escolher_filtros(contagem: Counter, total: int) -> dict:
    lei_ampla, n_ampla = max(contagem.items(), key=lambda item: (item[1], _numero(item[0]), item[0]))
    alvo = FRACAO_SELETIVO * total
    lei_seletiva, n_seletiva = min(contagem.items(), key=lambda item: (abs(item[1] - alvo), -_numero(item[0]), item[0]))
    return {
        "amplo": {"lei": lei_ampla, "dispositivos": n_ampla},
        "seletivo": {"lei": lei_seletiva, "dispositivos": n_seletiva},
    }


def exata_no_subconjunto(indice: Indice, vetor: np.ndarray, permitidos: set[str], k: int = K_FILTRO) -> list[str]:
    """A busca exata do R1 só entre os dispositivos do filtro, com o mesmo desempate pela ordem."""
    return [a.id for a in buscar(indice, vetor, k=len(indice.ids)) if a.id in permitidos][:k]


def registro_da_pergunta(
    pergunta: str, *, banco: Sequence[str], exato: Sequence[str], permitidos: set[str],
    notas: Mapping[str, float] | None = None, tolerancia: float = 0.0,
) -> dict:
    """Quantos vieram, se todos têm a lei, quem veio de fora e a fração dos esperados que o banco trouxe.

    Com as `notas` e a `tolerancia`, um vizinho do filtro que empata com o último esperado também conta (T007).
    """
    esperados = len(exato)
    fora = [b for b in banco if b not in permitidos]
    dentro = set(exato)
    if esperados and notas is not None and tolerancia > 0:
        fronteira = notas[exato[-1]] - tolerancia
        em_comum = sum(1 for b in dict.fromkeys(banco[:esperados]) if b in permitidos and (b in dentro or notas[b] >= fronteira))
    else:
        em_comum = len(set(banco[:esperados]) & dentro)
    return {
        "pergunta": pergunta,
        "vieram": len(banco),
        "esperados": esperados,
        "todos_com_atributo": not fora,
        "fora_do_filtro": fora,
        "vizinhos_em_comum": em_comum / esperados if esperados else 1.0,
    }


def resumir(registros: Sequence[dict]) -> dict:
    pior = min(registros, key=lambda r: (r["vizinhos_em_comum"], r["vieram"]))
    return {
        "perguntas": len(registros),
        "vieram_media": round(float(np.mean([r["vieram"] for r in registros])), 2),
        "vieram_menor": min(r["vieram"] for r in registros),
        "todos_com_atributo": all(r["todos_com_atributo"] for r in registros),
        "perguntas_com_fora_do_filtro": sum(1 for r in registros if r["fora_do_filtro"]),
        "vizinhos_em_comum_media": round(float(np.mean([r["vizinhos_em_comum"] for r in registros])), 4),
        "pior": {"pergunta": pior["pergunta"], "vizinhos_em_comum": pior["vizinhos_em_comum"], "vieram": pior["vieram"]},
    }


# --- a medição, sobre um banco já conectado e carregado (o comando `filtro` e o `juncao`) ---

K_JUNCAO = 30
FORA_DO_BANCO = (
    "o banco não junta a busca a outra tabela: a fonte (norma, versão e data da cópia) pede uma segunda consulta ao "
    "Postgres do produto, pelos ids dos vizinhos, ou a cópia dela no payload de cada vetor, refeita a cada versão nova"
)


def leis_por_trecho(trechos, corpus) -> dict[str, list[str]]:
    """As leis de cada trecho: as de todos os dispositivos que ele cobre (no S1, um trecho é um dispositivo)."""
    return {t.id: leis_do_dispositivo(a for d in t.dispositivos for a in corpus.trechos[d].alteracoes) for t in trechos}


def _percentis(valores: Sequence[float]) -> dict:
    return {"p50": round(float(np.percentile(valores, 50)), 3), "p95": round(float(np.percentile(valores, 95)), 3)}


def medir_filtro(banco, indice: Indice, vetores: Mapping[str, np.ndarray], permitidos: set[str], lei: str, *,
                 tolerancia: float, aquecimento: int, cronometro) -> list[dict]:
    """Uma variante por modo de varredura do banco; em cada uma, o registro de cada pergunta, o resumo e a latência."""
    variantes = []
    for variante in banco.variantes_do_filtro():
        primeiros = list(vetores.values())
        for i in range(aquecimento):
            banco.vizinhos_filtrados(primeiros[i % len(primeiros)], K_FILTRO, lei, variante)
        registros, latencias = [], []
        for pid, vetor in vetores.items():
            inicio = cronometro()
            achados = banco.vizinhos_filtrados(vetor, K_FILTRO, lei, variante)
            latencias.append((cronometro() - inicio) * 1000)
            notas = dict(zip(indice.ids, (indice.matriz @ np.asarray(vetor, dtype=np.float32)).tolist(), strict=True))
            exato = exata_no_subconjunto(indice, vetor, permitidos)
            registro = registro_da_pergunta(pid, banco=[a.id for a in achados], exato=exato, permitidos=permitidos,
                                            notas=notas, tolerancia=tolerancia)
            registro["vizinhos_em_comum"] = round(registro["vizinhos_em_comum"], 4)
            registros.append(registro)
        variantes.append({"nome": variante, "por_pergunta": registros, "resumo": resumir(registros),
                          "latencia_ms": _percentis(latencias)})
    return variantes


def medir_juncao(banco, vetores: Mapping[str, np.ndarray], *, aquecimento: int, cronometro) -> dict:
    """A busca com a fonte numa consulta só, contra a busca sozinha; sem junção, o que seria preciso fazer fora."""
    consulta = banco.consulta_com_fonte()
    primeiros = list(vetores.values())
    for i in range(aquecimento):
        banco.vizinhos(primeiros[i % len(primeiros)], K_JUNCAO)
        if consulta is not None:
            banco.vizinhos_com_fonte(primeiros[i % len(primeiros)], K_JUNCAO)
    por_pergunta, sem, com = [], [], []
    for pid, vetor in vetores.items():
        inicio = cronometro()
        vizinhos = [a.id for a in banco.vizinhos(vetor, K_JUNCAO)]
        sem.append((cronometro() - inicio) * 1000)
        if consulta is None:
            continue
        inicio = cronometro()
        linhas = banco.vizinhos_com_fonte(vetor, K_JUNCAO)
        com.append((cronometro() - inicio) * 1000)
        fontes = {(l["norma"], l["versao"], str(l["copiada_em"])) for l in linhas}
        norma, versao, copiada_em = min(fontes) if fontes else (None, None, None)
        por_pergunta.append({
            "pergunta": pid,
            "iguais_aos_vizinhos": [l["id"] for l in linhas] == vizinhos,
            "mesmo_conjunto": {l["id"] for l in linhas} == set(vizinhos),  # a junção reordena pela nota; o índice, nem sempre
            "fontes_distintas": len(fontes),
            "fonte": {"norma": norma, "versao": versao, "copiada_em": copiada_em},
        })
    latencia = {"sem_fonte": _percentis(sem)}
    if consulta is not None:
        latencia["com_fonte"] = _percentis(com)
    return {
        "juncao": consulta is not None,
        "consulta": consulta,
        "por_pergunta": por_pergunta,
        "latencia_ms": latencia,
        "fora_do_banco": None if consulta is not None else FORA_DO_BANCO,
    }
