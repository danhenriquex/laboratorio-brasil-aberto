"""`reranquear` num comercial pela linha de comando: a estimativa, o teto, o orçamento e o erro (T009 do R4).

O rerank do OpenRouter é simulado com o `respx`; a chave é de teste e vem do ambiente.
"""

from __future__ import annotations

import json

import httpx
import pytest
import respx
import yaml
from rag_trilha.__main__ import main
from rag_trilha.reranker import openrouter
from rag_trilha.reranker.openrouter import URL

from tests.integration.test_rodada_busca import _fabrica, projeto  # noqa: F401  (fixture)

CHAVE = "sk-or-v1-chave-de-teste-que-nao-pode-vazar"
BASE = {"embedding": {"modelo": "falso"}, "trecho": {"divisao": "dispositivo", "entrega": "artigo"}, "busca": "densa_exata", "k_contexto": 10}
RERANKER = {
    "modelo": "cohere/rerank-5-pro", "fornecedor": "openrouter", "leitura": "artigo", "candidatos": 3,
    "preco": {"por_milhao": 0.05}, "teto_usd": 0.10, "limite_tokens": 32768,
}
CUSTO = 0.00001  # por chamada, no usage


def _responder(requisicao: httpx.Request) -> httpx.Response:
    corpo = json.loads(requisicao.content)
    resultados = [{"index": i, "relevance_score": 1 / (1 + i)} for i in range(len(corpo["documents"]))][::-1]
    return httpx.Response(200, json={"model": "rerank-v5.0-pro", "results": resultados, "usage": {"total_tokens": 200, "cost": CUSTO}})


def _configurar(raiz, nome, **reranker):
    configuracao = {"nome": nome, **BASE, "reranker": {**RERANKER, **reranker}}
    (raiz / "configuracoes" / f"{nome}.yaml").write_text(yaml.safe_dump(configuracao), encoding="utf-8")


@pytest.fixture
def comercial(projeto, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OPENROUTER_API_KEY", CHAVE)
    monkeypatch.setattr(openrouter, "ESPERAS", (0.0, 0.0))
    _configurar(projeto, "r4-com")
    assert main(["indexar", "r4-com"], fabrica_embedding=_fabrica) == 0
    return projeto


def _orcamento(raiz):
    caminho = raiz / "orcamento.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else None


def _notas(raiz, nome="r4-com"):
    return json.loads((raiz / "notas" / f"{nome}.json").read_text(encoding="utf-8"))


@respx.mock
def test_estimar_nao_chama(comercial, capsys):
    rota = respx.post(URL).mock(side_effect=_responder)
    assert main(["reranquear", "r4-com", "--estimar"], fabrica_embedding=_fabrica) == 0
    saida = capsys.readouterr().out
    assert rota.call_count == 0
    assert "5 perguntas, 15 pares" in saida and "estimativa US$" in saida
    assert "teto da configuração US$ 0,10" in saida and "restam US$ 2,00 no orçamento" in saida
    assert not (comercial / "notas" / "r4-com.json").exists() and _orcamento(comercial) is None


@respx.mock
def test_sem_a_chave(comercial, monkeypatch, capsys):
    monkeypatch.delenv("OPENROUTER_API_KEY")
    rota = respx.post(URL).mock(side_effect=_responder)
    assert main(["reranquear", "r4-com"], fabrica_embedding=_fabrica) == 2
    assert "OPENROUTER_API_KEY ausente" in capsys.readouterr().err and rota.call_count == 0


@respx.mock
def test_recusa_acima_do_teto_da_configuracao(comercial, capsys):
    _configurar(comercial, "r4-com", teto_usd=0.0000001)
    rota = respx.post(URL).mock(side_effect=_responder)
    assert main(["reranquear", "r4-com"], fabrica_embedding=_fabrica) == 2
    erro = capsys.readouterr().err
    assert "passa do teto da configuração" in erro and "nada foi chamado" in erro
    assert rota.call_count == 0 and _orcamento(comercial) is None


@respx.mock
def test_recusa_acima_do_que_resta_no_orcamento(comercial, capsys):
    lancamento = {"rodada": "antes", "custo_usd": 1.9999999, "tokens_entrada": 0, "tokens_saida": 0, "fonte": "provedor"}
    (comercial / "orcamento.json").write_text(
        json.dumps({"teto_total_usd": 2.0, "gasto_usd": 1.9999999, "lancamentos": [lancamento]}), encoding="utf-8"
    )
    rota = respx.post(URL).mock(side_effect=_responder)
    assert main(["reranquear", "r4-com"], fabrica_embedding=_fabrica) == 2
    assert "do que resta no orçamento" in capsys.readouterr().err and rota.call_count == 0


@respx.mock
def test_as_notas_e_o_lancamento_no_orcamento(comercial, capsys):
    rota = respx.post(URL).mock(side_effect=_responder)
    assert main(["reranquear", "r4-com"], fabrica_embedding=_fabrica) == 0
    saida = capsys.readouterr().out
    assert rota.call_count == 5
    assert "estimativa US$" in saida and "notas de r4-com (completa)" in saida and "(provedor)" in saida
    notas = _notas(comercial)
    assert notas["estado"] == "completa" and notas["reranker"]["versao"] == "rerank-v5.0-pro"
    assert notas["custo"]["usd"] == pytest.approx(5 * CUSTO) and notas["custo"]["fonte"] == "provedor"
    lancamentos = _orcamento(comercial)["lancamentos"]
    assert len(lancamentos) == 1 and lancamentos[0]["rodada"].startswith("reranquear:r4-com:")
    assert lancamentos[0]["custo_usd"] == pytest.approx(5 * CUSTO) and lancamentos[0]["fonte"] == "provedor"
    assert CHAVE not in saida


@respx.mock
def test_erro_do_provedor_deixa_as_notas_incompletas_e_lanca_o_gasto(comercial, capsys):
    falha = httpx.Response(503, json={"error": "fora"})
    respx.post(URL).mock(side_effect=[_responder, _responder, falha, falha, falha])
    assert main(["reranquear", "r4-com"], fabrica_embedding=_fabrica) == 3
    erro = capsys.readouterr().err
    assert "na pergunta" in erro and "3 tentativas" in erro and "o gasto até aqui foi lançado" in erro
    notas = _notas(comercial)
    assert notas["estado"] == "incompleta" and len(notas["perguntas"]) == 2
    lancamentos = _orcamento(comercial)["lancamentos"]
    assert len(lancamentos) == 1 and lancamentos[0]["custo_usd"] == pytest.approx(2 * CUSTO)


@respx.mock
def test_retomar_estima_e_cobra_so_o_que_falta(comercial, capsys):
    rota = respx.post(URL).mock(side_effect=_responder)
    assert main(["reranquear", "r4-com", "--ate", "2"], fabrica_embedding=_fabrica) == 0
    capsys.readouterr()
    assert main(["reranquear", "r4-com", "--estimar"], fabrica_embedding=_fabrica) == 0
    assert "3 perguntas" in capsys.readouterr().out
    assert main(["reranquear", "r4-com"], fabrica_embedding=_fabrica) == 0
    assert rota.call_count == 5
    assert _notas(comercial)["estado"] == "completa"
    assert [l["custo_usd"] for l in _orcamento(comercial)["lancamentos"]] == pytest.approx([2 * CUSTO, 3 * CUSTO])


@respx.mock
def test_posicao_pela_linha_de_comando(comercial, capsys):
    respx.post(URL).mock(side_effect=_responder)
    assert main(["reranquear", "r4-com"], fabrica_embedding=_fabrica) == 0
    assert main(["rodar", "r4-com", "--so-busca"], fabrica_embedding=_fabrica) == 0
    capsys.readouterr()
    pasta = next((comercial / "rodadas").iterdir()).name
    assert main(["posicao", pasta, "--perguntas", "lit-01,par-01"]) == 0
    linhas = capsys.readouterr().out.splitlines()
    assert any(l.startswith(f"lit-01  {pasta}  essencial art305 na posição") and "(densa:" in l for l in linhas)
    assert any(l.startswith(f"par-01  {pasta}") for l in linhas)


def test_posicao_de_pergunta_que_nao_esta_na_rodada(comercial, capsys):
    (comercial / "configuracoes" / "base.yaml").write_text(yaml.safe_dump({"nome": "base", **BASE}), encoding="utf-8")
    assert main(["indexar", "base"], fabrica_embedding=_fabrica) == 0
    assert main(["rodar", "base", "--so-busca"], fabrica_embedding=_fabrica) == 0
    capsys.readouterr()
    pasta = next((comercial / "rodadas").iterdir()).name
    assert main(["posicao", pasta, "--perguntas", "xx-99"]) == 2
    assert "xx-99 não está na rodada" in capsys.readouterr().err
    assert main(["posicao", "nao-existe", "--perguntas", "lit-01"]) == 2
