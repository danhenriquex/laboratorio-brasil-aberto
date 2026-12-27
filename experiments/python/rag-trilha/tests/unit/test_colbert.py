"""O ColBERT do BGE-M3 (T015 do R4, *late interaction*), sem carregar o modelo real."""

from __future__ import annotations

import sys

import numpy as np
import pytest

from rag_trilha.config import Configuracao
from rag_trilha.reranker import ConfigReranker
from rag_trilha.reranker.colbert import RerankerColbert, nota_colbert
from rag_trilha.reranker.fabrica import criar_reranker

# um vetor por palavra, de um vocabulário pequeno: a palavra vira um eixo
EIXOS = {"multa": 0, "sinal": 1, "vermelho": 2, "velocidade": 3, "carro": 4}


def _vetores(texto: str) -> np.ndarray:
    linhas = []
    for palavra in texto.split():
        v = np.zeros(len(EIXOS) + 1, dtype=np.float32)
        v[EIXOS.get(palavra, len(EIXOS))] = 1.0
        linhas.append(v)
    return np.array(linhas)


def _carregador(chamadas: list):
    def carregar(modelo, dir_modelos, threads):
        def codificar(textos, limite):
            chamadas.append(list(textos))
            return [_vetores(t)[:limite] for t in textos], [len(t.split()) > limite for t in textos]

        return codificar

    return carregar


def test_nota_e_a_media_do_melhor_casamento_de_cada_token_da_pergunta():
    pergunta = _vetores("multa sinal")
    assert nota_colbert(pergunta, _vetores("sinal vermelho multa")) == pytest.approx(1.0)
    assert nota_colbert(pergunta, _vetores("multa carro")) == pytest.approx(0.5)
    assert nota_colbert(pergunta, _vetores("carro")) == pytest.approx(0.0)


def test_avaliar_ordena_pelo_casamento_e_marca_os_cortes():
    chamadas = []
    reranker = RerankerColbert("BAAI/bge-m3", None, limite_tokens=3, carregador=_carregador(chamadas))
    avaliacao = reranker.avaliar("multa sinal", ["carro", "sinal vermelho multa carro", "multa"])
    assert avaliacao.notas == pytest.approx([0.0, 1.0, 0.5])
    assert avaliacao.cortados == [False, True, False]
    assert avaliacao.custo.fonte == "nenhum"


def test_cada_texto_e_codificado_uma_vez_so():
    chamadas = []
    reranker = RerankerColbert("BAAI/bge-m3", None, limite_tokens=100, carregador=_carregador(chamadas))
    reranker.avaliar("multa", ["sinal", "carro"])
    reranker.avaliar("velocidade", ["carro", "multa"])
    codificados = [t for c in chamadas for t in c]
    assert sorted(codificados) == sorted(["multa", "sinal", "carro", "velocidade", "multa"])  # pergunta + textos novos
    assert reranker.extras()["textos_codificados"] == 3
    assert reranker.extras()["arquitetura"] == "colbert"


def test_a_fabrica_escolhe_o_colbert_pela_arquitetura(tmp_path):
    bloco = {"modelo": "BAAI/bge-m3", "fornecedor": "local", "arquitetura": "colbert", "leitura": "artigo", "candidatos": 30, "limite_tokens": 8192}
    reranker = criar_reranker(ConfigReranker.da_configuracao(bloco), Configuracao(dir_dados=tmp_path))
    assert isinstance(reranker, RerankerColbert) and reranker.limite_tokens == 8192
    assert "torch" not in sys.modules and "transformers" not in sys.modules
