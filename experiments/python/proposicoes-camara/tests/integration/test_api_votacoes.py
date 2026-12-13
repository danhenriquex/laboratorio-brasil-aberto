from tests.conftest import CAMARA
from tests.integration.conftest import assert_problema

LISTA = "/v1/proposicoes/{id}/votacoes"
DETALHE = "/v1/votacoes/{id}"


def _servir_votacao(servir, id_, votacao, votos, orientacoes, orgao=("180", "orgao-180.json")):
    return (
        servir(f"/votacoes/{id_}", votacao),
        servir(f"/votacoes/{id_}/votos", votos),
        servir(f"/votacoes/{id_}/orientacoes", orientacoes),
        servir(f"/orgaos/{orgao[0]}", orgao[1]),
    )


def test_lista_do_pl_2630(pedir, servir):
    servir("/proposicoes/2256735/votacoes", "votacoes-2256735.json")
    r = pedir("/v1/proposicoes/2256735/votacoes", LISTA)
    assert r.status_code == 200
    votacoes = r.json()["dados"]
    assert [v["id"] for v in votacoes] == ["2279398-5", "2281018-2", "2256735-128", "2310837-8"]
    urgencia = votacoes[-1]
    assert (urgencia["objeto"], urgencia["orgao_sigla"], urgencia["resultado"], urgencia["data"]) == (
        "REQ 2721/2021", "PLEN", "aprovada", "2023-04-25")
    assert urgencia["data_hora_registro"] == "2023-04-25T19:09:51"
    assert votacoes[2]["objeto"] is None
    assert len(r.json()["meta"]["consultas"]) == 1


def test_cenario_4_lista_vazia(pedir, mock_fonte):
    import httpx

    mock_fonte.get(f"{CAMARA}/proposicoes/1/votacoes").mock(return_value=httpx.Response(200, json={"dados": []}))
    assert pedir("/v1/proposicoes/1/votacoes", LISTA).json()["dados"] == []


def test_detalhe_da_urgencia(pedir, servir):
    _servir_votacao(servir, "2310837-8", "votacao-2310837-8.json", "votos-2310837-8.json", "orientacoes-2310837-8.json")
    r = pedir("/v1/votacoes/2310837-8", DETALHE)
    assert r.status_code == 200
    d = r.json()["dados"]
    assert (d["id"], d["nominal"], d["total_votos"], d["resultado"]) == ("2310837-8", True, 431, "aprovada")
    assert d["orgao"] == {"id": 180, "sigla": "PLEN", "nome": "Plenário"}
    assert d["objeto"] is None or isinstance(d["objeto"], str)
    # cenário 2: as contagens somam o total
    assert sum(sum(p["votos"].values()) for p in d["resumo_por_partido"]) == d["total_votos"]
    assert sum(p["votos"]["artigo_17"] for p in d["resumo_por_partido"]) == 1
    assert {o["tipo"] for o in d["orientacoes"]} == {"partido", "bloco_federacao_ou_lideranca"}
    meta = r.json()["meta"]
    assert [c["url_fonte"] for c in meta["consultas"]] == [
        f"{CAMARA}/votacoes/2310837-8",
        f"{CAMARA}/votacoes/2310837-8/votos",
        f"{CAMARA}/votacoes/2310837-8/orientacoes",
        f"{CAMARA}/orgaos/180",
    ]


def test_cenario_5_partido_sem_orientacao_propria(pedir, servir):
    _servir_votacao(servir, "2196833-373", "votacao-2196833-373.json", "votos-2196833-373.json", "orientacoes-2196833-373.json")
    resumo = pedir("/v1/votacoes/2196833-373", DETALHE).json()["dados"]["resumo_por_partido"]
    orientados = {p["partido"]: p["orientacao"] for p in resumo if p["orientacao"]}
    assert orientados == {"NOVO": "liberado", "PL": "nao"}


def test_cenario_3_sem_registro_nominal(pedir, servir):
    _servir_votacao(servir, "2196833-312", "votacao-2196833-312.json", "votos-vazio.json", "orientacoes-vazio.json")
    d = pedir("/v1/votacoes/2196833-312", DETALHE).json()["dados"]
    assert (d["nominal"], d["resumo_por_partido"], d["total_votos"], d["resultado"]) == (False, None, None, "rejeitada")


def test_id_mal_formado_e_inexistente(pedir, servir, mock_fonte):
    assert_problema(pedir("/v1/votacoes/abc", DETALHE), 400, "entrada-invalida")
    assert_problema(pedir("/v1/proposicoes/abc/votacoes", LISTA), 400, "entrada-invalida")
    assert len(mock_fonte.calls) == 0
    servir("/votacoes/1-1", "nao-encontrado-404.json", status=404)
    assert_problema(pedir("/v1/votacoes/1-1", DETALHE), 404, "nao-encontrado")


def test_deputado_repetido_cita_os_votos(pedir, servir):
    _servir_votacao(servir, "2310837-8", "votacao-2310837-8.json", "votos-deputado-repetido.json", "orientacoes-2310837-8.json")
    corpo = assert_problema(pedir("/v1/votacoes/2310837-8", DETALHE), 502, "resposta-inesperada-da-fonte")
    assert "votos da votação 2310837-8" in corpo["detail"]
