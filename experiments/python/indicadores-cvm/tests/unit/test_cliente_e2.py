"""Cliente do serviço de séries do E2: Selic e IPCA do ano, cópia de 24 h e falhas (research.md R10; FR-015, FR-016)."""

import asyncio
from decimal import Decimal

import httpx
import pytest
import respx

from indicadores_cvm.cliente_e2 import ClienteE2
from indicadores_cvm.config import Configuracao
from tests.e2_simulado import resposta_e2, servir_e2, url_observacoes


def rodar(coro):
    return asyncio.run(coro)


@pytest.fixture
def e2():
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as roteador:
        yield roteador


@pytest.fixture
def cliente(relogio):
    return ClienteE2(Configuracao(), relogio)


def test_duas_consultas_com_o_intervalo_e_a_correlacao(e2, cliente):
    rotas = servir_e2(e2, 2020, 2025)
    rodar(cliente.series_do_intervalo(2020, 2025, correlacao_id="c-1"))
    for rota in rotas.values():
        assert rota.call_count == 1
        assert rota.calls.last.request.headers["X-Correlation-Id"] == "c-1"


def test_selic_composta_e_ipca_de_dezembro(e2, cliente):
    servir_e2(e2, 2023, 2024)
    resultado = rodar(cliente.series_do_intervalo(2023, 2024))
    assert resultado.motivo is None
    ano = resultado.anos[2024]
    # ∏(1 + x/100) − 1 sobre as 12 observações de 2024 = 10,888126434...%
    assert ano.selic_ano.quantize(Decimal("0.000001")) == Decimal("10.888126")
    assert ano.ipca_ano == Decimal("4.83")
    assert resultado.anos[2023].ipca_ano == Decimal("4.62")
    assert resultado.meta == {
        "fonte": "Banco Central do Brasil — SGS, pelo serviço de séries do laboratório (E2)",
        "series": ["4390", "13522"],
        "coletado_em": "2026-12-15T09:00:00.000Z",
        "desatualizado": False,
    }


def test_ano_sem_12_meses_de_selic_nao_fechou(e2, cliente):
    servir_e2(e2, 2024, 2024, meses_selic=11)
    resultado = rodar(cliente.series_do_intervalo(2024, 2024))
    assert resultado.anos.get(2024) is None
    assert resultado.motivo_do_ano(2024) == "ano-nao-fechado"


def test_ano_sem_dezembro_do_ipca_nao_fechou(e2, cliente):
    servir_e2(e2, 2024, 2024, sem_dezembro_ipca=True)
    assert rodar(cliente.series_do_intervalo(2024, 2024)).motivo_do_ano(2024) == "ano-nao-fechado"


def test_copia_de_24_horas(e2, cliente, relogio):
    rotas = servir_e2(e2, 2023, 2024)
    rodar(cliente.series_do_intervalo(2023, 2024))
    rodar(cliente.series_do_intervalo(2023, 2024))
    assert [r.call_count for r in rotas.values()] == [1, 1]
    relogio.avancar(86401)
    rodar(cliente.series_do_intervalo(2023, 2024))
    assert [r.call_count for r in rotas.values()] == [2, 2]


def test_duas_chamadas_simultaneas_uma_consulta(e2, cliente):
    rotas = servir_e2(e2, 2023, 2024)

    async def juntas():
        return await asyncio.gather(cliente.series_do_intervalo(2023, 2024), cliente.series_do_intervalo(2023, 2024))

    a, b = rodar(juntas())
    assert a.anos[2024].selic_ano == b.anos[2024].selic_ano
    assert [r.call_count for r in rotas.values()] == [1, 1]


FALHAS = [httpx.Response(502), httpx.ConnectError("recusada"), httpx.ReadTimeout("lento")]


@pytest.mark.parametrize("falha", FALHAS, ids=["502", "conexao", "prazo"])
def test_e2_fora_sem_copia(e2, cliente, falha):
    for codigo in ("4390", "13522"):
        rota = e2.get(url_observacoes(codigo))
        rota.mock(return_value=falha) if isinstance(falha, httpx.Response) else rota.mock(side_effect=falha)
    resultado = rodar(cliente.series_do_intervalo(2023, 2024))
    assert (resultado.motivo, resultado.anos, resultado.meta) == ("e2-indisponivel", {}, None)
    assert resultado.motivo_do_ano(2024) == "e2-indisponivel"


@pytest.mark.parametrize("falha", FALHAS, ids=["502", "conexao", "prazo"])
def test_e2_fora_com_copia_vencida(e2, cliente, relogio, falha):
    servir_e2(e2, 2023, 2024)
    rodar(cliente.series_do_intervalo(2023, 2024))
    relogio.avancar(86401)
    e2.routes.clear()
    for codigo in ("4390", "13522"):
        rota = e2.get(url_observacoes(codigo))
        rota.mock(return_value=falha) if isinstance(falha, httpx.Response) else rota.mock(side_effect=falha)
    resultado = rodar(cliente.series_do_intervalo(2023, 2024))
    assert resultado.motivo is None
    assert resultado.anos[2024].ipca_ano == Decimal("4.83")
    assert resultado.meta["desatualizado"] is True


@pytest.mark.parametrize("corpo", [
    {"dados": {}},
    {"dados": {"observacoes": [{"data": "2024-01-01", "valor": "0.97"}]}, "meta": {"coletado_em": "x"}},
    {"dados": {"observacoes": [{"data": "01/01/2024", "valor": 0.97}]}, "meta": {"coletado_em": "2026-12-15T10:00:00.000Z"}},
    [],
])
def test_resposta_fora_do_contrato_e_indisponivel(e2, cliente, corpo):
    for codigo in ("4390", "13522"):
        e2.get(url_observacoes(codigo)).respond(200, json=corpo)
    resultado = rodar(cliente.series_do_intervalo(2024, 2024))
    assert resultado.motivo == "e2-indisponivel"
    assert resultado.anos == {}


def test_e2_ja_desatualizado_passa_adiante(e2, cliente):
    for codigo in ("4390", "13522"):
        from tests.e2_simulado import observacoes

        e2.get(url_observacoes(codigo)).mock(return_value=resposta_e2(
            codigo, "2024-01-01", "2024-12-31", observacoes(codigo, [2024]), desatualizado=(codigo == "13522")
        ))
    assert rodar(cliente.series_do_intervalo(2024, 2024)).meta["desatualizado"] is True
