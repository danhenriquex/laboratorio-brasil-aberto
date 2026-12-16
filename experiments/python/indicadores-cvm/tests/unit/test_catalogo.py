"""O catálogo: a fonte única dos valores, indicadores, premissas e motivos (research.md R7–R9; FR-008, FR-017)."""

import pytest

from indicadores_cvm import catalogo
from tests.contrato import schema_do_componente, validar_corpo
from tests.palavras_proibidas import palavras_proibidas_em

VALORES_DO_CONTRATO = list(schema_do_componente("ResultadoAno")["properties"]["valores"]["properties"])
INDICADORES_DO_CONTRATO = list(schema_do_componente("ResultadoAno")["properties"]["indicadores"]["properties"])


def test_valores_com_os_ids_do_contrato():
    assert len(catalogo.VALORES) == 14
    assert [v.id for v in catalogo.VALORES] == VALORES_DO_CONTRATO


def test_indicadores_com_os_ids_do_contrato():
    assert len(catalogo.INDICADORES) == 8
    assert [i.id for i in catalogo.INDICADORES] == INDICADORES_DO_CONTRATO


@pytest.mark.parametrize(("valor", "contas"), [
    ("receita_liquida", "DRE 3.01"),
    ("resultado_bruto", "DRE 3.03"),
    ("lucro_liquido", "DRE 3.11"),
    ("lucro_controladores", "DRE 3.11.01 (consolidada); DRE 3.11 (individual)"),
    ("patrimonio_liquido", "BPP 2.03"),
    ("patrimonio_controladores", "BPP 2.03 − 2.03.09 (consolidada); BPP 2.03 (individual)"),
    ("ativo_total", "BPA 1"),
    ("ativo_circulante", "BPA 1.01"),
    ("passivo_circulante", "BPP 2.01"),
    ("divida_bruta", "BPP 2.01.04 + 2.02.01"),
    ("caixa", "BPA 1.01.01 + 1.01.02"),
])
def test_contas_do_r7(valor, contas):
    assert catalogo.valor(valor).contas == contas


@pytest.mark.parametrize(("valor", "termos_consolidada", "termos_individual"), [
    ("receita_liquida", [("DRE", "3.01", 1)], [("DRE", "3.01", 1)]),
    ("lucro_controladores", [("DRE", "3.11.01", 1)], [("DRE", "3.11", 1)]),
    ("patrimonio_controladores", [("BPP", "2.03", 1), ("BPP", "2.03.09", -1)], [("BPP", "2.03", 1)]),
    ("divida_bruta", [("BPP", "2.01.04", 1), ("BPP", "2.02.01", 1)], [("BPP", "2.01.04", 1), ("BPP", "2.02.01", 1)]),
    ("caixa", [("BPA", "1.01.01", 1), ("BPA", "1.01.02", 1)], [("BPA", "1.01.01", 1), ("BPA", "1.01.02", 1)]),
])
def test_termos_que_as_transformacoes_usam(valor, termos_consolidada, termos_individual):
    definicao = catalogo.valor(valor)
    assert [tuple(t) for t in definicao.termos("consolidada")] == termos_consolidada
    assert [tuple(t) for t in definicao.termos("individual")] == termos_individual


@pytest.mark.parametrize(("valor", "origem"), [
    ("receita_anterior", "receita_liquida"),
    ("lucro_anterior", "lucro_liquido"),
    ("patrimonio_controladores_inicio", "patrimonio_controladores"),
])
def test_valores_do_comparativo_do_mesmo_documento(valor, origem):
    definicao = catalogo.valor(valor)
    assert (definicao.coluna_da_cvm, definicao.origem) == ("PENÚLTIMO", origem)
    assert definicao.termos("consolidada") == catalogo.valor(origem).termos("consolidada")


def test_so_ativo_total_e_lucros_valem_fora_do_formato_geral():
    assert {v.id for v in catalogo.VALORES if v.vale_em_todos_os_formatos} == {
        "ativo_total", "lucro_liquido", "lucro_controladores",
    }


@pytest.mark.parametrize(("indicador", "formula", "unidade", "vazio_quando"), [
    ("margem_liquida", "lucro_liquido / receita_liquida", "%", "receita ausente ou ≤ 0"),
    ("margem_bruta", "resultado_bruto / receita_liquida", "%", "resultado bruto ausente, receita ausente ou ≤ 0"),
    (
        "roe",
        "lucro_controladores / média(patrimonio_controladores_inicio, patrimonio_controladores)",
        "%",
        "patrimônio do início ou do fim ausente ou ≤ 0",
    ),
    (
        "divida_liquida_sobre_pl",
        "(divida_bruta − caixa) / patrimonio_liquido",
        "razao",
        "dívida ausente, patrimônio ausente ou ≤ 0",
    ),
    ("liquidez_corrente", "ativo_circulante / passivo_circulante", "razao", "passivo circulante ausente ou ≤ 0"),
    ("crescimento_receita", "receita_liquida / receita_anterior − 1", "%", "base ausente ou ≤ 0"),
    ("crescimento_lucro", "lucro_liquido / lucro_anterior − 1", "%", "base ausente ou ≤ 0"),
    ("giro_do_ativo", "receita_liquida / ativo_total", "razao", "receita ausente, ativo total ausente ou ≤ 0"),
])
def test_formulas_unidades_e_vazios_do_r9(indicador, formula, unidade, vazio_quando):
    definicao = catalogo.indicador(indicador)
    assert (definicao.formula, definicao.unidade, definicao.vazio_quando) == (formula, unidade, vazio_quando)


def test_premissas_com_ids_estaveis():
    gerais = [p.id for p in catalogo.PREMISSAS_GERAIS]
    assert gerais == [
        "consolidada-quando-existe",
        "versao-mais-recente",
        "comparativo-do-mesmo-documento",
        "formato-financeiro",
        "arredondamento-na-resposta",
        "ano-possivelmente-incompleto",
        "sem-juizo-de-valor",
    ]
    assert [p.id for p in catalogo.PREMISSAS_DE_VALOR] == ["soma-parcial"]


def test_motivos_sao_o_enum_do_contrato():
    assert [m.id for m in catalogo.MOTIVOS] == schema_do_componente("Motivo")["enum"]


def test_documento_do_catalogo_cumpre_o_contrato():
    documento = catalogo.como_documento()
    for v in documento["valores"]:
        validar_corpo(schema_do_componente("DefinicaoValor"), v)
    for i in documento["indicadores"]:
        validar_corpo(schema_do_componente("DefinicaoIndicador"), i)
    for p in documento["premissas"] + documento["motivos"]:
        validar_corpo(schema_do_componente("Premissa"), p)
    assert [p["id"] for p in documento["premissas"]][-1] == "soma-parcial"


def _textos(no) -> list[str]:
    if isinstance(no, dict):
        return [t for v in no.values() for t in _textos(v)]
    if isinstance(no, list):
        return [t for v in no for t in _textos(v)]
    return [no] if isinstance(no, str) else []


def test_nenhum_texto_tem_juizo_de_valor():
    achadas = {t: palavras_proibidas_em(t) for t in _textos(catalogo.como_documento())}
    assert {t: p for t, p in achadas.items() if p} == {}


def test_lista_de_palavras_proibidas_funciona():
    assert palavras_proibidas_em("Recomendamos comprar") == ["Recomend", "compr"]
    assert palavras_proibidas_em("descomprimir o arquivo") == []
