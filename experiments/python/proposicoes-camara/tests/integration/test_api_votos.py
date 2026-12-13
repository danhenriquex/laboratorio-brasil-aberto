import json
from collections import Counter

import httpx

from tests.conftest import CAMARA, fixture_json
from tests.integration.conftest import COLETADO_EM, assert_problema

MODELO = "/v1/votacoes/{id}/votos"
CAMPOS = {"deputado_id", "nome", "partido", "uf", "voto", "voto_fonte"}


def test_cenario_1_votos_com_dados_minimos_e_em_ordem(pedir, servir):
    rota = servir("/votacoes/2196833-373/votos", "votos-2196833-373.json")
    r = pedir("/v1/votacoes/2196833-373/votos", MODELO)
    assert r.status_code == 200 and rota.call_count == 1
    dados = r.json()["dados"]
    assert dados["votacao_id"] == "2196833-373" and dados["nominal"] is True
    votos = dados["votos"]
    assert len(votos) == 491
    assert all(set(v) == CAMPOS for v in votos)
    assert len({v["deputado_id"] for v in votos}) == 491
    assert votos == sorted(votos, key=lambda v: (v["nome"].casefold(), v["deputado_id"]))
    diego = next(v for v in votos if v["deputado_id"] == 178929)
    assert diego == {
        "deputado_id": 178929, "nome": "Diego Garcia", "partido": "REPUBLICANOS", "uf": "PR", "voto": "sim", "voto_fonte": "Sim"
    }
    meta = r.json()["meta"]
    assert [c["url_fonte"] for c in meta["consultas"]] == [f"{CAMARA}/votacoes/2196833-373/votos"]
    assert meta["coletado_em"] == COLETADO_EM


def test_nenhum_dado_pessoal_alem_do_minimo(pedir, mock_fonte):
    corpo = fixture_json("votos-2196833-373.json")
    for voto in corpo["dados"]:
        voto["deputado_"]["email"] = f"dep.{voto['deputado_']['id']}@camara.leg.br"
        voto["deputado_"]["urlFoto"] = f"https://www.camara.leg.br/internet/deputado/bandep/{voto['deputado_']['id']}.jpg"
    mock_fonte.get(f"{CAMARA}/votacoes/2196833-373/votos").mock(return_value=httpx.Response(200, json=corpo))
    texto = pedir("/v1/votacoes/2196833-373/votos", MODELO).text
    for proibido in ("email", "urlFoto", "@camara.leg.br", "bandep"):
        assert proibido not in texto


def test_cenario_2_votacao_sem_votos_individuais(pedir, servir):
    servir("/votacoes/2196833-312/votos", "votos-vazio.json")
    dados = pedir("/v1/votacoes/2196833-312/votos", MODELO).json()["dados"]
    assert dados == {"votacao_id": "2196833-312", "nominal": False, "votos": []}


def test_cenario_3_contagem_bate_com_o_resumo_da_votacao(pedir, servir):
    servir("/votacoes/2196833-373", "votacao-2196833-373.json")
    servir("/votacoes/2196833-373/votos", "votos-2196833-373.json")
    servir("/votacoes/2196833-373/orientacoes", "orientacoes-2196833-373.json")
    servir("/orgaos/180", "orgao-180.json")
    resumo = pedir("/v1/votacoes/2196833-373", "/v1/votacoes/{id}").json()["dados"]["resumo_por_partido"]
    votos = pedir("/v1/votacoes/2196833-373/votos", MODELO).json()["dados"]["votos"]
    contagem = Counter((v["partido"], v["voto"]) for v in votos)
    for linha in resumo:
        for tipo, quantidade in linha["votos"].items():
            assert contagem[(linha["partido"], tipo)] == quantidade
    assert sum(linha["total"] for linha in resumo) == len(votos)


def test_deputado_repetido_e_resposta_inesperada(pedir, servir):
    servir("/votacoes/2310837-8/votos", "votos-deputado-repetido.json")
    corpo = assert_problema(pedir("/v1/votacoes/2310837-8/votos", MODELO), 502, "resposta-inesperada-da-fonte")
    assert "votos da votação 2310837-8" in corpo["detail"]


def test_id_mal_formado_nao_consulta(pedir, mock_fonte):
    for id_ in ("abc", "1-", "-1", "1%ZZ"):
        assert_problema(pedir(f"/v1/votacoes/{id_}/votos", MODELO), 400, "entrada-invalida")
    assert len(mock_fonte.calls) == 0


def test_votacao_inexistente(pedir, servir):
    servir("/votacoes/1-1/votos", "nao-encontrado-404.json", status=404)
    assert_problema(pedir("/v1/votacoes/1-1/votos", MODELO), 404, "nao-encontrado")


def test_validade_dos_votos(pedir, servir, relogio):
    """Com a votação (encerrada) já guardada, os votos valem 24 h; sem ela, 1 h, como na US2."""
    servir("/votacoes/2310837-8", "votacao-2310837-8.json")
    votos = servir("/votacoes/2310837-8/votos", "votos-2310837-8.json")
    servir("/votacoes/2310837-8/orientacoes", "orientacoes-2310837-8.json")
    servir("/orgaos/180", "orgao-180.json")
    sem_votacao = servir("/votacoes/2196833-373/votos", "votos-2196833-373.json")

    pedir("/v1/votacoes/2310837-8", "/v1/votacoes/{id}")
    pedir("/v1/votacoes/2310837-8/votos", MODELO)  # reaproveita a cópia `votos:{id}` do detalhe
    pedir("/v1/votacoes/2196833-373/votos", MODELO)
    assert (votos.call_count, sem_votacao.call_count) == (1, 1)
    relogio.avancar(2 * 3600)
    pedir("/v1/votacoes/2310837-8/votos", MODELO)
    pedir("/v1/votacoes/2196833-373/votos", MODELO)
    assert (votos.call_count, sem_votacao.call_count) == (1, 2)


def test_corpo_sem_campos_extras_da_fonte(pedir, servir):
    servir("/votacoes/2310837-8/votos", "votos-2310837-8.json")
    texto = json.dumps(pedir("/v1/votacoes/2310837-8/votos", MODELO).json())
    for campo in ("dataRegistroVoto", "uriPartido", "idLegislatura", "deputados/"):
        assert campo not in texto
