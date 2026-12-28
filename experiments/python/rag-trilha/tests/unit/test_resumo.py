"""O resumo da trilha (T016 do R3): as rodadas de referência de cada passo num JSON só, para o site."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from rag_trilha.__main__ import main
from rag_trilha.resumo import ESQUEMA_TRILHA, ErroResumo, montar_resumo

PROJETO = Path(__file__).resolve().parents[2]
TEXTO_DA_PERGUNTA = "Estacionei na calçada em frente à padaria, qual a multa?"


def _rodada(dir_rodadas, nome, configuracao, indice=None, total=None, por_tipo=None, latencia=None):
    total = total or {"perguntas": 59, "recall_5": 0.9, "recall_10": 0.95, "recall_30": 1.0, "mrr": 0.9, "ndcg_10": 0.56,
                      "sancoes": {"essenciais": 39, "nos_30": 39, "recall_30": 1.0}}
    rodada = {"id": nome, "estado": "completa", "configuracao": {"nome": nome, **configuracao},
              "metricas": {"total": total, "por_tipo": por_tipo or {"literal": {"perguntas": 10, "recall_30": 1.0}}}}
    if indice is not None:
        rodada["indice"] = indice
    if latencia is not None:
        rodada["latencia_busca_ms"] = latencia
    pasta = dir_rodadas / nome
    pasta.mkdir(parents=True)
    (pasta / "rodada.json").write_text(json.dumps(rodada), encoding="utf-8")
    linha = {"id": "cas-01", "pergunta": TEXTO_DA_PERGUNTA, "achados": []}
    (pasta / "perguntas.jsonl").write_text(json.dumps(linha, ensure_ascii=False) + "\n", encoding="utf-8")


GEMINI = {"embedding": {"modelo": "google/gemini-embedding-2"}}
ESPARSA = {"nome": "artigo--portugues-k1-1.2-b-0.75", "divisao": "artigo", "preparo": "portugues"}
REFERENCIAS = {
    "passos": [
        {"id": "R1", "titulo": "Embeddings", "pergunta": "Qual embedding?", "results": "specs/015-rag-embeddings/RESULTS.md",
         "escolha": "Gemini Embedding 2",
         "hipotese": [{"item": "o comercial ganha", "numero": "0,753 contra 0,474", "veredito": "confirmada"}],
         "rodadas": [{"rodada": "r1-bge", "papel": "ponto de partida"}, {"rodada": "r1-gemini", "papel": "escolhido"}]},
        {"id": "R3", "titulo": "Busca", "pergunta": "Densa, esparsa ou híbrida?",
         "results": "specs/017-rag-busca-hibrida/RESULTS.md", "escolha": None, "hipotese": [],
         "rodadas": [{"rodada": "r3-esparsa", "papel": "comparada"}, {"rodada": "r3-hibrida", "papel": "comparada"}]},
    ]
}


@pytest.fixture
def trilha(tmp_path):
    rodadas, indices = tmp_path / "rodadas", tmp_path / "indices"
    _rodada(rodadas, "r1-bge", {"embedding": {"modelo": "BAAI/bge-m3"}, "trecho": "dispositivo", "busca": "densa_exata"})
    _rodada(rodadas, "r1-gemini", {**GEMINI, "busca": "densa_exata"}, indice={"modelo": "google/gemini-embedding-2"})
    total_r3 = {"perguntas": 59, "recall_5": 0.5, "recall_10": 0.75, "recall_30": 0.825, "mrr": 0.6, "ndcg_10": 0.38,
                "sancoes": {"essenciais": 39, "nos_30": 28, "recall_30": 0.718},
                "orcamento": {"2000": 0.483, "4000": 0.645, "8000": 0.8}, "citacao_exata": 0.03}
    _rodada(rodadas, "r3-esparsa", {"trecho": {"divisao": "artigo"}, "busca": {"tipo": "esparsa", "preparo": "portugues"}},
            indice={"busca": "esparsa", "esparsa": ESPARSA, "divisao": "artigo"}, total=total_r3,
            por_tipo={"literal": {"perguntas": 10, "recall_30": 0.9, "orcamento": {"2000": 0.9}}},
            latencia={"p50": 0.315, "p95": 0.434})
    _rodada(rodadas, "r3-hibrida",
            {**GEMINI, "trecho": {"divisao": "dispositivo", "entrega": "artigo"}, "busca": {"tipo": "hibrida", "k_rrf": 60}},
            indice={"busca": "hibrida", "modelo": "google/gemini-embedding-2", "esparsa": ESPARSA, "k_rrf": 60,
                    "divisao": "dispositivo", "entrega": "artigo"},
            latencia={"p50": 2.643, "p95": 2.86})
    indices.mkdir()
    (indices / "google--gemini-embedding-2.json").write_text(
        json.dumps({"custo": {"usd": 0.0117, "fonte": "provedor"}}), encoding="utf-8")
    (indices / "BAAI--bge-m3.json").write_text(json.dumps({"custo": {"usd": 0, "fonte": "nenhum"}}), encoding="utf-8")
    orcamento = tmp_path / "orcamento.json"
    orcamento.write_text(json.dumps({"teto_total_usd": 2.0, "gasto_usd": 0.257681, "lancamentos": []}), encoding="utf-8")
    return {"dir_rodadas": rodadas, "dir_indices": indices, "arquivo_orcamento": orcamento}


def _por_id(resumo):
    return {r["id"]: r for r in resumo["rodadas"]}


def test_o_resumo_valida_contra_o_contrato_e_segue_a_ordem_das_referencias(trilha):
    resumo = montar_resumo(REFERENCIAS, **trilha)
    Draft202012Validator(ESQUEMA_TRILHA).validate(resumo)
    assert [r["id"] for r in resumo["rodadas"]] == ["r1-bge", "r1-gemini", "r3-esparsa", "r3-hibrida"]
    assert [(r["passo"], r["papel"]) for r in resumo["rodadas"][:2]] == [("R1", "ponto de partida"), ("R1", "escolhido")]


def test_o_contrato_da_spec_e_o_do_pacote_sao_iguais():
    spec = PROJETO.parents[2] / "specs/017-rag-busca-hibrida/contracts/trilha.schema.json"
    assert json.loads(spec.read_text(encoding="utf-8")) == ESQUEMA_TRILHA


def test_a_configuracao_resumida_de_cada_busca(trilha):
    rodadas = _por_id(montar_resumo(REFERENCIAS, **trilha))
    assert rodadas["r1-gemini"]["configuracao"] == {
        "nome": "r1-gemini", "embedding": "google/gemini-embedding-2", "divisao": "dispositivo", "entrega": None,
        "busca": {"tipo": "densa", "esparsa": None, "k_rrf": None}, "banco": None, "reranker": None, "transformacao": None}
    assert rodadas["r1-bge"]["configuracao"]["divisao"] == "dispositivo"  # o R0 e o R1 gravavam o trecho como texto
    assert rodadas["r3-esparsa"]["configuracao"]["embedding"] is None
    assert rodadas["r3-esparsa"]["configuracao"]["busca"] == {"tipo": "esparsa", "esparsa": "artigo", "k_rrf": None}
    hibrida = rodadas["r3-hibrida"]["configuracao"]
    assert hibrida["entrega"] == "artigo" and hibrida["busca"] == {"tipo": "hibrida", "esparsa": "artigo", "k_rrf": 60}


def test_as_medidas_no_total_e_por_tipo_com_null_no_que_a_rodada_antiga_nao_mede(trilha):
    rodadas = _por_id(montar_resumo(REFERENCIAS, **trilha))
    esparsa = rodadas["r3-esparsa"]
    assert esparsa["total"]["recall_2000"] == 0.483 and esparsa["total"]["recall_8000"] == 0.8
    assert esparsa["total"]["sancoes"] == {"essenciais": 39, "nos_30": 28}
    assert esparsa["por_tipo"]["literal"]["recall_2000"] == 0.9 and esparsa["por_tipo"]["literal"]["sancoes"] is None
    antiga = rodadas["r1-bge"]["total"]
    assert antiga["recall_30"] == 1.0
    assert antiga["recall_2000"] is None and antiga["citacao_exata"] is None


def test_o_tempo_de_busca_e_o_custo_do_indice(trilha):
    rodadas = _por_id(montar_resumo(REFERENCIAS, **trilha))
    assert rodadas["r3-esparsa"]["busca_p50_ms"] == 0.315 and rodadas["r3-esparsa"]["custo_indice_usd"] == 0
    assert rodadas["r3-hibrida"]["custo_indice_usd"] == 0.0117  # o índice denso por dispositivo
    assert rodadas["r1-gemini"]["busca_p50_ms"] is None
    assert rodadas["r1-bge"]["custo_indice_usd"] == 0


def test_os_passos_com_a_hipotese_e_o_gasto_acumulado(trilha):
    resumo = montar_resumo(REFERENCIAS, **trilha)
    r1 = resumo["passos"][0]
    assert r1["id"] == "R1" and r1["escolha"] == "Gemini Embedding 2"
    assert r1["results"] == "specs/015-rag-embeddings/RESULTS.md"
    assert r1["hipotese"] == [{"item": "o comercial ganha", "numero": "0,753 contra 0,474", "veredito": "confirmada"}]
    assert "rodadas" not in r1  # as rodadas vão na lista de rodadas, com o passo
    assert resumo["orcamento"] == {"teto_usd": 2.0, "gasto_usd": 0.257681}


def test_nenhum_texto_de_pergunta_vai_para_o_json(trilha):
    texto = json.dumps(montar_resumo(REFERENCIAS, **trilha), ensure_ascii=False)
    assert TEXTO_DA_PERGUNTA not in texto and "calçada" not in texto


def test_rodada_ausente_e_papel_desconhecido_sao_recusados(trilha):
    falta = {"passos": [{**REFERENCIAS["passos"][0], "rodadas": [{"rodada": "nao-existe", "papel": "escolhido"}]}]}
    with pytest.raises(ErroResumo, match="nao-existe"):
        montar_resumo(falta, **trilha)
    papel = {"passos": [{**REFERENCIAS["passos"][0], "rodadas": [{"rodada": "r1-bge", "papel": "campeã"}]}]}
    with pytest.raises(ErroResumo, match="campeã"):
        montar_resumo(papel, **trilha)


def test_comando_grava_o_json_e_repete_igual(trilha, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)  # rodadas/, indices/ e orcamento.json relativos à pasta do projeto
    (tmp_path / "referencias.yaml").write_text(yaml.safe_dump(REFERENCIAS, allow_unicode=True), encoding="utf-8")
    saida = tmp_path / "docs" / "dados" / "trilha-rag.json"
    assert main(["resumo", "--saida", str(saida)]) == 0
    primeiro = saida.read_bytes()
    Draft202012Validator(ESQUEMA_TRILHA).validate(json.loads(primeiro))
    assert "4 rodadas" in capsys.readouterr().out
    assert main(["resumo", "--saida", str(saida)]) == 0
    assert saida.read_bytes() == primeiro  # sem data de geração: o JSON só muda quando as rodadas mudam


def test_comando_sem_referencias_saida_2(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["resumo", "--saida", str(tmp_path / "x.json")]) == 2
    assert "referencias.yaml" in capsys.readouterr().err


# --- S1: o banco na configuração resumida (T018 do S1) --------------------------------------------------------------


def test_a_rodada_do_banco_traz_o_banco_os_vizinhos_em_comum_e_o_tempo_no_banco(trilha):
    rodada = json.loads((trilha["dir_rodadas"] / "r3-hibrida" / "rodada.json").read_text(encoding="utf-8"))
    pasta = trilha["dir_rodadas"] / "s1-pgvector-hnsw"
    pasta.mkdir()
    rodada.update({
        "id": "s1-pgvector-hnsw",
        "configuracao": {"nome": "s1-pgvector-hnsw", **GEMINI, "trecho": {"divisao": "dispositivo", "entrega": "artigo"}},
        "indice": {"modelo": "google/gemini-embedding-2", "divisao": "dispositivo", "entrega": "artigo",
                   "banco": {"nome": "pgvector", "indice": "hnsw", "precisao": "halfvec", "vizinhos": 100,
                             "parametros": {"m": 16, "ef_construction": 64, "ef_search": 40}},
                   "vizinhos_em_comum": {"30": 0.98765, "100": 0.979}},
        "latencia_busca_ms": {"p50": 5.951, "p95": 7.324},
        "latencia_no_banco_ms": {"p50": 3.249, "p95": 3.751},
    })
    (pasta / "rodada.json").write_text(json.dumps(rodada), encoding="utf-8")
    s1 = {"passos": [*REFERENCIAS["passos"], {
        "id": "S1", "titulo": "Banco de vetores", "pergunta": "Onde guardar os vetores?",
        "results": "specs/018-rag-banco-vetorial/RESULTS.md", "escolha": None, "hipotese": [],
        "rodadas": [{"rodada": "s1-pgvector-hnsw", "papel": "comparada"}]}]}
    resumo = montar_resumo(s1, **trilha)
    Draft202012Validator(ESQUEMA_TRILHA).validate(resumo)
    rodadas = _por_id(resumo)
    banco = rodadas["s1-pgvector-hnsw"]
    assert banco["configuracao"]["banco"] == {"nome": "pgvector", "indice": "hnsw", "precisao": "halfvec",
                                              "parametros": {"m": 16, "ef_construction": 64, "ef_search": 40}}
    assert banco["configuracao"]["busca"]["tipo"] == "densa"
    assert banco["vizinhos_em_comum"] == {"30": 0.9877, "100": 0.979}
    assert banco["no_banco_p50_ms"] == 3.249 and banco["busca_p50_ms"] == 5.951
    antiga = rodadas["r3-hibrida"]
    assert antiga["configuracao"]["banco"] is None
    assert antiga["vizinhos_em_comum"] is None and antiga["no_banco_p50_ms"] is None


# --- R4: o reranker na configuração resumida (T016 do R4) ----------------------------------------------------------


def test_a_rodada_com_reranker_traz_o_reranker_o_tempo_e_o_custo_dele(trilha):
    reranker = {"modelo": "mongodb/rerank-3", "fornecedor": "openrouter", "versao": "rerank-3", "leitura": "artigo",
                "candidatos": 30, "limite_tokens": 32000, "notas": {"arquivo": "notas/r4.json", "sha256": "0" * 64},
                "pares_por_pergunta": {"media": 30, "menor": 30, "maior": 30}, "cortados": 0,
                "latencia_ms": {"p50": 883.901, "p95": 1159.122}, "custo_mil_perguntas_usd": 0.40223}
    _rodada(trilha["dir_rodadas"], "r4-voyage", {**GEMINI, "trecho": {"divisao": "dispositivo", "entrega": "artigo"}, "busca": "densa_exata"},
            indice={"modelo": "google/gemini-embedding-2", "divisao": "dispositivo", "entrega": "artigo"})
    caminho = trilha["dir_rodadas"] / "r4-voyage" / "rodada.json"
    rodada = json.loads(caminho.read_text(encoding="utf-8"))
    caminho.write_text(json.dumps({**rodada, "reranker": reranker}), encoding="utf-8")
    colbert = {**reranker, "modelo": "BAAI/bge-m3", "fornecedor": "local", "arquitetura": "colbert", "custo_mil_perguntas_usd": 0.0}
    _rodada(trilha["dir_rodadas"], "r4-colbert", {**GEMINI, "busca": "densa_exata"}, indice={"modelo": "google/gemini-embedding-2"})
    caminho = trilha["dir_rodadas"] / "r4-colbert" / "rodada.json"
    caminho.write_text(json.dumps({**json.loads(caminho.read_text(encoding="utf-8")), "reranker": colbert}), encoding="utf-8")
    referencias = {"passos": [*REFERENCIAS["passos"], {
        "id": "R4", "titulo": "Reranker", "pergunta": "Reordenar os 30?", "results": "specs/019-rag-reranker/RESULTS.md",
        "escolha": None, "hipotese": [],
        "rodadas": [{"rodada": "r4-voyage", "papel": "escolhido"}, {"rodada": "r4-colbert", "papel": "comparada"}]}]}
    resumo = montar_resumo(referencias, **trilha)
    Draft202012Validator(ESQUEMA_TRILHA).validate(resumo)
    rodadas = _por_id(resumo)
    assert rodadas["r4-voyage"]["configuracao"]["reranker"] == {
        "modelo": "mongodb/rerank-3", "fornecedor": "openrouter", "arquitetura": "cross_encoder", "leitura": "artigo", "candidatos": 30,
        "pergunta": "original"}
    assert rodadas["r4-voyage"]["reranker_p50_ms"] == 883.901
    assert rodadas["r4-voyage"]["reranker_mil_perguntas_usd"] == 0.40223
    assert rodadas["r4-colbert"]["configuracao"]["reranker"]["arquitetura"] == "colbert"
    sem = rodadas["r1-gemini"]
    assert sem["configuracao"]["reranker"] is None and sem["reranker_p50_ms"] is None and sem["reranker_mil_perguntas_usd"] is None


# --- R5: a transformação na configuração resumida, a pergunta lida, o tempo e o custo dela (T016 do R5) --------------


def test_a_rodada_com_transformacao_traz_a_tecnica_a_pergunta_lida_o_tempo_e_o_custo(trilha):
    reranker = {"modelo": "mongodb/rerank-3", "fornecedor": "openrouter", "versao": "rerank-3", "leitura": "artigo",
                "candidatos": 30, "limite_tokens": 32000, "notas": {"arquivo": "notas/r5.json", "sha256": "0" * 64},
                "pares_por_pergunta": {"media": 30, "menor": 30, "maior": 30}, "cortados": 0,
                "latencia_ms": {"p50": 858.0, "p95": 1096.0}, "custo_mil_perguntas_usd": 0.445762,
                "pergunta": "transformada", "reaproveitados": 0}
    transformacao = {
        "tecnica": "reescrita", "prompt": "r5-v1", "modelo": "google/gemini-3.5-flash-lite", "versao_modelo": "google/gemini-3.5-flash-lite",
        "versoes": 1, "inclui_hyde": False, "arquivo": "transformacoes/x.json", "sha256": "0" * 64, "caiu_na_original": 0,
        "latencia_ms": {"p50": 1522.539, "p95": 2124.717},
        "custo_mil_perguntas_usd": {"transformacao": 0.120654, "embedding": 0.007251, "reranker": 0.445762, "total": 0.573667},
    }
    _rodada(trilha["dir_rodadas"], "r5-reescrita", {**GEMINI, "busca": "densa_exata"}, indice={"modelo": "google/gemini-embedding-2"})
    caminho = trilha["dir_rodadas"] / "r5-reescrita" / "rodada.json"
    rodada = json.loads(caminho.read_text(encoding="utf-8"))
    caminho.write_text(json.dumps({**rodada, "reranker": reranker, "transformacao": transformacao}), encoding="utf-8")
    referencias = {"passos": [*REFERENCIAS["passos"], {
        "id": "R5", "titulo": "Transformar a pergunta", "pergunta": "Reescrever ajuda?", "results": "specs/020/RESULTS.md",
        "escolha": None, "hipotese": [], "rodadas": [{"rodada": "r5-reescrita", "papel": "comparada"}]}]}
    resumo = montar_resumo(referencias, **trilha)
    Draft202012Validator(ESQUEMA_TRILHA).validate(resumo)
    rodadas = _por_id(resumo)
    r5 = rodadas["r5-reescrita"]
    assert r5["configuracao"]["transformacao"] == {"tecnica": "reescrita", "modelo": "google/gemini-3.5-flash-lite", "prompt": "r5-v1", "versoes": 1}
    assert r5["configuracao"]["reranker"]["pergunta"] == "transformada"
    assert r5["transformacao_p50_ms"] == 1522.539
    assert r5["transformacao_mil_perguntas_usd"] == 0.127905  # a transformação e o embedding do texto transformado
    sem = rodadas["r1-gemini"]
    assert sem["configuracao"]["transformacao"] is None
    assert sem["transformacao_p50_ms"] is None and sem["transformacao_mil_perguntas_usd"] is None


# --- o gate do R7 (T011 do R7) ----------------------------------------------------------------------------------

GATE = {
    "passo": "R7",
    "separacao": {"auc": 0.9983050847, "auc_ic95": [0.98983, 1.0]},
    "gate": {
        "recusas_certas": {"n": 9, "de": 10, "taxa": 0.9, "ic95_bootstrap": [0.7, 1.0], "ic95_wilson": [0.596, 0.982]},
        "recusas_sem_motivo": {"n": 2, "de": 59, "taxa": 0.0339, "ic95_bootstrap": [0.0, 0.0847457], "ic95_wilson": [0.009, 0.115]},
        "limiar_do_produto": {"valor": 0.62712345, "nota": "só registro"},
    },
}


def _com_r7(trilha, gate="r7-gate"):
    pasta = trilha["dir_rodadas"] / "r7-gate"
    pasta.mkdir()
    (pasta / "gate.json").write_text(json.dumps(GATE), encoding="utf-8")
    passo = {"id": "R7", "titulo": "Gate de abstenção", "pergunta": "A nota separa?", "results": "specs/021/RESULTS.md",
             "escolha": "gate pela maior nota", "hipotese": [], "gate": gate,
             "rodadas": [{"rodada": "r1-gemini", "papel": "ponto de partida"}]}
    return {"passos": [*REFERENCIAS["passos"], passo]}


def test_o_passo_com_gate_traz_a_separacao_e_as_recusas(trilha):
    resumo = montar_resumo(_com_r7(trilha), **trilha)
    Draft202012Validator(ESQUEMA_TRILHA).validate(resumo)
    r7 = resumo["passos"][-1]
    assert r7["gate"] == {
        "rodada": "r7-gate", "auc": 0.9983, "auc_ic95": [0.9898, 1.0],
        "recusas_certas": {"n": 9, "de": 10, "ic95": [0.7, 1.0]},
        "recusas_sem_motivo": {"n": 2, "de": 59, "ic95": [0.0, 0.0847]},
        "limiar_do_produto": 0.6271,
    }


def test_passo_sem_gate_fica_como_antes(trilha):
    resumo = montar_resumo(_com_r7(trilha), **trilha)
    assert all("gate" not in p for p in resumo["passos"][:-1])


def test_rodada_do_gate_ausente_e_recusada(trilha):
    with pytest.raises(ErroResumo, match="rodada do gate r7-nada do R7 não encontrada"):
        montar_resumo(_com_r7(trilha, gate="r7-nada"), **trilha)
