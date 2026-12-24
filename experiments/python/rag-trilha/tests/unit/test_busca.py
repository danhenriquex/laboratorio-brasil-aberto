"""Busca exata e desempate estável, com o embedding falso (T018; research R3 e R4). O índice guardado está em test_indice.py."""

from __future__ import annotations

import numpy as np
import pytest

from rag_trilha.busca import Indice, buscar
from rag_trilha.corpus import VERSAO, ler_corpus
from rag_trilha.embeddings import EmbeddingFalso
from tests.conftest import ler_fixture


@pytest.fixture
def corpus():
    return ler_corpus(ler_fixture("compilacao-extrato.html"), versao=VERSAO)


def test_embedding_falso_e_deterministico_e_normalizado():
    a = EmbeddingFalso().vetorizar(["socorro à vítima", "velocidade máxima"])
    b = EmbeddingFalso().vetorizar(["socorro à vítima", "velocidade máxima"])
    assert np.array_equal(a, b)
    assert np.allclose(np.linalg.norm(a, axis=1), 1.0)


def test_busca_exata_devolve_os_30_mais_proximos(corpus):
    embedding = EmbeddingFalso()
    trechos = list(corpus.trechos.values())
    indice = Indice(ids=[t.id for t in trechos], matriz=embedding.vetorizar([t.texto for t in trechos]), ordens=[t.ordem for t in trechos])
    alvo = corpus.trechos["art305_cpt"].texto
    achados = buscar(indice, embedding.vetorizar([alvo])[0], k=30)

    assert len(achados) == 30
    assert achados[0].id == "art305_cpt" and achados[0].score == pytest.approx(1.0)
    # igual à ordenação por força bruta
    pontos = indice.matriz @ embedding.vetorizar([alvo])[0]
    esperado = sorted(range(len(indice.ids)), key=lambda i: (-pontos[i], indice.ordens[i]))[:30]
    assert [a.id for a in achados] == [indice.ids[i] for i in esperado]
    assert all(achados[i].score >= achados[i + 1].score for i in range(29))


def test_empates_pela_ordem_do_dispositivo_e_repetivel():
    v = np.array([1.0, 0.0], dtype=np.float32)
    w = np.array([0.0, 1.0], dtype=np.float32)
    indice = Indice(ids=["c", "a", "b", "d"], matriz=np.stack([v, v, w, v]), ordens=[30, 10, 5, 20])
    primeira = buscar(indice, v, k=4)
    assert [a.id for a in primeira] == ["a", "d", "c", "b"]
    assert buscar(indice, v, k=4) == primeira


def test_k_maior_que_o_corpus():
    v = np.array([1.0, 0.0], dtype=np.float32)
    indice = Indice(ids=["a"], matriz=np.stack([v]), ordens=[1])
    assert [a.id for a in buscar(indice, v, k=30)] == ["a"]
