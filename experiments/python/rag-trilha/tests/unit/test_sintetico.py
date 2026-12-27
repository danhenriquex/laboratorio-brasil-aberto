"""O corpus sintético do S1 (T017; research R10): vetores aleatórios na dimensão do índice, só para tempo e espaço."""

from __future__ import annotations

import numpy as np

from rag_trilha.banco.sintetico import gerar, perguntas_sinteticas, rotulo_da_carga


def test_a_mesma_semente_gera_os_mesmos_vetores():
    ids, matriz = gerar(50, 16, semente=18)
    ids2, matriz2 = gerar(50, 16, semente=18)
    assert ids == ids2 and np.array_equal(matriz, matriz2)
    assert not np.array_equal(matriz, gerar(50, 16, semente=19)[1])


def test_os_vetores_tem_norma_1_a_dimensao_pedida_e_float32():
    ids, matriz = gerar(40, 3072, semente=18)
    assert matriz.shape == (40, 3072) and matriz.dtype == np.float32
    assert np.allclose(np.linalg.norm(matriz, axis=1), 1.0, atol=1e-5)
    assert ids[0] == "sint-000000" and len(set(ids)) == 40


def test_as_perguntas_nao_repetem_os_vetores_do_corpus():
    _, matriz = gerar(30, 16, semente=18)
    perguntas = perguntas_sinteticas(5, 16, semente=18)
    assert perguntas.shape == (5, 16) and np.allclose(np.linalg.norm(perguntas, axis=1), 1.0, atol=1e-5)
    assert not any(np.allclose(p, v) for p in perguntas for v in matriz)


def test_a_carga_sintetica_leva_o_tamanho_no_nome():
    assert rotulo_da_carga("s1-qdrant-hnsw", 20000) == "s1-qdrant-hnsw--sintetico-20000"
