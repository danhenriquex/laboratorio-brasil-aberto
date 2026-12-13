from tests.conftest import CAMARA
from tests.integration.conftest import assert_problema

MODELO = "/v1/proposicoes/{id}/tramitacao"


def test_cenario_2_andamentos_em_ordem(pedir, servir):
    servir("/proposicoes/2256735/tramitacoes", "tramitacoes-2256735.json")
    r = pedir("/v1/proposicoes/2256735/tramitacao", MODELO)
    assert r.status_code == 200
    andamentos = r.json()["dados"]
    assert len(andamentos) == 76
    chaves = [(a["data_hora"], a["sequencia"]) for a in andamentos]
    assert chaves == sorted(chaves)
    assert len({a["sequencia"] for a in andamentos}) == 76
    assert (andamentos[0]["sequencia"], andamentos[0]["orgao_sigla"]) == (1, "MESA")
    assert andamentos[-1]["sequencia"] == 128
    assert set(andamentos[0]) == {"sequencia", "data_hora", "orgao_sigla", "descricao", "situacao", "despacho"}
    assert andamentos[0]["data_hora"] == "2020-07-03T00:00:00"


def test_meta_com_uma_consulta(pedir, servir):
    servir("/proposicoes/2256735/tramitacoes", "tramitacoes-2256735.json")
    meta = pedir("/v1/proposicoes/2256735/tramitacao", MODELO).json()["meta"]
    assert meta["url_fonte"] == f"{CAMARA}/proposicoes/2256735/tramitacoes" and len(meta["consultas"]) == 1


def test_sequencia_repetida_e_mantida_como_publicada(pedir, servir):
    """A sequência não é única na fonte (PEC 45/2019, real): os andamentos repetidos entram todos, na ordem da Câmara."""
    servir("/proposicoes/2196833/tramitacoes", "tramitacoes-2196833.json")
    andamentos = pedir("/v1/proposicoes/2196833/tramitacao", MODELO).json()["dados"]
    assert len(andamentos) == 368 and len({a["sequencia"] for a in andamentos}) == 363
    assert andamentos == sorted(andamentos, key=lambda a: (a["data_hora"], a["sequencia"]))
    de_67 = [a for a in andamentos if a["sequencia"] == 67]
    assert [a["data_hora"] for a in de_67] == ["2019-07-10T18:26:00", "2019-07-11T17:12:00"]
    de_215 = [a["despacho"] for a in andamentos if a["sequencia"] == 215]
    assert len(de_215) == 2 and de_215[0].startswith("Aprovado requerimento do Sr. Vermelho")


def test_andamento_identico_repetido_tambem_e_mantido(pedir, servir):
    servir("/proposicoes/2256735/tramitacoes", "tramitacoes-sequencia-repetida.json")
    andamentos = pedir("/v1/proposicoes/2256735/tramitacao", MODELO).json()["dados"]
    assert len(andamentos) == 77 and sum(a["sequencia"] == andamentos[1]["sequencia"] for a in andamentos) == 2


def test_id_mal_formado(pedir, mock_fonte):
    assert_problema(pedir("/v1/proposicoes/x/tramitacao", MODELO), 400, "entrada-invalida")
    assert len(mock_fonte.calls) == 0
