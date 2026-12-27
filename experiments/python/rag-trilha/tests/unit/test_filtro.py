"""O filtro pelas leis que alteraram o dispositivo (T013 do S1; research R7; data-model "A consulta com filtro")."""

from __future__ import annotations

from collections import Counter

import numpy as np
import pytest

from rag_trilha.banco.filtro import (
    contar_leis,
    escolher_filtros,
    exata_no_subconjunto,
    leis_da_anotacao,
    leis_do_dispositivo,
    registro_da_pergunta,
    resumir,
)
from rag_trilha.busca import Indice


@pytest.mark.parametrize(
    ("anotacao", "leis"),
    [
        ("Parágrafo acrescido pela Lei nº 14.071, de 13/10/2020, publicada no DOU de 14/10/2020", ["lei-14071"]),
        ("Parágrafo acrescido pela Lei nº 13.614, de 11/1/2018, e com nova redação dada pela Lei nº 14.599, de 19/6/2023",
         ["lei-13614", "lei-14599"]),
        ("Inciso com redação dada pela Medida Provisória nº 1.153, de 29/12/2022", ["mp-1153"]),
        ("Artigo acrescido pela Lei Complementar nº 207, de 16/5/2024", ["lc-207"]),
        ("Expressão “que podem ser fracionadas” vetada", []),  # a única anotação do corpus sem lei
    ],
)
def test_as_leis_da_anotacao(anotacao, leis):
    assert leis_da_anotacao(anotacao) == leis


def test_as_leis_do_dispositivo_sem_repetir_e_em_ordem():
    anotacoes = ("Inciso acrescido pela Lei nº 14.071, de 13/10/2020", "Inciso com redação dada pela Lei nº 14.071, de 13/10/2020",
                 "Inciso com redação dada pela Lei nº 13.281, de 4/5/2016")
    assert leis_do_dispositivo(anotacoes) == ["lei-13281", "lei-14071"]
    assert leis_do_dispositivo(()) == []


def test_a_contagem_conta_dispositivos_e_nao_anotacoes():
    contagem = contar_leis({"a": ["lei-1", "lei-2"], "b": ["lei-1"], "c": []})
    assert contagem == Counter({"lei-1": 2, "lei-2": 1})


def test_o_amplo_e_a_lei_que_mais_alterou_e_o_seletivo_fica_perto_de_1_por_cento():
    # a contagem do CTB inteiro (1.910 dispositivos): 1% são 19,1; 13.614 e 9.602 empatam com 15, e vale a mais recente
    contagem = Counter({"lei-14071": 120, "lei-14599": 108, "lei-14440": 25, "lei-13614": 15, "lei-9602": 15, "lei-13154": 13})
    assert escolher_filtros(contagem, 1910) == {
        "amplo": {"lei": "lei-14071", "dispositivos": 120},
        "seletivo": {"lei": "lei-13614", "dispositivos": 15},
    }


def test_o_desempate_do_seletivo_e_pela_lei_mais_recente_e_depois_pelo_nome():
    contagem = Counter({"lei-1": 10, "mp-900": 2, "lei-800": 2})
    assert escolher_filtros(contagem, 200)["seletivo"] == {"lei": "mp-900", "dispositivos": 2}


def _indice():
    # 6 dispositivos em 2 dimensões; a pergunta aponta para (1, 0)
    ids = ["a", "b", "c", "d", "e", "f"]
    matriz = np.array([[1, 0], [0.9, 0.1], [0.8, 0.2], [0.7, 0.3], [0.6, 0.4], [0.5, 0.5]], dtype=np.float32)
    matriz /= np.linalg.norm(matriz, axis=1, keepdims=True)
    return Indice(ids, matriz, list(range(6))), np.array([1, 0], dtype=np.float32)


def test_a_exata_no_subconjunto_so_ordena_os_permitidos():
    indice, vetor = _indice()
    assert exata_no_subconjunto(indice, vetor, {"b", "d", "f"}, k=30) == ["b", "d", "f"]
    assert exata_no_subconjunto(indice, vetor, {"b", "d", "f"}, k=2) == ["b", "d"]


def test_o_registro_de_uma_pergunta_que_o_banco_acerta():
    registro = registro_da_pergunta("p1", banco=["b", "d", "f"], exato=["b", "d", "f"], permitidos={"b", "d", "f"})
    assert registro == {"pergunta": "p1", "vieram": 3, "esperados": 3, "todos_com_atributo": True, "fora_do_filtro": [],
                        "vizinhos_em_comum": 1.0}


def test_o_registro_aponta_o_que_veio_fora_do_filtro_e_o_que_faltou():
    registro = registro_da_pergunta("p1", banco=["a", "b"], exato=["b", "d", "f"], permitidos={"b", "d", "f"})
    assert registro["vieram"] == 2 and registro["esperados"] == 3
    assert registro["todos_com_atributo"] is False and registro["fora_do_filtro"] == ["a"]
    assert registro["vizinhos_em_comum"] == pytest.approx(1 / 3)


def test_o_resumo_traz_as_medias_e_o_pior_caso():
    registros = [
        {"pergunta": "p1", "vieram": 30, "esperados": 30, "todos_com_atributo": True, "fora_do_filtro": [], "vizinhos_em_comum": 1.0},
        {"pergunta": "p2", "vieram": 20, "esperados": 30, "todos_com_atributo": False, "fora_do_filtro": ["x"], "vizinhos_em_comum": 0.5},
    ]
    assert resumir(registros) == {
        "perguntas": 2,
        "vieram_media": 25.0,
        "vieram_menor": 20,
        "todos_com_atributo": False,
        "perguntas_com_fora_do_filtro": 1,
        "vizinhos_em_comum_media": 0.75,
        "pior": {"pergunta": "p2", "vizinhos_em_comum": 0.5, "vieram": 20},
    }
