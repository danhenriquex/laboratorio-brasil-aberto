"""Comparação de duas rodadas pergunta a pergunta (T020; research R9)."""

from __future__ import annotations

import json

import pytest

from rag_trilha import embeddings, indice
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


def _gravar(pasta, linhas, nome, sancoes=None):
    pasta.mkdir(parents=True)
    rodada = {"id": nome, "estado": "completa"}
    if sancoes is not None:  # as rodadas do R0 não têm as sanções separadas
        rodada["metricas"] = {"total": sancoes}
    (pasta / "rodada.json").write_text(json.dumps(rodada), encoding="utf-8")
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
    ], "b", sancoes={
        "sancoes": {"essenciais": 39, "nos_30": 8, "recall_30": 8 / 39},
        "outros": {"essenciais": 112, "nos_30": 57, "recall_30": 57 / 112},
    })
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


def test_teste_do_sinal_e_bootstrap_sobre_o_recall_30(rodadas):
    c = comparar(*rodadas)
    # recall@30 por pergunta, B − A: lit-01 0, lit-02 −1, par-01 +1, par-02 0, var-a 0, var-b +1
    assert c.teste_sinal == {"ganhou": 2, "perdeu": 1, "empatou": 3, "p": 1.0, "passa_do_acaso": False}
    assert c.bootstrap["diferenca_media"] == pytest.approx(1 / 6)
    inferior, superior = c.bootstrap["ic95"]
    assert inferior < 1 / 6 < superior
    assert c.bootstrap["reamostragens"] == 10_000 and c.bootstrap["semente"] == 14


def test_sancoes_a_para_b_e_ausentes_no_r0(rodadas):
    c = comparar(*rodadas)
    assert c.sancoes["sancoes"][0] is None  # a rodada A não separou as sanções
    assert c.sancoes["sancoes"][1]["nos_30"] == 8 and c.sancoes["outros"][1]["essenciais"] == 112


def test_formatar_mostra_o_teste_e_as_sancoes(rodadas):
    texto = formatar(comparar(*rodadas))
    assert "teste do sinal: ganhou 2, perdeu 1, empatou 3; p = 1.000 (não passa do acaso)" in texto
    assert "intervalo de 95% da diferença média" in texto and "+0.167" in texto
    assert "sanções (essenciais com _dpg nos 30): — → 8/39 (0.205)" in texto
    assert "demais essenciais nos 30: — → 57/112 (0.509)" in texto


def test_formatar_e_o_comando_sem_modelo_nem_embedding(rodadas, monkeypatch, capsys, tmp_path):
    def proibido(*_a, **_k):
        raise AssertionError("a comparação não pode calcular vetores")

    monkeypatch.setattr(indice, "indexar", proibido)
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


# --- US2: o contexto igualado na comparação (T011 do R2) ----------------------------------------------------------


def _com_orcamento(linha, r4000, r2000=None):
    r2000 = r4000 if r2000 is None else r2000
    linha["orcamento"] = {"2000": {"recall": r2000, "trechos": 1}, "4000": {"recall": r4000, "trechos": 2}, "8000": {"recall": r4000, "trechos": 3}}
    return linha


def test_contexto_igualado_com_o_teste_com_2000_e_com_4000(tmp_path):
    a = _gravar(tmp_path / "a", [
        _com_orcamento(_linha("p1", "literal", ["x"], 0.0, 1.0), 0.0, r2000=0.0),
        _com_orcamento(_linha("p2", "literal", ["x"], 0.0, 1.0), 0.5, r2000=0.0),
        _com_orcamento(_linha("p3", "parafrase", ["x"], 0.0, 1.0), 1.0, r2000=1.0),
    ], "a")
    b = _gravar(tmp_path / "b", [
        _com_orcamento(_linha("p1", "literal", ["y"], 0.0, 1.0), 1.0, r2000=0.0),  # ganhou com 4.000, empatou com 2.000
        _com_orcamento(_linha("p2", "literal", ["y"], 0.0, 1.0), 1.0, r2000=1.0),  # ganhou nos dois
        _com_orcamento(_linha("p3", "parafrase", ["y"], 0.0, 1.0), 0.0, r2000=0.0),  # perdeu nos dois
    ], "b")
    c = comparar(a, b)
    assert list(c.contexto_igualado) == ["2000", "4000"]  # o de 2.000, a medida principal do R3, primeiro
    quatro = c.contexto_igualado["4000"]
    assert quatro["orcamento"] == 4000
    assert quatro["medias"]["total"] == pytest.approx((0.5, 2 / 3))
    assert quatro["medias"]["literal"] == pytest.approx((0.25, 1.0))
    assert quatro["teste_sinal"]["ganhou"] == 2 and quatro["teste_sinal"]["perdeu"] == 1
    assert quatro["bootstrap"]["diferenca_media"] == pytest.approx(1 / 6)
    dois = c.contexto_igualado["2000"]
    assert dois["orcamento"] == 2000
    assert dois["medias"]["total"] == pytest.approx((1 / 3, 1 / 3))
    assert (dois["teste_sinal"]["ganhou"], dois["teste_sinal"]["perdeu"], dois["teste_sinal"]["empatou"]) == (1, 1, 1)
    texto = formatar(c)
    assert "contexto igualado, recall com 2.000 caracteres (lado a lado com o recall@30 acima): 0.333 → 0.333" in texto
    assert "contexto igualado, recall com 4.000 caracteres (lado a lado com o recall@30 acima): 0.500 → 0.667" in texto
    assert texto.index("2.000 caracteres") < texto.index("4.000 caracteres")


def test_sem_orcamento_nas_rodadas_o_contexto_igualado_fica_de_fora(rodadas):
    c = comparar(*rodadas)
    assert c.contexto_igualado == {}
    assert "caracteres" not in formatar(c)


def test_formatar_mostra_o_mrr_ao_lado_do_ndcg(rodadas):
    """FR-009 do R4: o MRR ao lado do recall e do nDCG@10, no total e por tipo."""
    c = comparar(*rodadas)
    texto = formatar(c)
    a, b = c.medias["total"]["mrr"]
    linha_total = next(l for l in texto.splitlines() if l.startswith("  total:"))
    assert f"MRR {a:.3f} → {b:.3f}; nDCG@10" in linha_total
    por_tipo = [l for l in texto.splitlines() if l.startswith("  ") and "(ganhou" in l and "nDCG@10" in l]
    assert len(por_tipo) == len(c.contagem) and all("MRR" in l for l in por_tipo)
