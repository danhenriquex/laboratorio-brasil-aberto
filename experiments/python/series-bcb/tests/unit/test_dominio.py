from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from series_bcb.dominio import (
    Consulta,
    Procedencia,
    ler_data_sgs,
    ler_valor_sgs,
    validar_codigo,
    validar_periodo,
)
from series_bcb.erros import EntradaInvalida, RespostaInesperada

HOJE = date(2026, 12, 5)


def test_ler_data_sgs():
    assert ler_data_sgs("05/12/2026") == date(2026, 12, 5)
    assert ler_data_sgs("01/02/2024") == date(2024, 2, 1)  # dia e mês não são trocados


@pytest.mark.parametrize("texto", ["31/02/2026", "2026-12-01", "", "5/12/2026", None, 20261205])
def test_ler_data_sgs_invalida(texto):
    with pytest.raises(RespostaInesperada):
        ler_data_sgs(texto)


@pytest.mark.parametrize("texto,esperado", [("0.82", "0.82"), ("-0.21", "-0.21"), ("15", "15"), ("15.00", "15.00")])
def test_ler_valor_sgs(texto, esperado):
    valor = ler_valor_sgs(texto)
    assert isinstance(valor, Decimal) and valor == Decimal(esperado)


@pytest.mark.parametrize("texto", ["n/d", "1,5", "", None, "1e3", " 1.5", "1.", ".5", "١٢", 1.5])
def test_ler_valor_sgs_invalido(texto):
    with pytest.raises(RespostaInesperada):
        ler_valor_sgs(texto)


def test_validar_periodo_com_datas():
    assert validar_periodo("2024-01-01", "2024-03-31", HOJE, 30) == (date(2024, 1, 1), date(2024, 3, 31))


@pytest.mark.parametrize(
    "inicio,fim",
    [("2024-02-31", None), (None, "2024-13-01"), ("2024-1-1", None), ("ontem", None), ("2024-03-01", "2024-01-01")],
)
def test_validar_periodo_invalido(inicio, fim):
    with pytest.raises(EntradaInvalida):
        validar_periodo(inicio, fim, HOJE, 30)


def test_validar_periodo_acima_do_limite():
    with pytest.raises(EntradaInvalida) as erro:
        validar_periodo("1990-01-01", "2024-12-31", HOJE, 30)
    assert "30 anos" in erro.value.detalhe


def test_validar_periodo_exatamente_no_limite():
    assert validar_periodo("1994-12-31", "2024-12-31", HOJE, 30) == (date(1994, 12, 31), date(2024, 12, 31))
    with pytest.raises(EntradaInvalida):
        validar_periodo("1994-12-30", "2024-12-31", HOJE, 30)


def test_periodo_padrao():
    assert validar_periodo(None, None, HOJE, 30) == (date(2025, 12, 1), HOJE)
    assert validar_periodo("", "", HOJE, 30) == (date(2025, 12, 1), HOJE)


def test_so_inicio_vai_ate_hoje():
    assert validar_periodo("2026-01-15", None, HOJE, 30) == (date(2026, 1, 15), HOJE)


def test_so_fim_comeca_no_dia_1_do_mesmo_mes_do_ano_anterior():
    assert validar_periodo(None, "2026-03-10", HOJE, 30) == (date(2025, 3, 1), date(2026, 3, 10))
    assert validar_periodo(None, "2024-02-29", HOJE, 30) == (date(2023, 2, 1), date(2024, 2, 29))


@pytest.mark.parametrize("codigo", ["432", "13522", "1"])
def test_validar_codigo(codigo):
    assert validar_codigo(codigo) == codigo


@pytest.mark.parametrize("codigo", ["abc", "", "123456", "４３２", "43 2", "-1"])
def test_validar_codigo_invalido(codigo):
    with pytest.raises(EntradaInvalida):
        validar_codigo(codigo)


def test_procedencia_de_varias_consultas():
    antiga = datetime(2026, 12, 5, 10, tzinfo=UTC)
    nova = datetime(2026, 12, 5, 12, tzinfo=UTC)
    consultas = [Consulta("https://x/a", nova, False), Consulta("https://x/b", antiga, True)]
    p = Procedencia.de(consultas, url_base="https://x")
    assert (p.url_fonte, p.coletado_em, p.desatualizado) == ("https://x", antiga, True)
    assert p.consultas == tuple(consultas)


def test_procedencia_de_uma_consulta_usa_a_url_dela():
    c = Consulta("https://x/a", datetime(2026, 12, 5, tzinfo=UTC), False)
    p = Procedencia.de([c], url_base="https://x")
    assert (p.url_fonte, p.desatualizado) == ("https://x/a", False)
