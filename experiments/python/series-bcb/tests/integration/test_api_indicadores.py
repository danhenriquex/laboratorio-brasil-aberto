import time

import httpx

from tests.conftest import SGS
from tests.integration.conftest import COLETADO_EM, assert_problema, atrasada, fixture_resp, json_resp

ROTA = "/v1/indicadores/atuais"
URL_432 = f"{SGS}/bcdata.sgs.432/dados/ultimos/1?formato=json"
URL_13522 = f"{SGS}/bcdata.sgs.13522/dados/ultimos/1?formato=json"


def _mock_padrao(mock_fontes):
    return (
        mock_fontes.get(URL_432).mock(return_value=fixture_resp("sgs-432-ultimo.json")),
        mock_fontes.get(URL_13522).mock(return_value=fixture_resp("sgs-13522-ultimo.json")),
    )


def test_os_dois_indicadores_com_procedencia(pedir, mock_fontes):
    _mock_padrao(mock_fontes)
    r = pedir(ROTA)
    assert r.status_code == 200
    corpo = r.json()
    selic, ipca = corpo["dados"]["selic_meta"], corpo["dados"]["ipca_12_meses"]
    assert selic == {
        "serie": {
            "codigo": "432",
            "nome": "Taxa de juros: meta Selic definida pelo Copom",
            "unidade": "% a.a.",
            "periodicidade": "diaria",
        },
        "data_referencia": "2026-12-05",
        "valor": 15.0,
    }
    assert ipca["serie"]["codigo"] == "13522" and ipca["serie"]["unidade"] == "% em 12 meses"
    assert (ipca["data_referencia"], ipca["valor"]) == ("2026-10-01", 4.63)
    meta = corpo["meta"]
    assert meta["fonte"] == "Banco Central do Brasil — SGS"
    assert meta["licenca"] == "ODbL"
    assert meta["url_fonte"] == SGS
    assert meta["coletado_em"] == COLETADO_EM and meta["desatualizado"] is False
    assert meta["consultas"] == [
        {"url_fonte": URL_432, "coletado_em": COLETADO_EM, "desatualizado": False},
        {"url_fonte": URL_13522, "coletado_em": COLETADO_EM, "desatualizado": False},
    ]


def test_ipca_sem_o_mes_mais_recente_nao_e_estimado(pedir, mock_fontes):
    mock_fontes.get(URL_432).mock(return_value=fixture_resp("sgs-432-ultimo.json"))
    mock_fontes.get(URL_13522).mock(return_value=json_resp(b'[{"data":"01/09/2026","valor":"4.58"}]'))
    ipca = pedir(ROTA).json()["dados"]["ipca_12_meses"]
    assert (ipca["data_referencia"], ipca["valor"]) == ("2026-09-01", 4.58)


def test_falha_de_uma_serie_diz_qual(pedir, mock_fontes):
    mock_fontes.get(URL_432).mock(return_value=fixture_resp("sgs-432-ultimo.json"))
    mock_fontes.get(URL_13522).mock(return_value=httpx.Response(503, text="fora"))
    corpo = assert_problema(pedir(ROTA), 502, "fonte-indisponivel")
    assert "13522" in corpo["detail"] and "IPCA acumulado em 12 meses" in corpo["detail"]
    assert "432" not in corpo["detail"].replace("13522", "")


def test_resposta_html_da_432(pedir, mock_fontes):
    mock_fontes.get(URL_432).mock(return_value=fixture_resp("sgs-pagina-html.html"))
    mock_fontes.get(URL_13522).mock(return_value=fixture_resp("sgs-13522-ultimo.json"))
    corpo = assert_problema(pedir(ROTA), 502, "resposta-inesperada-da-fonte")
    assert "432" in corpo["detail"] and "meta Selic" in corpo["detail"]
    assert "manutenção" not in corpo["detail"].lower()


def test_as_duas_series_sao_pedidas_em_paralelo(pedir, mock_fontes):
    mock_fontes.get(URL_432).mock(side_effect=atrasada(fixture_resp("sgs-432-ultimo.json"), 0.3))
    mock_fontes.get(URL_13522).mock(side_effect=atrasada(fixture_resp("sgs-13522-ultimo.json"), 0.3))
    inicio = time.monotonic()
    assert pedir(ROTA).status_code == 200
    assert time.monotonic() - inicio < 0.5


def test_uma_consulta_por_serie_e_nenhuma_no_segundo_pedido(pedir, mock_fontes):
    selic, ipca = _mock_padrao(mock_fontes)
    primeira = pedir(ROTA).json()
    segunda = pedir(ROTA).json()
    assert (selic.call_count, ipca.call_count) == (1, 1)
    assert segunda == primeira
