"""US1: transferências de um município num mês."""

import pytest

from tests.conftest import CANARIO
from tests.integration.conftest import COLETADO_EM, TRANSF, assert_problema, resposta_fonte

ROTA = "/v1/municipios/{codigo_ibge}/transferencias/{mes}"


def pedir_mes(pedir, ibge, mes):
    return pedir("GET", f"/v1/municipios/{ibge}/transferencias/{mes}", ROTA)


def test_joao_pessoa(pedir, fonte):
    fonte.mes("2507507", "202410", "transferencias-jp-202410.json")
    r = pedir_mes(pedir, "2507507", "2024-10")
    assert r.status_code == 200
    dados, meta = r.json()["dados"], r.json()["meta"]
    assert dados["total"] == "115250049.80"
    assert [t["total"] for t in dados["por_tipo"]] == ["73910179.04", "41339870.76"]
    assert len(dados["itens"]) == 164 and len({i["id"] for i in dados["itens"]}) == 164
    assert meta["fonte"] == "Portal da Transparência do Governo Federal (CGU)"
    assert meta["licenca"].startswith("Decreto nº 8.777/2016")
    assert len(meta["consultas"]) == 11
    assert meta["coletado_em"] == COLETADO_EM and meta["desatualizado"] is False
    assert meta["consultas"][0]["url_fonte"] == TRANSF + "?mesAno=202410&codigoIbge=2507507&pagina=1"
    assert CANARIO not in r.text


@pytest.mark.parametrize("ibge, fixture, itens", [("3166600", "transferencias-peq-202410.json", 20), ("3550308", "transferencias-sp-202410.json", 147)])
def test_outros_municipios(pedir, fonte, ibge, fixture, itens):
    fonte.mes(ibge, "202410", fixture)
    r = pedir_mes(pedir, ibge, "2024-10")
    assert r.status_code == 200 and len(r.json()["dados"]["itens"]) == itens


def test_mes_vazio_nao_e_erro(pedir, fonte):
    r = pedir_mes(pedir, "2507507", "2026-12")
    assert r.status_code == 200
    dados = r.json()["dados"]
    assert dados["publicado"] is False and dados["total"] == "0.00" and dados["itens"] == []


@pytest.mark.parametrize(
    "ibge, mes, campos",
    [
        ("9999999", "2024-10", {"codigo_ibge"}),
        ("25", "2024-10", {"codigo_ibge"}),
        ("abc", "2024-10", {"codigo_ibge"}),
        ("2507507", "2024-13", {"mes"}),
        ("2507507", "2003-12", {"mes"}),
        ("2507507", "2027-01", {"mes"}),
        ("2507507", "202410", {"mes"}),
        ("abc", "2024-13", {"codigo_ibge", "mes"}),
    ],
)
def test_entradas_invalidas_sem_consultar_a_fonte(pedir, fonte, mock_fonte, ibge, mes, campos):
    r = pedir_mes(pedir, ibge, mes)
    corpo = assert_problema(r, 400, "entrada-invalida")
    assert {e["campo"] for e in corpo["erros"]} == campos
    assert len(mock_fonte.calls) == 0


def test_copia_guardada_sem_nova_consulta(pedir, fonte, relogio):
    fonte.mes("3166600", "202410", "transferencias-peq-202410.json")
    primeira = pedir_mes(pedir, "3166600", "2024-10")
    consultas = fonte.consultas_transf()
    relogio.avancar(3600)
    segunda = pedir_mes(pedir, "3166600", "2024-10")
    assert fonte.consultas_transf() == consultas == 3  # 2 páginas e 1 descartada, só na primeira vez
    assert len(primeira.json()["meta"]["consultas"]) == 2
    assert segunda.json()["meta"]["coletado_em"] == primeira.json()["meta"]["coletado_em"]
    assert segunda.json()["dados"] == primeira.json()["dados"]


def test_tipos_consultados_uma_vez(pedir, fonte, mock_fonte):
    pedir_mes(pedir, "3166600", "2024-10")
    pedir_mes(pedir, "3166600", "2024-09")
    tipos = [c for c in mock_fonte.calls if c.request.url.path.endswith("tipo-transferencia")]
    assert len(tipos) == 1


def test_valor_invalido_em_qualquer_pagina(pedir, fonte):
    fonte.mes("2507507", "202410", "transferencias-jp-202410.json")
    fonte.falhar("2507507", "202410", 4, resposta_fonte(fixture="transferencias-valor-invalido.json"))
    r = pedir_mes(pedir, "2507507", "2024-10")
    assert_problema(r, 502, "resposta-inesperada-da-fonte")
    fonte.falhas.clear()
    assert pedir_mes(pedir, "2507507", "2024-10").status_code == 200
