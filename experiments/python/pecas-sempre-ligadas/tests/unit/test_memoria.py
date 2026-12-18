import pytest

from pecas.memoria import Amostrador, uso_mb

STAT = """anon 400000000
file 120000000
kernel 9000000
active_file 20000000
inactive_file 100000000
"""


def test_uso_desconta_o_cache_de_arquivos_inativos():
    # 600 MB no cgroup, 100 MB de arquivos inativos: 500 MB usados (critério do docker stats)
    assert uso_mb(600 * 1024 * 1024, STAT) == pytest.approx((600 * 1024 * 1024 - 100_000_000) / 1024 / 1024)


def test_sem_inactive_file_usa_o_total():
    assert uso_mb(1024 * 1024, "anon 10\n") == 1.0


def test_inactive_file_maior_que_o_total_nao_fica_negativo():
    assert uso_mb(10, "inactive_file 50\n") == 0.0


def test_amostrador_guarda_o_maximo_e_as_amostras():
    leituras = iter([100.0, 300.0, 200.0])
    amostrador = Amostrador(ler=lambda: next(leituras))
    for _ in range(3):
        amostrador.amostrar()
    assert amostrador.maximo == 300.0
    assert amostrador.amostras == [100.0, 300.0, 200.0]


def test_amostrador_sem_amostra_nao_tem_maximo():
    assert Amostrador(ler=lambda: 1.0).maximo is None
