"""As duas leituras do reranker, a nota do artigo e a ordem nova (research R1 e R2 do R4)."""

from __future__ import annotations

import pytest

from rag_trilha.busca import Achado
from rag_trilha.reranker.leitura import (
    Par,
    candidatos,
    notas_dos_artigos,
    pares,
    reordenar,
)

# A densa por dispositivo: art1 entra pelo 1º achado, art2 pelo 2º, art3 pelo 4º, art4 pelo 6º.
ORDEM = [
    Achado("art1_cpt", 0.9),
    Achado("art2_cpt", 0.8),
    Achado("art1_cpt_inc1", 0.7),
    Achado("art3_cpt", 0.6),
    Achado("art2_cpt_inc1", 0.5),
    Achado("art4_cpt", 0.4),
    Achado("art3_cpt_inc1", 0.3),
]
TEXTO_ARTIGO = {"art1": "artigo um", "art2": "artigo dois", "art3": "artigo três", "art4": "artigo quatro"}
TEXTO_DISPOSITIVO = {a.id: f"texto de {a.id}" for a in ORDEM}


def test_candidatos_sao_os_primeiros_artigos_e_os_dispositivos_ate_o_ultimo_entrar():
    artigos, achados = candidatos(ORDEM, 3)
    assert artigos == ["art1", "art2", "art3"]
    # para no dispositivo que trouxe o 3º artigo; o art2_cpt_inc1 vem depois e fica de fora
    assert achados == ["art1_cpt", "art2_cpt", "art1_cpt_inc1", "art3_cpt"]


def test_candidatos_com_menos_artigos_que_o_pedido():
    artigos, achados = candidatos(ORDEM, 30)
    assert artigos == ["art1", "art2", "art3", "art4"]
    assert achados == [a.id for a in ORDEM]


def test_pares_na_leitura_do_artigo():
    lista = pares("artigo", ["art1", "art2"], ["art1_cpt", "art2_cpt", "art1_cpt_inc1"], TEXTO_ARTIGO, TEXTO_DISPOSITIVO)
    assert lista == [Par("art1", "art1", "artigo um"), Par("art2", "art2", "artigo dois")]


def test_pares_na_leitura_do_dispositivo():
    lista = pares("dispositivo", ["art1", "art2"], ["art1_cpt", "art2_cpt", "art1_cpt_inc1"], TEXTO_ARTIGO, TEXTO_DISPOSITIVO)
    assert [(p.id, p.artigo) for p in lista] == [("art1_cpt", "art1"), ("art2_cpt", "art2"), ("art1_cpt_inc1", "art1")]
    assert lista[0].texto == "texto de art1_cpt"


def test_leitura_desconhecida():
    with pytest.raises(ValueError, match="leitura"):
        pares("paragrafo", ["art1"], ["art1_cpt"], TEXTO_ARTIGO, TEXTO_DISPOSITIVO)


def test_nota_do_artigo_e_a_do_melhor_dispositivo():
    notas = notas_dos_artigos([("art1_cpt", "art1", 0.2), ("art2_cpt", "art2", 0.5), ("art1_cpt_inc1", "art1", 0.9)])
    assert notas == {"art1": 0.9, "art2": 0.5}


def test_reordenar_so_os_primeiros_e_mantem_a_cauda():
    densa = [Achado("art1", 0.9), Achado("art2", 0.8), Achado("art3", 0.6), Achado("art4", 0.4)]
    nova = reordenar(densa, {"art1": 0.1, "art2": 0.7, "art3": 0.5}, 3)
    assert [a.id for a in nova] == ["art2", "art3", "art1", "art4"]
    assert nova[0].score == 0.7  # os reordenados levam a nota do reranker
    assert nova[3] == Achado("art4", 0.4)  # a cauda fica com a nota e a posição da densa


def test_empate_fica_na_ordem_da_densa():
    densa = [Achado("art1", 0.9), Achado("art2", 0.8), Achado("art3", 0.6)]
    nova = reordenar(densa, {"art1": 0.5, "art2": 0.9, "art3": 0.5}, 3)
    assert [a.id for a in nova] == ["art2", "art1", "art3"]


def test_reordenar_recusa_artigo_sem_nota():
    with pytest.raises(ValueError, match="art2"):
        reordenar([Achado("art1", 0.9), Achado("art2", 0.8)], {"art1": 0.5}, 2)


def test_mesmo_conjunto_nos_primeiros():
    densa = [Achado(f"art{i}", 1 - i / 10) for i in range(1, 8)]
    notas = {f"art{i}": float(i) for i in range(1, 6)}
    nova = reordenar(densa, notas, 5)
    assert {a.id for a in nova[:5]} == {a.id for a in densa[:5]}
    assert nova[5:] == densa[5:]
