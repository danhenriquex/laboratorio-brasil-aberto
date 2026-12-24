"""`indexar` e `rodar` com um embedding comercial, de ponta a ponta e sem rede (T012; research R2 e R6 do R1)."""

from __future__ import annotations

import json

import pytest
import respx
import yaml
from jsonschema import Draft202012Validator

from rag_trilha.__main__ import main
from rag_trilha.indice import ESQUEMA_INDICE
from rag_trilha.openrouter import URL
from tests.integration.test_rodada_busca import ESQUEMA_RODADA, _unica_rodada, projeto  # noqa: F401 (fixture)
from tests.unit.test_openrouter import CHAVE, MODELO, _responder


@pytest.fixture
def comercial(projeto, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OPENROUTER_API_KEY", CHAVE)
    configuracao = {
        "nome": "comercial",
        "embedding": {
            "modelo": MODELO, "fornecedor": "openrouter",
            "preco": {"entrada_por_milhao": 0.13}, "teto_por_indexacao_usd": 0.10,
        },
        "trecho": "dispositivo", "busca": "densa_exata",
    }
    (projeto / "configuracoes" / "comercial.yaml").write_text(yaml.safe_dump(configuracao), encoding="utf-8")
    return projeto


def _todos_os_arquivos(pasta) -> str:
    return "".join(p.read_bytes().decode("utf-8", errors="replace") for p in pasta.rglob("*") if p.is_file())


def test_indexar_grava_o_indice_e_o_lancamento_e_rodar_nao_chama(comercial, capsys):
    with respx.mock:
        rota = respx.post(URL).mock(side_effect=_responder(custo=0.0001, tokens=50))
        assert main(["indexar", "comercial"]) == 0
        chamadas = len(rota.calls)
    # 142 textos distintos em lotes de 64 (3 chamadas) e as 6 perguntas do conjunto, uma por chamada
    assert chamadas == 3 + 6
    saida = capsys.readouterr().out
    assert "146 trechos" in saida and "custo" in saida and "provedor" in saida

    indice = json.loads((comercial / "indices" / "openai--text-embedding-3-large.json").read_text(encoding="utf-8"))
    Draft202012Validator(ESQUEMA_INDICE, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(indice)
    assert indice["estado"] == "completo" and indice["fornecedor"] == "openrouter" and indice["dimensao"] == 3
    assert indice["custo"] == {"usd": pytest.approx(9 * 0.0001), "tokens_entrada": 9 * 50, "fonte": "provedor"}
    assert indice["custo_mil_perguntas_usd"] == pytest.approx(0.0001 * 1000)  # cada pergunta custou US$ 0,0001

    orcamento = json.loads((comercial / "orcamento.json").read_text(encoding="utf-8"))
    (lancamento,) = orcamento["lancamentos"]
    assert lancamento["rodada"] == f"indexacao:{MODELO}:{indice['data']}"
    assert lancamento["custo_usd"] == pytest.approx(9 * 0.0001) and lancamento["fonte"] == "provedor"

    # a rodada só lê o índice: com o respx sem rota, qualquer chamada falharia, e a rede externa está bloqueada
    with respx.mock(assert_all_called=False) as simulado:
        assert main(["rodar", "comercial", "--so-busca"]) == 0
        assert len(simulado.calls) == 0
    rodada = json.loads((_unica_rodada(comercial) / "rodada.json").read_text(encoding="utf-8"))
    Draft202012Validator(ESQUEMA_RODADA, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(rodada)
    assert rodada["estado"] == "completa" and rodada["indice"]["modelo"] == MODELO
    assert rodada["indice"]["custo_mil_perguntas_usd"] == pytest.approx(0.1)  # FR-007 nos comerciais

    assert CHAVE not in _todos_os_arquivos(comercial)


def test_indexar_de_novo_nao_chama_nem_lanca(comercial):
    with respx.mock:
        respx.post(URL).mock(side_effect=_responder())
        assert main(["indexar", "comercial"]) == 0
    with respx.mock(assert_all_called=False) as simulado:
        assert main(["indexar", "comercial"]) == 0
        assert len(simulado.calls) == 0
    orcamento = json.loads((comercial / "orcamento.json").read_text(encoding="utf-8"))
    assert len(orcamento["lancamentos"]) == 1


# --- R2: o índice de uma divisão, pelo comercial (T007 do R2) ----------------------------------------------------


def test_indexar_a_divisao_lanca_com_o_nome_dela_e_reaproveita_as_perguntas(comercial, capsys):
    configuracao = yaml.safe_load((comercial / "configuracoes" / "comercial.yaml").read_text(encoding="utf-8"))
    configuracao.update({"nome": "comercial-artigo", "trecho": {"divisao": "artigo"}})
    (comercial / "configuracoes" / "comercial-artigo.yaml").write_text(yaml.safe_dump(configuracao), encoding="utf-8")
    with respx.mock:
        respx.post(URL).mock(side_effect=_responder(custo=0.0001, tokens=50))
        assert main(["indexar", "comercial"]) == 0
    with respx.mock:
        rota = respx.post(URL).mock(side_effect=_responder(custo=0.0001, tokens=50))
        assert main(["indexar", "comercial-artigo"]) == 0
        chamadas = len(rota.calls)
    assert "(artigo)" in capsys.readouterr().out

    indice = json.loads((comercial / "indices" / "openai--text-embedding-3-large--artigo.json").read_text(encoding="utf-8"))
    Draft202012Validator(ESQUEMA_INDICE, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(indice)
    assert indice["perguntas_reaproveitadas"] is not None
    assert chamadas == -(-indice["textos_distintos"] // 64)  # só os lotes dos trechos: nenhuma pergunta

    orcamento = json.loads((comercial / "orcamento.json").read_text(encoding="utf-8"))
    assert orcamento["lancamentos"][-1]["rodada"] == f"indexacao:{MODELO}:artigo:{indice['data']}"

    with respx.mock(assert_all_called=False) as simulado:
        assert main(["rodar", "comercial-artigo", "--so-busca"]) == 0
        assert len(simulado.calls) == 0
    rodada = json.loads(next(p for p in (comercial / "rodadas").glob("*-comercial-artigo/rodada.json")).read_text(encoding="utf-8"))
    Draft202012Validator(ESQUEMA_RODADA, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(rodada)
    assert rodada["indice"]["divisao"] == "artigo"
    assert CHAVE not in _todos_os_arquivos(comercial)
