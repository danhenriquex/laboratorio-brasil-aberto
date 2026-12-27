"""`transformar` pela linha de comando: a estimativa, o teto, o orçamento, o lançamento e o erro (T006 do R5)."""

from __future__ import annotations

import json

import pytest
import yaml

from rag_trilha.__main__ import main
from rag_trilha.transformacao import vigiado
from rag_trilha.transformacao.falso import ModeloFalso
from tests.integration.test_rodada_busca import _fabrica, projeto  # noqa: F401  (fixture)

BASE = {"embedding": {"modelo": "falso"}, "trecho": {"divisao": "dispositivo", "entrega": "artigo"}, "busca": "densa_exata", "k_contexto": 10}
HYDE = {"tecnica": "hyde", "prompt": "r5-v1", "modelo": "falso", "versoes": 1, "max_tokens": 300,
        "preco": {"entrada_por_milhao": 0.30, "saida_por_milhao": 2.50}, "teto_usd": 0.05}
ARQUIVO = "transformacoes/hyde-r5-v1-falso.json"


@pytest.fixture
def r5(projeto, monkeypatch):  # noqa: F811
    monkeypatch.setattr(vigiado, "ESPERAS", (0.0, 0.0))
    (projeto / "configuracoes" / "r5-hyde.yaml").write_text(yaml.safe_dump({"nome": "r5-hyde", **BASE, "transformacao": HYDE}), encoding="utf-8")
    return projeto


def _main(*argv, modelo=None):
    modelo = modelo or ModeloFalso(usd_por_chamada=0.001)
    return main(list(argv), fabrica_embedding=_fabrica, fabrica_modelo=lambda _d, _c: modelo), modelo


def _configurar(raiz, **mudancas):
    (raiz / "configuracoes" / "r5-hyde.yaml").write_text(
        yaml.safe_dump({"nome": "r5-hyde", **BASE, "transformacao": {**HYDE, **mudancas}}), encoding="utf-8")


def _orcamento(raiz):
    caminho = raiz / "orcamento.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else {"lancamentos": []}


def test_estimar_nao_chama(r5, capsys):
    codigo, modelo = _main("transformar", "r5-hyde", "--estimar")
    assert codigo == 0 and modelo.chamadas == []
    saida = capsys.readouterr().out
    assert "4 perguntas, técnica hyde, ≈ " in saida and "tokens; estimativa US$ " in saida
    assert "teto da configuração US$ 0,05" in saida and "restam US$ 2,00 no orçamento" in saida
    assert not (r5 / ARQUIVO).exists()


def test_acima_do_teto_nada_e_chamado(r5, capsys):
    _configurar(r5, teto_usd=0.000001)
    codigo, modelo = _main("transformar", "r5-hyde")
    assert codigo == 2 and modelo.chamadas == []
    assert "nada foi chamado" in capsys.readouterr().err
    assert not (r5 / ARQUIVO).exists()


def test_acima_do_que_resta_no_orcamento(r5, capsys):
    (r5 / "orcamento.json").write_text(json.dumps({"teto_total_usd": 2.0, "gasto_usd": 1.9999995, "lancamentos": [
        {"rodada": "antes", "custo_usd": 1.9999995, "tokens_entrada": 0, "tokens_saida": 0, "fonte": "provedor"}]}), encoding="utf-8")
    codigo, modelo = _main("transformar", "r5-hyde")
    assert codigo == 2 and modelo.chamadas == []
    assert "nada foi chamado" in capsys.readouterr().err


def test_o_gasto_vai_para_o_orcamento(r5, capsys):
    codigo, modelo = _main("transformar", "r5-hyde")
    assert codigo == 0 and len(modelo.chamadas) == 4
    [lancamento] = [l for l in _orcamento(r5)["lancamentos"] if l["rodada"].startswith("transformar:hyde-r5-v1-falso:")]
    assert lancamento["custo_usd"] == pytest.approx(0.004) and lancamento["fonte"] == "provedor"
    dados = json.loads((r5 / ARQUIVO).read_text(encoding="utf-8"))
    assert dados["custo"] == {"usd": pytest.approx(0.004), "fonte": "provedor"}
    assert "custo US$ 0,0040 (provedor)" in capsys.readouterr().out


def test_erro_do_provedor_deixa_incompleta_e_lanca_o_gasto(r5, capsys):
    codigo, modelo = _main("transformar", "r5-hyde", modelo=ModeloFalso(usd_por_chamada=0.001, falhar_a_partir_de=3))
    assert codigo == 3
    erro = capsys.readouterr().err
    assert "a transformação falhou na pergunta" in erro and "depois de 3 tentativas" in erro
    assert "o gasto até aqui foi lançado" in erro
    dados = json.loads((r5 / ARQUIVO).read_text(encoding="utf-8"))
    assert dados["estado"] == "incompleta" and len(dados["perguntas"]) == 2
    [lancamento] = [l for l in _orcamento(r5)["lancamentos"] if l["rodada"].startswith("transformar:")]
    assert lancamento["custo_usd"] == pytest.approx(0.002)
    assert len(modelo.chamadas) == 2 + 3  # duas boas e três tentativas na terceira


def test_vetorizar_de_novo_nao_chama_o_modelo(r5, capsys):
    codigo, _ = _main("transformar", "r5-hyde")
    assert codigo == 0
    codigo, modelo = _main("transformar", "r5-hyde", "--vetorizar")
    assert codigo == 0 and modelo.chamadas == []
    assert "vetores gravados" in capsys.readouterr().out
