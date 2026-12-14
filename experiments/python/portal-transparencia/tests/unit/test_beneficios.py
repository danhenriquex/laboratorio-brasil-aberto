"""US5: catálogo de programas e composição de um mês de benefícios (research.md, R6; FR-011, FR-012, FR-027)."""

import json
from decimal import Decimal

import pytest

from portal_transparencia import programas
from portal_transparencia.dominio import montar_mes_beneficios
from portal_transparencia.erros import RespostaInesperada
from tests.conftest import ler_fixture

IDS = [
    "novo-bolsa-familia",
    "bolsa-familia",
    "auxilio-brasil",
    "auxilio-emergencial",
    "bpc",
    "garantia-safra",
    "seguro-defeso",
    "peti",
    "pe-de-meia",
    "gas-do-povo",
    "auxilio-reconstrucao",
]


def beneficio(nome: str) -> list:
    """A fixture lida como o cliente lê: valores JSON como `Decimal`."""
    return json.loads(ler_fixture(nome), parse_float=Decimal)


def respostas(**por_programa) -> dict:
    base = {id_: [] for id_ in IDS}
    base.update({k.replace("_", "-"): v for k, v in por_programa.items()})
    return base


# --- catálogo ---


def test_catalogo_na_ordem_do_r6():
    assert [p.id for p in programas.CATALOGO] == IDS
    assert programas.por_id("garantia-safra").rota_fonte == "/safra-por-municipio"
    assert programas.por_id("novo-bolsa-familia").rota_fonte == "/novo-bolsa-familia-por-municipio"
    assert all(p.nome for p in programas.CATALOGO)
    assert all(p.rota_fonte.startswith("/") and p.rota_fonte.endswith("-por-municipio") for p in programas.CATALOGO)


def test_por_id_desconhecido():
    with pytest.raises(KeyError):
        programas.por_id("nao-existe")


# --- composição do mês ---


def test_mes_com_os_programas():
    mes = montar_mes_beneficios(
        "2507507",
        "2024-10",
        respostas(
            novo_bolsa_familia=beneficio("beneficio-novo-bolsa-familia-jp-202410.json"),
            bpc=beneficio("beneficio-bpc-jp-202410.json"),
        ),
    )
    assert mes["mes"] == "2024-10"
    assert [p["programa"]["id"] for p in mes["programas"]] == IDS
    nbf = mes["programas"][0]
    assert nbf == {
        "programa": {"id": "novo-bolsa-familia", "nome": "Novo Bolsa Família"},
        "publicado": True,
        "valor": "53530147.00",
        "beneficiarios": 82155,
    }
    bpc = mes["programas"][4]
    assert bpc["publicado"] is True
    assert mes["total"] == str(Decimal(nbf["valor"]) + Decimal(bpc["valor"]))


def test_programa_sem_linha():
    mes = montar_mes_beneficios("2507507", "2024-10", respostas())
    safra = mes["programas"][5]
    assert safra == {
        "programa": {"id": "garantia-safra", "nome": programas.por_id("garantia-safra").nome},
        "publicado": False,
        "valor": None,
        "beneficiarios": None,
    }
    assert mes["total"] == "0.00"


def test_municipio_do_primeiro_programa_com_dado():
    mes = montar_mes_beneficios(
        "2507507", "2024-10", respostas(seguro_defeso=beneficio("beneficio-seguro-defeso-jp-202410.json"))
    )
    assert mes["municipio"] == {"codigo_ibge": "2507507", "nome": "JOÃO PESSOA", "uf": "PB"}
    assert montar_mes_beneficios("2507507", "2024-10", respostas())["municipio"] == {"codigo_ibge": "2507507"}


def test_duas_linhas_somadas():
    mes = montar_mes_beneficios("2507507", "2024-10", respostas(novo_bolsa_familia=beneficio("beneficio-duas-linhas.json")))
    nbf = mes["programas"][0]
    assert nbf["valor"] == "53531147.50"
    assert nbf["beneficiarios"] == 82165


def test_sem_dados_pessoais():
    linhas = beneficio("beneficio-com-dados-pessoais.json")
    mes = montar_mes_beneficios("2507507", "2024-10", respostas(novo_bolsa_familia=linhas))
    texto = json.dumps(mes, ensure_ascii=False)
    for campo in ("cpf", "nis"):
        assert f'"{campo}"' not in texto
        assert str(linhas[0][campo]) not in texto
    assert linhas[0]["nome"] not in texto
    assert '"nome": "BELTRANA' not in texto


def test_valor_em_texto():
    linhas = beneficio("beneficio-novo-bolsa-familia-jp-202410.json")
    linhas[0]["valor"] = "53.530.147,00"
    with pytest.raises(RespostaInesperada):
        montar_mes_beneficios("2507507", "2024-10", respostas(novo_bolsa_familia=linhas))


def test_erro_diz_o_programa():
    linhas = beneficio("beneficio-bpc-jp-202410.json")
    linhas[0]["valor"] = "texto"
    with pytest.raises(RespostaInesperada) as erro:
        montar_mes_beneficios("2507507", "2024-10", respostas(bpc=linhas))
    assert "programa bpc de 2507507 em 2024-10" in erro.value.problema("x")["detail"]


def test_beneficiarios_fora_do_formato():
    linhas = beneficio("beneficio-novo-bolsa-familia-jp-202410.json")
    linhas[0]["quantidadeBeneficiados"] = "muitos"
    with pytest.raises(RespostaInesperada):
        montar_mes_beneficios("2507507", "2024-10", respostas(novo_bolsa_familia=linhas))


def test_premissas():
    mes = montar_mes_beneficios("2507507", "2024-10", respostas())
    ids = [p["id"] for p in mes["premissas"]]
    assert "so-agregados" in ids
    assert "mes-parcial" in ids
    assert all(p["texto"] for p in mes["premissas"])
