"""O índice guardado de cada modelo (research R4 e R5 do R1): vetores do corpus e das perguntas, estado e medidas.

Fica em `<dados>/vetores/<modelo com / trocado por -->/<versão do corpus>/`, com `trechos.npz`, `perguntas.npz` e
`indice.json`; o `indice.json` é copiado para `indices/<modelo>.json`, que é versionado. A rodada só lê o índice:
não vetoriza nada, então todos os modelos são comparados com a mesma busca, sem o custo de rede na latência.

Estados: `completo`, ou `incompleto` com o motivo quando a indexação falha no meio. Um índice completo com o mesmo
formato, os mesmos textos e as mesmas perguntas não é refeito, a não ser com `refazer`.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from importlib import resources
from pathlib import Path

import numpy as np

from rag_trilha.busca import Indice
from rag_trilha.conjunto import Pergunta
from rag_trilha.corpus import Corpus
from rag_trilha.embeddings import Embedding, Formato, resumo

ESQUEMA_INDICE = json.loads(resources.files("rag_trilha").joinpath("esquemas/indice.schema.json").read_text(encoding="utf-8"))
MEDIDAS = ("pico_memoria_bytes", "bytes_modelo", "trechos_cortados", "limite_tokens")
DIR_INDICES = Path("indices")


class ErroIndice(Exception):
    def __init__(self, mensagem: str, saida: int = 2) -> None:
        super().__init__(mensagem)
        self.saida = saida


def nome_da_pasta(modelo: str) -> str:
    return modelo.replace("/", "--")


def pasta_do_indice(dir_dados: Path, modelo: str, versao_corpus: str) -> Path:
    return dir_dados / "vetores" / nome_da_pasta(modelo) / versao_corpus


def _percentis(valores: list[float]) -> dict:
    if not valores:
        return {"p50": 0.0, "p95": 0.0}
    return {"p50": round(float(np.percentile(valores, 50)), 3), "p95": round(float(np.percentile(valores, 95)), 3)}


def _gravar_json(caminho: Path, dados: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    provisorio = caminho.with_suffix(".parcial")
    provisorio.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    provisorio.replace(caminho)


def _gravar_npz(caminho: Path, ids: list[str], resumos: list[str], matriz: np.ndarray) -> None:
    provisorio = caminho.with_name(caminho.stem + ".parcial.npz")
    np.savez(provisorio, ids=np.array(ids), resumos=np.array(resumos), matriz=matriz.astype(np.float32))
    provisorio.replace(caminho)


def _ler_npz(caminho: Path) -> tuple[list[str], list[str], np.ndarray] | None:
    if not caminho.is_file():
        return None
    with np.load(caminho, allow_pickle=False) as arquivo:
        return [str(i) for i in arquivo["ids"]], [str(r) for r in arquivo["resumos"]], np.asarray(arquivo["matriz"], dtype=np.float32)


def _ler_metadados(pasta: Path) -> dict | None:
    caminho = pasta / "indice.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else None


def _textos_dos_trechos(corpus: Corpus, formato: Formato) -> tuple[list[str], list[str]]:
    trechos = list(corpus.trechos.values())
    return [t.id for t in trechos], [formato.no_trecho(t.texto) for t in trechos]


def _textos_das_perguntas(perguntas: Iterable[Pergunta], formato: Formato) -> tuple[list[str], list[str]]:
    perguntas = list(perguntas)
    return [p.id for p in perguntas], [formato.na_pergunta(p.texto) for p in perguntas]


def _usd(embedding: Embedding) -> float:
    custo_fn = getattr(embedding, "custo", None)
    return float(custo_fn()["usd"]) if callable(custo_fn) else 0.0


def indice_valido(*, corpus: Corpus, perguntas: Iterable[Pergunta], modelo: str, formato: Formato, dir_dados: Path) -> dict | None:
    """Os metadados do índice guardado, se ele está completo e serve para este corpus, formato e perguntas."""
    pasta = pasta_do_indice(dir_dados, modelo, corpus.versao)
    metadados = _ler_metadados(pasta)
    if not metadados or metadados.get("estado") != "completo" or metadados.get("formato") != formato.como_dict():
        return None
    trechos, guardadas = _ler_npz(pasta / "trechos.npz"), _ler_npz(pasta / "perguntas.npz")
    if trechos is None or guardadas is None:
        return None
    ids, textos = _textos_dos_trechos(corpus, formato)
    if trechos[0] != ids or trechos[1] != [resumo(t) for t in textos]:
        return None
    ja = dict(zip(guardadas[0], guardadas[1], strict=True))
    ids_p, textos_p = _textos_das_perguntas(perguntas, formato)
    if any(ja.get(i) != resumo(t) for i, t in zip(ids_p, textos_p, strict=True)):
        return None
    return metadados


def indexar(
    *,
    corpus: Corpus,
    perguntas: Iterable[Pergunta],
    embedding: Embedding,
    formato: Formato,
    dir_dados: Path,
    dir_indices: Path = DIR_INDICES,
    cronometro: Callable[[], float] = time.perf_counter,
    agora: datetime,
    refazer: bool = False,
) -> dict:
    """Vetoriza os trechos num lote e cada pergunta numa chamada (para medir a latência), e grava o índice."""
    perguntas = list(perguntas)
    if not refazer:
        guardado = indice_valido(corpus=corpus, perguntas=perguntas, modelo=embedding.nome, formato=formato, dir_dados=dir_dados)
        if guardado is not None:
            return guardado

    pasta = pasta_do_indice(dir_dados, embedding.nome, corpus.versao)
    pasta.mkdir(parents=True, exist_ok=True)
    for antigo in ("trechos.npz", "perguntas.npz"):
        (pasta / antigo).unlink(missing_ok=True)
    dados = {
        "modelo": embedding.nome,
        "fornecedor": getattr(embedding, "fornecedor", "local"),
        "formato": formato.como_dict(),
        "versao_corpus": corpus.versao,
        "data": agora.isoformat(),
        "estado": "incompleto",
        "motivo": "indexação em andamento",
    }
    _gravar_json(pasta / "indice.json", dados)

    try:
        inicio = cronometro()
        ids, textos = _textos_dos_trechos(corpus, formato)
        # Cada texto distinto uma vez só: texto igual ganha o mesmo vetor, o empate fica exato e cai na ordem da lei
        # (sem isso, o ruído do lote, ~1e-6, decidia entre as 75 "Penalidade - multa."; verificacao-real-2026-12-23).
        distintos = list(dict.fromkeys(textos))
        vetores_distintos = np.asarray(embedding.vetorizar(distintos), dtype=np.float32)
        posicao = {texto: i for i, texto in enumerate(distintos)}
        matriz = vetores_distintos[[posicao[t] for t in textos]]
        _gravar_npz(pasta / "trechos.npz", ids, [resumo(t) for t in textos], matriz)

        ids_p, textos_p = _textos_das_perguntas(perguntas, formato)
        usd_antes_das_perguntas = _usd(embedding)
        vetores, latencias = [], []
        for texto in textos_p:
            antes = cronometro()
            vetores.append(np.asarray(embedding.vetorizar([texto]), dtype=np.float32)[0])
            latencias.append((cronometro() - antes) * 1000)
        matriz_p = np.stack(vetores) if vetores else np.zeros((0, matriz.shape[1]), dtype=np.float32)
        _gravar_npz(pasta / "perguntas.npz", ids_p, [resumo(t) for t in textos_p], matriz_p)
        tempo = cronometro() - inicio
        usd_das_perguntas = _usd(embedding) - usd_antes_das_perguntas
    except BaseException as erro:
        dados["motivo"] = f"{type(erro).__name__}: {erro}"
        _gravar_json(pasta / "indice.json", dados)
        raise

    medidas = embedding.medidas() if hasattr(embedding, "medidas") else {}
    custo_fn = getattr(embedding, "custo", None)
    custo = custo_fn() if callable(custo_fn) else {"usd": 0, "tokens_entrada": 0, "fonte": "nenhum"}
    mil = None
    if custo["fonte"] != "nenhum" and perguntas:
        # o custo de vetorizar uma pergunta na hora, para mil perguntas (o que o produto pagaria por mil consultas)
        mil = round(usd_das_perguntas / len(perguntas) * 1000, 6)
    dados.update(
        {
            "estado": "completo",
            "motivo": None,
            "dimensao": int(matriz.shape[1]),
            "trechos": len(ids),
            "textos_distintos": len(distintos),
            "bytes_trechos": (pasta / "trechos.npz").stat().st_size,
            "tempo_s": round(max(tempo, 0.0), 3),
            **{chave: medidas.get(chave) for chave in MEDIDAS},
            "latencia_pergunta_ms": _percentis(latencias),
            "custo": custo,
            "custo_mil_perguntas_usd": mil,
        }
    )
    _gravar_json(pasta / "indice.json", dados)
    _gravar_json(dir_indices / f"{nome_da_pasta(embedding.nome)}.json", dados)
    return dados


@dataclass(frozen=True)
class IndiceGuardado:
    indice: Indice
    metadados: dict
    _perguntas: dict[str, np.ndarray]

    def vetor_da_pergunta(self, pergunta: Pergunta) -> np.ndarray:
        if pergunta.id not in self._perguntas:
            raise ErroIndice(f"a pergunta {pergunta.id} não está no índice de {self.metadados['modelo']}; rode indexar --refazer")
        return self._perguntas[pergunta.id]


def carregar_indice(
    *, corpus: Corpus, perguntas: Iterable[Pergunta], modelo: str, formato: Formato, dir_dados: Path, nome_configuracao: str
) -> IndiceGuardado:
    """O índice para a rodada; recusa (saída 2) se ele falta, está incompleto ou foi feito com outro formato."""
    pasta = pasta_do_indice(dir_dados, modelo, corpus.versao)
    metadados = _ler_metadados(pasta)
    trechos, guardadas = _ler_npz(pasta / "trechos.npz"), _ler_npz(pasta / "perguntas.npz")
    if not metadados or metadados.get("estado") != "completo" or trechos is None or guardadas is None:
        raise ErroIndice(f"índice de {modelo} incompleto ou ausente; rode indexar {nome_configuracao}")
    if metadados.get("formato") != formato.como_dict():
        raise ErroIndice(f"o índice de {modelo} foi feito com outro formato; rode indexar --refazer {nome_configuracao}")
    ids, textos = _textos_dos_trechos(corpus, formato)
    if trechos[0] != ids or trechos[1] != [resumo(t) for t in textos]:
        raise ErroIndice(f"o índice de {modelo} não bate com o corpus {corpus.versao}; rode indexar --refazer {nome_configuracao}")

    vetores = {}
    for id_, r, vetor in zip(*guardadas, strict=True):
        vetores[id_] = (r, vetor)
    por_pergunta = {}
    for pergunta in perguntas:
        if pergunta.id in vetores and vetores[pergunta.id][0] == resumo(formato.na_pergunta(pergunta.texto)):
            por_pergunta[pergunta.id] = vetores[pergunta.id][1]
    ordens = [t.ordem for t in corpus.trechos.values()]
    return IndiceGuardado(indice=Indice(ids=ids, matriz=trechos[2], ordens=ordens), metadados=metadados, _perguntas=por_pergunta)
