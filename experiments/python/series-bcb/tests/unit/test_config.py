import pytest

from series_bcb.config import Configuracao


def test_padroes():
    c = Configuracao.do_ambiente({})
    assert c.host == "127.0.0.1"
    assert c.porta == 8002
    assert c.sgs_url == "https://api.bcb.gov.br/dados/serie"
    assert c.expectativas_url == "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata"
    assert c.prazo_fonte_s == 10
    assert c.validade_s == 3600
    assert c.periodo_max_anos == 30


def test_leitura_das_variaveis():
    c = Configuracao.do_ambiente(
        {
            "SERIES_BCB_HOST": "0.0.0.0",
            "SERIES_BCB_PORTA": "9000",
            "SERIES_BCB_SGS_URL": "http://127.0.0.1:9/sgs/",
            "SERIES_BCB_EXPECTATIVAS_URL": "http://127.0.0.1:9/odata/",
            "SERIES_BCB_PRAZO_FONTE_S": "0.5",
            "SERIES_BCB_VALIDADE_S": "60",
            "SERIES_BCB_PERIODO_MAX_ANOS": "5",
        }
    )
    assert (c.host, c.porta) == ("0.0.0.0", 9000)
    assert c.sgs_url == "http://127.0.0.1:9/sgs"
    assert c.expectativas_url == "http://127.0.0.1:9/odata"
    assert (c.prazo_fonte_s, c.validade_s, c.periodo_max_anos) == (0.5, 60, 5)


@pytest.mark.parametrize("variavel", ["SERIES_BCB_PRAZO_FONTE_S", "SERIES_BCB_VALIDADE_S"])
@pytest.mark.parametrize("valor", ["abc", "0", "-1", "NaN", "inf", "infinity"])
def test_recusa_prazo_e_validade_invalidos(variavel, valor):
    with pytest.raises(ValueError) as erro:
        Configuracao.do_ambiente({variavel: valor})
    assert variavel in str(erro.value) and valor in str(erro.value)


@pytest.mark.parametrize("valor", ["0", "1.5", "abc", "-3"])
def test_recusa_periodo_max_invalido(valor):
    with pytest.raises(ValueError) as erro:
        Configuracao.do_ambiente({"SERIES_BCB_PERIODO_MAX_ANOS": valor})
    assert "SERIES_BCB_PERIODO_MAX_ANOS" in str(erro.value) and valor in str(erro.value)


@pytest.mark.parametrize("variavel", ["SERIES_BCB_SGS_URL", "SERIES_BCB_EXPECTATIVAS_URL"])
def test_recusa_url_sem_http(variavel):
    with pytest.raises(ValueError) as erro:
        Configuracao.do_ambiente({variavel: "ftp://x"})
    assert variavel in str(erro.value) and "ftp://x" in str(erro.value)


@pytest.mark.parametrize("valor", ["abc", "99999", "0", "1.5"])
def test_recusa_porta_invalida(valor):
    with pytest.raises(ValueError) as erro:
        Configuracao.do_ambiente({"SERIES_BCB_PORTA": valor})
    assert "SERIES_BCB_PORTA" in str(erro.value) and valor in str(erro.value)
