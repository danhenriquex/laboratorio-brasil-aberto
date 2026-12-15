"""Entradas do consumidor, validadas antes de tocar na base (data-model.md, "Entradas do consumidor"; FR-025)."""

import pytest

from indicadores_cvm import entradas
from indicadores_cvm.erros import EntradaInvalida

ANO = 2026  # o relógio falso está em 2026-12-15


def recusa(funcao, *args, campo: str, **kwargs) -> EntradaInvalida:
    with pytest.raises(EntradaInvalida) as erro:
        funcao(*args, **kwargs)
    assert erro.value.status == 400
    assert erro.value.erros, "toda recusa traz a lista de erros"
    assert [e["campo"] for e in erro.value.erros] == [campo]
    assert all(e["mensagem"] for e in erro.value.erros)
    return erro.value


# codigo_cvm: "1 a 6 dígitos; normalizado com zeros à esquerda para 6 (`9512` → `009512`)"
@pytest.mark.parametrize(("valor", "esperado"), [("9512", "009512"), ("009512", "009512"), ("1", "000001")])
def test_codigo_cvm_normalizado(valor, esperado):
    assert entradas.codigo_cvm(valor) == esperado


@pytest.mark.parametrize("valor", ["abc", "1234567", "-1", "", " 9512", "95.12"])
def test_codigo_cvm_recusado(valor):
    recusa(entradas.codigo_cvm, valor, campo="codigo_cvm")


# inicio, fim: "inteiros de 2010 até o ano corrente; `inicio ≤ fim`; `fim − inicio + 1 ≤ INDICADORES_INTERVALO_MAX_ANOS`
# (20). Sem `inicio`: `fim − 4`. Sem `fim`: o último ano carregado"
def intervalo(inicio=None, fim=None, ultimo=2024, maximo=20):
    return entradas.intervalo(inicio, fim, ano_corrente=ANO, ultimo_carregado=ultimo, maximo=maximo)


def test_intervalo_explicito():
    assert intervalo("2020", "2024") == (2020, 2024)
    assert intervalo("2024", "2024") == (2024, 2024)


def test_sem_inicio_usa_fim_menos_4():
    assert intervalo(fim="2024") == (2020, 2024)


def test_sem_inicio_nao_passa_de_2010():
    assert intervalo(fim="2012") == (2010, 2012)


def test_sem_fim_usa_o_ultimo_ano_carregado():
    assert intervalo() == (2020, 2024)
    assert intervalo(inicio="2023") == (2023, 2024)


def test_sem_fim_e_base_vazia_usa_o_ano_corrente():
    assert intervalo(ultimo=None) == (2022, 2026)


@pytest.mark.parametrize(("inicio", "fim", "campo"), [
    (None, "2027", "fim"),
    ("2009", "2024", "inicio"),
    ("abc", "2024", "inicio"),
    ("2020", "1.5", "fim"),
    ("2024", "2020", "inicio"),
])
def test_intervalo_recusado(inicio, fim, campo):
    recusa(entradas.intervalo, inicio, fim, ano_corrente=ANO, ultimo_carregado=2024, maximo=20, campo=campo)


def test_intervalo_longo_demais_cita_o_limite():
    erro = recusa(
        entradas.intervalo, "2005", "2024", ano_corrente=ANO, ultimo_carregado=2024, maximo=20, campo="inicio"
    )
    assert "2010" in erro.detalhe
    erro = recusa(
        entradas.intervalo, "2010", "2030", ano_corrente=2030, ultimo_carregado=2030, maximo=20, campo="inicio"
    )
    assert "20 anos" in erro.detalhe


@pytest.mark.parametrize(("valor", "esperado"), [(None, False), ("true", True), ("false", False)])
def test_comparar(valor, esperado):
    assert entradas.comparar(valor) is esperado


@pytest.mark.parametrize("valor", ["sim", "1", ""])
def test_comparar_recusado(valor):
    recusa(entradas.comparar, valor, campo="comparar")


# busca: "2 a 100 caracteres; comparado sem maiúsculas nem acentos"; cnpj: "14 dígitos, com ou sem `.`, `/` e `-`"
def test_busca_normalizada_sem_acentos_nem_maiusculas():
    b = entradas.busca_empresas(busca="  Petróleo  ", cnpj=None, pagina=None, itens=None)
    assert (b.busca, b.cnpj, b.pagina, b.itens) == ("petroleo", None, 1, 20)


def test_cnpj_com_pontuacao():
    b = entradas.busca_empresas(busca=None, cnpj="47.960.950/0001-21", pagina="2", itens="100")
    assert (b.busca, b.cnpj, b.pagina, b.itens) == (None, "47960950000121", 2, 100)


@pytest.mark.parametrize("valor", ["a", "x" * 101, "   "])
def test_busca_recusada(valor):
    recusa(entradas.busca_empresas, busca=valor, cnpj=None, pagina=None, itens=None, campo="busca")


@pytest.mark.parametrize("valor", ["4796095000012", "479609500001210", "47.960.950/0001-2A"])
def test_cnpj_recusado(valor):
    recusa(entradas.busca_empresas, busca=None, cnpj=valor, pagina=None, itens=None, campo="cnpj")


@pytest.mark.parametrize(("busca", "cnpj"), [("weg", "84429695000111"), (None, None)])
def test_busca_e_cnpj_juntos_ou_nenhum_recusados(busca, cnpj):
    recusa(entradas.busca_empresas, busca=busca, cnpj=cnpj, pagina=None, itens=None, campo="busca")


# pagina, itens: "`pagina ≥ 1`; `itens` de 1 a 100, padrão 20"
@pytest.mark.parametrize("valor", ["0", "-1", "abc", "1.5"])
def test_pagina_recusada(valor):
    recusa(entradas.busca_empresas, busca="weg", cnpj=None, pagina=valor, itens=None, campo="pagina")


@pytest.mark.parametrize("valor", ["0", "101", "abc"])
def test_itens_recusado(valor):
    recusa(entradas.busca_empresas, busca="weg", cnpj=None, pagina=None, itens=valor, campo="itens")


# anos (carga): "lista de 1 a 20 anos distintos, de 2010 até o ano corrente"
def test_anos_da_carga_ordenados():
    assert entradas.anos_da_carga([2024, 2023], ano_corrente=ANO) == [2023, 2024]


@pytest.mark.parametrize("anos", [
    [],
    list(range(2005, 2026)),
    [2024, 2024],
    [2009],
    [2027],
    ["2024"],
    [True],
    [2024.0],
    "2024",
])
def test_anos_da_carga_recusados(anos):
    recusa(entradas.anos_da_carga, anos, ano_corrente=ANO, campo="anos")
