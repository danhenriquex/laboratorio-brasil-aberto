import httpx

from tests.integration.conftest import assert_problema

CAMPOS = {"codigo", "nome", "unidade", "periodicidade", "inicio", "url_documentacao", "verificacao"}


def test_catalogo(pedir, mock_fontes):
    mock_fontes.route().mock(side_effect=httpx.ConnectError("não deveria consultar"))
    r = pedir("/v1/series")
    assert r.status_code == 200
    corpo = r.json()
    assert [s["codigo"] for s in corpo["dados"]] == ["432", "433", "13522"]
    assert all(set(s) == CAMPOS for s in corpo["dados"])
    assert [s["inicio"] for s in corpo["dados"]] == ["1999-03-05", "1980-01-01", "1980-12-01"]
    assert [s["verificacao"] for s in corpo["dados"]] == ["confirmado", "nao-verificado", "nao-verificado"]
    assert corpo["meta"] == {
        "fonte": "Banco Central do Brasil — SGS",
        "url_documentacao": "https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom",
        "licenca": "ODbL",
        "verificado_em": "2026-12-05",
    }
    assert len(mock_fontes.calls) == 0


def test_uma_serie(pedir, mock_fontes):
    r = pedir("/v1/series/13522", "/v1/series/{codigo}")
    assert r.status_code == 200
    dados = r.json()["dados"]
    assert dados["codigo"] == "13522" and dados["verificacao"] == "nao-verificado"
    assert dados["url_documentacao"].endswith("hdOidSerieSelecionada=13522")
    assert r.json()["meta"]["verificado_em"] == "2026-12-05"
    assert len(mock_fontes.calls) == 0


def test_serie_fora_do_catalogo(pedir, mock_fontes):
    assert_problema(pedir("/v1/series/9999", "/v1/series/{codigo}"), 404, "nao-encontrado")
    assert_problema(pedir("/v1/series/9999/observacoes", "/v1/series/{codigo}/observacoes"), 404, "nao-encontrado")
    assert len(mock_fontes.calls) == 0


def test_codigo_mal_formado(pedir, mock_fontes):
    assert_problema(pedir("/v1/series/abc", "/v1/series/{codigo}"), 400, "entrada-invalida")
    assert_problema(pedir("/v1/series/abc/observacoes", "/v1/series/{codigo}/observacoes"), 400, "entrada-invalida")
    assert_problema(pedir("/v1/series/%ZZ", "/v1/series/{codigo}"), 400, "entrada-invalida")
    assert len(mock_fontes.calls) == 0
