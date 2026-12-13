import json
from datetime import UTC, datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from series_bcb.api import criar_app
from series_bcb.config import Configuracao
from tests.conftest import EXPECTATIVAS, SGS, RelogioFalso, fixture_json
from tests.contrato import validar_resposta
from tests.integration.conftest import COLETADO_EM, assert_problema, fixture_resp, json_resp

ENTIDADE = f"{EXPECTATIVAS}/ExpectativasMercadoAnuais"
BASE_CALCULO = "expectativas informadas nos 30 dias anteriores à data da pesquisa"
CHAVES_EXPECTATIVA = {"indicador", "ano_referencia", "mediana", "numero_respondentes"}


def _odata(linhas: list[dict]) -> httpx.Response:
    return json_resp(json.dumps({"@odata.context": "x", "value": linhas}).encode())


@pytest.fixture
def focus(mock_fontes):
    return mock_fontes.get(ENTIDADE).mock(return_value=fixture_resp("focus-anuais-ipca-e-selic-top40.json"))


def test_expectativas_recentes(pedir, focus):
    r = pedir("/v1/expectativas")
    assert r.status_code == 200
    dados, meta = r.json()["dados"], r.json()["meta"]
    assert dados["data_pesquisa"] == "2026-11-27"
    assert dados["base_calculo"] == BASE_CALCULO
    assert dados["expectativas"] == [
        {"indicador": "selic", "ano_referencia": "2026", "mediana": 13.75, "numero_respondentes": 144},
        {"indicador": "selic", "ano_referencia": "2027", "mediana": 13.0, "numero_respondentes": 143},
        {"indicador": "ipca", "ano_referencia": "2026", "mediana": 5.1715, "numero_respondentes": 147},
        {"indicador": "ipca", "ano_referencia": "2027", "mediana": 5.1885, "numero_respondentes": 146},
    ]
    assert dados["ausentes"] == []
    assert meta["fonte"] == "Banco Central do Brasil — Expectativas de Mercado (Focus)"
    assert meta["licenca"] == "ODbL" and meta["coletado_em"] == COLETADO_EM
    assert len(meta["consultas"]) == 1
    assert meta["url_fonte"] == meta["consultas"][0]["url_fonte"]
    assert meta["url_fonte"].startswith(ENTIDADE + "?")
    assert "bcnet" not in r.text  # o @odata.context, com host interno, não é repassado


def test_so_o_ipca(pedir, focus):
    r = pedir("/v1/expectativas/ipca", "/v1/expectativas/{indicador}")
    assert [(e["indicador"], e["ano_referencia"]) for e in r.json()["dados"]["expectativas"]] == [
        ("ipca", "2026"),
        ("ipca", "2027"),
    ]


def test_expectativas_fora_nao_afeta_indicadores(pedir, mock_fontes):
    mock_fontes.get(ENTIDADE).mock(side_effect=httpx.ConnectError("fora"))
    mock_fontes.get(f"{SGS}/bcdata.sgs.432/dados/ultimos/1?formato=json").mock(
        return_value=fixture_resp("sgs-432-ultimo.json")
    )
    mock_fontes.get(f"{SGS}/bcdata.sgs.13522/dados/ultimos/1?formato=json").mock(
        return_value=fixture_resp("sgs-13522-ultimo.json")
    )
    corpo = assert_problema(pedir("/v1/expectativas"), 502, "fonte-indisponivel")
    assert "expectativas" in corpo["detail"].lower()
    assert pedir("/v1/indicadores/atuais").status_code == 200


def test_indicador_fora_dos_oferecidos(pedir, focus):
    assert_problema(pedir("/v1/expectativas/cambio", "/v1/expectativas/{indicador}"), 404, "nao-encontrado")
    assert focus.call_count == 0


def test_ano_ausente_na_pesquisa_mais_recente(pedir, mock_fontes):
    linhas = [
        l
        for l in fixture_json("focus-anuais-ipca-e-selic-top40.json")["value"]
        if not (l["Data"] == "2026-11-27" and l["Indicador"] == "Selic" and l["DataReferencia"] == "2027")
    ]
    mock_fontes.get(ENTIDADE).mock(return_value=_odata(linhas))
    dados = pedir("/v1/expectativas").json()["dados"]
    assert dados["data_pesquisa"] == "2026-11-27"
    assert [(e["indicador"], e["ano_referencia"]) for e in dados["expectativas"]] == [
        ("selic", "2026"),
        ("ipca", "2026"),
        ("ipca", "2027"),
    ]
    assert dados["ausentes"] == [{"indicador": "selic", "ano_referencia": "2027"}]


def test_virada_do_ano(mock_fontes):
    linhas = [
        {"Indicador": ind, "Data": "2026-12-31", "DataReferencia": ano, "Mediana": mediana, "numeroRespondentes": 100}
        for ind, ano, mediana in (
            ("IPCA", "2026", 5.0), ("IPCA", "2027", 4.5), ("IPCA", "2028", 4.0),
            ("Selic", "2026", 15.0), ("Selic", "2027", 13.0), ("Selic", "2028", 11.0),
        )
    ]  # fmt: skip
    mock_fontes.get(ENTIDADE).mock(return_value=_odata(linhas))
    relogio = RelogioFalso(datetime(2027, 1, 2, 15, 0, tzinfo=UTC))
    with TestClient(criar_app(Configuracao(), relogio=relogio)) as c:
        r = c.get("/v1/expectativas")
    validar_resposta("GET", "/v1/expectativas", r)
    assert [(e["indicador"], e["ano_referencia"]) for e in r.json()["dados"]["expectativas"]] == [
        ("selic", "2027"),
        ("selic", "2028"),
        ("ipca", "2027"),
        ("ipca", "2028"),
    ]


def test_copia_guardada_e_desatualizada(pedir, focus, relogio):
    pedir("/v1/expectativas")
    pedir("/v1/expectativas/selic", "/v1/expectativas/{indicador}")
    assert focus.call_count == 1
    relogio.avancar(3601)
    focus.mock(side_effect=httpx.ConnectError("fora"))
    meta = pedir("/v1/expectativas").json()["meta"]
    assert meta["desatualizado"] is True and meta["coletado_em"] == COLETADO_EM


def test_nenhuma_comparacao_com_valores_realizados(pedir, focus):
    dados = pedir("/v1/expectativas").json()["dados"]
    assert set(dados) == {"data_pesquisa", "base_calculo", "expectativas", "ausentes"}
    assert all(set(e) == CHAVES_EXPECTATIVA for e in dados["expectativas"])
