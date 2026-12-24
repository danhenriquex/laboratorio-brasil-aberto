"""Embeddings comerciais pelo OpenRouter, com o `respx` e sem rede (T010; research R2 e R6 do R1)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import httpx
import numpy as np
import pytest
import respx
import yaml

from rag_trilha.__main__ import main
from rag_trilha.config import Segredo
from rag_trilha.corpus import VERSAO, ler_corpus
from rag_trilha.embeddings import Formato
from rag_trilha.indice import indexar
from rag_trilha.modelos import ErroModelo
from rag_trilha.openrouter import LOTE, URL, EmbeddingOpenRouter
from rag_trilha.orcamento import ErroOrcamento, Orcamento, TetoAtingido
from tests.conftest import ler_fixture
from tests.integration.test_rodada_busca import projeto  # noqa: F401 (fixture)

CHAVE = "sk-or-v1-chave-de-teste-que-nao-pode-vazar"
MODELO = "openai/text-embedding-3-large"


def _vetor(texto: str) -> list[float]:
    """Vetor previsível, sem normalizar: o número no fim do texto ("t 7" → [7, 1, 0]) ou, sem número, o tamanho."""
    ultimo = texto.split()[-1] if texto.split() else ""
    return [float(ultimo) if ultimo.isdigit() else float(len(texto)), 1.0, 0.0]


def _responder(custo=0.0001, tokens=10, invertido=True, sem_custo=False):
    """Resposta no formato da OpenAI; com `invertido`, os itens vêm fora de ordem, cada um com o seu `index`."""

    def resposta(requisicao: httpx.Request) -> httpx.Response:
        corpo = json.loads(requisicao.content)
        dados = [{"object": "embedding", "index": i, "embedding": _vetor(t)} for i, t in enumerate(corpo["input"])]
        if invertido:
            dados.reverse()
        uso = {"prompt_tokens": tokens, "total_tokens": tokens}
        if not sem_custo:
            uso["cost"] = custo
        return httpx.Response(200, json={"object": "list", "model": corpo["model"], "data": dados, "usage": uso})

    return resposta


def _embedding(teto_usd=0.10, preco=0.13, orcamento=None):
    return EmbeddingOpenRouter(
        MODELO, chave=Segredo(CHAVE), prazo_s=5.0, preco_por_milhao=preco, teto_usd=teto_usd, orcamento=orcamento
    )


TEXTOS = [f"t {i}" for i in range(130)]


# --- a chamada ---------------------------------------------------------------------------------------------------


@respx.mock
def test_lotes_de_64_com_o_corpo_da_openai():
    rota = respx.post(URL).mock(side_effect=_responder())
    _embedding().vetorizar(TEXTOS)
    assert LOTE == 64
    corpos = [json.loads(c.request.content) for c in rota.calls]
    assert [len(c["input"]) for c in corpos] == [64, 64, 2]
    assert all(c["model"] == MODELO and set(c) == {"model", "input"} for c in corpos)
    assert [t for c in corpos for t in c["input"]] == TEXTOS
    assert rota.calls[0].request.headers["Authorization"] == f"Bearer {CHAVE}"


@respx.mock
def test_a_ordem_segue_o_input_e_os_vetores_saem_normalizados():
    respx.post(URL).mock(side_effect=_responder(invertido=True))
    vetores = _embedding().vetorizar(TEXTOS)
    assert vetores.shape == (130, 3) and vetores.dtype == np.float32
    assert np.allclose(np.linalg.norm(vetores, axis=1), 1.0)
    esperado = np.array([_vetor(t) for t in TEXTOS], dtype=np.float32)
    esperado /= np.linalg.norm(esperado, axis=1, keepdims=True)
    assert np.allclose(vetores, esperado, atol=1e-6)


# --- o custo -----------------------------------------------------------------------------------------------------


@respx.mock
def test_custo_do_provedor_quando_vem_usage_cost():
    respx.post(URL).mock(side_effect=_responder(custo=0.0002, tokens=100))
    embedding = _embedding()
    embedding.vetorizar(TEXTOS)
    assert embedding.custo() == {"usd": pytest.approx(0.0006), "tokens_entrada": 300, "fonte": "provedor"}


@respx.mock
def test_custo_estimado_pelos_tokens_sem_usage_cost():
    respx.post(URL).mock(side_effect=_responder(tokens=1_000, sem_custo=True))
    embedding = _embedding(preco=0.13)
    embedding.vetorizar(TEXTOS)
    assert embedding.custo() == {"usd": pytest.approx(3 * 1_000 * 0.13 / 1e6), "tokens_entrada": 3_000, "fonte": "estimado"}


# --- erros -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "resposta",
    [
        httpx.Response(400, json={"error": {"message": f"chave {CHAVE} sem permissão"}}),
        httpx.Response(500, text=f"erro interno ao usar {CHAVE}"),
        httpx.ReadTimeout("prazo estourado"),
        httpx.Response(200, json={"object": "list", "usage": {"prompt_tokens": 3}}),
    ],
    ids=["4xx", "5xx", "prazo", "sem-data"],
)
@respx.mock
def test_erros_viram_erro_modelo_sem_a_chave(resposta):
    respx.post(URL).mock(side_effect=[resposta])
    with pytest.raises(ErroModelo) as erro:
        _embedding().vetorizar(["t 1"])
    assert erro.value.saida == 3
    assert CHAVE not in str(erro.value) and MODELO in str(erro.value)


# --- teto --------------------------------------------------------------------------------------------------------


@respx.mock
def test_teto_atingido_antes_do_lote_nao_chama():
    # cada lote custa US$ 0,05 no provedor; com teto de US$ 0,10, o terceiro lote não sai
    rota = respx.post(URL).mock(side_effect=_responder(custo=0.05))
    embedding = _embedding(teto_usd=0.10)
    with pytest.raises(TetoAtingido):
        embedding.vetorizar(TEXTOS)
    assert len(rota.calls) == 2
    assert embedding.custo()["usd"] == pytest.approx(0.10)


@respx.mock
def test_orcamento_total_conferido_antes_do_lote(tmp_path):
    rota = respx.post(URL).mock(side_effect=_responder())
    orcamento = Orcamento(caminho=tmp_path / "orcamento.json", teto_total_usd=2.00)
    orcamento.lancamentos.append({"rodada": "antes", "custo_usd": 2.00, "tokens_entrada": 0, "tokens_saida": 0, "fonte": "provedor"})
    with pytest.raises(ErroOrcamento):
        _embedding(orcamento=orcamento).vetorizar(["t 1"])
    assert len(rota.calls) == 0


@respx.mock
def test_indice_incompleto_pelo_teto_e_com_o_custo_ate_ali(tmp_path):
    # o teto confere o pior caso estimado antes de cada lote; o provedor cobrou US$ 0,11 no primeiro, e o segundo não sai
    respx.post(URL).mock(side_effect=_responder(custo=0.11))
    corpus = ler_corpus(ler_fixture("compilacao-extrato.html"), versao=VERSAO)
    embedding = _embedding(teto_usd=0.10)
    with pytest.raises(TetoAtingido):
        indexar(
            corpus=corpus, perguntas=[], embedding=embedding, formato=Formato.da_configuracao(None),
            dir_dados=tmp_path / "dados", dir_indices=tmp_path / "indices", agora=datetime(2026, 12, 24, tzinfo=UTC),
        )
    pasta = tmp_path / "dados" / "vetores" / "openai--text-embedding-3-large" / VERSAO
    dados = json.loads((pasta / "indice.json").read_text(encoding="utf-8"))
    assert dados["estado"] == "incompleto" and "teto" in dados["motivo"] and dados["fornecedor"] == "openrouter"
    assert embedding.custo()["usd"] == pytest.approx(0.11)  # o lote que saiu foi cobrado


# --- pela linha de comando: configuração, chave e lançamento ------------------------------------------------------


def _comercial(projeto, **trocas):
    bloco = {
        "modelo": MODELO, "fornecedor": "openrouter",
        "preco": {"entrada_por_milhao": 0.13}, "teto_por_indexacao_usd": 0.10,
    }
    bloco.update(trocas)
    bloco = {k: v for k, v in bloco.items() if v is not None}
    configuracao = {"nome": "comercial", "embedding": bloco, "trecho": "dispositivo", "busca": "densa_exata"}
    (projeto / "configuracoes" / "comercial.yaml").write_text(yaml.safe_dump(configuracao), encoding="utf-8")


def test_sem_chave_saida_2(projeto, capsys):  # noqa: F811
    _comercial(projeto)
    assert main(["indexar", "comercial"]) == 2
    assert "defina OPENROUTER_API_KEY no .env" in capsys.readouterr().err


@pytest.mark.parametrize("campo", ["preco", "teto_por_indexacao_usd"])
def test_sem_preco_ou_teto_saida_2(projeto, capsys, monkeypatch, campo):  # noqa: F811
    monkeypatch.setenv("OPENROUTER_API_KEY", CHAVE)
    _comercial(projeto, **{campo: None})
    assert main(["indexar", "comercial"]) == 2
    assert f"a configuração comercial não tem embedding.{campo}" in capsys.readouterr().err


@respx.mock
def test_teto_pela_linha_de_comando_lanca_o_gasto_e_sai_3(projeto, capsys, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OPENROUTER_API_KEY", CHAVE)
    _comercial(projeto, teto_por_indexacao_usd=0.10)
    respx.post(URL).mock(side_effect=_responder(custo=0.11))
    assert main(["indexar", "comercial"]) == 3
    erro = capsys.readouterr().err
    assert "incompleto" in erro and "teto" in erro and CHAVE not in erro
    orcamento = json.loads((projeto / "orcamento.json").read_text(encoding="utf-8"))
    lancamento = orcamento["lancamentos"][-1]
    assert lancamento["rodada"].startswith(f"indexacao:{MODELO}:") and lancamento["custo_usd"] == pytest.approx(0.11)
    assert lancamento["fonte"] == "provedor"


# --- limite de tokens (FR-006) -----------------------------------------------------------------------------------


@respx.mock
def test_medidas_do_comercial_com_o_limite_e_os_cortados_no_pior_caso():
    respx.post(URL).mock(side_effect=_responder())
    embedding = EmbeddingOpenRouter(
        MODELO, chave=Segredo(CHAVE), prazo_s=5.0, preco_por_milhao=0.13, teto_usd=0.10, limite_tokens=3
    )
    embedding.vetorizar(["t 1", "um texto de doze", "t 2"])  # 3, 16 e 3 caracteres: só o do meio passa de 3 tokens
    assert embedding.medidas() == {
        "limite_tokens": 3, "trechos_cortados": 1, "pico_memoria_bytes": None, "bytes_modelo": None,
    }


def test_sem_limite_na_configuracao_as_medidas_ficam_nulas():
    assert _embedding().medidas()["limite_tokens"] is None and _embedding().medidas()["trechos_cortados"] is None
