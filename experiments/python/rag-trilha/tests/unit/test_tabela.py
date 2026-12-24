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
