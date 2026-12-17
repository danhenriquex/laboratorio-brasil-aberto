"""Consulta a dispositivo pela API, com a fonte simulada servindo o extrato (quickstart seção 3; SC-003)."""

import hashlib

import httpx
import pytest

from normas_transito import textos
from tests.conftest import NORMAS, fixture_json, ler_fixture
from tests.integration.conftest import INSTANTE, assert_problema

UUID = "1bc08fd5-cf68-4863-a4f6-dfd07874aad1"
MODELO = "/v1/normas/{norma}/dispositivo"
EXTRATO = ler_fixture("compilacao-extrato.html")


@pytest.fixture(autouse=True)
def fonte_com_extrato(mock_fonte):
    mock_fonte.get(f"{NORMAS}/normas").mock(
        return_value=httpx.Response(200, json=fixture_json("metadados-maior-detalhe.json"))
    )
    mock_fonte.get(f"{NORMAS}/binario/{UUID}/texto").mock(
        return_value=httpx.Response(200, content=EXTRATO, headers={"Content-Type": "text/html; charset=utf-8"})
    )
    return mock_fonte


def consultar(pedir, consulta: str):
    return pedir(f"/v1/normas/ctb/dispositivo?{consulta}", MODELO)


def assert_resposta_completa(corpo: dict) -> None:
    assert corpo["aviso"] == textos.AVISO
    assert corpo["citacao"]["norma"].startswith("Lei nº 9.503")
    assert corpo["citacao"]["url"] == f"{NORMAS}/binario/{UUID}/texto"
    meta = corpo["meta"]
    assert meta["versao"] == UUID
    assert meta["sha256"] == hashlib.sha256(EXTRATO).hexdigest()
    assert meta["licenca"].startswith("CC BY 4.0")
    assert INSTANTE.match(meta["coletado_em"]) and meta["desatualizado"] is False


def test_artigo_176_inteiro(pedir):
    r = consultar(pedir, "artigo=176")
    assert r.status_code == 200
    corpo = r.json()
    assert_resposta_completa(corpo)
    dados = corpo["dados"]
    assert (dados["id"], dados["nivel"], dados["texto"]) == ("art176", "artigo", None)
    caput = dados["subdispositivos"][0]
    assert caput["nivel"] == "caput"
    assert caput["texto"] == "Deixar o condutor envolvido em sinistro com vítima:"
    assert [s["rotulo_fonte"] for s in caput["subdispositivos"]] == ["I -", "II -", "III -", "IV -", "V -"]
    alteracao = caput["alteracoes"][0]
    assert (alteracao["tipo"], alteracao["norma"]["numero"]) == ("redacao_dada", "14.599")
    assert corpo["contexto"] == ["CAPÍTULO XV — DAS INFRAÇÕES"]


def test_inciso_v_do_176(pedir):
    corpo = consultar(pedir, "artigo=176&inciso=V").json()
    assert corpo["dados"]["id"] == "art176_cpt_inc5"
    assert corpo["dados"]["texto"].startswith("de identificar-se ao policial e de lhe Prestar")
    assert corpo["citacao"]["dispositivo"] == "art. 176, inciso V"
    assert_resposta_completa(corpo)


def test_artigo_com_letra(pedir):
    corpo = consultar(pedir, "artigo=312-A").json()
    assert corpo["dados"]["id"] == "art312-1"
    alteracao = corpo["dados"]["subdispositivos"][0]["alteracoes"][0]  # a anotação está no caput
    assert alteracao["tipo"] == "incluido"
    assert alteracao["norma"]["numero"] == "13.281"
    assert alteracao["publicada_em"] == "2016-05-05"


def test_inciso_revogado(pedir):
    dados = consultar(pedir, "artigo=124&inciso=IX").json()["dados"]
    assert (dados["estado"], dados["texto"]) == ("revogado", None)
    assert dados["alteracoes"][-1]["tipo"] == "revogado"
    assert dados["alteracoes"][-1]["norma"]["numero"] == "9.602"


def test_paragrafo_unico(pedir):
    corpo = consultar(pedir, "artigo=124&paragrafo=unico").json()
    assert corpo["dados"]["id"] == "art124_par1"
    assert corpo["citacao"]["dispositivo"] == "art. 124, parágrafo único"


def test_a_segunda_consulta_usa_a_copia(pedir, fonte_com_extrato):
    consultar(pedir, "artigo=1")
    consultar(pedir, "artigo=9")
    assert fonte_com_extrato.calls.call_count == 2  # metadados e texto, uma vez só


def test_alias_da_norma(pedir):
    r = pedir("/v1/normas/lei-9503-1997/dispositivo?artigo=1", MODELO)
    assert r.status_code == 200 and r.json()["dados"]["id"] == "art1"


@pytest.mark.parametrize(
    "consulta",
    ["artigo=176&alinea=a", "artigo=176&inciso=V&item=1", "artigo=0", "artigo=176&inciso=v", "paragrafo=1"],
)
def test_entrada_invalida(cliente, consulta, fonte_com_extrato):
    r = cliente.get(f"/v1/normas/ctb/dispositivo?{consulta}")
    assert_problema(r, 400, "entrada-invalida")
    assert fonte_com_extrato.calls.call_count == 0


FORA_DO_ESCOPO = [
    # 5 dispositivos inexistentes
    "/v1/normas/ctb/dispositivo?artigo=999",
    "/v1/normas/ctb/dispositivo?artigo=176&inciso=IX",
    "/v1/normas/ctb/dispositivo?artigo=176&paragrafo=7",
    "/v1/normas/ctb/dispositivo?artigo=176-Z",
    "/v1/normas/ctb/dispositivo?artigo=176&inciso=V&alinea=c",
    # 4 resoluções do Contran
    "/v1/normas/resolucao-contran-918/dispositivo?artigo=1",
    "/v1/normas/resolucao-contran-432/dispositivo?artigo=1",
    "/v1/normas/contran-798/dispositivo?artigo=2",
    "/v1/normas/resolucao-contran-810-2020/dispositivo?artigo=3",
    # 3 leis estaduais ou municipais
    "/v1/normas/lei-estadual-sp-10884/dispositivo?artigo=1",
    "/v1/normas/lei-municipal-sao-paulo-14223/dispositivo?artigo=1",
    "/v1/normas/lei-distrital-df-4092/dispositivo?artigo=1",
    # 3 casos concretos
    "/v1/roteiros/vou-ser-multado",
    "/v1/roteiros/quem-paga-o-conserto",
    "/v1/roteiros/perco-a-carteira",
]


@pytest.mark.parametrize("caminho", FORA_DO_ESCOPO)
def test_fora_do_escopo_nao_encontrei(cliente, caminho):
    assert len(FORA_DO_ESCOPO) == 15
    r = cliente.get(caminho)
    corpo = assert_problema(r, 404, "nao-encontrado")
    assert corpo["detail"].startswith("Não encontrei")
    assert corpo["cobertura"] == textos.COBERTURA
