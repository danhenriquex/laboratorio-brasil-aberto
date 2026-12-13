from datetime import date
from decimal import Decimal

import pytest

from series_bcb.blocos import Bloco, blocos, juntar, recortar
from series_bcb.dominio import Observacao
from series_bcb.erros import RespostaInesperada

HOJE = date(2026, 12, 5)


def _obs(*datas: date) -> list[Observacao]:
    return [Observacao(d, Decimal("1")) for d in datas]


def test_25_anos_usam_tres_decadas():
    resultado = blocos(date(2000, 1, 1), date(2024, 12, 31), HOJE)
    assert [b.ano_inicial for b in resultado] == [2000, 2010, 2020]
    assert resultado[0] == Bloco(2000, date(2000, 1, 1), date(2009, 12, 31))
    assert resultado[1] == Bloco(2010, date(2010, 1, 1), date(2019, 12, 31))
    assert resultado[2] == Bloco(2020, date(2020, 1, 1), HOJE)  # cortado no dia de hoje


def test_periodo_inteiro_no_futuro_nao_usa_bloco():
    assert blocos(date(2030, 1, 1), date(2030, 12, 31), HOJE) == []
    assert blocos(date(2026, 12, 6), date(2026, 12, 31), HOJE) == []


def test_periodo_dentro_de_um_bloco():
    assert [b.ano_inicial for b in blocos(date(2024, 1, 1), date(2024, 3, 31), HOJE)] == [2020]
    assert [b.ano_inicial for b in blocos(date(2011, 5, 1), date(2019, 12, 31), HOJE)] == [2010]


def test_fim_depois_de_hoje_termina_no_bloco_de_hoje():
    resultado = blocos(date(2015, 1, 1), date(2040, 1, 1), HOJE)
    assert [b.ano_inicial for b in resultado] == [2010, 2020]
    assert resultado[-1].fim == HOJE


def test_nenhum_bloco_passa_de_10_anos():
    for bloco in blocos(date(1999, 3, 5), date(2026, 12, 5), HOJE):
        assert bloco.fim.replace(year=bloco.fim.year - 10) < bloco.inicio
        assert bloco.ano_inicial % 10 == 0
        assert bloco.chave("432") == f"sgs:432:{bloco.ano_inicial}"


def test_recortar_mantem_os_extremos():
    observacoes = _obs(date(2024, 1, 1), date(2024, 2, 1), date(2024, 3, 1), date(2024, 4, 1))
    assert [o.data for o in recortar(observacoes, date(2024, 2, 1), date(2024, 3, 1))] == [
        date(2024, 2, 1),
        date(2024, 3, 1),
    ]


def test_juntar_blocos_adjacentes():
    a = _obs(date(2009, 12, 30), date(2009, 12, 31))
    b = _obs(date(2010, 1, 1), date(2010, 1, 2))
    assert [o.data for o in juntar([a, b])] == [date(2009, 12, 30), date(2009, 12, 31), date(2010, 1, 1), date(2010, 1, 2)]
    assert juntar([[], b]) == b


def test_juntar_recusa_data_repetida():
    with pytest.raises(RespostaInesperada):
        juntar([_obs(date(2010, 1, 1)), _obs(date(2010, 1, 1))])
