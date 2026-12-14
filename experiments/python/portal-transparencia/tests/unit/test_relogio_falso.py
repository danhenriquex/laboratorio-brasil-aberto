"""O relógio falso dos testes: tarefas dormindo ao mesmo tempo não somam os tempos."""

import asyncio

from tests.conftest import RelogioFalso, paginas


def test_dormir_em_paralelo_nao_soma():
    relogio = RelogioFalso()
    inicio = relogio.monotonic()
    acordou = {}

    async def dormir(nome, s):
        await relogio.dormir(s)
        acordou[nome] = relogio.monotonic() - inicio

    async def principal():
        await asyncio.gather(dormir("a", 30), dormir("b", 1), dormir("c", 5))

    asyncio.run(principal())
    assert acordou == {"a": 30, "b": 1, "c": 5}


def test_dormir_zero_nao_avanca():
    relogio = RelogioFalso()
    asyncio.run(relogio.dormir(0))
    assert relogio.monotonic() == 1000.0


def test_paginas_de_15_com_pagina_vazia_final_quando_a_ultima_enche():
    assert [len(p) for p in paginas(list(range(164)))] == [15] * 10 + [14]
    assert [len(p) for p in paginas(list(range(30)))] == [15, 15, 0]
    assert [len(p) for p in paginas([])] == [0]
