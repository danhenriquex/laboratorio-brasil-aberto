"""Endereçamento, id LexML, rótulo por extenso, vigência e citação (research R5, R7; contrato)."""

from datetime import date

import pytest

from normas_transito import textos
from normas_transito.dispositivos import buscar, citacao, pedido, serializar, vigencia
from normas_transito.erros import EntradaInvalida, NaoEncontrado
from normas_transito.leitura import ler_compilacao
from tests.conftest import ler_fixture
from tests.contrato import _documento, _resolver, validar_corpo

COLETA = date(2026, 12, 16)


@pytest.fixture(scope="module")
def extrato():
    return ler_compilacao(ler_fixture("compilacao-extrato.html"))


@pytest.fixture(scope="module")
def sintetico():
    return ler_compilacao(ler_fixture("sintetico.html"))


@pytest.mark.parametrize(
    "params, id_, rotulo",
    [
        ({"artigo": "176"}, "art176", "art. 176"),
        ({"artigo": "1"}, "art1", "art. 1º"),
        ({"artigo": "176", "inciso": "V"}, "art176_cpt_inc5", "art. 176, inciso V"),
        ({"artigo": "2", "paragrafo": "unico"}, "art2_par1", "art. 2º, parágrafo único"),
        ({"artigo": "2", "paragrafo": "1-A"}, "art2_par1-1", "art. 2º, § 1º-A"),
        ({"artigo": "302", "paragrafo": "10"}, "art302_par10", "art. 302, § 10"),
        ({"artigo": "312-A"}, "art312-1", "art. 312-A"),
        ({"artigo": "312-A", "inciso": "II"}, "art312-1_cpt_inc2", "art. 312-A, inciso II"),
        ({"artigo": "302", "paragrafo": "1", "inciso": "XII-A"}, "art302_par1_inc12-1", "art. 302, § 1º, inciso XII-A"),
        ({"artigo": "244", "paragrafo": "1", "alinea": "a"}, "art244_par1_ali1", "art. 244, § 1º, alínea a"),
        (
            {"artigo": "96", "inciso": "II", "alinea": "f", "item": "12"},
            "art96_cpt_inc2_ali6_ite12",
            "art. 96, inciso II, alínea f, item 12",
        ),
    ],
)
def test_pedido(params, id_, rotulo):
    p = pedido("ctb", params)
    assert (p.id, p.rotulo) == (id_, rotulo)


def test_norma_pelo_numero():
    assert pedido("lei-9503-1997", {"artigo": "1"}).id == "art1"


@pytest.mark.parametrize("norma", ["resolucao-contran-918", "lei-14599-2023", "lei-estadual-sp-1", "CTB"])
def test_norma_fora_da_cobertura(norma):
    with pytest.raises(NaoEncontrado) as erro:
        pedido(norma, {"artigo": "1"})
    assert erro.value.detalhe.startswith("Não encontrei")


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"artigo": "0"},
        {"artigo": "176a"},
        {"artigo": "176", "inciso": "v"},
        {"artigo": "176", "inciso": "5"},
        {"artigo": "176", "paragrafo": "único"},
        {"artigo": "176", "alinea": "a"},  # alínea sem inciso nem parágrafo
        {"artigo": "96", "inciso": "II", "item": "1"},  # item sem alínea
        {"artigo": "96", "inciso": "II", "alinea": "A"},
        {"artigo": "1", "paragrafo": "0"},
    ],
)
def test_entrada_invalida(params):
    with pytest.raises(EntradaInvalida):
        pedido("ctb", params)


def test_buscar_e_nao_encontrei(extrato):
    assert buscar(extrato, pedido("ctb", {"artigo": "176", "inciso": "V"})).id == "art176_cpt_inc5"
    with pytest.raises(NaoEncontrado) as erro:
        buscar(extrato, pedido("ctb", {"artigo": "999"}))
    assert erro.value.detalhe == textos.NAO_ENCONTREI_DISPOSITIVO.format(rotulo="art. 999")


def test_vigencia_da_ultima_alteracao_que_deu_o_texto(extrato):
    v = vigencia(extrato.indice["art312-1_cpt_inc1"], COLETA)
    assert v["desde"] == "2016-05-05"
    assert v["descricao"].startswith("em vigor 180 dias após")
    assert v["aviso"] == textos.AVISO_PRAZO_RELATIVO


def test_vigencia_sem_publicacao_informada(extrato):
    v = vigencia(extrato.indice["art176_cpt"], COLETA)
    assert v == {"desde": None, "descricao": textos.VIGENCIA_NAO_INFORMADA, "aviso": None}


def test_vigencia_herdada_e_texto_original(extrato):
    # inciso sem anotação de artigo alterado herda a vigência do caput alterado
    assert vigencia(extrato.indice["art176_cpt_inc1"], COLETA)["descricao"] == textos.VIGENCIA_NAO_INFORMADA
    original = vigencia(extrato.indice["art1_par1"], COLETA)
    assert original == {"desde": None, "descricao": textos.VIGENCIA_ORIGINAL, "aviso": None}


def test_vigencia_futura(sintetico):
    v = vigencia(sintetico.indice["art3_cpt_inc3_ali2"], COLETA)
    assert v["desde"] == "2098-06-02" and v["aviso"] == textos.AVISO_VIGENCIA_FUTURA.format(texto="em vigor em 1º/1/2099")


def test_serializar_segue_o_contrato(extrato):
    documento = _documento()
    schema = _resolver(documento["components"]["schemas"]["Dispositivo"], documento)
    for id_ in ("art176", "art124", "art302", "art312-1", "art96", "art1"):
        validar_corpo(schema, serializar(extrato.indice[id_], COLETA))
    corpo = serializar(extrato.indice["art124_cpt_inc9"], COLETA)
    assert (corpo["estado"], corpo["texto"], corpo["tipo"]) == ("revogado", None, "texto_legal")
    assert corpo["alteracoes"][0]["norma"]["data"] == "1998-01-21"


def test_artigo_inteiro_traz_a_arvore(extrato):
    corpo = serializar(extrato.indice["art176"], COLETA)
    assert corpo["nivel"] == "artigo" and corpo["texto"] is None
    assert corpo["subdispositivos"][0]["id"] == "art176_cpt"
    assert len(corpo["subdispositivos"][0]["subdispositivos"]) == 5


def test_citacao(extrato):
    c = citacao(extrato.indice["art176_cpt_inc5"], "https://normas.leg.br/?urn=x", "2026-12-16T12:00:00.123Z")
    assert c == {
        "norma": "Lei nº 9.503, de 23 de setembro de 1997 (Código de Trânsito Brasileiro)",
        "dispositivo": "art. 176, inciso V",
        "fonte": textos.FONTE,
        "url": "https://normas.leg.br/?urn=x",
        "coletado_em": "2026-12-16T12:00:00.123Z",
    }
