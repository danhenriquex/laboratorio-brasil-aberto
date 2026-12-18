from decimal import Decimal

from pecas.series import anuais, ler_sgs


def sgs(pares):
    return [{"data": d, "valor": v} for d, v in pares]


def test_le_o_formato_do_sgs():
    assert ler_sgs(sgs([("01/03/2024", "0.83")])) == {"2024-03-01": Decimal("0.83")}


def test_selic_do_ano_compoe_os_12_meses_e_ipca_e_dezembro():
    selic = ler_sgs(sgs([(f"01/{m:02d}/2024", "1") for m in range(1, 13)]))
    ipca = ler_sgs(sgs([("01/11/2024", "4.87"), ("01/12/2024", "4.83")]))
    linha = anuais(selic, ipca, 2024, 2024)[2024]
    assert linha["selic_ano"].quantize(Decimal("0.0001")) == Decimal("12.6825")  # 1,01^12 − 1
    assert linha["ipca_ano"] == Decimal("4.83")


def test_ano_incompleto_fica_vazio():
    selic = ler_sgs(sgs([(f"01/{m:02d}/2025", "1") for m in range(1, 12)]))  # sem dezembro
    linha = anuais(selic, {}, 2025, 2025)[2025]
    assert linha == {"selic_ano": None, "ipca_ano": None}
