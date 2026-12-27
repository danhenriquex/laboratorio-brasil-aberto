"""A fusão pela posição (RRF) sobre os artigos entregues (T010 do R3; research R4) e a de N listas (R5)."""

from __future__ import annotations

import pytest

from rag_trilha.busca import Achado
from rag_trilha.fusao import artigos_na_ordem, rrf, rrf_varias

ORDEM = {f"art{i}": i - 1 for i in range(1, 9)}


def _lista(*pares):
    return [Achado(i, s) for i, s in pares]


def test_dispositivos_viram_artigos_na_ordem_do_primeiro_achado():
    achados = _lista(("art3_cpt_inc2", 0.9), ("art1_cpt", 0.8), ("art3_cpt", 0.7), ("art2_dpg1", 0.6))
    assert artigos_na_ordem(achados) == _lista(("art3", 0.9), ("art1", 0.8), ("art2", 0.6))


def test_uma_lista_de_artigos_fica_igual():
    artigos = _lista(("art2", 3.0), ("art10-1", 2.0), ("art1", 1.0))
    assert artigos_na_ordem(artigos) == artigos


def test_rrf_conferida_a_mao_com_k_60():
    densa = _lista(("art1", 0.9), ("art2", 0.8), ("art3", 0.7))
    esparsa = _lista(("art3", 2.0), ("art1", 1.0), ("art4", 0.0))  # o art4 tem nota zero: fica fora
    fundida = rrf(densa, esparsa, k=60, ordem=ORDEM)
    assert [a.id for a in fundida] == ["art1", "art3", "art2"]
    notas = {a.id: a.score for a in fundida}
    assert notas["art1"] == pytest.approx(1 / 61 + 1 / 62)
    assert notas["art3"] == pytest.approx(1 / 63 + 1 / 61)
    assert notas["art2"] == pytest.approx(1 / 62)  # só está na densa: soma só ela


def test_o_k_muda_quanto_o_topo_manda():
    densa = _lista(("art1", 0.9), ("art3", 0.8), ("art6", 0.7), ("art2", 0.6))
    esparsa = _lista(("art4", 5.0), ("art5", 4.0), ("art7", 3.0), ("art2", 2.0))
    # o art2 está em quarto nas duas: soma 2 / (k + 4); o art1 é o primeiro de uma só: 1 / (k + 1)
    assert rrf(densa, esparsa, k=1, ordem=ORDEM)[0].id == "art1"  # 0,5 contra 0,4: o topo de uma lista manda
    assert rrf(densa, esparsa, k=60, ordem=ORDEM)[0].id == "art2"  # 1/61 contra 2/64: estar nas duas manda


def test_empate_pela_ordem_no_corpus():
    densa = _lista(("art5", 0.9), ("art2", 0.8))
    esparsa = _lista(("art2", 1.0), ("art5", 0.5))
    assert [a.id for a in rrf(densa, esparsa, k=60, ordem=ORDEM)] == ["art2", "art5"]  # mesma nota; art2 vem antes


def test_sem_palavra_do_corpus_so_a_densa_decide():
    densa = _lista(("art3", 0.9), ("art1", 0.8), ("art2", 0.7))
    esparsa = _lista(("art1", 0.0), ("art2", 0.0), ("art3", 0.0))
    assert [a.id for a in rrf(densa, esparsa, k=60, ordem=ORDEM)] == ["art3", "art1", "art2"]


def test_rrf_varias_com_duas_listas_e_a_rrf_do_r3():
    densa = _lista(("art1", 0.9), ("art2", 0.8), ("art3", 0.7))
    esparsa = _lista(("art3", 2.0), ("art4", 1.0))
    assert rrf_varias([densa, esparsa], k=60, ordem=ORDEM) == rrf(densa, esparsa, k=60, ordem=ORDEM)


def test_rrf_varias_soma_nas_listas_em_que_o_artigo_aparece():
    fundida = rrf_varias([_lista(("art1", 1), ("art2", 1)), _lista(("art2", 1), ("art1", 1)), _lista(("art2", 1), ("art3", 1))],
                         k=60, ordem=ORDEM)
    assert [a.id for a in fundida] == ["art2", "art1", "art3"]
    assert fundida[0].score == pytest.approx(1 / 62 + 1 / 61 + 1 / 61)


def test_rrf_varias_empate_pela_ordem_no_corpus():
    assert [a.id for a in rrf_varias([_lista(("art4", 1)), _lista(("art3", 1))], k=60, ordem=ORDEM)] == ["art3", "art4"]


def test_rrf_varias_com_uma_lista_so_mantem_a_ordem():
    lista = _lista(("art3", 0.9), ("art1", 0.8), ("art2", 0.7))
    assert [a.id for a in rrf_varias([lista], k=60, ordem=ORDEM)] == ["art3", "art1", "art2"]
