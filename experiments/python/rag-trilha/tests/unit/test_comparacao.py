"""Comparação de duas rodadas pergunta a pergunta (T020; research R9)."""

from __future__ import annotations

import json

import pytest

from rag_trilha import embeddings
from rag_trilha.__main__ import main
from rag_trilha.comparacao import comparar, formatar


def _linha(pergunta, tipo, devolvidos, r10, r30, grupo=None, essenciais_ok=None):
    metricas = None if r30 is None else {"recall_5": r10, "recall_10": r10, "recall_30": r30, "mrr": r10, "ndcg_10": r10}
    linha = {
        "pergunta": pergunta, "tipo": tipo, "grupo": grupo,
        "devolvidos": [{"id": d, "nivel": None, "score": 0.0} for d in devolvidos],
        "metricas": metricas, "motivo_exclusao": None if metricas else "sem essenciais",
    }
    if essenciais_ok is not None:
        linha["essenciais_nos_30"] = essenciais_ok
    return linha


def _gravar(pasta, linhas, nome):
    pasta.mkdir(parents=True)
    (pasta / "rodada.json").write_text(json.dumps({"id": nome, "estado": "completa"}), encoding="utf-8")
    (pasta / "perguntas.jsonl").write_text("\n".join(json.dumps(l) for l in linhas) + "\n", encoding="utf-8")
    return pasta


@pytest.fixture
def rodadas(tmp_path):
    a = _gravar(tmp_path / "a", [
        _linha("lit-01", "literal", ["x", "e1"], 0.5, 1.0),
        _linha("lit-02", "literal", ["e2", "y"], 1.0, 1.0),
        _linha("par-01", "parafrase", ["z", "w"], 0.0, 0.0),
        _linha("par-02", "parafrase", ["e3", "q"], 1.0, 1.0),
        _linha("fora-01", "fora_do_escopo", ["k"], None, None),
        _linha("var-a", "parafrase", ["e4"], 1.0, 1.0, grupo="var", essenciais_ok=True),
        _linha("var-b", "parafrase", ["z"], 0.0, 0.0, grupo="var", essenciais_ok=False),
    ], "a")
    b = _gravar(tmp_path / "b", [
        _linha("lit-01", "literal", ["e1", "x"], 1.0, 1.0),       # ganhou no @10, empatou no @30
        _linha("lit-02", "literal", ["y", "u"], 0.0, 0.0),        # perdeu nos dois
        _linha("par-01", "parafrase", ["e5", "w"], 1.0, 1.0),     # ganhou nos dois
        _linha("par-02", "parafrase", ["e3", "q"], 1.0, 1.0),     # igual
        _linha("fora-01", "fora_do_escopo", ["k"], None, None),
        _linha("var-a", "parafrase", ["e4"], 1.0, 1.0, grupo="var", essenciais_ok=True),
        _linha("var-b", "parafrase", ["e6"], 1.0, 1.0, grupo="var", essenciais_ok=True),
    ], "b")
    return a, b


def test_ganhou_perdeu_empatou_por_tipo_e_total(rodadas):
    c = comparar(*rodadas)
    assert c.contagem["literal"]["recall_30"] == {"ganhou": 0, "perdeu": 1, "empatou": 1}
    assert c.contagem["literal"]["recall_10"] == {"ganhou": 1, "perdeu": 1, "empatou": 0}
    assert c.contagem["parafrase"]["recall_30"] == {"ganhou": 2, "perdeu": 0, "empatou": 2}
    assert c.contagem["total"]["recall_30"] == {"ganhou": 2, "perdeu": 1, "empatou": 3}
    assert "fora_do_escopo" not in c.contagem


def test_medias_e_diferencas(rodadas):
    c = comparar(*rodadas)
    assert c.medias["literal"]["recall_10"] == (0.75, 0.5)
    assert c.medias["total"]["recall_30"] == pytest.approx((4 / 6, 5 / 6))


def test_perguntas_que_mudaram_com_o_que_entrou_e_saiu(rodadas):
    mudaram = {m.pergunta: m for m in comparar(*rodadas).mudaram}
    assert set(mudaram) == {"lit-01", "lit-02", "par-01", "var-b"}  # lit-01 mudou a ordem
    assert mudaram["lit-02"].entraram == ["u"] and mudaram["lit-02"].sairam == ["e2"]
    assert mudaram["par-01"].entraram == ["e5"] and mudaram["par-01"].sairam == ["z"]
    assert mudaram["lit-01"].entraram == [] and mudaram["lit-01"].sairam == []


def test_grupos_lado_a_lado(rodadas):
    assert comparar(*rodadas).grupos == {"var": {"var-a": (True, True), "var-b": (False, True)}}


def test_duas_rodadas_iguais_empatam_em_tudo(rodadas):
    a, _ = rodadas
    c = comparar(a, a)
    assert c.contagem["total"]["recall_30"] == {"ganhou": 0, "perdeu": 0, "empatou": 6}
    assert c.contagem["total"]["recall_10"] == {"ganhou": 0, "perdeu": 0, "empatou": 6}
    assert c.mudaram == []


def test_formatar_e_o_comando_sem_modelo_nem_embedding(rodadas, monkeypatch, capsys, tmp_path):
    def proibido(*_a, **_k):
        raise AssertionError("a comparação não pode calcular vetores")

    monkeypatch.setattr(embeddings, "vetores_do_corpus", proibido)
    monkeypatch.setattr(embeddings.EmbeddingFalso, "vetorizar", proibido)
    texto = formatar(comparar(*rodadas))
    assert "literal" in texto and "ganhou" in texto and "lit-02" in texto

    monkeypatch.chdir(tmp_path)
    assert main(["comparar", str(rodadas[0]), str(rodadas[1])]) == 0
    assert "recall@30" in capsys.readouterr().out


def test_comparar_rodada_inexistente(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["comparar", "nao-existe-a", "nao-existe-b"]) == 2
    assert "nao-existe-a" in capsys.readouterr().err
