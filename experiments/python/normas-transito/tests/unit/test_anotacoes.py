"""Gramática das anotações da compilação (research R4, R5; data-model "Alteracao")."""

from datetime import date

import pytest

from normas_transito.anotacoes import ler_anotacao

URL_14599 = "https://www2.camara.leg.br/legin/fed/lei/2023/lei-14599.html"


def uma(conteudo, links=()):
    alteracoes = ler_anotacao(conteudo, links)
    assert len(alteracoes) == 1, alteracoes
    return alteracoes[0]


@pytest.mark.parametrize(
    "conteudo, tipo",
    [
        ("Parágrafo acrescido pela Lei nº 9.602, de 21/1/1998", "incluido"),
        ("Inciso acrescido pela Lei nº 14.071, de 13/10/2020", "incluido"),
        ("“Caput” do artigo com redação dada pela Lei nº 14.599, de 19/6/2023", "redacao_dada"),
        ("Inciso com redação dada pela Lei nº 14.599, de 19/6/2023", "redacao_dada"),
        ("Revogado pela Lei nº 9.602, de 21/1/1998", "revogado"),
        ("Revogada pela Lei nº 14.599, de 19/6/2023", "revogado"),
        ("VETADO", "vetado"),
        ("VETADO na Lei nº 14.304, de 23/2/2022", "vetado"),
        ("Item renumerado pela Lei nº 14.599, de 19/6/2023", "renumerado"),
        ("Inciso com nota estranha que não segue a gramática", "outro"),
    ],
)
def test_tipos(conteudo, tipo):
    assert uma(conteudo).tipo == tipo


def test_norma_numero_e_data_como_na_fonte():
    a = uma("“Caput” do artigo com redação dada pela Lei nº 14.599, de 19/6/2023", [("(“Caput” …)", URL_14599)])
    assert (a.norma.tipo, a.norma.numero, a.norma.data) == ("Lei", "14.599", date(2023, 6, 19))
    assert a.norma.url == URL_14599
    assert a.norma.urn is None
    assert a.anotacao_original == "“Caput” do artigo com redação dada pela Lei nº 14.599, de 19/6/2023"


def test_publicacao_e_vigencia_literal_sem_calculo():
    a = uma(
        "Parágrafo único com redação dada pela Lei nº 13.146, de 6/7/2015, publicada no DOU de 7/7/2015, "
        "em vigor 180 dias após sua publicação"
    )
    assert a.publicada_em == date(2015, 7, 7)
    assert a.norma.publicada_em == date(2015, 7, 7)
    assert a.vigencia_texto == "em vigor 180 dias após sua publicação"
    # prazo relativo: nada é somado, e não há data explícita
    assert a.data_vigencia is None
    assert a.futura(date(2015, 7, 8)) is False


def test_vigencia_com_data_explicita():
    a = uma(
        "Alínea com redação dada pela Lei nº 99.999, de 1º/6/2098, publicada no DOU de 2/6/2098, "
        "em vigor em 1º/1/2099"
    )
    assert a.norma.data == date(2098, 6, 1)
    assert a.data_vigencia == date(2099, 1, 1)
    assert a.futura(date(2026, 12, 16)) is True
    assert a.futura(date(2099, 1, 1)) is False


def test_vigencia_com_produzindo_efeitos():
    alteracoes = ler_anotacao(
        "Parágrafo único acrescido pela Lei nº 12.619, de 30/4/2012, transformado em § 1º com redação dada pela "
        "Lei nº 13.103, de 2/3/2015, publicada no DOU de 3/3/2015, em vigor 45 dias após a publicação, produzindo "
        "efeitos nos termos do art. 12 da referida Lei"
    )
    assert [(a.tipo, a.norma.numero) for a in alteracoes] == [("incluido", "12.619"), ("renumerado", "13.103")]
    assert alteracoes[0].publicada_em is None
    assert alteracoes[1].publicada_em == date(2015, 3, 3)
    assert alteracoes[1].vigencia_texto == (
        "em vigor 45 dias após a publicação, produzindo efeitos nos termos do art. 12 da referida Lei"
    )


def test_medida_provisoria_com_vigencia_encerrada():
    a = uma(
        "Artigo acrescido pela Medida Provisória nº 646, de 26/5/2014, com prazo de vigência encerrado em "
        "23/9/2014, conforme Ato Declaratório nº 38, de 25/9/2014, publicado no DOU de 26/9/2014"
    )
    assert (a.tipo, a.norma.tipo, a.norma.numero) == ("incluido", "Medida Provisória", "646")
    assert a.vigencia_texto == "com prazo de vigência encerrado em 23/9/2014"


def test_medida_provisoria_convertida_nao_vira_alteracao_da_lei_de_conversao():
    links = [
        ("(“Caput” do artigo com redação dada pela Medida Provisória nº 1.153, de 29/12/2022,", "https://mp"),
        ("convertida na Lei nº 14.599, de 19/6/2023)", URL_14599),
    ]
    a = uma(
        "“Caput” do artigo com redação dada pela Medida Provisória nº 1.153, de 29/12/2022, convertida na Lei nº "
        "14.599, de 19/6/2023",
        links,
    )
    assert (a.tipo, a.norma.tipo, a.norma.numero, a.norma.url) == (
        "redacao_dada",
        "Medida Provisória",
        "1.153",
        "https://mp",
    )


def test_incluido_e_depois_revogado_na_mesma_anotacao():
    alteracoes = ler_anotacao(
        "Inciso acrescido pela Lei nº 14.071, de 13/10/2020, revogado pela Medida Provisória nº 1.153, de "
        "29/12/2022, convertida na Lei nº 14.599, de 19/6/2023"
    )
    assert [(a.tipo, a.norma.numero) for a in alteracoes] == [("incluido", "14.071"), ("revogado", "1.153")]


def test_vetado_simples_sem_norma():
    a = uma("VETADO")
    assert a.norma is None and a.publicada_em is None and a.vigencia_texto is None


def test_expressao_vetada_sem_norma():
    a = uma(
        "Expressão “e outra” vetada pelo Presidente da República, mantida pelo Congresso Nacional e publicada no "
        "DOU de 13/1/2015"
    )
    assert a.tipo == "vetado" and a.norma is None
    assert a.publicada_em == date(2015, 1, 13)


def test_fora_da_gramatica_nao_levanta():
    a = uma("Inciso com nota estranha que não segue a gramática")
    assert a.tipo == "outro" and a.norma is None
    assert a.anotacao_original == "Inciso com nota estranha que não segue a gramática"
