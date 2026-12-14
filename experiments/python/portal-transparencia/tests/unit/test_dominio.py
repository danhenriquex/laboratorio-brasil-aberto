"""Entradas, dinheiro e procedência (data-model.md; research.md, R5 e R12)."""

import json
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from portal_transparencia.dominio import (
    FONTE,
    LICENCA,
    URL_DOCUMENTACAO,
    Consulta,
    Procedencia,
    formatar_dinheiro,
    ler_valor_br,
    ler_valor_json,
    mes_fonte,
    meses_do_periodo,
    validar_codigo_ibge,
    validar_mes,
    validar_municipio_e_mes,
    validar_pedido_tarefa,
)
from portal_transparencia.erros import EntradaInvalida, RespostaInesperada

HOJE = date(2026, 12, 13)


# --- código IBGE ---


@pytest.mark.parametrize("codigo", ["2507507", "3550308", "1100015", "5300108"])
def test_ibge_aceito(codigo):
    assert validar_codigo_ibge(codigo) == codigo


@pytest.mark.parametrize("codigo", ["25", "250750", "25075071", "9999999", "1007507", "abcdefg", "２５０７５０７", "", " 2507507"])
def test_ibge_recusado(codigo):
    with pytest.raises(EntradaInvalida):
        validar_codigo_ibge(codigo)


def test_ibge_de_uf_explica_que_o_servico_trata_municipios():
    with pytest.raises(EntradaInvalida, match="município"):
        validar_codigo_ibge("25")


# --- mês ---


@pytest.mark.parametrize("mes", ["2004-01", "2024-10", "2026-12"])
def test_mes_aceito(mes):
    assert validar_mes(mes, HOJE) == mes


@pytest.mark.parametrize("mes", ["2003-12", "2027-01", "2024-13", "2024-00", "24-10", "2024-1", "202410", "2024/10", "２０２４-１０"])
def test_mes_recusado(mes):
    with pytest.raises(EntradaInvalida):
        validar_mes(mes, HOJE)


def test_mes_futuro_depende_do_hoje():
    assert validar_mes("2027-01", date(2027, 1, 1)) == "2027-01"


def test_mes_fonte():
    assert mes_fonte("2024-10") == "202410"


def test_municipio_e_mes_juntam_os_erros():
    with pytest.raises(EntradaInvalida) as erro:
        validar_municipio_e_mes("abc", "2024-13", HOJE)
    assert {e["campo"] for e in erro.value.erros} == {"codigo_ibge", "mes"}


# --- período e pedido de tarefa ---


def test_meses_do_periodo():
    assert meses_do_periodo("2024-11", "2025-02") == ["2024-11", "2024-12", "2025-01", "2025-02"]
    assert meses_do_periodo("2024-10", "2024-10") == ["2024-10"]


def _pedido(**extra):
    return {"dados": "transferencias", "codigo_ibge": "2507507", "inicio": "2024-01", "fim": "2024-06", **extra}


def test_pedido_aceito():
    pedido = validar_pedido_tarefa(_pedido(), HOJE, 120)
    assert (pedido.dados, pedido.codigo_ibge, pedido.inicio, pedido.fim) == ("transferencias", "2507507", "2024-01", "2024-06")
    assert pedido.meses == ("2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06")


def test_pedido_beneficios_aceito():
    assert validar_pedido_tarefa(_pedido(dados="beneficios"), HOJE, 120).dados == "beneficios"


@pytest.mark.parametrize(
    "corpo, campo",
    [
        (_pedido(extra=1), "extra"),
        (_pedido(dados="x"), "dados"),
        (_pedido(inicio="2024-07"), "fim"),
        (_pedido(codigo_ibge="25"), "codigo_ibge"),
        (_pedido(fim="2027-01"), "fim"),
        ({"dados": "transferencias"}, "codigo_ibge"),
    ],
)
def test_pedido_recusado(corpo, campo):
    with pytest.raises(EntradaInvalida) as erro:
        validar_pedido_tarefa(corpo, HOJE, 120)
    assert campo in {e["campo"] for e in erro.value.erros}


@pytest.mark.parametrize("corpo", [None, [], "x", 1])
def test_pedido_que_nao_e_objeto(corpo):
    with pytest.raises(EntradaInvalida):
        validar_pedido_tarefa(corpo, HOJE, 120)


def test_periodo_maximo_conta_os_dois_meses_e_cita_o_maximo():
    assert len(validar_pedido_tarefa(_pedido(inicio="2015-01", fim="2024-12"), HOJE, 120).meses) == 120
    with pytest.raises(EntradaInvalida, match="120") as erro:
        validar_pedido_tarefa(_pedido(inicio="2014-12", fim="2024-12"), HOJE, 120)
    assert "fim" in {e["campo"] for e in erro.value.erros}


# --- dinheiro ---


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("1.547.928,64", Decimal("1547928.64")),
        ("-1.234,56", Decimal("-1234.56")),
        ("- 3.110,00", Decimal("-3110.00")),  # visto na fonte em 2026-12-14
        ("0,00", Decimal("0.00")),
        ("2.451,00", Decimal("2451.00")),
        ("47.954.594,95", Decimal("47954594.95")),
        ("5,10", Decimal("5.10")),
    ],
)
def test_valor_br(texto, esperado):
    assert ler_valor_br(texto) == esperado


@pytest.mark.parametrize("valor", ["1,2,3", "1.234", "abc", "", None, 12.5, "1.23,45", "12,5", " 1,00", "-  1,00", " - 1,00", "+ 1,00", "-\t1,00"])
def test_valor_br_recusado(valor):
    with pytest.raises(RespostaInesperada):
        ler_valor_br(valor)


def test_valor_json():
    dados = json.loads('{"valor": 53530147.0, "inteiro": 10}', parse_float=Decimal)
    assert ler_valor_json(dados["valor"]) == Decimal("53530147.0")
    assert ler_valor_json(dados["inteiro"]) == Decimal(10)


@pytest.mark.parametrize("valor", [True, "10", None, float("nan")])
def test_valor_json_recusado(valor):
    with pytest.raises(RespostaInesperada):
        ler_valor_json(valor)


@pytest.mark.parametrize(
    "valor, texto",
    [(Decimal("53530147.0"), "53530147.00"), (Decimal("-1234.5"), "-1234.50"), (Decimal("0"), "0.00"), (Decimal("1.005"), "1.01")],
)
def test_formatar_dinheiro(valor, texto):
    assert formatar_dinheiro(valor) == texto


# --- procedência ---


def test_procedencia_de_uma_consulta():
    c = Consulta("https://x/a?mesAno=202410", datetime(2026, 12, 13, 15, tzinfo=UTC))
    p = Procedencia.de([c], "https://x")
    assert (p.url_fonte, p.coletado_em, p.desatualizado) == (c.url_fonte, c.coletado_em, False)


def test_procedencia_de_varias_consultas():
    a = Consulta("https://x/a", datetime(2026, 12, 13, 15, tzinfo=UTC))
    b = Consulta("https://x/b", datetime(2026, 12, 13, 14, tzinfo=UTC), desatualizado=True)
    p = Procedencia.de([a, b], "https://x")
    assert p.url_fonte == "https://x"
    assert p.coletado_em == b.coletado_em
    assert p.desatualizado is True
    assert p.consultas == (a, b)


def test_constantes_do_contrato():
    assert FONTE == "Portal da Transparência do Governo Federal (CGU)"
    assert URL_DOCUMENTACAO == "https://api.portaldatransparencia.gov.br/swagger-ui/index.html"
    assert LICENCA == "Decreto nº 8.777/2016 (Política de Dados Abertos do Poder Executivo federal)"
