"""A página da trilha gerada do resumo: números, escape, vereditos e o comando `pagina`."""

from __future__ import annotations

import copy
import json

import pytest

from rag_trilha.__main__ import main
from rag_trilha.pagina import (
    classe_do_veredito,
    descrever,
    medida,
    montar_pagina,
    tempo,
)


def _total(**medidas):
    base = {
        "perguntas": 59, "recall_5": None, "recall_10": None, "recall_30": None, "mrr": None, "ndcg_10": None,
        "recall_2000": None, "recall_4000": None, "recall_8000": None, "citacao_exata": None, "sancoes": None,
    }
    return {**base, **medidas}


def _rodada(passo, papel, nome, *, reranker=None, por_tipo=None, **medidas):
    return {
        "id": f"2026-12-27-{nome}", "passo": passo, "papel": papel,
        "configuracao": {
            "nome": nome, "embedding": "google/gemini-embedding-2", "divisao": "dispositivo", "entrega": "artigo",
            "busca": {"tipo": "densa", "esparsa": None, "k_rrf": None}, "banco": None, "reranker": reranker,
        },
        "total": _total(**medidas), "por_tipo": por_tipo or {},
        "busca_p50_ms": 1.5, "custo_indice_usd": 0.0117, "vizinhos_em_comum": None, "no_banco_p50_ms": None,
        "reranker_p50_ms": 883.9 if reranker else None, "reranker_mil_perguntas_usd": 0.40223 if reranker else None,
    }


RERANKER = {"modelo": "mongodb/rerank-3", "fornecedor": "openrouter", "arquitetura": "cross_encoder", "leitura": "artigo", "candidatos": 30}
RESUMO = {
    "versao": 1,
    "orcamento": {"teto_usd": 2.0, "gasto_usd": 0.368781},
    "passos": [
        {"id": "R0", "titulo": "Ponto de partida", "pergunta": "Quanto acha?", "results": "specs/014/RESULTS.md", "hipotese": [], "escolha": "BGE-M3"},
        {
            "id": "R4", "titulo": "Reranker", "pergunta": "Reordenar <ajuda>?", "results": "specs/019/RESULTS.md",
            "hipotese": [
                {"item": "Sobe pouco", "numero": "0,842", "veredito": "refutada"},
                {"item": "Artigo > dispositivo", "numero": "0,573", "veredito": "confirmou-se"},
                {"item": "Corte", "numero": "19 de 2.070", "veredito": "vale para o aberto"},
            ],
            "escolha": "Voyage lendo o artigo",
        },
    ],
    "rodadas": [
        _rodada("R0", "ponto de partida", "r0", recall_30=0.4737, mrr=0.4025),
        _rodada("R4", "ponto de partida", "r2-pequeno-grande", recall_2000=0.7542, mrr=0.9362,
                por_tipo={"caso_concreto": {"perguntas": 13, "recall_2000": 0.641}}),
        _rodada("R4", "escolhido", "r4-voyage-artigo", reranker=RERANKER, recall_2000=0.8418, mrr=0.9831,
                por_tipo={"caso_concreto": {"perguntas": 13, "recall_2000": 0.795}}),
    ],
}


def test_o_topo_traz_a_medida_do_ultimo_passo_e_o_orcamento():
    html = montar_pagina(RESUMO)
    assert "Dois passos depois, o recall dos dispositivos essenciais chega a 0,842 com 2.000 caracteres" in html
    assert "<b>0,983</b>" in html
    assert "US$ 0,37" in html and "US$ 2,00" in html
    assert "<b>3</b><span>rodadas em 2 passos</span>" in html


def test_cada_passo_tem_secao_com_rodadas_por_tipo_e_hipotese():
    html = montar_pagina(RESUMO)
    assert 'id="r0"' in html and 'id="r4"' in html
    assert "não teve hipótese" in html
    assert "caso concreto <small>13 perguntas</small>" in html
    assert "0,641 → 0,795" in html and "+0,154" in html
    assert "rerank p50 884 ms · US$ 0,40 por mil perguntas" in html
    assert 'href="https://github.com/danhenriquex/laboratorio-brasil-aberto/blob/develop/specs/019/RESULTS.md"' in html


def test_o_texto_do_resumo_passa_por_escape():
    resumo = copy.deepcopy(RESUMO)
    resumo["passos"][1]["hipotese"][0]["item"] = "<script>alert(1)</script>"
    html = montar_pagina(resumo)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
    assert "Reordenar &lt;ajuda&gt;?" in html


def test_o_veredito_vira_classe():
    assert classe_do_veredito("confirmou-se, com mais folga") == "sim"
    assert classe_do_veredito("em parte, só com 4.000") == "parte"
    assert classe_do_veredito("vale para o aberto; refutada para os comerciais") == "parte"
    assert classe_do_veredito("não se confirmou") == "nao"
    assert classe_do_veredito("refutada") == "nao"


def test_descrever_e_tempo():
    c = RESUMO["rodadas"][2]["configuracao"]
    assert descrever(c) == "gemini-embedding-2 · busca por dispositivo, entrega o artigo · rerank rerank-3 lendo o artigo, 30 candidatos"
    assert tempo(16280.6) == "16,3 s"
    assert tempo(5.8) == "5,8 ms"
    assert tempo(None) == "—"


def test_o_comando_grava_a_pagina(tmp_path, capsys):
    entrada = tmp_path / "trilha.json"
    entrada.write_text(json.dumps(RESUMO), encoding="utf-8")
    saida = tmp_path / "painel" / "trilha-rag.html"
    assert main(["pagina", "--entrada", str(entrada), "--saida", str(saida)]) == 0
    assert saida.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
    assert "3 rodadas de 2 passos" in capsys.readouterr().out


def test_o_comando_recusa_sem_o_resumo(tmp_path, capsys):
    codigo = main(["pagina", "--entrada", str(tmp_path / "nao-existe.json"), "--saida", str(tmp_path / "x.html")])
    assert codigo != 0
    assert "rag-trilha resumo" in capsys.readouterr().err


@pytest.mark.parametrize("passo", ["R0", "R1"])
def test_r0_e_r1_usam_o_recall_30(passo):
    assert medida(passo) == "recall_30"
    assert medida("R4") == "recall_2000"


# --- R5: a transformação na linha da configuração e no detalhe (T016 do R5) ----------------------------------------


def test_descrever_e_detalhe_com_a_transformacao():
    from rag_trilha.pagina import detalhe

    rodada = copy.deepcopy(RESUMO["rodadas"][2])
    rodada["passo"] = "R5"
    rodada["configuracao"]["transformacao"] = {"tecnica": "reescrita", "modelo": "google/gemini-3.5-flash-lite", "prompt": "r5-v1", "versoes": 1}
    rodada["configuracao"]["reranker"] = {**RERANKER, "pergunta": "transformada"}
    rodada["transformacao_p50_ms"] = 1522.5
    rodada["transformacao_mil_perguntas_usd"] = 0.127905
    assert descrever(rodada["configuracao"]) == (
        "gemini-embedding-2 · busca por dispositivo, entrega o artigo · reescrita da pergunta (gemini-3.5-flash-lite)"
        " · rerank rerank-3 lendo o artigo e a pergunta transformada, 30 candidatos"
    )
    assert detalhe(rodada) == "MRR 0,983 · transformação p50 1,5 s · rerank p50 884 ms · US$ 0,53 por mil perguntas"
    multiplas = {**rodada["configuracao"], "transformacao": {**rodada["configuracao"]["transformacao"], "tecnica": "multiplas", "versoes": 3},
                 "reranker": None}
    assert "múltiplas consultas, 3 versões (gemini-3.5-flash-lite)" in descrever(multiplas)
    # sem a chave transformacao (resumos antigos) e com o reranker que lê a original, a linha é a do R4
    assert descrever(RESUMO["rodadas"][2]["configuracao"]).endswith("rerank rerank-3 lendo o artigo, 30 candidatos")


def test_o_passo_com_gate_mostra_a_separacao_e_as_recusas():
    resumo = copy.deepcopy(RESUMO)
    resumo["passos"].append({
        "id": "R7", "titulo": "Gate de abstenção", "pergunta": "A nota separa?", "results": "specs/021/RESULTS.md",
        "hipotese": [], "escolha": "gate pela maior nota",
        "gate": {"rodada": "r7-gate", "auc": 0.9983, "auc_ic95": [0.9898, 1.0],
                 "recusas_certas": {"n": 9, "de": 10, "ic95": [0.7, 1.0]},
                 "recusas_sem_motivo": {"n": 2, "de": 59, "ic95": [0.0, 0.0847]}, "limiar_do_produto": 0.6271},
    })
    resumo["rodadas"].append(_rodada("R7", "ponto de partida", "r4-voyage-artigo", reranker=RERANKER, recall_2000=0.8418, mrr=0.9831))
    html = montar_pagina(resumo)
    assert 'id="r7"' in html and "O gate de abstenção" in html
    assert "AUC 0,998 [0,990, 1,000]" in html
    assert "9 de 10" in html and "fora do escopo recusadas" in html
    assert "2 de 59" in html and "recusadas sem motivo" in html
    assert "limiar 0,627" in html


def test_o_passo_sem_gate_nao_mostra_o_bloco():
    assert "O gate de abstenção" not in montar_pagina(RESUMO)
