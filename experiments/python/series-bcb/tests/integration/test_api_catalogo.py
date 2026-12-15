import httpx

from tests.integration.conftest import assert_problema

CAMPOS = {"codigo", "nome", "unidade", "periodicidade", "inicio", "url_documentacao", "verificacao"}

# Taxas médias de juros das operações de crédito, acrescentadas pelo E5 (specs/008-simulador-credito, R11).
TAXAS_MEDIAS = ["20749", "20772", "20773", "20742", "20746", "20723"]
# Selic acumulada no mês, acrescentada pelo E9 (specs/010-indicadores-cvm, R10).
SELIC_MES = "4390"


def test_catalogo(pedir, mock_fontes):
    mock_fontes.route().mock(side_effect=httpx.ConnectError("não deveria consultar"))
    r = pedir("/v1/series")
    assert r.status_code == 200
    corpo = r.json()
    assert [s["codigo"] for s in corpo["dados"]] == ["432", "433", "13522", *TAXAS_MEDIAS, SELIC_MES]
    assert all(set(s) == CAMPOS for s in corpo["dados"])
    assert [s["inicio"] for s in corpo["dados"]][:3] == ["1999-03-05", "1980-01-01", "1980-12-01"]
    assert [s["verificacao"] for s in corpo["dados"]] == ["confirmado", "nao-verificado", "nao-verificado"] + ["confirmado"] * 7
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


def test_taxa_media_de_veiculos(pedir, mock_fontes):
    r = pedir("/v1/series/20749", "/v1/series/{codigo}")
    assert r.status_code == 200
    dados = r.json()["dados"]
    assert dados == {
        "codigo": "20749",
        "nome": "Taxa média de juros das operações de crédito com recursos livres - Pessoas físicas - Aquisição de veículos",
        "unidade": "% a.a.",
        "periodicidade": "mensal",
        "inicio": "2000-06-01",
        "url_documentacao": "https://dadosabertos.bcb.gov.br/dataset/"
        "20749-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-livres---pessoas-fisicas---aquisica",
        "verificacao": "confirmado",
    }
    assert len(mock_fontes.calls) == 0


def test_taxas_medias_mensais_ao_ano(pedir, mock_fontes):
    for codigo in TAXAS_MEDIAS:
        dados = pedir(f"/v1/series/{codigo}", "/v1/series/{codigo}").json()["dados"]
        assert (dados["unidade"], dados["periodicidade"], dados["verificacao"]) == ("% a.a.", "mensal", "confirmado")
        assert dados["nome"].startswith("Taxa média de juros das operações de crédito com recursos")
        assert dados["url_documentacao"].startswith(f"https://dadosabertos.bcb.gov.br/dataset/{codigo}-taxa-media-de-juros")
    assert len(mock_fontes.calls) == 0


def test_selic_acumulada_no_mes(pedir, mock_fontes):
    r = pedir("/v1/series/4390", "/v1/series/{codigo}")
    assert r.status_code == 200
    assert r.json()["dados"] == {
        "codigo": "4390",
        "nome": "Taxa de juros: Selic acumulada no mês",
        "unidade": "% a.m.",
        "periodicidade": "mensal",
        "inicio": "1986-08-01",
        "url_documentacao": "https://dadosabertos.bcb.gov.br/dataset/4390-taxa-de-juros---selic-acumulada-no-mes",
        "verificacao": "confirmado",
    }
    assert len(mock_fontes.calls) == 0
