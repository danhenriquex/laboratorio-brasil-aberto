"""O rerank do OpenRouter, com o `respx` e sem rede (T009 do R4; research R4, R5 e R8)."""

from __future__ import annotations

import json

import httpx
import pytest
import respx
from rag_trilha.config import Segredo
from rag_trilha.orcamento import ErroOrcamento, Orcamento
from rag_trilha.reranker import ErroReranker, openrouter
from rag_trilha.reranker.openrouter import URL, RerankerOpenRouter, estimar

CHAVE = "sk-or-v1-chave-de-teste-que-nao-pode-vazar"
MODELO = "cohere/rerank-5-pro"


@pytest.fixture(autouse=True)
def _sem_espera(monkeypatch):
    monkeypatch.setattr(openrouter, "ESPERAS", (0.0, 0.0))


def _responder(custo=0.00001, tokens=200, sem_custo=False, sem_uso=False, modelo="rerank-v5.0-pro"):
    """Resposta no formato do rerank: ordenada pela nota (a maior primeiro), cada resultado com o `index` enviado."""

    def resposta(requisicao: httpx.Request) -> httpx.Response:
        corpo = json.loads(requisicao.content)
        resultados = [
            {"index": i, "relevance_score": len(d) / 100, "document": {"text": d}} for i, d in enumerate(corpo["documents"])
        ]
        resultados.sort(key=lambda r: -r["relevance_score"])
        uso = {"total_tokens": tokens}
        if not sem_custo:
            uso["cost"] = custo
        dados = {"id": "gen-1", "model": modelo, "provider": "Cohere", "results": resultados}
        if not sem_uso:
            dados["usage"] = uso
        return httpx.Response(200, json=dados)

    return resposta


def _reranker(teto_usd=0.10, orcamento=None, limite_tokens=32768, ja_gasto=0.0):
    return RerankerOpenRouter(
        MODELO, chave=Segredo(CHAVE), prazo_s=5.0, preco_por_milhao=0.05, teto_usd=teto_usd,
        limite_tokens=limite_tokens, orcamento=orcamento, ja_gasto=ja_gasto,
    )


TEXTOS = ["um", "três tres", "dois d"]


@respx.mock
def test_o_corpo_enviado():
    rota = respx.post(URL).mock(side_effect=_responder())
    _reranker().avaliar("a pergunta", TEXTOS)
    pedido = rota.calls[0].request
    corpo = json.loads(pedido.content)
    assert corpo == {"model": MODELO, "query": "a pergunta", "documents": TEXTOS, "top_n": 3}
    assert pedido.headers["Authorization"] == f"Bearer {CHAVE}"


@respx.mock
def test_as_notas_seguem_o_index_e_nao_a_ordem_da_resposta():
    respx.post(URL).mock(side_effect=_responder())
    avaliacao = _reranker().avaliar("a pergunta", TEXTOS)
    assert avaliacao.notas == [0.02, 0.09, 0.06]
    assert avaliacao.cortados == [False, False, False]


@respx.mock
def test_o_custo_vem_do_usage_e_a_versao_do_modelo_devolvido():
    respx.post(URL).mock(side_effect=_responder(custo=0.00002, tokens=400))
    reranker = _reranker()
    avaliacao = reranker.avaliar("a pergunta", TEXTOS)
    assert avaliacao.custo.usd == pytest.approx(0.00002)
    assert avaliacao.custo.fonte == "provedor" and avaliacao.custo.tokens_entrada == 400
    assert reranker.versao == "rerank-v5.0-pro"
    assert reranker.gasto.usd == pytest.approx(0.00002)


@respx.mock
def test_sem_custo_no_usage_o_custo_e_estimado_pelos_tokens():
    respx.post(URL).mock(side_effect=_responder(tokens=1000, sem_custo=True))
    avaliacao = _reranker().avaliar("a pergunta", TEXTOS)
    assert avaliacao.custo.fonte == "estimado"
    assert avaliacao.custo.usd == pytest.approx(1000 * 0.05 / 1e6)


@respx.mock
def test_sem_usage_o_custo_e_a_estimativa_pessimista():
    respx.post(URL).mock(side_effect=_responder(sem_uso=True))
    avaliacao = _reranker().avaliar("a pergunta", TEXTOS)
    tokens, usd = estimar("a pergunta", TEXTOS, 0.05)
    assert avaliacao.custo.fonte == "estimado" and avaliacao.custo.usd == pytest.approx(usd)
    assert avaliacao.custo.tokens_entrada == tokens


def test_estimar_conta_a_pergunta_em_cada_par_com_3_caracteres_por_token():
    tokens, usd = estimar("abc", ["abcdef", "a"], 0.05)
    assert tokens == 5  # (3 + 6 + 3 + 1) / 3 = 4,33 → 5
    assert usd == pytest.approx(5 * 0.05 / 1e6)


@respx.mock
def test_corte_pelo_pior_caso_de_tokens():
    respx.post(URL).mock(side_effect=_responder())
    avaliacao = _reranker(limite_tokens=2).avaliar("abc", ["abcdef", "a"])
    assert avaliacao.cortados == [True, False]  # 9 caracteres = 3 tokens passa de 2; 4 caracteres = 2 tokens não passa


@respx.mock
@pytest.mark.parametrize("status", [429, 500, 503])
def test_nova_tentativa_nos_erros_passageiros(status):
    rota = respx.post(URL).mock(side_effect=[httpx.Response(status, json={"error": "x"}), _responder()])
    avaliacao = _reranker().avaliar("a pergunta", TEXTOS)
    assert rota.call_count == 2 and len(avaliacao.notas) == 3


@respx.mock
def test_nova_tentativa_no_timeout():
    rota = respx.post(URL).mock(side_effect=[httpx.ReadTimeout("devagar"), _responder()])
    _reranker().avaliar("a pergunta", TEXTOS)
    assert rota.call_count == 2


@respx.mock
def test_desiste_depois_de_3_tentativas():
    rota = respx.post(URL).mock(return_value=httpx.Response(503, json={"error": "fora"}))
    with pytest.raises(ErroReranker) as erro:
        _reranker().avaliar("a pergunta", TEXTOS)
    assert rota.call_count == 3
    assert erro.value.saida == 3 and "3 tentativas" in str(erro.value) and "503" in str(erro.value)


@respx.mock
def test_erro_do_pedido_nao_tenta_de_novo():
    rota = respx.post(URL).mock(return_value=httpx.Response(400, json={"error": "modelo inválido"}))
    with pytest.raises(ErroReranker) as erro:
        _reranker().avaliar("a pergunta", TEXTOS)
    assert rota.call_count == 1 and erro.value.saida == 3 and "400" in str(erro.value)


@respx.mock
def test_a_mensagem_de_erro_nao_leva_a_chave():
    respx.post(URL).mock(return_value=httpx.Response(401, text=f"chave {CHAVE} recusada"))
    with pytest.raises(ErroReranker) as erro:
        _reranker().avaliar("a pergunta", TEXTOS)
    assert CHAVE not in str(erro.value) and "***" in str(erro.value)
    assert erro.value.__cause__ is None and erro.value.__suppress_context__


@respx.mock
def test_resposta_sem_todos_os_indices_e_erro():
    respx.post(URL).mock(return_value=httpx.Response(200, json={"model": "m", "results": [{"index": 0, "relevance_score": 1}], "usage": {"cost": 0.0, "total_tokens": 1}}))
    with pytest.raises(ErroReranker, match="1 notas para 3"):
        _reranker().avaliar("a pergunta", TEXTOS)


@respx.mock
def test_o_teto_da_configuracao_recusa_antes_de_chamar():
    rota = respx.post(URL).mock(side_effect=_responder())
    _, usd = estimar("a pergunta", TEXTOS, 0.05)
    with pytest.raises(ErroReranker, match="teto"):
        _reranker(teto_usd=0.10, ja_gasto=0.10 - usd / 2).avaliar("a pergunta", TEXTOS)
    assert rota.call_count == 0


@respx.mock
def test_o_orcamento_total_recusa_antes_de_chamar(tmp_path):
    rota = respx.post(URL).mock(side_effect=_responder())
    orcamento = Orcamento(caminho=tmp_path / "orcamento.json", teto_total_usd=0.000001)
    with pytest.raises(ErroOrcamento):
        _reranker(orcamento=orcamento).avaliar("a pergunta", ["x" * 3000])
    assert rota.call_count == 0
