"""Limitador de janela deslizante com duas classes (research.md, R7; FR-013, FR-009d, SC-003)."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from portal_transparencia.config import Configuracao
from portal_transparencia.erros import ServicoNoLimite
from portal_transparencia.limitador import Limitador
from tests.conftest import RelogioFalso


def rodar(coro):
    return asyncio.run(coro)


def maximo_em_janela(instantes, janela=60.0):
    """O maior número de instantes em qualquer janela semiaberta (t - 60, t]."""
    return max((sum(1 for x in instantes if t - janela < x <= t) for t in instantes), default=0)


class Observador:
    def __init__(self):
        self.esperas = []

    def espera(self, classe, segundos):
        self.esperas.append((classe, segundos))


async def liberar(limitador, relogio, classe, registro, limite=None, nome=None):
    await limitador.aguardar(classe, limite)
    registro.append((relogio.monotonic(), classe, nome))


def test_janela_deslizante(relogio):
    limitador = Limitador(Configuracao(limite_por_minuto=10), relogio)
    registro = []

    async def cenario():
        await asyncio.gather(*(liberar(limitador, relogio, "interativa", registro) for _ in range(25)))

    rodar(cenario())
    instantes = [t for t, _, _ in registro]
    assert len(instantes) == 25
    assert maximo_em_janela(instantes) == 10
    assert sorted(instantes) == [1000.0] * 10 + [1060.0] * 10 + [1120.0] * 5


def test_tarefas_limitadas_a_fracao(relogio):
    limitador = Limitador(Configuracao(limite_por_minuto=8, fracao_tarefas=0.75), relogio)
    registro = []

    async def cenario():
        await asyncio.gather(*(liberar(limitador, relogio, "tarefa", registro) for _ in range(10)))

    rodar(cenario())
    instantes = sorted(t for t, _, _ in registro)
    assert instantes == [1000.0] * 6 + [1060.0] * 4


def test_interativa_usa_a_janela_inteira(relogio):
    limitador = Limitador(Configuracao(limite_por_minuto=8, fracao_tarefas=0.75), relogio)
    registro = []

    async def cenario():
        await asyncio.gather(*(liberar(limitador, relogio, "interativa", registro) for _ in range(8)))

    rodar(cenario())
    assert [t for t, _, _ in registro] == [1000.0] * 8


def test_interativa_passa_na_frente(relogio):
    limitador = Limitador(Configuracao(limite_por_minuto=4, fracao_tarefas=0.5), relogio)
    registro = []

    async def cenario():
        await asyncio.gather(*(liberar(limitador, relogio, "interativa", []) for _ in range(4)))
        tarefas = [asyncio.ensure_future(liberar(limitador, relogio, "tarefa", registro, nome=f"t{i}")) for i in range(3)]
        await asyncio.sleep(0)
        interativas = [asyncio.ensure_future(liberar(limitador, relogio, "interativa", registro, nome=f"i{i}")) for i in range(3)]
        await asyncio.gather(*tarefas, *interativas)

    rodar(cenario())
    em_1060 = [nome for t, _, nome in registro if t == 1060.0]
    assert em_1060[:3] == ["i0", "i1", "i2"]
    assert em_1060[3:] == ["t0"]
    assert maximo_em_janela([t for t, _, _ in registro]) <= 4


def test_prazo_esgotado_na_fila(relogio):
    limitador = Limitador(Configuracao(limite_por_minuto=2), relogio)

    async def cenario():
        await limitador.aguardar("interativa", None)
        relogio.avancar(10)
        await limitador.aguardar("interativa", None)
        with pytest.raises(ServicoNoLimite) as erro:
            await limitador.aguardar("interativa", relogio.monotonic() + 10)
        return erro.value, limitador.consultas_ultimo_minuto()

    erro, consultas = rodar(cenario())
    assert erro.retry_after == 50
    assert consultas == 2


def test_cancelado_sai_da_fila_sem_gastar_vaga(relogio):
    limitador = Limitador(Configuracao(limite_por_minuto=1), relogio)
    registro = []

    async def cenario():
        await limitador.aguardar("interativa", None)
        esperando = asyncio.ensure_future(limitador.aguardar("interativa", None))
        for _ in range(5):
            await asyncio.sleep(0)
        esperando.cancel()
        await asyncio.gather(esperando, return_exceptions=True)
        await liberar(limitador, relogio, "interativa", registro)

    rodar(cenario())
    assert [t for t, _, _ in registro] == [1060.0]


def _relogio_em_sp(hora, minuto, segundo):
    """São Paulo é UTC-3, sem horário de verão: 23h em SP do dia 14 são 2h UTC do dia 15."""
    utc = datetime(2026, 12, 14, hora, minuto, segundo, tzinfo=UTC) + timedelta(hours=3)
    return RelogioFalso(utc)


def test_virada_para_a_madrugada():
    relogio = _relogio_em_sp(23, 59, 30)
    limitador = Limitador(Configuracao(limite_por_minuto=10, limite_madrugada_por_minuto=20), relogio)
    registro = []

    async def cenario():
        await asyncio.gather(*(liberar(limitador, relogio, "interativa", registro) for _ in range(40)))

    rodar(cenario())
    instantes = sorted(t for t, _, _ in registro)
    antes_da_meia_noite = [t for t in instantes if t < 1030.0]
    assert len(antes_da_meia_noite) == 10
    assert instantes.count(1030.0) == 10  # 0h: o limite passa a 20
    assert maximo_em_janela(instantes) == 20


def test_virada_para_o_dia():
    relogio = _relogio_em_sp(5, 59, 30)
    limitador = Limitador(Configuracao(limite_por_minuto=10, limite_madrugada_por_minuto=20), relogio)
    registro = []

    async def cenario():
        await asyncio.gather(*(liberar(limitador, relogio, "interativa", registro) for _ in range(30)))

    rodar(cenario())
    instantes = sorted(t for t, _, _ in registro)
    assert instantes[:20] == [1000.0] * 20
    depois = instantes[20:]
    assert depois[0] >= 1060.0  # às 6h a janela ainda tem 20: nada sai até ela cair abaixo de 10
    for t in depois:
        assert sum(1 for x in instantes if t - 60 < x < t) < 10


def test_observador_recebe_as_esperas(relogio):
    observador = Observador()
    limitador = Limitador(Configuracao(limite_por_minuto=1), relogio, observador=observador)

    async def cenario():
        await limitador.aguardar("interativa", None)
        await limitador.aguardar("tarefa", None)

    rodar(cenario())
    assert observador.esperas == [("interativa", 0.0), ("tarefa", 60.0)]
    assert limitador.consultas_ultimo_minuto() == 1
