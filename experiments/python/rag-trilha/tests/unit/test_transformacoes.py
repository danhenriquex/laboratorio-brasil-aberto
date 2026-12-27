"""As transformações guardadas: gerar com retomada, a queda para a original, os vetores e a conferência (fundação do R5)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pytest
from jsonschema import Draft202012Validator

from rag_trilha.embeddings import EmbeddingFalso, Formato
from rag_trilha.transformacao import ConfigTransformacao, ErroTransformacao
from rag_trilha.transformacao.falso import ModeloFalso
from rag_trilha.transformacao.guardadas import (
    ESQUEMA_TRANSFORMACOES,
    caminho_das_transformacoes,
    conferir_transformacoes,
    gerar,
    ler_transformacoes,
    vetores_por_pergunta,
    vetorizar,
)

PERGUNTAS = [SimpleNamespace(id=f"par-0{i}", texto=f"pergunta número {i} sobre o celular") for i in range(1, 4)]
IDS = [p.id for p in PERGUNTAS]
BLOCO = {"tecnica": "hyde", "prompt": "r5-v1", "modelo": "falso", "versoes": 1}
MULTIPLAS = {**BLOCO, "tecnica": "multiplas", "versoes": 3, "k_rrf": 60}


def _gerar(tmp_path, bloco=BLOCO, modelo=None, **extra):
    config = ConfigTransformacao.da_configuracao(bloco)
    caminho = caminho_das_transformacoes(config.nome, tmp_path / "transformacoes")
    dados = gerar(config, PERGUNTAS, modelo or ModeloFalso(), caminho=caminho, versao_corpus="v1", versao_conjunto=1, **extra)
    return config, caminho, dados


def _vetorizar(tmp_path, dados, caminho):
    return vetorizar(dados, caminho=caminho, embedding=EmbeddingFalso(nome="falso"), formato=Formato.da_configuracao(None),
                     modelo_embedding="falso", dir_dados=tmp_path / "dados")


def test_gera_uma_por_pergunta_e_grava_no_esquema(tmp_path):
    _, caminho, dados = _gerar(tmp_path)
    gravado = json.loads(caminho.read_text(encoding="utf-8"))
    Draft202012Validator(ESQUEMA_TRANSFORMACOES).validate(gravado)
    assert gravado == dados
    assert [p["pergunta"] for p in dados["perguntas"]] == IDS
    assert dados["estado"] == "incompleta" and dados["vetores"] is None  # completa só com os vetores
    primeira = dados["perguntas"][0]
    assert len(primeira["textos"]) == 1 and "*" not in primeira["textos"][0]  # o markdown do falso foi limpo
    assert primeira["caiu_na_original"] is False and primeira["tokens"]["entrada"] > 0


def test_retoma_de_onde_parou(tmp_path):
    modelo = ModeloFalso()
    _, caminho, dados = _gerar(tmp_path, modelo=modelo, ate=2)
    assert len(dados["perguntas"]) == 2 and len(modelo.chamadas) == 2
    _, _, dados = _gerar(tmp_path, modelo=modelo)
    assert [p["pergunta"] for p in dados["perguntas"]] == IDS and len(modelo.chamadas) == 3  # só a que faltava


def test_formato_ruim_refaz_uma_vez(tmp_path):
    modelo = ModeloFalso(formato_ruim=1)
    _, _, dados = _gerar(tmp_path, bloco=MULTIPLAS, modelo=modelo)
    assert len(modelo.chamadas) == 4  # a primeira pergunta pediu duas
    primeira = dados["perguntas"][0]
    assert len(primeira["textos"]) == 3 and primeira["caiu_na_original"] is False


def test_formato_ruim_duas_vezes_cai_na_original(tmp_path):
    _, _, dados = _gerar(tmp_path, bloco=MULTIPLAS, modelo=ModeloFalso(formato_ruim=2))
    primeira = dados["perguntas"][0]
    assert primeira["textos"] == [] and primeira["caiu_na_original"] is True
    assert all(len(p["textos"]) == 3 for p in dados["perguntas"][1:])


def test_multiplas_com_hyde_tem_quatro_textos(tmp_path):
    modelo = ModeloFalso()
    _, _, dados = _gerar(tmp_path, bloco={**MULTIPLAS, "inclui_hyde": True}, modelo=modelo)
    assert all(len(p["textos"]) == 4 for p in dados["perguntas"])
    assert len(modelo.chamadas) == 6  # duas chamadas por pergunta


def test_outra_chave_recusa_sem_refazer(tmp_path):
    _, caminho, _ = _gerar(tmp_path, ate=1)
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados["versao_corpus"] = "outra"
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    with pytest.raises(ErroTransformacao, match="--refazer"):
        _gerar(tmp_path)
    _, _, refeito = _gerar(tmp_path, refazer=True)
    assert refeito["versao_corpus"] == "v1" and len(refeito["perguntas"]) == 3


def test_vetorizar_completa_e_guarda_o_sha256(tmp_path):
    _, caminho, dados = _gerar(tmp_path, bloco=MULTIPLAS)
    dados = _vetorizar(tmp_path, dados, caminho)
    assert dados["estado"] == "completa"
    vetores = dados["vetores"]
    assert vetores["modelo"] == "falso" and len(vetores["sha256"]) == 64
    assert (tmp_path / "dados" / vetores["arquivo"]).is_file()
    conferir_transformacoes(dados, nome=caminho.stem, versao_corpus="v1", versao_conjunto=1, ids=IDS)
    por_pergunta = vetores_por_pergunta(dados, tmp_path / "dados")
    assert set(por_pergunta) == set(IDS) and all(len(v) == 3 for v in por_pergunta.values())
    esperado = EmbeddingFalso(nome="falso").vetorizar([dados["perguntas"][0]["textos"][1]])[0]
    assert np.allclose(por_pergunta["par-01"][1], esperado)


def test_vetores_mexidos_sao_recusados(tmp_path):
    _, caminho, dados = _gerar(tmp_path)
    dados = _vetorizar(tmp_path, dados, caminho)
    (tmp_path / "dados" / dados["vetores"]["arquivo"]).write_bytes(b"outra coisa")
    with pytest.raises(ErroTransformacao, match="sha256"):
        vetores_por_pergunta(dados, tmp_path / "dados")


@pytest.mark.parametrize(
    ("mexer", "trecho"),
    [
        (lambda d: d.update(estado="incompleta"), "não estão completas"),
        (lambda d: d.update(versao_conjunto=2), "outra versão"),
        (lambda d: d["perguntas"].pop(), "par-03"),
    ],
)
def test_conferir_recusa(tmp_path, mexer, trecho):
    _, caminho, dados = _gerar(tmp_path)
    dados = _vetorizar(tmp_path, dados, caminho)
    mexer(dados)
    with pytest.raises(ErroTransformacao, match=trecho):
        conferir_transformacoes(dados, nome=caminho.stem, versao_corpus="v1", versao_conjunto=1, ids=IDS)


def test_ler_recusa_ausente_e_fora_do_esquema(tmp_path):
    caminho = caminho_das_transformacoes("nada", tmp_path)
    with pytest.raises(ErroTransformacao, match="transformar"):
        ler_transformacoes(caminho)
    caminho.write_text(json.dumps({"tecnica": "outra"}), encoding="utf-8")
    with pytest.raises(ErroTransformacao, match="esquema"):
        ler_transformacoes(caminho)
