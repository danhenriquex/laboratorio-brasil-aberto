"""A tabela lado a lado das rodadas, com as medidas e o custo de cada índice (T015; research R9 do R1)."""

from __future__ import annotations

import json
import time

import pytest

from rag_trilha.__main__ import main
from rag_trilha.tabela import ErroTabela, linha_da_rodada, montar_tabela


def _rodada(pasta, nome, modelo, recall, sancoes=(6, 39)):
    por_tipo = {
        "literal": {"recall_30": recall + 0.1, "ndcg_10": 0.4},
        "parafrase": {"recall_30": recall, "ndcg_10": 0.3},
        "caso_concreto": {"recall_30": recall - 0.2, "ndcg_10": 0.1},
    }
    total = {"perguntas": 59, "recall_30": recall, "ndcg_10": recall - 0.1,
             "sancoes": {"essenciais": sancoes[1], "nos_30": sancoes[0], "recall_30": sancoes[0] / sancoes[1]}}
    rodada = {"id": nome, "estado": "completa", "configuracao": {"nome": nome, "embedding": {"modelo": modelo}},
              "metricas": {"total": total, "por_tipo": por_tipo}}
    destino = pasta / nome
    destino.mkdir(parents=True)
    (destino / "rodada.json").write_text(json.dumps(rodada), encoding="utf-8")
    return destino


def _indice(pasta, modelo, **extra):
    dados = {"modelo": modelo, "estado": "completo", "dimensao": 1024, "bytes_trechos": 8_504_070, "tempo_s": 108.4,
             "latencia_pergunta_ms": {"p50": 119.3, "p95": 155.4},
             "custo": {"usd": 0, "tokens_entrada": 0, "fonte": "nenhum"}, "custo_mil_perguntas_usd": None, **extra}
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / f"{modelo.replace('/', '--')}.json").write_text(json.dumps(dados), encoding="utf-8")


@pytest.fixture
def medidas(tmp_path):
    rodadas, indices = tmp_path / "rodadas", tmp_path / "indices"
    a = _rodada(rodadas, "r-bge", "BAAI/bge-m3", 0.474)
    b = _rodada(rodadas, "r-gemini", "google/gemini-embedding-2", 0.753, sancoes=(12, 39))
    c = _rodada(rodadas, "r-sem-indice", "fulano/sem-indice", 0.5)
    _indice(indices, "BAAI/bge-m3")
    _indice(indices, "google/gemini-embedding-2", dimensao=3072, bytes_trechos=24_000_000, tempo_s=111.3,
            latencia_pergunta_ms={"p50": 628.8, "p95": 803.8},
            custo={"usd": 0.0117, "tokens_entrada": 58508, "fonte": "provedor"}, custo_mil_perguntas_usd=0.004496)
    return [a, b, c], indices


def test_uma_linha_por_rodada_na_ordem_dada(medidas):
    pastas, indices = medidas
    texto = montar_tabela([pastas[1], pastas[0]], dir_indices=indices)
    linhas = [l for l in texto.splitlines() if l.startswith("| ") and "---" not in l]
    assert len(linhas) == 3  # cabeçalho e duas rodadas
    assert "google/gemini-embedding-2" in linhas[1] and "BAAI/bge-m3" in linhas[2]


def test_a_linha_traz_a_busca_as_sancoes_e_as_medidas(medidas):
    pastas, indices = medidas
    linha = linha_da_rodada(pastas[1], dir_indices=indices)
    assert linha["modelo"] == "google/gemini-embedding-2" and linha["rodada"] == "r-gemini"
    assert linha["recall_30"] == "0,753" and linha["ndcg_10"] == "0,653"
    assert linha["literal"] == "0,853" and linha["caso_concreto"] == "0,553" and linha["varias_normas"] == "—"
    assert linha["sancoes"] == "12/39"
    assert linha["dimensao"] == "3072" and linha["vetores"] == "24,0 MB" and linha["tempo"] == "111 s"
    assert linha["pergunta_p50"] == "629 ms"
    assert linha["custo"] == "US$ 0,0117" and linha["mil_perguntas"] == "US$ 0,004496"


def test_aberto_sem_custo(medidas):
    pastas, indices = medidas
    linha = linha_da_rodada(pastas[0], dir_indices=indices)
    assert linha["custo"] == "nenhum" and linha["mil_perguntas"] == "—"


def test_indice_ausente_deixa_as_medidas_vazias(medidas):
    pastas, indices = medidas
    linha = linha_da_rodada(pastas[2], dir_indices=indices)
    assert linha["recall_30"] == "0,500"
    assert all(linha[c] == "—" for c in ("dimensao", "vetores", "tempo", "pergunta_p50", "custo", "mil_perguntas"))


def test_rodada_inexistente(tmp_path):
    with pytest.raises(ErroTabela, match="nao-existe"):
        linha_da_rodada(tmp_path / "nao-existe", dir_indices=tmp_path)


def test_comando_grava_com_saida_e_sem_modelo(medidas, tmp_path, monkeypatch, capsys):
    pastas, indices = medidas
    monkeypatch.chdir(tmp_path)  # indices/ relativo à pasta do projeto
    inicio = time.perf_counter()
    assert main(["tabela", *map(str, pastas), "--saida", "tabela.md"]) == 0
    assert time.perf_counter() - inicio < 60  # SC-005
    texto = (tmp_path / "tabela.md").read_text(encoding="utf-8")
    assert sum(l.startswith("| ") for l in texto.splitlines()) == 4  # cabeçalho e três rodadas
    assert "google/gemini-embedding-2" in texto
    assert "tabela.md" in capsys.readouterr().out

    assert main(["tabela", str(pastas[0])]) == 0
    assert "BAAI/bge-m3" in capsys.readouterr().out


def test_comando_com_rodada_inexistente_saida_2(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["tabela", "nao-existe"]) == 2
    assert "nao-existe" in capsys.readouterr().err


# --- R2: as colunas da divisão (T017 do R2) ------------------------------------------------------------------------


def _rodada_r2(pasta, nome, divisao, entrega=None):
    destino = _rodada(pasta, nome, "google/gemini-embedding-2", 1.0, sancoes=(39, 39))
    rodada = json.loads((destino / "rodada.json").read_text(encoding="utf-8"))
    rodada["indice"] = {"modelo": "google/gemini-embedding-2", "divisao": divisao, **({"entrega": entrega} if entrega else {})}
    rodada["metricas"]["total"].update(
        {"orcamento": {"2000": 0.836, "4000": 0.9449, "8000": 1.0}, "entregue_30_chars": 16191.3,
         "citacao_exata": 0.0328, "dispositivos_por_achado": 10.77}
    )
    (destino / "rodada.json").write_text(json.dumps(rodada), encoding="utf-8")
    return destino


def test_a_linha_traz_a_divisao_o_contexto_igualado_e_a_citacao(medidas, tmp_path):
    _, indices = medidas
    (indices / "google--gemini-embedding-2--artigo.json").write_text(
        json.dumps({"dimensao": 3072, "tempo_s": 18.1, "tamanho_trechos": {"media": 678.6, "mediana": 362, "maximo": 6225},
                    "custo": {"usd": 0.0122, "tokens_entrada": 60903, "fonte": "provedor"}}),
        encoding="utf-8",
    )
    linha = linha_da_rodada(_rodada_r2(tmp_path / "r2", "r-artigo", "artigo"), dir_indices=indices)
    assert linha["divisao"] == "artigo"
    assert linha["recall_4000"] == "0,945"
    assert linha["entregue_30"] == "16.191"
    assert linha["citacao_exata"] == "3,3%"
    assert linha["tamanho_medio"] == "679"
    assert linha["custo"] == "US$ 0,0122" and linha["tempo"] == "18 s"  # as medidas do índice da divisão


def test_rodada_do_r1_sem_os_campos_novos_mostra_traco(medidas):
    pastas, indices = medidas
    linha = linha_da_rodada(pastas[1], dir_indices=indices)
    assert linha["divisao"] == "dispositivo"
    assert all(linha[c] == "—" for c in ("recall_4000", "entregue_30", "citacao_exata", "tamanho_medio"))
    assert linha["custo"] == "US$ 0,0117"  # o índice por dispositivo, como no R1


def test_entrega_por_artigo_usa_o_indice_por_dispositivo(medidas, tmp_path):
    _, indices = medidas
    linha = linha_da_rodada(_rodada_r2(tmp_path / "r2", "r-pg", "dispositivo", entrega="artigo"), dir_indices=indices)
    assert linha["divisao"] == "dispositivo, entrega artigo"
    assert linha["custo"] == "US$ 0,0117"


def test_o_cabecalho_traz_as_colunas_novas(medidas):
    pastas, indices = medidas
    cabecalho = montar_tabela(pastas[:1], dir_indices=indices).splitlines()[0]
    for rotulo in ("divisão", "recall com 4.000", "entregue nos 30", "citação exata", "tamanho médio"):
        assert rotulo in cabecalho


# --- R3: a busca, o recall com 2.000 caracteres e o tempo de busca (T014 do R3) ------------------------------------


def _rodada_r3(pasta, nome, indice, configuracao_busca, latencia=None):
    destino = _rodada_r2(pasta, nome, indice["divisao"], indice.get("entrega"))
    rodada = json.loads((destino / "rodada.json").read_text(encoding="utf-8"))
    rodada["indice"] = indice
    rodada["configuracao"]["busca"] = configuracao_busca
    if configuracao_busca.get("tipo") == "esparsa":
        del rodada["configuracao"]["embedding"]
    if latencia:
        rodada["latencia_busca_ms"] = latencia
    (destino / "rodada.json").write_text(json.dumps(rodada), encoding="utf-8")
    return destino


ESPARSA_ARTIGO = {"nome": "artigo--portugues-k1-1.2-b-0.75", "divisao": "artigo", "preparo": "portugues"}


def test_a_esparsa_mostra_a_unidade_e_traco_no_modelo_no_custo_e_na_pergunta(medidas, tmp_path):
    _, indices = medidas
    (indices / "esparso--artigo--portugues-k1-1.2-b-0.75.json").write_text(
        json.dumps({"nome": ESPARSA_ARTIGO["nome"], "trechos": 364, "tempo_s": 0.412, "bytes_indice": 570852}),
        encoding="utf-8",
    )
    pasta = _rodada_r3(tmp_path / "r3", "r-esparsa", {"busca": "esparsa", "esparsa": ESPARSA_ARTIGO, "divisao": "artigo"},
                       {"tipo": "esparsa", "preparo": "portugues", "k1": 1.2, "b": 0.75}, {"p50": 0.315, "p95": 0.434})
    linha = linha_da_rodada(pasta, dir_indices=indices)
    assert linha["busca"] == "esparsa no artigo"
    assert all(linha[c] == "—" for c in ("modelo", "custo", "pergunta_p50", "mil_perguntas", "dimensao"))
    assert linha["busca_p50"] == "0,3 ms"
    assert linha["recall_2000"] == "0,836"
    assert linha["tempo"] == "0,4 s"  # o índice esparso, montado na máquina
    assert linha["vetores"] == "0,6 MB"  # o tamanho do índice esparso (T026, FR-009)


def test_a_hibrida_mostra_a_esparsa_e_o_k_e_o_custo_da_densa(medidas, tmp_path):
    _, indices = medidas
    indice = {"busca": "hibrida", "modelo": "google/gemini-embedding-2", "esparsa": ESPARSA_ARTIGO, "k_rrf": 60,
              "divisao": "dispositivo", "entrega": "artigo"}
    pasta = _rodada_r3(tmp_path / "r3", "r-hibrida", indice,
                       {"tipo": "hibrida", "k_rrf": 60, "esparsa": {"divisao": "artigo"}}, {"p50": 2.643, "p95": 2.86})
    linha = linha_da_rodada(pasta, dir_indices=indices)
    assert linha["busca"] == "híbrida: esparsa no artigo, k 60"
    assert linha["modelo"] == "google/gemini-embedding-2"
    assert linha["divisao"] == "dispositivo, entrega artigo"
    assert linha["custo"] == "US$ 0,0117" and linha["pergunta_p50"] == "629 ms"  # o índice denso por dispositivo
    assert linha["busca_p50"] == "2,6 ms"


def test_a_rodada_densa_do_r2_mostra_densa_e_a_do_r1_traco_no_tempo(medidas, tmp_path):
    pastas, indices = medidas
    r2 = linha_da_rodada(_rodada_r2(tmp_path / "r2", "r-artigo", "artigo"), dir_indices=indices)
    assert r2["busca"] == "densa" and r2["recall_2000"] == "0,836"
    r1 = linha_da_rodada(pastas[1], dir_indices=indices)
    assert r1["busca"] == "densa"
    assert r1["busca_p50"] == "—" and r1["recall_2000"] == "—"


def test_o_cabecalho_traz_as_colunas_do_r3(medidas):
    pastas, indices = medidas
    cabecalho = montar_tabela(pastas[:1], dir_indices=indices).splitlines()[0]
    for rotulo in ("busca", "recall com 2.000", "busca p50", "tamanho do índice"):
        assert rotulo in cabecalho


# --- S1: o banco de cada rodada (T018 do S1) ------------------------------------------------------------------------

BANCO_HNSW = {"nome": "pgvector", "indice": "hnsw", "precisao": "halfvec", "vizinhos": 100, "carga": "2026-12-27T02:37:47+00:00"}


def _rodada_do_banco(pasta, nome, banco=BANCO_HNSW, em_comum=None, no_banco=None):
    destino = _rodada(pasta, nome, "google/gemini-embedding-2", 0.989)
    rodada = json.loads((destino / "rodada.json").read_text(encoding="utf-8"))
    rodada["configuracao"]["nome"] = nome
    rodada["indice"] = {"modelo": "google/gemini-embedding-2", "divisao": "dispositivo", "entrega": "artigo", "banco": banco,
                        "vizinhos_em_comum": em_comum or {"30": 0.988, "100": 0.979}}
    rodada["latencia_busca_ms"] = {"p50": 5.951, "p95": 7.324}
    if no_banco is not None:
        rodada["latencia_no_banco_ms"] = no_banco
    (destino / "rodada.json").write_text(json.dumps(rodada), encoding="utf-8")
    return destino


def _carga(dir_cargas, nome, espaco_bytes):
    dir_cargas.mkdir(parents=True, exist_ok=True)
    (dir_cargas / f"{nome}.json").write_text(json.dumps({"configuracao": nome, "espaco_bytes": espaco_bytes}), encoding="utf-8")


def test_a_rodada_do_banco_mostra_o_banco_os_vizinhos_em_comum_e_o_tempo_no_banco(medidas, tmp_path):
    _, indices = medidas
    cargas = tmp_path / "cargas"
    pasta = _rodada_do_banco(tmp_path / "rodadas-s1", "s1-pgvector-hnsw", no_banco={"p50": 3.249, "p95": 3.751})
    _carga(cargas, "s1-pgvector-hnsw", 39_944_192)
    linha = linha_da_rodada(pasta, dir_indices=indices, dir_cargas=cargas)
    assert linha["banco"] == "pgvector hnsw halfvec"
    assert linha["em_comum"] == "0,988 / 0,979"
    assert linha["no_banco_p50"] == "3,2 ms" and linha["busca_p50"] == "6,0 ms"
    assert linha["vetores"] == "39,9 MB"  # o espaço no banco, da carga, e não o arquivo de vetores do índice denso


def test_o_banco_que_nao_informa_o_tempo_e_a_carga_ausente_mostram_traco(medidas, tmp_path):
    _, indices = medidas
    chroma = {"nome": "chroma", "indice": "hnsw", "precisao": "float32", "vizinhos": 100}
    pasta = _rodada_do_banco(tmp_path / "rodadas-s1", "s1-chroma-hnsw", banco=chroma)
    linha = linha_da_rodada(pasta, dir_indices=indices, dir_cargas=tmp_path / "sem-cargas")
    assert linha["banco"] == "chroma hnsw float32"
    assert linha["no_banco_p50"] == "—" and linha["vetores"] == "—"


def test_a_densa_em_numpy_mostra_memoria_e_traco_nos_vizinhos(medidas, tmp_path):
    pastas, indices = medidas
    linha = linha_da_rodada(pastas[1], dir_indices=indices, dir_cargas=tmp_path / "cargas")
    assert linha["banco"] == "memória"
    assert linha["em_comum"] == "—" and linha["no_banco_p50"] == "—"
    assert linha["vetores"] == "24,0 MB"  # o índice denso, como antes


def test_o_cabecalho_traz_as_colunas_do_s1(medidas):
    pastas, indices = medidas
    cabecalho = montar_tabela(pastas[:1], dir_indices=indices).splitlines()[0]
    for rotulo in ("banco", "vizinhos em comum (30 / 100)", "busca no banco p50"):
        assert rotulo in cabecalho


# --- R4: o reranker, a leitura, o MRR e a latência dele (T016 do R4) -----------------------------------------------


def _rodada_r4(pasta, nome, reranker):
    destino = _rodada_r2(pasta, nome, "dispositivo", entrega="artigo")
    rodada = json.loads((destino / "rodada.json").read_text(encoding="utf-8"))
    rodada["metricas"]["total"]["mrr"] = 0.98321
    rodada["reranker"] = reranker
    (destino / "rodada.json").write_text(json.dumps(rodada), encoding="utf-8")
    return destino


VOYAGE = {"modelo": "mongodb/rerank-3", "fornecedor": "openrouter", "versao": "rerank-3", "leitura": "artigo", "candidatos": 30,
          "limite_tokens": 32000, "notas": {"arquivo": "notas/r4-voyage-artigo.json", "sha256": "0" * 64},
          "pares_por_pergunta": {"media": 30, "menor": 30, "maior": 30}, "cortados": 0,
          "latencia_ms": {"p50": 883.9, "p95": 1159.1}, "custo_mil_perguntas_usd": 0.40223}


def test_a_linha_traz_o_reranker_a_leitura_e_o_tempo_dele(medidas, tmp_path):
    _, indices = medidas
    linha = linha_da_rodada(_rodada_r4(tmp_path / "r4", "r4-voyage", VOYAGE), dir_indices=indices)
    assert linha["reranker"] == "mongodb/rerank-3, 30 candidatos"
    assert linha["leitura"] == "artigo"
    assert linha["mrr"] == "0,983"
    assert linha["reranker_p50"] == "884 ms"
    assert linha["reranker_mil"] == "US$ 0,40223"


def test_o_reranker_aberto_e_o_colbert(medidas, tmp_path):
    _, indices = medidas
    bge = {**VOYAGE, "modelo": "BAAI/bge-reranker-v2-m3", "fornecedor": "local", "latencia_ms": {"p50": 16280.6, "p95": 24721.5},
           "custo_mil_perguntas_usd": 0.0}
    colbert = {**bge, "modelo": "BAAI/bge-m3", "arquitetura": "colbert", "leitura": "artigo", "latencia_ms": {"p50": 1056.0, "p95": 27852.0}}
    linha_bge = linha_da_rodada(_rodada_r4(tmp_path / "r4", "r4-bge", bge), dir_indices=indices)
    linha_colbert = linha_da_rodada(_rodada_r4(tmp_path / "r4", "r4-colbert", colbert), dir_indices=indices)
    assert linha_bge["reranker_p50"] == "16,3 s" and linha_bge["reranker_mil"] == "nenhum"
    assert linha_colbert["reranker"] == "BAAI/bge-m3 (colbert), 30 candidatos"


def test_rodada_sem_reranker_tem_traco(medidas):
    pastas, indices = medidas
    linha = linha_da_rodada(pastas[1], dir_indices=indices)
    assert linha["reranker"] == "—" and linha["leitura"] == "—"
    assert linha["reranker_p50"] == "—" and linha["reranker_mil"] == "—"


def test_o_cabecalho_traz_as_colunas_do_r4(medidas):
    pastas, indices = medidas
    cabecalho = montar_tabela(pastas[:1], dir_indices=indices).splitlines()[0]
    for rotulo in ("reranker", "leitura", "MRR", "reranker p50", "reranker por mil perguntas"):
        assert rotulo in cabecalho


# --- R5: a transformação da pergunta, a pergunta lida, o tempo e o custo dela (T016 do R5) --------------------------

TRANSFORMACAO = {
    "tecnica": "reescrita", "prompt": "r5-v1", "modelo": "google/gemini-3.5-flash-lite", "versao_modelo": "google/gemini-3.5-flash-lite",
    "versoes": 1, "inclui_hyde": False, "arquivo": "transformacoes/reescrita-r5-v1-gemini-3.5-flash-lite.json", "sha256": "0" * 64,
    "caiu_na_original": 0, "latencia_ms": {"p50": 1522.5, "p95": 2124.7},
    "custo_mil_perguntas_usd": {"transformacao": 0.120654, "embedding": 0.007251, "reranker": 0.445762, "total": 0.573667},
}


def _rodada_r5(pasta, nome, reranker, transformacao):
    destino = _rodada_r4(pasta, nome, reranker)
    rodada = json.loads((destino / "rodada.json").read_text(encoding="utf-8"))
    rodada["transformacao"] = transformacao
    (destino / "rodada.json").write_text(json.dumps(rodada), encoding="utf-8")
    return destino


def test_a_linha_traz_a_transformacao_a_pergunta_lida_o_tempo_e_o_custo(medidas, tmp_path):
    _, indices = medidas
    reranker = {**VOYAGE, "pergunta": "transformada", "reaproveitados": 0}
    linha = linha_da_rodada(_rodada_r5(tmp_path / "r5", "r5-reescrita-transformada", reranker, TRANSFORMACAO), dir_indices=indices)
    assert linha["transformacao"] == "reescrita (r5-v1, gemini-3.5-flash-lite)"
    assert linha["pergunta_lida"] == "transformada"
    assert linha["transformacao_p50"] == "1,5 s"
    assert linha["transformacao_mil"] == "US$ 0,127905"  # a transformação e o embedding do texto transformado
    assert linha["total_mil"] == "US$ 0,573667"


def test_sem_reranker_a_pergunta_lida_e_traco_e_nas_multiplas_aparecem_as_versoes(medidas, tmp_path):
    _, indices = medidas
    multiplas = {**TRANSFORMACAO, "tecnica": "multiplas", "versoes": 3, "custo_mil_perguntas_usd": {
        "transformacao": 0.173293, "embedding": 0.010275, "reranker": None, "total": 0.183568}}
    destino = _rodada_r2(tmp_path / "r5", "r5-multiplas", "dispositivo", entrega="artigo")
    rodada = json.loads((destino / "rodada.json").read_text(encoding="utf-8"))
    (destino / "rodada.json").write_text(json.dumps({**rodada, "transformacao": multiplas}), encoding="utf-8")
    linha = linha_da_rodada(destino, dir_indices=indices)
    assert linha["transformacao"] == "multiplas, 3 versões (r5-v1, gemini-3.5-flash-lite)"
    assert linha["pergunta_lida"] == "—"
    assert linha["total_mil"] == "US$ 0,183568"


def test_rodada_do_r4_le_a_original_e_rodada_sem_transformacao_tem_traco(medidas, tmp_path):
    pastas, indices = medidas
    linha = linha_da_rodada(_rodada_r4(tmp_path / "r4", "r4-voyage", VOYAGE), dir_indices=indices)
    assert linha["pergunta_lida"] == "original"
    assert linha["transformacao"] == "—" and linha["transformacao_p50"] == "—" and linha["transformacao_mil"] == "—"
    assert linha["total_mil"] == "—"
    sem = linha_da_rodada(pastas[1], dir_indices=indices)
    assert sem["transformacao"] == "—" and sem["pergunta_lida"] == "—"


def test_o_cabecalho_traz_as_colunas_do_r5(medidas):
    pastas, indices = medidas
    cabecalho = montar_tabela(pastas[:1], dir_indices=indices).splitlines()[0]
    for rotulo in ("transformação", "pergunta lida", "transformação p50", "transformação por mil perguntas", "total por mil perguntas"):
        assert rotulo in cabecalho
