from datetime import UTC, date, datetime

import pytest

from proposicoes_camara.dominio import (
    Consulta,
    Procedencia,
    chave_filtros,
    deputado_id_da_uri,
    id_da_uri,
    ler_data,
    ler_data_hora,
    ler_resultado,
    normalizar_orientacao,
    normalizar_voto,
    validar_filtros,
    validar_id_proposicao,
    validar_id_votacao,
)
from proposicoes_camara.erros import EntradaInvalida, RespostaInesperada

HOJE = date(2026, 12, 13)


# --- identificadores ---


def test_id_de_proposicao():
    assert validar_id_proposicao("2256735") == 2256735


@pytest.mark.parametrize("texto", ["0", "-1", "abc", "", "12345678901", "２２５", " 1", "1.0"])
def test_id_de_proposicao_invalido(texto):
    with pytest.raises(EntradaInvalida):
        validar_id_proposicao(texto)


def test_id_de_votacao():
    assert validar_id_votacao("2196833-373") == "2196833-373"


@pytest.mark.parametrize("texto", ["2196833", "abc", "1-", "-1", "1-1234567", "", "1-1-1", "１-1"])
def test_id_de_votacao_invalido(texto):
    with pytest.raises(EntradaInvalida):
        validar_id_votacao(texto)


# --- filtros da busca ---


def test_filtros_completos_e_padroes():
    f = validar_filtros({"tipo": "pl", "numero": "2630", "ano": "2020"}, HOJE)
    assert (f.tipo, f.numero, f.ano, f.palavra_chave, f.autor, f.pagina, f.itens) == ("PL", 2630, 2020, None, None, 1, 100)
    f = validar_filtros({"palavra_chave": "  fake news ", "autor": " Orlando Silva ", "pagina": "3", "itens": "30"}, HOJE)
    assert (f.palavra_chave, f.autor, f.pagina, f.itens) == ("fake news", "Orlando Silva", 3, 30)


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"numero": "2630"},
        {"pagina": "2"},
        {"tipo": "XYZ"},
        {"tipo": "REQ"},
        {"tipo": "PL", "numero": "0"},
        {"tipo": "PL", "numero": "100000"},
        {"ano": "1799"},
        {"ano": "2027"},
        {"ano": "20a0"},
        {"palavra_chave": "   "},
        {"palavra_chave": "x" * 101},
        {"autor": ""},
        {"ano": "2020", "pagina": "0"},
        {"ano": "2020", "itens": "0"},
        {"ano": "2020", "itens": "101"},
        {"ano": "2020", "itens": "abc"},
    ],
)
def test_filtros_invalidos(params):
    with pytest.raises(EntradaInvalida):
        validar_filtros(params, HOJE)


def test_busca_sem_filtro_explica():
    with pytest.raises(EntradaInvalida, match="tipo, ano, palavra_chave ou autor"):
        validar_filtros({"numero": "1"}, HOJE)


def test_ano_corrente_aceito():
    assert validar_filtros({"ano": "2026"}, HOJE).ano == 2026


def test_chave_dos_filtros_estavel():
    a = validar_filtros({"tipo": "pl", "ano": "2020", "palavra_chave": " fake news "}, HOJE)
    b = validar_filtros({"palavra_chave": "fake news", "ano": "2020", "tipo": "PL", "pagina": "3", "itens": "7"}, HOJE)
    assert chave_filtros(a) == chave_filtros(b)
    assert chave_filtros(a) != chave_filtros(validar_filtros({"tipo": "PL", "ano": "2021"}, HOJE))


# --- datas ---


def test_datas():
    assert ler_data_hora("2020-07-03T16:28") == "2020-07-03T16:28:00"
    assert ler_data_hora("2023-04-25T19:09:51") == "2023-04-25T19:09:51"
    assert ler_data("2023-04-25") == "2023-04-25"


@pytest.mark.parametrize("valor", ["03/07/2020", "", None, "2020-02-30T10:00", "2020-07-03", 20200703])
def test_data_hora_invalida(valor):
    with pytest.raises(RespostaInesperada):
        ler_data_hora(valor)


@pytest.mark.parametrize("valor", ["25/04/2023", "2023-02-30", None, "2023-04-25T10:00"])
def test_data_invalida(valor):
    with pytest.raises(RespostaInesperada):
        ler_data(valor)


# --- vocabulários ---


@pytest.mark.parametrize(
    "fonte,normalizado",
    [("Sim", "sim"), ("Não", "nao"), ("Abstenção", "abstencao"), ("Obstrução", "obstrucao"), ("Artigo 17", "artigo_17"),
     (" sim ", "sim"), ("NÃO", "nao"), ("Presidente", "outro")],
)
def test_voto(fonte, normalizado):
    assert normalizar_voto(fonte) == normalizado


@pytest.mark.parametrize(
    "fonte,normalizado",
    [("Sim", "sim"), ("Não", "nao"), ("Liberado", "liberado"), ("Obstrução", "obstrucao"), ("Abstenção", "abstencao"),
     ("Artigo 17", "outro"), ("Qualquer", "outro")],
)
def test_orientacao(fonte, normalizado):
    assert normalizar_orientacao(fonte) == normalizado


def test_voto_que_nao_e_texto():
    with pytest.raises(RespostaInesperada):
        normalizar_voto(None)


def test_resultado():
    assert (ler_resultado(1), ler_resultado(0), ler_resultado(None)) == ("aprovada", "rejeitada", "nao_informado")
    with pytest.raises(RespostaInesperada):
        ler_resultado(2)


# --- URIs ---


def test_ids_das_uris():
    assert id_da_uri("https://dadosabertos.camara.leg.br/api/v2/orgaos/180") == 180
    assert deputado_id_da_uri("https://dadosabertos.camara.leg.br/api/v2/deputados/204553") == 204553
    assert deputado_id_da_uri("https://dadosabertos.camara.leg.br/api/v2/orgaos/78") is None
    assert deputado_id_da_uri(None) is None
    with pytest.raises(RespostaInesperada):
        id_da_uri("https://dadosabertos.camara.leg.br/api/v2/orgaos/")


# --- procedência ---


def test_procedencia_de_varias_consultas():
    t1 = datetime(2026, 12, 13, 15, 0, tzinfo=UTC)
    t0 = datetime(2026, 12, 13, 14, 0, tzinfo=UTC)
    p = Procedencia.de([Consulta("https://x/a", t1), Consulta("https://x/b", t0, desatualizado=True)], url_base="https://x")
    assert (p.url_fonte, p.coletado_em, p.desatualizado, len(p.consultas)) == ("https://x", t0, True, 2)
    um = Procedencia.de([Consulta("https://x/a", t1)], url_base="https://x")
    assert (um.url_fonte, um.desatualizado) == ("https://x/a", False)
