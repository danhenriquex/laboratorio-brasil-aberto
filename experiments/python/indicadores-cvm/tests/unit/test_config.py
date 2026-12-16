"""Configuração por `INDICADORES_*` (research.md, R14)."""

from pathlib import Path

import pytest

from indicadores_cvm.config import Configuracao


def test_padroes():
    c = Configuracao.do_ambiente({})
    assert c.transformacao == "pandas"
    assert c.dados == Path("./dados")
    assert c.url_cvm == "https://dados.cvm.gov.br/dados/CIA_ABERTA"
    assert c.url_e2 == "http://127.0.0.1:8002"
    assert (c.prazo_download_s, c.prazo_e2_s, c.validade_e2_s) == (120, 5, 86400)
    assert c.intervalo_max_anos == 20
    assert (c.host, c.porta) == ("127.0.0.1", 8009)


def test_leitura_de_cada_variavel(tmp_path):
    env = {
        "INDICADORES_TRANSFORMACAO": "dbt",
        "INDICADORES_DADOS": str(tmp_path),
        "INDICADORES_URL_CVM": "http://127.0.0.1:9/cvm/",
        "INDICADORES_URL_E2": "http://127.0.0.1:9002/",
        "INDICADORES_PRAZO_DOWNLOAD_S": "30.5",
        "INDICADORES_PRAZO_E2_S": "1",
        "INDICADORES_VALIDADE_E2_S": "60",
        "INDICADORES_INTERVALO_MAX_ANOS": "5",
        "INDICADORES_HOST": "0.0.0.0",
        "INDICADORES_PORTA": "9009",
    }
    c = Configuracao.do_ambiente(env)
    assert (c.transformacao, c.dados) == ("dbt", tmp_path)
    assert (c.url_cvm, c.url_e2) == ("http://127.0.0.1:9/cvm", "http://127.0.0.1:9002")
    assert (c.prazo_download_s, c.prazo_e2_s, c.validade_e2_s) == (30.5, 1, 60)
    assert (c.intervalo_max_anos, c.host, c.porta) == (5, "0.0.0.0", 9009)


def test_transformacao_polars_aceita():
    assert Configuracao.do_ambiente({"INDICADORES_TRANSFORMACAO": "polars"}).transformacao == "polars"


def test_transformacao_desconhecida_recusada():
    with pytest.raises(ValueError, match="INDICADORES_TRANSFORMACAO.*pandas.*dbt.*polars"):
        Configuracao.do_ambiente({"INDICADORES_TRANSFORMACAO": "spark"})


@pytest.mark.parametrize("nome", ["PRAZO_DOWNLOAD_S", "PRAZO_E2_S", "VALIDADE_E2_S"])
@pytest.mark.parametrize("valor", ["abc", "0", "-1", "NaN", "inf"])
def test_prazos_e_validade_recusados(nome, valor):
    with pytest.raises(ValueError, match=f"INDICADORES_{nome}.*{valor}"):
        Configuracao.do_ambiente({f"INDICADORES_{nome}": valor})


@pytest.mark.parametrize("valor", ["0", "21", "1.5"])
def test_intervalo_maximo_recusado(valor):
    with pytest.raises(ValueError, match="INDICADORES_INTERVALO_MAX_ANOS.*entre 1 e 20"):
        Configuracao.do_ambiente({"INDICADORES_INTERVALO_MAX_ANOS": valor})


@pytest.mark.parametrize("nome", ["URL_CVM", "URL_E2"])
def test_url_sem_http_recusada(nome):
    with pytest.raises(ValueError, match=f"INDICADORES_{nome}.*http"):
        Configuracao.do_ambiente({f"INDICADORES_{nome}": "ftp://x"})


@pytest.mark.parametrize("valor", ["abc", "99999"])
def test_porta_recusada(valor):
    with pytest.raises(ValueError, match="INDICADORES_PORTA"):
        Configuracao.do_ambiente({"INDICADORES_PORTA": valor})
