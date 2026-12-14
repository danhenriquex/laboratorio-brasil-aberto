"""Novas tentativas com backoff exponencial, variação total e `Retry-After` (research.md, R8; FR-015 a FR-017)."""

import asyncio

import pytest

from portal_transparencia.backoff import com_novas_tentativas
from portal_transparencia.erros import (
    CredenciaisRecusadas,
    FonteIndisponivel,
    FonteLenta,
    RespostaInesperada,
    ServicoNaoConfigurado,
)


class Chamada:
    def __init__(self, relogio, erros, valor="ok"):
        self.relogio = relogio
        self.erros = list(erros)
        self.valor = valor
        self.instantes = []

    async def __call__(self):
        self.instantes.append(self.relogio.monotonic())
        if self.erros:
            raise self.erros.pop(0)
        return self.valor


class LimitadorFalso:
    def __init__(self):
        self.pedidos = []

    async def aguardar(self, classe, limite):
        self.pedidos.append((classe, limite))


class Observador:
    def __init__(self):
        self.motivos = []

    def nova_tentativa(self, motivo):
        self.motivos.append(motivo)


def rodar(coro):
    return asyncio.run(coro)


def tentar(relogio, chamada, *, tentativas=4, limite=None, aleatorio=lambda: 1.0, limitador=None, observador=None, classe="tarefa"):
    return rodar(
        com_novas_tentativas(
            chamada,
            tentativas=tentativas,
            limite=limite,
            relogio=relogio,
            aleatorio=aleatorio,
            limitador=limitador,
            classe=classe,
            observador=observador,
        )
    )


@pytest.mark.parametrize(
    "erro",
    [
        FonteIndisponivel("x", motivo="limite"),
        FonteIndisponivel("x", motivo="5xx"),
        FonteIndisponivel("x", motivo="conexao"),
        FonteLenta("x", motivo="tempo"),
    ],
)
def test_tenta_de_novo_nas_falhas_passageiras(relogio, erro):
    chamada = Chamada(relogio, [erro])
    assert tentar(relogio, chamada) == "ok"
    assert len(chamada.instantes) == 2


@pytest.mark.parametrize(
    "erro", [RespostaInesperada("x"), CredenciaisRecusadas("x"), ServicoNaoConfigurado("x")]
)
def test_nao_tenta_de_novo(relogio, erro):
    chamada = Chamada(relogio, [erro])
    with pytest.raises(type(erro)):
        tentar(relogio, chamada)
    assert len(chamada.instantes) == 1


def test_intervalo_exponencial_com_variacao(relogio):
    falhas = [FonteIndisponivel("x", motivo="5xx") for _ in range(4)]
    chamada = Chamada(relogio, falhas)
    tentar(relogio, chamada, aleatorio=lambda: 0.5)
    intervalos = [b - a for a, b in zip(chamada.instantes, chamada.instantes[1:])]
    assert intervalos == [0.5, 1.0, 2.0, 4.0]


def test_intervalo_limitado_a_30(relogio):
    falhas = [FonteIndisponivel("x", motivo="5xx") for _ in range(7)]
    chamada = Chamada(relogio, falhas)
    tentar(relogio, chamada, tentativas=7, aleatorio=lambda: 1.0)
    intervalos = [b - a for a, b in zip(chamada.instantes, chamada.instantes[1:])]
    assert intervalos == [1, 2, 4, 8, 16, 30, 30]


def test_retry_after_e_o_minimo(relogio):
    chamada = Chamada(relogio, [FonteIndisponivel("x", motivo="limite", retry_after=7)])
    tentar(relogio, chamada, aleatorio=lambda: 0.1)
    assert chamada.instantes[1] - chamada.instantes[0] == 7


def test_maximo_de_tentativas(relogio):
    falhas = [FonteIndisponivel(f"falha {i}", motivo="5xx") for i in range(5)]
    chamada = Chamada(relogio, falhas)
    with pytest.raises(FonteIndisponivel, match="falha 2"):
        tentar(relogio, chamada, tentativas=2)
    assert len(chamada.instantes) == 3


def test_zero_tentativas(relogio):
    chamada = Chamada(relogio, [FonteIndisponivel("x", motivo="5xx")])
    with pytest.raises(FonteIndisponivel):
        tentar(relogio, chamada, tentativas=0)
    assert len(chamada.instantes) == 1


def test_desiste_ja_se_a_espera_passa_do_prazo(relogio):
    chamada = Chamada(relogio, [FonteIndisponivel("x", motivo="limite", retry_after=20)])
    with pytest.raises(FonteIndisponivel):
        tentar(relogio, chamada, limite=relogio.monotonic() + 10)
    assert len(chamada.instantes) == 1
    assert relogio.monotonic() == 1000.0  # não dormiu à toa


def test_toda_tentativa_passa_pelo_limitador(relogio):
    limitador = LimitadorFalso()
    chamada = Chamada(relogio, [FonteIndisponivel("x", motivo="5xx"), FonteIndisponivel("x", motivo="5xx")])
    tentar(relogio, chamada, limitador=limitador, classe="interativa", limite=2000.0)
    assert limitador.pedidos == [("interativa", 2000.0)] * 3


def test_observador_recebe_o_motivo(relogio):
    observador = Observador()
    chamada = Chamada(relogio, [FonteIndisponivel("x", motivo="limite"), FonteLenta("x", motivo="tempo")])
    tentar(relogio, chamada, observador=observador)
    assert observador.motivos == ["limite", "tempo"]
