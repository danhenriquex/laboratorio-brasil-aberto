from pathlib import Path

import pytest

from normas_transito.config import Configuracao


def test_padroes():
    c = Configuracao.do_ambiente({})
    assert (c.host, c.porta, c.url_base) == ("127.0.0.1", 8010, "https://normas.leg.br/api/public")
    assert (c.prazo_fonte_s, c.validade_h, c.dir_dados, c.minimo_artigos) == (15.0, 24.0, Path("dados"), 341)


def test_variaveis():
    c = Configuracao.do_ambiente(
        {
            "NORMAS_TRANSITO_PORTA": "9000",
            "NORMAS_TRANSITO_URL_BASE": "http://127.0.0.1:1/api/public/",
            "NORMAS_TRANSITO_VALIDADE_H": "0",
            "NORMAS_TRANSITO_DIR_DADOS": "/tmp/x",
            "NORMAS_TRANSITO_MINIMO_ARTIGOS": "0",
        }
    )
    assert c.porta == 9000 and c.url_base == "http://127.0.0.1:1/api/public"
    assert c.validade_h == 0 and c.dir_dados == Path("/tmp/x") and c.minimo_artigos == 0


@pytest.mark.parametrize(
    "nome, valor",
    [
        ("PORTA", "0"),
        ("PORTA", "abc"),
        ("URL_BASE", "ftp://x"),
        ("PRAZO_FONTE_S", "0"),
        ("PRAZO_FONTE_S", "inf"),
        ("VALIDADE_H", "-1"),
        ("VALIDADE_H", "nan"),
        ("MINIMO_ARTIGOS", "-1"),
    ],
)
def test_valores_recusados(nome, valor):
    with pytest.raises(ValueError, match=f"NORMAS_TRANSITO_{nome}"):
        Configuracao.do_ambiente({f"NORMAS_TRANSITO_{nome}": valor})
