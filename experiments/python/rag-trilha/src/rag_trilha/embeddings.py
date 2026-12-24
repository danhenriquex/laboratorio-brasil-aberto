"""Embeddings: a porta, o formato de cada modelo, o falso dos testes e o adaptador da `sentence-transformers`.

Os vetores guardados (o índice) ficam em `indice.py`.
"""

from __future__ import annotations

import hashlib
import re
import resource
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

MARCA = "{texto}"


class Embedding(Protocol):
    nome: str

    def vetorizar(self, textos: list[str]) -> np.ndarray:
        """Vetores normalizados (norma 1), um por linha, em float32."""


@dataclass(frozen=True)
class Formato:
    """Como o modelo quer a pergunta e o trecho (research R3 do R1): só `{texto}` é trocado, nada mais é interpretado."""

    pergunta: str = MARCA
    trecho: str = MARCA

    @classmethod
    def da_configuracao(cls, bloco: dict | None) -> Formato:
        bloco = bloco or {}
        formato = cls(pergunta=bloco.get("pergunta", MARCA), trecho=bloco.get("trecho", MARCA))
        for parte in ("pergunta", "trecho"):
            if MARCA not in getattr(formato, parte):
                raise ValueError(f"o formato de {parte} precisa ter {MARCA}")
        return formato

    def na_pergunta(self, texto: str) -> str:
        return self.pergunta.replace(MARCA, texto)

    def no_trecho(self, texto: str) -> str:
        return self.trecho.replace(MARCA, texto)

    def como_dict(self) -> dict:
        return {"pergunta": self.pergunta, "trecho": self.trecho}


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
        self._cortados = 0

    def _carregar(self):
        if self._modelo is None:
            from sentence_transformers import SentenceTransformer  # importado só quando usado

            self._dir_modelos.mkdir(parents=True, exist_ok=True)
            self._modelo = SentenceTransformer(self.nome, device="cpu", cache_folder=str(self._dir_modelos))
            self._modelo.max_seq_length = self.TAMANHO_MAXIMO
        return self._modelo

    def vetorizar(self, textos: list[str]) -> np.ndarray:
        modelo = self._carregar()
        self._cortados += sum(len(ids) > self.TAMANHO_MAXIMO for ids in modelo.tokenizer(textos)["input_ids"])
        vetores = modelo.encode(
            textos,
            batch_size=self.LOTE,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=len(textos) > 100,
        )
        return np.asarray(vetores, dtype=np.float32)

    def medidas(self) -> dict:
        """Pico de memória do processo, tamanho do modelo em disco e textos cortados pelo limite (research R5 do R1)."""
        pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform != "darwin":
            pico *= 1024  # no Linux vem em KB; no macOS, em bytes
        pasta = self._dir_modelos / ("models--" + self.nome.replace("/", "--"))
        tamanho = None
        if pasta.is_dir():
            # no cache do Hugging Face, os arquivos do modelo são links para blobs (às vezes numa pasta compartilhada)
            arquivos = {f.resolve() for f in (pasta / "snapshots").rglob("*") if f.is_file()}
            tamanho = sum(f.stat().st_size for f in arquivos)
        return {"pico_memoria_bytes": int(pico), "bytes_modelo": tamanho, "trechos_cortados": self._cortados, "limite_tokens": self.TAMANHO_MAXIMO}


def criar_embedding(modelo: str, dir_dados: Path) -> Embedding:
    return EmbeddingSentenceTransformers(modelo, dir_dados / "modelos")


def resumo(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()
