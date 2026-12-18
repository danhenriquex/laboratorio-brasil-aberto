import pytest

from pecas.estatistica import mediana, percentil


def test_um_item_e_o_proprio_valor():
    assert percentil([7.0], 95) == 7.0
    assert mediana([7.0]) == 7.0


def test_valores_repetidos():
    assert percentil([3.0, 3.0, 3.0], 99) == 3.0


def test_percentis_de_1_a_100_por_interpolacao_linear():
    valores = [float(v) for v in range(1, 101)]
    # método linear (numpy padrão): posição (n - 1) * p / 100
    assert percentil(valores, 50) == pytest.approx(50.5)
    assert percentil(valores, 95) == pytest.approx(95.05)
    assert percentil(valores, 99) == pytest.approx(99.01)
    assert percentil(valores, 100) == 100.0
    assert percentil(valores, 0) == 1.0


def test_ordem_da_entrada_nao_importa():
    assert mediana([3.0, 1.0, 2.0]) == 2.0
    assert mediana([4.0, 1.0, 3.0, 2.0]) == 2.5


def test_lista_vazia_e_erro():
    with pytest.raises(ValueError):
        percentil([], 50)


def test_percentil_fora_de_0_a_100_e_erro():
    with pytest.raises(ValueError):
        percentil([1.0], 101)
