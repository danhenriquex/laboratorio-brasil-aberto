"""Leitura da compilação em árvore de dispositivos (research R4; data-model "Dispositivo"; FR-003, FR-006, FR-012)."""

from datetime import date

import pytest

from normas_transito.erros import ErroLeitura
from normas_transito.leitura import ler_compilacao
from tests.conftest import ler_fixture


@pytest.fixture(scope="module")
def extrato():
    return ler_compilacao(ler_fixture("compilacao-extrato.html"))


@pytest.fixture(scope="module")
def sintetico():
    return ler_compilacao(ler_fixture("sintetico.html"))


def tipos(no):
    return [(a.tipo, a.norma.numero if a.norma else None) for a in no.alteracoes]


def test_art_176(extrato):
    artigo = extrato.indice["art176"]
    assert artigo.nivel == "artigo" and artigo.texto is None and artigo.estado == "em_vigor"
    caput = artigo.filhos[0]
    assert caput.id == "art176_cpt" and caput.nivel == "caput"
    assert caput.texto == "Deixar o condutor envolvido em sinistro com vítima:"
    assert tipos(caput) == [("redacao_dada", "14.599")]
    incisos = [f.id for f in caput.filhos]
    assert incisos == [f"art176_cpt_inc{i}" for i in range(1, 6)]
    v = extrato.indice["art176_cpt_inc5"]
    assert v.rotulo == "art. 176, inciso V" and v.rotulo_fonte == "V -"
    # o texto fica como na fonte, inclusive "Prestar" com maiúscula
    assert v.texto.startswith("de identificar-se ao policial e de lhe Prestar informações")
    assert v.alteracoes == []


def test_sancoes_sao_do_artigo_e_aceitam_falta_de_travessao(extrato):
    artigo = extrato.indice["art176"]
    sancoes = [f for f in artigo.filhos if f.nivel == "sancao"]
    assert [(s.id, s.rotulo_fonte) for s in sancoes] == [
        ("art176_dpg1", "Infração -"),
        ("art176_dpg2", "Penalidade -"),
        ("art176_dpg3", "Medida administrativa"),
    ]
    assert sancoes[0].texto == "gravíssima;"
    assert sancoes[2].texto == "recolhimento do documento de habilitação."


def test_artigo_com_letra(extrato):
    artigo = extrato.indice["art312-1"]
    assert artigo.rotulo == "art. 312-A"
    caput = artigo.filhos[0]
    assert caput.alteracoes[0].tipo == "incluido"
    assert caput.alteracoes[0].publicada_em == date(2016, 5, 5)
    assert tipos(extrato.indice["art312-1_cpt_inc2"]) == [("incluido", "13.281"), ("redacao_dada", "14.599")]


def test_revogado_e_vetado(extrato):
    ix = extrato.indice["art124_cpt_inc9"]
    assert (ix.estado, ix.texto, tipos(ix)) == ("revogado", None, [("revogado", "9.602")])
    assert extrato.indice["art187_cpt_inc2"].estado == "revogado"  # rótulo com travessão "–"
    quarto = extrato.indice["art1_par4"]
    assert (quarto.estado, quarto.texto) == ("vetado", None)
    v = extrato.indice["art302_par1_inc5"]
    assert (v.estado, tipos(v)) == ("revogado", [("incluido", "11.275"), ("revogado", "11.705")])


def test_paragrafo_unico_e_par1(extrato):
    unico = extrato.indice["art124_par1"]
    assert unico.rotulo == "art. 124, parágrafo único" and unico.rotulo_fonte == "Parágrafo único."


def test_anotacao_vai_para_o_dispositivo_que_nomeia(extrato):
    # "(Parágrafo acrescido …)" aparece na linha "Penas -" do § 3º e é do § 3º
    par3 = extrato.indice["art302_par3"]
    assert tipos(par3) == [("incluido", "13.546")]
    penas = extrato.indice["art302_par3_dpg1"]
    assert penas.nivel == "sancao" and penas.alteracoes == []
    # "Penas -" logo depois do caput é sanção do artigo
    assert extrato.indice["art302_dpg1"].rotulo_fonte == "Penas -"


def test_contexto(extrato):
    assert extrato.indice["art176"].contexto == ["CAPÍTULO XV — DAS INFRAÇÕES"]
    assert extrato.indice["art302"].contexto == [
        "CAPÍTULO XIX — DOS CRIMES DE TRÂNSITO",
        "Seção II — Dos Crimes em Espécie",
    ]


def test_itens_nos_dois_formatos(extrato):
    assert extrato.indice["art96_cpt_inc2_ali1_ite1"].texto == "bicicleta:"
    item = extrato.indice["art96_cpt_inc2_ali6_ite12"]
    assert item.texto == "motor-casa;" and tipos(item) == [("incluido", "14.599")]
    assert extrato.indice["art96_cpt_inc1_ali2"].estado == "revogado"


def test_contagem_de_anotacoes(extrato):
    assert extrato.contagem["redacao_dada"] >= 1
    assert extrato.contagem["revogado"] >= 4
    assert sum(extrato.contagem.values()) == sum(
        len(no.alteracoes) for no in extrato.indice.values()
    )


def test_casos_dificeis_do_sintetico(sintetico):
    i = sintetico.indice
    assert i["art2"].filhos[0].texto == "Texto do caput, com multa (cinco vezes) no meio."  # parêntese da lei fica
    assert i["art2_par1-1"].rotulo == "art. 2º, § 1º-A"
    assert i["art2_par2"].estado == "vetado"
    assert i["art2_par3"].estado == "vetado" and tipos(i["art2_par3"]) == [("vetado", "14.304")]
    # expressão vetada não muda o estado do dispositivo vigente
    art2a = i["art2-1"]
    assert art2a.estado == "em_vigor"
    assert [a.tipo for a in art2a.alteracoes] == ["incluido"]  # "Artigo acrescido" é do artigo
    assert [a.tipo for a in art2a.filhos[0].alteracoes] == ["vetado"]  # a expressão fica no caput
    assert i["art3_cpt_inc1"].texto == "primeiro inciso, com travessão;"
    assert i["art3_cpt_inc2"].estado == "revogado"
    assert i["art3_cpt_inc3_ali1_ite2"].texto == "segundo item;"
    assert i["art3_cpt_inc3_ali2"].alteracoes[0].data_vigencia == date(2099, 1, 1)
    assert i["art3_cpt_inc4"].alteracoes[0].tipo == "outro"
    assert [s.rotulo_fonte for s in i["art3"].filhos if s.nivel == "sancao"] == [
        "Infração -",
        "Penalidade -",
        "Medida administrativa -",
    ]
    assert i["art3_par1_dpg1"].texto == "detenção, de seis meses a um ano."
    assert i["art4"].estado == "revogado" and i["art4"].filhos[0].texto is None
    # casos achados na fonte real (art. 244, § 1º; "Medida Administrativa" com maiúscula)
    assert i["art6_par1_ali1"].texto == "conduzir fora da garupa;"
    assert i["art6_par1_ali1"].rotulo == "art. 6º, § 1º, alínea a"
    assert (i["art6_par1_dpg1"].rotulo_fonte, i["art6_par1_dpg1"].texto) == (
        "Medida Administrativa -",
        "remoção do veículo.",
    )
    # "I - (VETADO); e": o que sobra sem a anotação não é texto (art. 148-A, § 5º, I)
    assert (i["art6_par2_inc1"].estado, i["art6_par2_inc1"].texto) == ("vetado", None)
    assert sintetico.ignorados == []


def test_le_so_o_body():
    html = ler_fixture("sintetico.html").decode("utf-8").replace(
        "<title>sintetico</title>",
        "<title>sintetico</title><xml><o:DocumentProperties><o:Author>Pessoa Exemplo</o:Author>"
        "</o:DocumentProperties></xml>",
    )
    compilacao = ler_compilacao(html)
    textos = " ".join(n.texto or "" for n in compilacao.indice.values())
    assert "Pessoa Exemplo" not in textos


@pytest.mark.parametrize(
    "fixture", ["quebrado-fora-de-ordem.html", "quebrado-rotulo-repetido.html", "quebrado-paragrafo-sem-artigo.html"]
)
def test_estrutura_quebrada_falha_de_forma_explicita(fixture):
    with pytest.raises(ErroLeitura):
        ler_compilacao(ler_fixture(fixture))


def test_menos_artigos_que_o_minimo():
    with pytest.raises(ErroLeitura, match="artigos"):
        ler_compilacao(ler_fixture("compilacao-extrato.html"), minimo_artigos=341)
