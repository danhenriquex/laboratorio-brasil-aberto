"""As notas guardadas do reranker: gravar, retomar, validar e conferir (FR-005 do R4)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from rag_trilha.reranker import ConfigReranker, ErroReranker
from rag_trilha.reranker.falso import RerankerFalso
from rag_trilha.reranker.notas import conferir_notas, ler_notas, reranquear

CONFIG = ConfigReranker.da_configuracao(
    {"modelo": "falso", "fornecedor": "falso", "leitura": "artigo", "candidatos": 2, "limite_tokens": 512}
)
PERGUNTAS = [SimpleNamespace(id="p1", texto="multa por estacionar"), SimpleNamespace(id="p2", texto="socorro à vítima")]
ARTIGOS = {"art1": "estacionar em local proibido: multa", "art2": "prestar socorro à vítima", "art3": "outro"}
DISPOSITIVOS = {"art1_cpt": ARTIGOS["art1"], "art2_cpt": ARTIGOS["art2"], "art3_cpt": ARTIGOS["art3"]}


def _candidatos(pergunta):
    return ["art1", "art2"], ["art1_cpt", "art2_cpt"]


def _reranquear(tmp_path, **extra):
    argumentos = {
        "nome": "r4-teste", "config_reranker": CONFIG, "reranker": RerankerFalso(), "perguntas": PERGUNTAS,
        "candidatos_da_pergunta": _candidatos, "texto_do_artigo": ARTIGOS, "texto_do_dispositivo": DISPOSITIVOS,
        "versao_corpus": "c1", "versao_conjunto": 1, "dir_notas": tmp_path, "agora": datetime(2026, 12, 27, tzinfo=UTC),
        "progresso": lambda _texto: None,
    }
    argumentos.update(extra)
    return reranquear(**argumentos)


def test_grava_notas_completas_e_validas(tmp_path):
    notas = _reranquear(tmp_path)
    assert notas["estado"] == "completa"
    gravadas = ler_notas(tmp_path / "r4-teste.json")  # valida pelo esquema
    assert [p["pergunta"] for p in gravadas["perguntas"]] == ["p1", "p2"]
    p1 = gravadas["perguntas"][0]
    assert p1["candidatos"] == ["art1", "art2"]
    assert [(par["id"], par["artigo"]) for par in p1["pares"]] == [("art1", "art1"), ("art2", "art2")]
    assert p1["pares"][0]["nota"] > p1["pares"][1]["nota"]  # "multa" e "estacionar" em comum com o art1
    assert gravadas["reranker"]["leitura"] == "artigo"
    assert gravadas["custo"] == {"usd": 0.0, "fonte": "nenhum"}


def test_ate_deixa_incompleta_e_retoma(tmp_path):
    chamadas = []

    class Contador(RerankerFalso):
        def avaliar(self, pergunta, textos):
            chamadas.append(pergunta)
            return super().avaliar(pergunta, textos)

    assert _reranquear(tmp_path, reranker=Contador(), ate=1)["estado"] == "incompleta"
    notas = _reranquear(tmp_path, reranker=Contador())
    assert notas["estado"] == "completa"
    assert chamadas == ["multa por estacionar", "socorro à vítima"]  # a p1 não foi avaliada de novo


def test_completas_nao_refaz_sem_refazer(tmp_path):
    _reranquear(tmp_path)
    chamadas = []

    class Contador(RerankerFalso):
        def avaliar(self, pergunta, textos):
            chamadas.append(pergunta)
            return super().avaliar(pergunta, textos)

    _reranquear(tmp_path, reranker=Contador())
    assert chamadas == []
    _reranquear(tmp_path, reranker=Contador(), refazer=True)
    assert len(chamadas) == 2


def test_falha_no_meio_grava_incompleta(tmp_path):
    class Quebra(RerankerFalso):
        def avaliar(self, pergunta, textos):
            if pergunta == "socorro à vítima":
                raise ErroReranker("o rerank falhou")
            return super().avaliar(pergunta, textos)

    with pytest.raises(ErroReranker):
        _reranquear(tmp_path, reranker=Quebra())
    gravadas = ler_notas(tmp_path / "r4-teste.json")
    assert gravadas["estado"] == "incompleta"
    assert [p["pergunta"] for p in gravadas["perguntas"]] == ["p1"]


def test_retomar_notas_de_outra_versao_recusa(tmp_path):
    _reranquear(tmp_path, ate=1)
    with pytest.raises(ErroReranker, match="versão"):
        _reranquear(tmp_path, versao_corpus="c2")


def test_ler_notas_ausentes_ou_invalidas(tmp_path):
    with pytest.raises(ErroReranker, match="reranquear"):
        ler_notas(tmp_path / "nada.json")
    (tmp_path / "ruim.json").write_text(json.dumps({"configuracao": "x"}), encoding="utf-8")
    with pytest.raises(ErroReranker, match="esquema"):
        ler_notas(tmp_path / "ruim.json")


def test_conferir_notas(tmp_path):
    notas = _reranquear(tmp_path)
    conferir_notas(notas, nome="r4-teste", versao_corpus="c1", versao_conjunto=1, ids=["p1", "p2"])
    with pytest.raises(ErroReranker, match="outra versão"):
        conferir_notas(notas, nome="r4-teste", versao_corpus="c2", versao_conjunto=1, ids=["p1", "p2"])
    with pytest.raises(ErroReranker, match="p3"):
        conferir_notas(notas, nome="r4-teste", versao_corpus="c1", versao_conjunto=1, ids=["p1", "p3"])
    incompletas = _reranquear(tmp_path / "outra", ate=1)
    with pytest.raises(ErroReranker, match="não estão completas"):
        conferir_notas(incompletas, nome="r4-teste", versao_corpus="c1", versao_conjunto=1, ids=["p1", "p2"])
