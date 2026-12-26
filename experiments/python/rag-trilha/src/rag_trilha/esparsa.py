"""A busca esparsa do R3: o preparo do texto e o BM25 de Okapi sobre listas invertidas (research R2, R3 e R6).

O preparo é o da configuração `portuguese` da busca textual do PostgreSQL: minúsculas, as palavras vazias e o radical
do Snowball. Os números ficam. O BM25 usa o IDF do Lucene, `ln(1 + (N − df + 0,5) / (df + 0,5))`, que nunca fica
negativo, e os parâmetros do plano (`k1 = 1,2`, `b = 0,75`), fixados antes de medir.

O índice é local e não custa nada: `dados/esparso/<versão>/<nome>/indice.npz`, com o `indice.json` copiado para
`indices/esparso--<nome>.json`. Como no R1, ele só vale para os mesmos ids e os mesmos textos dos trechos.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import resources
from importlib.metadata import version
from pathlib import Path

import numpy as np
import snowballstemmer

from rag_trilha.busca import Achado
from rag_trilha.busca_config import Busca
from rag_trilha.divisao import Divisao, Trecho
from rag_trilha.embeddings import resumo

ESQUEMA_INDICE_ESPARSO = json.loads(
    resources.files("rag_trilha").joinpath("esquemas/indice-esparso.schema.json").read_text(encoding="utf-8")
)
IDF = "ln(1 + (N - df + 0.5) / (df + 0.5))"
_PALAVRA = re.compile(r"\w+")
_RADICAL = snowballstemmer.stemmer("portuguese")
_LINHAS_VAZIAS = resources.files("rag_trilha").joinpath("dados/portugues.stop").read_text(encoding="utf-8").splitlines()
PALAVRAS_VAZIAS = frozenset(linha.strip() for linha in _LINHAS_VAZIAS if linha.strip() and not linha.startswith("#"))
RADICAL = f"snowballstemmer {version('snowballstemmer')}, português"
FONTE_VAZIAS = f"PostgreSQL, src/backend/snowball/stopwords/portuguese.stop (Snowball), {len(PALAVRAS_VAZIAS)} palavras"
_PREPARO = {"nome": "portugues", "radical": RADICAL, "palavras_vazias": FONTE_VAZIAS}


class ErroEsparsa(Exception):
    saida = 2


def preparar(texto: str) -> list[str]:
    """Minúsculas, palavras por `\\w+`, sem as palavras vazias, cada uma reduzida ao radical. Os números ficam."""
    return [_RADICAL.stemWord(p) for p in _PALAVRA.findall(texto.lower()) if p not in PALAVRAS_VAZIAS]


def nome_do_indice(divisao: Divisao, busca: Busca) -> str:
    return f"{divisao.nome}--{busca.preparo}-k1-{busca.k1:g}-b-{busca.b:g}"


@dataclass(frozen=True)
class IndiceEsparso:
    nome: str
    divisao: str
    k1: float
    b: float
    ids: list[str]
    resumos: list[str]
    ordens: np.ndarray
    tamanhos: np.ndarray  # palavras de cada trecho depois do preparo
    vocabulario: dict[str, int]
    inicio: np.ndarray  # a lista da palavra j vai de inicio[j] a inicio[j + 1]
    trechos: np.ndarray
    frequencias: np.ndarray

    @property
    def idf(self) -> np.ndarray:
        n, df = len(self.ids), np.diff(self.inicio).astype(np.float64)
        return np.log(1 + (n - df + 0.5) / (df + 0.5))

    @property
    def tamanho_medio(self) -> float:
        return float(self.tamanhos.mean()) if len(self.tamanhos) else 0.0


def montar_indice(trechos: list[Trecho], *, divisao: Divisao, busca: Busca) -> IndiceEsparso:
    contagens = [Counter(preparar(t.texto)) for t in trechos]
    vocabulario = {palavra: j for j, palavra in enumerate(sorted({p for c in contagens for p in c}))}
    listas: list[list[tuple[int, int]]] = [[] for _ in vocabulario]
    for i, contagem in enumerate(contagens):
        for palavra, frequencia in contagem.items():
            listas[vocabulario[palavra]].append((i, frequencia))
    inicio = np.zeros(len(vocabulario) + 1, dtype=np.int64)
    inicio[1:] = np.cumsum([len(lista) for lista in listas])
    pares = [par for lista in listas for par in lista]
    return IndiceEsparso(
        nome=nome_do_indice(divisao, busca),
        divisao=divisao.nome,
        k1=busca.k1,
        b=busca.b,
        ids=[t.id for t in trechos],
        resumos=[resumo(t.texto) for t in trechos],
        ordens=np.array([t.ordem for t in trechos], dtype=np.int64),
        tamanhos=np.array([sum(c.values()) for c in contagens], dtype=np.float64),
        vocabulario=vocabulario,
        inicio=inicio,
        trechos=np.array([i for i, _ in pares], dtype=np.int64),
        frequencias=np.array([f for _, f in pares], dtype=np.float64),
    )


def notas(indice: IndiceEsparso, texto: str) -> np.ndarray:
    """A nota BM25 de cada trecho; a palavra repetida na pergunta conta a cada repetição, como no Lucene."""
    pontos = np.zeros(len(indice.ids), dtype=np.float64)
    medio = indice.tamanho_medio or 1.0
    idf = indice.idf
    for palavra in preparar(texto):
        j = indice.vocabulario.get(palavra)
        if j is None:
            continue
        faixa = slice(indice.inicio[j], indice.inicio[j + 1])
        quais, tf = indice.trechos[faixa], indice.frequencias[faixa]
        normal = 1 - indice.b + indice.b * indice.tamanhos[quais] / medio
        pontos[quais] += idf[j] * tf * (indice.k1 + 1) / (tf + indice.k1 * normal)
    return pontos


def buscar_esparsa(indice: IndiceEsparso, texto: str) -> list[Achado]:
    """Todos os trechos, da maior nota para a menor; empate (e os de nota zero, no fim) pela ordem no corpus."""
    pontos = notas(indice, texto)
    ordem = np.lexsort((indice.ordens, -pontos))
    return [Achado(indice.ids[i], float(pontos[i])) for i in ordem]


def tem_termo(indice: IndiceEsparso, texto: str) -> bool:
    return any(palavra in indice.vocabulario for palavra in preparar(texto))


def pasta_do_indice_esparso(dir_dados: Path, versao_corpus: str, nome: str) -> Path:
    return dir_dados / "esparso" / versao_corpus / nome


def gravar_indice_esparso(indice: IndiceEsparso, *, dir_dados: Path, dir_indices: Path, versao_corpus: str, tempo_s: float) -> dict:
    pasta = pasta_do_indice_esparso(dir_dados, versao_corpus, indice.nome)
    pasta.mkdir(parents=True, exist_ok=True)
    provisorio = pasta / "indice.tmp.npz"
    palavras = sorted(indice.vocabulario, key=indice.vocabulario.__getitem__)
    np.savez(
        provisorio, ids=np.array(indice.ids), resumos=np.array(indice.resumos), ordens=indice.ordens,
        tamanhos=indice.tamanhos, vocabulario=np.array(palavras), inicio=indice.inicio,
        trechos=indice.trechos, frequencias=indice.frequencias,
    )
    provisorio.replace(pasta / "indice.npz")
    dados = {
        "nome": indice.nome,
        "divisao": indice.divisao,
        "preparo": _PREPARO,
        "bm25": {"k1": indice.k1, "b": indice.b, "idf": IDF},
        "versao_corpus": versao_corpus,
        "data": datetime.now(UTC).isoformat(),
        "estado": "completo",
        "trechos": len(indice.ids),
        "palavras_distintas": len(indice.vocabulario),
        "tamanho_medio_palavras": round(indice.tamanho_medio, 3),
        "bytes_indice": (pasta / "indice.npz").stat().st_size,
        "tempo_s": round(tempo_s, 3),
    }
    texto = json.dumps(dados, ensure_ascii=False, indent=2) + "\n"
    (pasta / "indice.json").write_text(texto, encoding="utf-8")
    dir_indices.mkdir(parents=True, exist_ok=True)
    (dir_indices / f"esparso--{indice.nome}.json").write_text(texto, encoding="utf-8")
    return dados


def carregar_indice_esparso(
    trechos: list[Trecho], *, divisao: Divisao, busca: Busca, dir_dados: Path, versao_corpus: str, nome_configuracao: str
) -> IndiceEsparso:
    nome = nome_do_indice(divisao, busca)
    pasta = pasta_do_indice_esparso(dir_dados, versao_corpus, nome)
    ausente = ErroEsparsa(f"índice esparso {nome} incompleto ou ausente; rode indexar {nome_configuracao}")
    if not (pasta / "indice.json").is_file() or not (pasta / "indice.npz").is_file():
        raise ausente
    gravado = json.loads((pasta / "indice.json").read_text(encoding="utf-8"))
    if gravado.get("estado") != "completo":
        raise ausente
    # o nome "portugues" não muda se o radical ou as palavras vazias mudarem: o preparo gravado tem de ser o de agora (FR-005)
    if gravado.get("preparo") != _PREPARO:
        raise ErroEsparsa(
            f"índice esparso {nome} montado com outro preparo ({(gravado.get('preparo') or {}).get('radical')}); "
            f"rode indexar {nome_configuracao} --refazer"
        )
    with np.load(pasta / "indice.npz") as arquivo:
        ids, resumos = [str(i) for i in arquivo["ids"]], [str(r) for r in arquivo["resumos"]]
        if ids != [t.id for t in trechos] or resumos != [resumo(t.texto) for t in trechos]:
            raise ErroEsparsa(f"índice esparso {nome} não bate com os trechos de agora; rode indexar {nome_configuracao}")
        return IndiceEsparso(
            nome=nome, divisao=divisao.nome, k1=busca.k1, b=busca.b, ids=ids, resumos=resumos,
            ordens=np.asarray(arquivo["ordens"]), tamanhos=np.asarray(arquivo["tamanhos"]),
            vocabulario={str(p): j for j, p in enumerate(arquivo["vocabulario"])},
            inicio=np.asarray(arquivo["inicio"]), trechos=np.asarray(arquivo["trechos"]),
            frequencias=np.asarray(arquivo["frequencias"]),
        )
