import pytest

from pecas.custo import Item, Opcao, degrau, meses_cobertos

HORAS_MES = 730


def test_degrau_arredonda_para_o_proximo_tamanho_com_folga():
    # 600 MB medidos com 30% de folga = 780 MB → próximo degrau de 1.024
    assert degrau(600, folga=0.30, degraus=[512, 1024, 2048]) == 1024
    assert degrau(300, folga=0.30, degraus=[512, 1024, 2048]) == 512


def test_degrau_acima_do_maior_e_erro():
    with pytest.raises(ValueError):
        degrau(3000, folga=0.0, degraus=[512, 1024, 2048])


def test_custo_por_segundo_vira_mensal_com_730_horas():
    item = Item("cpu", quantidade=1, preco_unitario=0.0000216, por="segundo")
    assert item.mensal() == pytest.approx(0.0000216 * HORAS_MES * 3600)


def test_custo_por_hora_e_por_mes():
    assert Item("vcpu", 2, 0.06195, "hora").mensal() == pytest.approx(2 * 0.06195 * HORAS_MES)
    assert Item("disco", 10, 0.255, "mes").mensal() == pytest.approx(2.55)


def test_opcao_soma_os_itens_e_desconta_o_gratuito():
    opcao = Opcao("x", [Item("a", 1, 10.0, "mes"), Item("b", 2, 5.0, "mes")], gratuito_mensal=3.0)
    assert opcao.mensal() == pytest.approx(17.0)


def test_gratuito_nao_deixa_negativo():
    assert Opcao("x", [Item("a", 1, 1.0, "mes")], gratuito_mensal=5.0).mensal() == 0.0


def test_meses_cobertos_e_o_menor_entre_valor_e_prazo():
    assert meses_cobertos(300, 90, custo_mensal=50) == pytest.approx(3.0)   # prazo limita: 90 dias
    assert meses_cobertos(300, 90, custo_mensal=200) == pytest.approx(1.5)  # valor limita
    assert meses_cobertos(300, 90, custo_mensal=0) == pytest.approx(3.0)
