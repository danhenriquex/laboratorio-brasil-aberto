from datetime import date
from decimal import Decimal

from pecas.copiar_base import comparar, conexao_pg


def test_linhas_iguais_nao_tem_diferenca():
    a = {("9512", 2024): {"receita_liquida": Decimal("10.50"), "roe": 0.1, "data_entrega": date(2025, 3, 1)}}
    assert comparar(a, dict(a)) == []


def test_decimal_com_escala_diferente_e_igual():
    a = {("1", 2024): {"x": Decimal("10.5")}}
    b = {("1", 2024): {"x": Decimal("10.50")}}
    assert comparar(a, b) == []


def test_aponta_valor_diferente_e_vazio_de_um_lado():
    a = {("1", 2024): {"x": Decimal("1.00"), "y": None}}
    b = {("1", 2024): {"x": Decimal("1.01"), "y": 2.0}}
    diferencas = comparar(a, b)
    assert {d["coluna"] for d in diferencas} == {"x", "y"}


def test_aponta_linha_ausente():
    assert comparar({("1", 2024): {"x": 1}}, {})[0]["coluna"] == "(linha ausente)"


def test_conexao_monta_o_texto_libpq_local():
    texto = conexao_pg("s3gredo")
    assert "s3gredo" in texto and texto.startswith("host=127.0.0.1")
