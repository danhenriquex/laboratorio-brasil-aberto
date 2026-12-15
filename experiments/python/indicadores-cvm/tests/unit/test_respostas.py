"""Montagem das respostas: arredondamento, situações, ano possivelmente incompleto e procedência (FR-011, R9, R12)."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from indicadores_cvm import catalogo, respostas
from tests.contrato import schema_do_componente, validar_corpo

HOJE = date(2026, 12, 15)
DOCUMENTO = {
    "versao": 1,
    "data_entrega": date(2025, 2, 26),
    "data_fim_exercicio": date(2024, 12, 31),
    "demonstracao": "consolidada",
    "formato": "geral",
    "escala_original": "MIL",
    "link_documento": "http://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?NumeroSequencialDocumento=1",
    "situacao": "entregue",
    "motivo": None,
}
VALORES = {v.id: Decimal("1000.00") for v in catalogo.VALORES}
INDICADORES = {i.id: 0.0754 for i in catalogo.INDICADORES}


def resultado_ano(**kwargs):
    padrao = {"carregado": True, "documento": DOCUMENTO, "resultado": {**VALORES, **INDICADORES},
              "motivos": {}, "premissas": {}, "hoje": HOJE}
    item = respostas.resultado_ano(2024, **{**padrao, **kwargs})
    validar_corpo(schema_do_componente("ResultadoAno"), item)
    return item


# --- arredondamento: meio para cima, a partir de Decimal(repr(x)) ---


@pytest.mark.parametrize(("razao", "texto"), [
    (0.0754, "7.54"),
    (0.075449999, "7.54"),
    (0.075450000, "7.55"),
    (-0.12345, "-12.35"),
    (0.0, "0.00"),
    (-0.00001, "0.00"),
])
def test_percentual(razao, texto):
    assert respostas.indicador(razao, "%") == texto


@pytest.mark.parametrize(("razao", "texto"), [(1.765, "1.77"), (0.6941, "0.69"), (2.0, "2.00")])
def test_razao(razao, texto):
    assert respostas.indicador(razao, "razao") == texto


def test_dinheiro():
    assert respostas.dinheiro(Decimal("490829000000")) == "490829000000.00"
    assert respostas.dinheiro(Decimal("-3333497000.00")) == "-3333497000.00"


def test_instante_com_milissegundos_e_z():
    assert respostas.instante(datetime(2026, 12, 15, 14, 0, 0, 123456, tzinfo=UTC)) == "2026-12-15T14:00:00.123Z"


# --- situações ---


def test_entregue_completo():
    item = resultado_ano(
        resultado={**VALORES, **INDICADORES, "caixa": None, "roe": None},
        motivos={"caixa": "conta-ausente", "roe": "sem-patrimonio-do-inicio"},
        premissas={"divida_bruta": ["soma-parcial"]},
    )
    assert item["situacao"] == "entregue"
    assert item["documento"]["link"] == DOCUMENTO["link_documento"]
    assert item["documento"]["data_entrega"] == "2025-02-26"
    assert set(item["valores"]) == {v.id for v in catalogo.VALORES}
    assert set(item["indicadores"]) == {i.id for i in catalogo.INDICADORES}
    assert item["valores"]["receita_liquida"] == {"valor": "1000.00", "motivo": None, "premissas": []}
    assert item["valores"]["caixa"] == {"valor": None, "motivo": "conta-ausente", "premissas": []}
    assert item["valores"]["divida_bruta"]["premissas"] == ["soma-parcial"]
    assert item["indicadores"]["margem_liquida"] == {"valor": "7.54", "unidade": "%", "motivo": None}
    assert item["indicadores"]["liquidez_corrente"] == {"valor": "0.08", "unidade": "razao", "motivo": None}
    assert item["indicadores"]["roe"] == {"valor": None, "unidade": "%", "motivo": "sem-patrimonio-do-inicio"}
    assert (item["comparacao"], item["motivo_comparacao"]) == (None, "nao-pedida")


def test_nao_entregue():
    item = resultado_ano(documento=None, resultado=None)
    assert (item["situacao"], item["documento"], item["valores"], item["indicadores"]) == ("nao_entregue", None, {}, {})


def test_nao_carregado():
    item = resultado_ano(carregado=False, documento=None, resultado=None)
    assert (item["situacao"], item["documento"], item["valores"]) == ("nao_carregado", None, {})


def test_fora_do_padrao():
    documento = {**DOCUMENTO, "situacao": "fora_do_padrao", "motivo": "moeda-diferente-do-real"}
    item = resultado_ano(documento=documento, resultado=None)
    assert (item["situacao"], item["motivo"], item["valores"]) == ("fora_do_padrao", "moeda-diferente-do-real", {})
    assert item["documento"]["versao"] == 1


def test_fora_do_padrao_sem_demonstracoes_nao_tem_documento_descrito():
    documento = {**DOCUMENTO, "situacao": "fora_do_padrao", "motivo": "sem-demonstracoes",
                 "demonstracao": None, "formato": None, "escala_original": None}
    item = resultado_ano(documento=documento, resultado=None)
    assert (item["situacao"], item["motivo"], item["documento"]) == ("fora_do_padrao", "sem-demonstracoes", None)


# --- ano possivelmente incompleto: até 1º de junho de Y+1, horário de Brasília (R12) ---


@pytest.mark.parametrize(("ano", "hoje", "esperado"), [
    (2026, date(2026, 12, 15), True),
    (2025, date(2026, 12, 15), False),
    (2025, date(2026, 5, 31), True),
    (2025, date(2026, 6, 1), False),
])
def test_possivelmente_incompleto(ano, hoje, esperado):
    assert respostas.possivelmente_incompleto(ano, hoje) is esperado


def test_item_marca_o_ano_incompleto():
    assert resultado_ano(hoje=date(2025, 5, 31))["possivelmente_incompleto"] is True
    assert resultado_ano()["possivelmente_incompleto"] is False


# --- premissas e procedência ---


def test_premissas_da_resposta_sao_as_do_catalogo():
    assert respostas.premissas() == [p.como_documento() for p in catalogo.PREMISSAS_GERAIS]


def test_meta_com_a_coleta_mais_antiga():
    arquivos = [
        {"ano": 2024, "url": "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_2024.zip",
         "data_arquivo": datetime(2026, 12, 13, 10, 27, 24, tzinfo=UTC),
         "coletado_em": datetime(2026, 12, 15, 14, 1, tzinfo=UTC)},
        {"ano": 2023, "url": "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_2023.zip",
         "data_arquivo": None, "coletado_em": datetime(2026, 12, 15, 14, 0, tzinfo=UTC)},
    ]
    meta = respostas.meta(arquivos)
    validar_corpo(schema_do_componente("Meta"), meta)
    assert meta["coletado_em"] == "2026-12-15T14:00:00.000Z"
    assert [a["ano"] for a in meta["arquivos"]] == [2023, 2024]
    # sem last-modified, a data do arquivo é a da coleta
    assert meta["arquivos"][0]["data_arquivo"] == "2026-12-15T14:00:00.000Z"
    assert meta["desatualizado"] is False
