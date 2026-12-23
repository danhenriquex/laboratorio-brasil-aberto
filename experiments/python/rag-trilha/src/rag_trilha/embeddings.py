"""Embeddings (research R3): a porta, o falso dos testes, o adaptador da `sentence-transformers` e o cache de vetores.

O cache fica em `<dados>/vetores/<modelo>/<versão do corpus>.npz`, com o id, o SHA-256 do texto e o vetor de cada
trecho. Um trecho só é recalculado se o texto mudar; outro modelo ou outra versão do corpus é outro arquivo.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Protocol

import numpy as np

from rag_trilha.busca import Indice
from rag_trilha.corpus import Corpus


class Embedding(Protocol):
    nome: str

    def vetorizar(self, textos: list[str]) -> np.ndarray:
        """Vetores normalizados (norma 1), um por linha, em float32."""


def _normalizar(matriz: np.ndarray) -> np.ndarray:
    normas = np.linalg.norm(matriz, axis=1, keepdims=True)
    normas[normas == 0] = 1.0
    return (matriz / normas).astype(np.float32)


class EmbeddingFalso:
    """Determinístico e sem rede: cada palavra soma ±1 numa posição tirada do SHA-256 dela."""

    def __init__(self, nome: str = "falso", dimensao: int = 256) -> None:
        self.nome = nome
        self.dimensao = dimensao
        self.textos_vetorizados = 0

    def vetorizar(self, textos: list[str]) -> np.ndarray:
        matriz = np.zeros((len(textos), self.dimensao), dtype=np.float64)
        for linha, texto in enumerate(textos):
            for palavra in re.findall(r"\w+", texto.lower()):
                resumo = hashlib.sha256(palavra.encode("utf-8")).digest()
                posicao = int.from_bytes(resumo[:4], "big") % self.dimensao
                matriz[linha, posicao] += 1.0 if resumo[4] % 2 == 0 else -1.0
            if not matriz[linha].any():
                matriz[linha, 0] = 1.0
        self.textos_vetorizados += len(textos)
        return _normalizar(matriz)


class EmbeddingSentenceTransformers:
    """Modelo aberto rodando na máquina, na CPU (BGE-M3 no ponto de partida; só o vetor denso)."""

    LOTE = 16
    TAMANHO_MAXIMO = 512  # os trechos são curtos; o BGE-M3 aceita 8192, mas a memória cresce com o tamanho

    def __init__(self, modelo: str, dir_modelos: Path) -> None:
        self.nome = modelo
        self._dir_modelos = dir_modelos
        self._modelo = None

    def _carregar(self):
        if self._modelo is None:
            from sentence_transformers import SentenceTransformer  # importado só quando usado

            self._dir_modelos.mkdir(parents=True, exist_ok=True)
            self._modelo = SentenceTransformer(self.nome, device="cpu", cache_folder=str(self._dir_modelos))
            self._modelo.max_seq_length = self.TAMANHO_MAXIMO
        return self._modelo

    def vetorizar(self, textos: list[str]) -> np.ndarray:
        vetores = self._carregar().encode(
            textos,
            batch_size=self.LOTE,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=len(textos) > 100,
        )
        return np.asarray(vetores, dtype=np.float32)


def criar_embedding(modelo: str, dir_dados: Path) -> Embedding:
    return EmbeddingSentenceTransformers(modelo, dir_dados / "modelos")


def _resumo(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def caminho_do_cache(dir_dados: Path, modelo: str, versao_corpus: str) -> Path:
    pasta = re.sub(r"[^a-zA-Z0-9._-]+", "__", modelo)
    return dir_dados / "vetores" / pasta / f"{versao_corpus}.npz"


def vetores_do_corpus(corpus: Corpus, embedding: Embedding, dir_dados: Path) -> Indice:
    """Os vetores de todos os trechos, na ordem do corpus, reaproveitando o cache."""
    caminho = caminho_do_cache(dir_dados, embedding.nome, corpus.versao)
    guardados: dict[str, np.ndarray] = {}
    if caminho.is_file():
        with np.load(caminho, allow_pickle=False) as arquivo:
            for resumo, vetor in zip(arquivo["resumos"], arquivo["matriz"], strict=True):
                guardados[str(resumo)] = vetor

    trechos = list(corpus.trechos.values())
    resumos = [_resumo(t.texto) for t in trechos]
    faltam = [i for i, r in enumerate(resumos) if r not in guardados]
    if faltam:
        novos = embedding.vetorizar([trechos[i].texto for i in faltam])
        for i, vetor in zip(faltam, novos, strict=True):
            guardados[resumos[i]] = vetor
    matriz = np.stack([guardados[r] for r in resumos]).astype(np.float32)

    if faltam or not caminho.is_file():
        caminho.parent.mkdir(parents=True, exist_ok=True)
        provisorio = caminho.with_name(caminho.stem + ".parcial.npz")
        np.savez(provisorio, ids=np.array([t.id for t in trechos]), resumos=np.array(resumos), matriz=matriz)
        provisorio.replace(caminho)

    return Indice(ids=[t.id for t in trechos], matriz=matriz, ordens=[t.ordem for t in trechos])
