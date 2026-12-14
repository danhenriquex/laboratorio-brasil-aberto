"""US5: benefícios sociais pagos no município num mês, só em números agregados (FR-011, FR-012, FR-027, FR-036)."""

from decimal import Decimal

import pytest

from tests.conftest import fixture_json, resposta_fonte
from tests.integration.conftest import PORTAL, assert_problema
from tests.integration.test_api_tarefas import esperar_tarefa
from tests.unit.test_beneficios import IDS

IBGE = "2507507"
ROTA_MES = "/v1/municipios/{codigo_ibge}/beneficios/{mes}"
MES = f"/v1/municipios/{IBGE}/beneficios/2024-10"
ROTAS = {
    "novo-bolsa-familia": "/novo-bolsa-familia-por-municipio",
    "bolsa-familia": "/bolsa-familia-por-municipio",
    "auxilio-brasil": "/auxilio-brasil-por-municipio",
    "auxilio-emergencial": "/auxilio-emergencial-por-municipio",
    "bpc": "/bpc-por-municipio",
    "garantia-safra": "/safra-por-municipio",
    "seguro-defeso": "/seguro-defeso-por-municipio",
    "peti": "/peti-por-municipio",
    "pe-de-meia": "/pe-de-meia-por-municipio",
    "gas-do-povo": "/gas-do-povo-por-municipio",
    "auxilio-reconstrucao": "/auxilio-reconstrucao-por-municipio",
}
REAIS = {
    "novo-bolsa-familia": "beneficio-novo-bolsa-familia-jp-202410.json",
    "bpc": "beneficio-bpc-jp-202410.json",
    "seguro-defeso": "beneficio-seguro-defeso-jp-202410.json",
    "pe-de-meia": "beneficio-pe-de-meia-jp-202410.json",
}


@pytest.fixture
def beneficios(mock_fonte):
    """As 11 rotas da fonte: 4 com as fixtures reais de João Pessoa, as demais vazias. Devolve as rotas do respx."""

    def _simular(**trocas):
        rotas = {}
        for id_, rota in ROTAS.items():
            resposta = trocas.get(id_) or (lambda f=REAIS.get(id_, "lista-vazia.json"): resposta_fonte(fixture=f))
            rotas[id_] = mock_fonte.get(PORTAL + rota).mock(side_effect=lambda request, r=resposta: r())
        return rotas

    return _simular


def test_mes_de_joao_pessoa(pedir, beneficios):
    rotas = beneficios()
    r = pedir("GET", MES, ROTA_MES)
    assert r.status_code == 200, r.text
    corpo = r.json()
    dados = corpo["dados"]
    assert [p["programa"]["id"] for p in dados["programas"]] == IDS
    publicados = {p["programa"]["id"]: p for p in dados["programas"] if p["publicado"]}
    assert set(publicados) == set(REAIS)
    assert publicados["novo-bolsa-familia"]["valor"] == "53530147.00"
    assert publicados["novo-bolsa-familia"]["beneficiarios"] == 82155
    assert dados["total"] == str(sum(Decimal(p["valor"]) for p in publicados.values()))
    assert dados["municipio"] == {"codigo_ibge": IBGE, "nome": "JOÃO PESSOA", "uf": "PB"}
    for programa in dados["programas"]:
        assert programa["meta"]["url_fonte"].startswith(PORTAL + ROTAS[programa["programa"]["id"]] + "?")
        assert "mesAno=202410" in programa["meta"]["url_fonte"]
    assert len(corpo["meta"]["consultas"]) == 11
    assert all(rota.call_count == 1 for rota in rotas.values())

    # o mesmo mês de novo sai da cópia guardada
    pedir("GET", MES, ROTA_MES)
    assert all(rota.call_count == 1 for rota in rotas.values())


def test_programas_sem_consultar_a_fonte(pedir, mock_fonte):
    r = pedir("GET", "/v1/programas")
    assert r.status_code == 200
    dados = r.json()["dados"]
    assert [p["id"] for p in dados] == IDS
    assert {p["id"]: p["rota_fonte"] for p in dados} == ROTAS
    assert len(mock_fonte.calls) == 0


def test_um_programa_falhando(pedir, beneficios):
    beneficios(bpc=lambda: resposta_fonte({"erro": "interno"}, status=500))
    r = pedir("GET", MES, ROTA_MES)
    corpo = assert_problema(r, 502, "fonte-indisponivel")
    assert "bpc-por-municipio" in corpo["detail"]
    assert "dados" not in corpo


def test_tarefa_de_beneficios(pedir, beneficios):
    beneficios()
    r = pedir("POST", "/v1/tarefas", json={"dados": "beneficios", "codigo_ibge": IBGE, "inicio": "2024-08", "fim": "2024-10"})
    assert r.status_code == 202, r.text
    final = esperar_tarefa(pedir, r.json()["dados"]["id"]).json()["dados"]
    assert final["estado"] == "concluida", final
    serie = final["resultado"]
    assert serie["dados"] == "beneficios"
    assert [m["mes"] for m in serie["meses"]] == ["2024-08", "2024-09", "2024-10"]
    assert all(len(m["programas"]) == 11 for m in serie["meses"])
    assert serie["total"] == str(sum(Decimal(m["total"]) for m in serie["meses"]))

    isolado = pedir("GET", MES, ROTA_MES).json()
    assert {k: v for k, v in serie["meses"][2].items() if k != "meta"} == isolado["dados"]


def test_sem_dados_pessoais(pedir, beneficios):
    pessoais = fixture_json("beneficio-com-dados-pessoais.json")[0]
    beneficios(**{"novo-bolsa-familia": lambda: resposta_fonte(fixture="beneficio-com-dados-pessoais.json")})
    r = pedir("GET", MES, ROTA_MES)
    assert r.status_code == 200, r.text
    for campo in ("cpf", "nis"):
        assert f'"{campo}"' not in r.text
        assert pessoais[campo] not in r.text
    assert pessoais["nome"] not in r.text
