import httpx

from tests.conftest import CAMARA
from tests.integration.conftest import COLETADO_EM, assert_problema

MODELO = "/v1/proposicoes/{id}"


def _servir_pl_2630(servir):
    return (
        servir("/proposicoes/2256735", "proposicao-2256735.json"),
        servir("/proposicoes/2256735/autores", "autores-2256735.json"),
        servir("/orgaos/180", "orgao-180.json"),
    )


def test_cenario_1_proposicao_com_situacao_e_autores(pedir, servir):
    _servir_pl_2630(servir)
    r = pedir("/v1/proposicoes/2256735", MODELO)
    assert r.status_code == 200
    d = r.json()["dados"]
    assert (d["id"], d["tipo"], d["numero"], d["ano"]) == (2256735, "PL", 2630, 2020)
    assert d["identificacao"] == "PL 2630/2020" and d["tipo_nome"] == "Projeto de Lei"
    assert d["data_apresentacao"] == "2020-07-03T16:28:00"
    assert d["ementa"] == "Institui a Lei Brasileira de Liberdade, Responsabilidade e Transparência na Internet."
    assert d["autores"] == [
        {"nome": "Senado Federal - Alessandro Vieira", "tipo": "Órgão do Poder Legislativo", "deputado_id": None, "proponente": True}
    ]
    s = d["situacao"]
    assert s["descricao"] == "Pronta para Pauta"
    assert s["orgao"] == {"id": 180, "sigla": "PLEN", "nome": "Plenário"}
    assert s["ultimo_andamento"] == "Apresentação de Requerimento"
    assert s["despacho"].startswith("Apresentação do REQ n. 1358/2024")
    assert s["data_hora"] == "2024-04-24T15:57:00"
    assert s["regime"] == "Urgência (Art. 154, RICD)"


def test_meta_com_tres_consultas(pedir, servir):
    _servir_pl_2630(servir)
    meta = pedir("/v1/proposicoes/2256735", MODELO).json()["meta"]
    assert meta["fonte"] == "Câmara dos Deputados — Dados Abertos"
    assert meta["licenca"] == "sem licença formal; dados públicos e gratuitos (FAQ da Câmara)"
    assert meta["url_fonte"] == CAMARA and meta["coletado_em"] == COLETADO_EM and meta["desatualizado"] is False
    assert [c["url_fonte"] for c in meta["consultas"]] == [
        f"{CAMARA}/proposicoes/2256735",
        f"{CAMARA}/proposicoes/2256735/autores",
        f"{CAMARA}/orgaos/180",
    ]


def test_cenario_4_situacao_como_publicada(pedir, servir, mock_fonte):
    servir("/proposicoes/2196833", "proposicao-2196833.json")
    mock_fonte.get(f"{CAMARA}/proposicoes/2196833/autores").mock(return_value=httpx.Response(200, json={"dados": []}))
    servir("/orgaos/4", "orgao-4.json")
    s = pedir("/v1/proposicoes/2196833", MODELO).json()["dados"]["situacao"]
    assert s["descricao"] == "Transformado em Norma Jurídica"
    assert s["orgao"]["sigla"] == "MESA"


def test_autor_deputado_traz_o_id(pedir, servir, mock_fonte):
    servir("/proposicoes/2256735", "proposicao-2256735.json")
    servir("/orgaos/180", "orgao-180.json")
    autores = [
        {"uri": f"{CAMARA}/deputados/204553", "nome": "Fulano", "codTipo": 10000, "tipo": "Deputado(a)", "ordemAssinatura": 2, "proponente": 0},
        {"uri": f"{CAMARA}/deputados/1", "nome": "Beltrano", "codTipo": 10000, "tipo": "Deputado(a)", "ordemAssinatura": 1, "proponente": 1},
    ]
    mock_fonte.get(f"{CAMARA}/proposicoes/2256735/autores").mock(return_value=httpx.Response(200, json={"dados": autores}))
    d = pedir("/v1/proposicoes/2256735", MODELO).json()["dados"]
    assert [(a["nome"], a["deputado_id"], a["proponente"]) for a in d["autores"]] == [("Beltrano", 1, True), ("Fulano", 204553, False)]


def test_cenario_3_inexistente(pedir, servir, mock_fonte):
    servir("/proposicoes/999999999", "nao-encontrado-404.json", status=404)
    servir("/proposicoes/999999999/autores", "nao-encontrado-404.json", status=404)
    assert_problema(pedir("/v1/proposicoes/999999999", MODELO), 404, "nao-encontrado")


def test_id_mal_formado_nao_consulta(pedir, mock_fonte):
    for id_ in ("abc", "0", "12345678901"):
        assert_problema(pedir(f"/v1/proposicoes/{id_}", MODELO), 400, "entrada-invalida")
    assert len(mock_fonte.calls) == 0


def test_proposicao_sem_status_e_inesperada(pedir, servir):
    servir("/proposicoes/2256735", "proposicao-sem-status.json")
    servir("/proposicoes/2256735/autores", "autores-2256735.json")
    corpo = assert_problema(pedir("/v1/proposicoes/2256735", MODELO), 502, "resposta-inesperada-da-fonte")
    assert "proposição 2256735" in corpo["detail"]
