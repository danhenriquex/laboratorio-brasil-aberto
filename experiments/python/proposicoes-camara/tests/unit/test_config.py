import pytest

from proposicoes_camara.config import Configuracao

PREFIXO = "PROPOSICOES_CAMARA_"


def test_padroes():
    c = Configuracao.do_ambiente({})
    assert (c.host, c.porta, c.url) == ("127.0.0.1", 8003, "https://dadosabertos.camara.leg.br/api/v2")
    assert (c.prazo_fonte_s, c.validade_s, c.validade_longa_s, c.consultas_paralelas) == (15, 3600, 86400, 4)
    assert c.prazo_busca_autor_s == 30


def test_leitura_das_variaveis():
    env = {
        PREFIXO + "HOST": "0.0.0.0",
        PREFIXO + "PORTA": "9000",
        PREFIXO + "URL": "http://127.0.0.1:9/api/v2/",
        PREFIXO + "PRAZO_FONTE_S": "2.5",
        PREFIXO + "PRAZO_BUSCA_AUTOR_S": "45",
        PREFIXO + "VALIDADE_S": "60",
        PREFIXO + "VALIDADE_LONGA_S": "120",
        PREFIXO + "CONSULTAS_PARALELAS": "2",
    }
    c = Configuracao.do_ambiente(env)
    assert (c.host, c.porta, c.url) == ("0.0.0.0", 9000, "http://127.0.0.1:9/api/v2")
    assert (c.prazo_fonte_s, c.validade_s, c.validade_longa_s, c.consultas_paralelas) == (2.5, 60, 120, 2)
    assert c.prazo_busca_autor_s == 45


@pytest.mark.parametrize("variavel", ["PRAZO_FONTE_S", "PRAZO_BUSCA_AUTOR_S", "VALIDADE_S", "VALIDADE_LONGA_S"])
@pytest.mark.parametrize("valor", ["abc", "0", "-1", "NaN", "inf", "infinity"])
def test_decimais_invalidos(variavel, valor):
    with pytest.raises(ValueError) as erro:
        Configuracao.do_ambiente({PREFIXO + variavel: valor})
    assert PREFIXO + variavel in str(erro.value) and repr(valor) in str(erro.value)


@pytest.mark.parametrize("valor", ["0", "1.5", "abc"])
def test_consultas_paralelas_invalidas(valor):
    with pytest.raises(ValueError, match=PREFIXO + "CONSULTAS_PARALELAS"):
        Configuracao.do_ambiente({PREFIXO + "CONSULTAS_PARALELAS": valor})


def test_url_invalida():
    with pytest.raises(ValueError, match=PREFIXO + "URL"):
        Configuracao.do_ambiente({PREFIXO + "URL": "ftp://x"})


@pytest.mark.parametrize("valor", ["abc", "99999"])
def test_porta_invalida(valor):
    with pytest.raises(ValueError, match=PREFIXO + "PORTA"):
        Configuracao.do_ambiente({PREFIXO + "PORTA": valor})
