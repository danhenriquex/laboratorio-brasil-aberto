import pytest

from proposicoes_camara.paginas import paginacao, paginas_da_fonte, recortar


@pytest.mark.parametrize(
    "pagina,itens,esperado",
    [((1), 100, [1]), (2, 30, [1]), (4, 30, [1, 2]), (1, 1, [1]), (100, 100, [100]), (3, 100, [3]), (7, 30, [2, 3])],
)
def test_paginas_da_fonte(pagina, itens, esperado):
    assert paginas_da_fonte(pagina, itens) == esperado


def test_nunca_mais_de_duas_paginas():
    for itens in range(1, 101):
        for pagina in range(1, 60):
            assert 1 <= len(paginas_da_fonte(pagina, itens)) <= 2


def _fonte(total):
    """Páginas de 100 de uma fonte com `total` itens (ids 1..total)."""
    ids = list(range(1, total + 1))
    return {n: ids[(n - 1) * 100 : n * 100] for n in range(1, total // 100 + 2)}


def test_recortar_devolve_exatamente_as_posicoes():
    fonte = _fonte(200)
    paginas = paginas_da_fonte(4, 30)
    assert recortar([fonte[n] for n in paginas], paginas[0], 4, 30) == list(range(91, 121))


def test_percorrer_todas_as_paginas_sem_repeticao_nem_falta():
    fonte = _fonte(200)
    vistos = []
    for pagina in range(1, 8):
        numeros = paginas_da_fonte(pagina, 30)
        vistos += recortar([fonte.get(n, []) for n in numeros], numeros[0], pagina, 30)
    assert vistos == list(range(1, 201))


def test_paginacao():
    assert paginacao(1, 100, 4757) == {"pagina": 1, "itens": 100, "total": 4757, "paginas": 48}
    assert paginacao(2, 30, 60) == {"pagina": 2, "itens": 30, "total": 60, "paginas": 2}
    assert paginacao(1, 30, 0) == {"pagina": 1, "itens": 30, "total": 0, "paginas": 0}
