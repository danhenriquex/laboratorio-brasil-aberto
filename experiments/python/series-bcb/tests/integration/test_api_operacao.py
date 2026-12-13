import json
import logging

import httpx
import pytest

from series_bcb.registro import LOGGER, FormatoJSON
from tests.conftest import EXPECTATIVAS, SGS
from tests.integration.conftest import fixture_resp

URL_432 = f"{SGS}/bcdata.sgs.432/dados/ultimos/1?formato=json"
URL_13522 = f"{SGS}/bcdata.sgs.13522/dados/ultimos/1?formato=json"


@pytest.fixture
def linhas(caplog):
    caplog.set_level(logging.INFO, logger=LOGGER.name)
    LOGGER.addHandler(caplog.handler)
    yield lambda: [json.loads(FormatoJSON().format(r)) for r in caplog.records if r.name == LOGGER.name]
    LOGGER.removeHandler(caplog.handler)


def _mock_indicadores(mock_fontes):
    return (
        mock_fontes.get(URL_432).mock(return_value=fixture_resp("sgs-432-ultimo.json")),
        mock_fontes.get(URL_13522).mock(return_value=fixture_resp("sgs-13522-ultimo.json")),
    )


def test_metricas(pedir, mock_fontes):
    _mock_indicadores(mock_fontes)
    mock_fontes.get(f"{EXPECTATIVAS}/ExpectativasMercadoAnuais").mock(side_effect=httpx.ConnectError("fora"))
    pedir("/v1/indicadores/atuais")  # falta
    pedir("/v1/indicadores/atuais")  # acerto
    pedir("/v1/expectativas")  # fonte-indisponivel
    pedir("/v1/series/abc/observacoes", "/v1/series/{codigo}/observacoes")  # entrada-invalida

    r = pedir("/metrics")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    texto = r.text
    for esperado in (
        'series_bcb_pedidos_total{rota="/v1/indicadores/atuais",status="200"} 2.0',
        'series_bcb_pedidos_total{rota="/v1/expectativas",status="502"} 1.0',
        'series_bcb_pedidos_total{rota="/v1/series/{codigo}/observacoes",status="400"} 1.0',
        'series_bcb_cache_total{fonte="sgs",resultado="falta"} 2.0',
        'series_bcb_cache_total{fonte="sgs",resultado="acerto"} 2.0',
        'series_bcb_erros_total{tipo="fonte-indisponivel"} 1.0',
        'series_bcb_erros_total{tipo="entrada-invalida"} 1.0',
        'series_bcb_fonte_duracao_segundos_count{fonte="sgs"} 2.0',
        'series_bcb_fonte_duracao_segundos_count{fonte="expectativas"} 1.0',
    ):
        assert esperado in texto, esperado
    assert "/v1/series/abc" not in texto


def test_cache_desatualizado_conta_por_fonte(pedir, mock_fontes, relogio):
    _mock_indicadores(mock_fontes)
    pedir("/v1/indicadores/atuais")
    relogio.avancar(3601)
    for rota in mock_fontes.routes:
        rota.mock(side_effect=httpx.ConnectError("fora"))
    pedir("/v1/indicadores/atuais")
    assert 'series_bcb_cache_total{fonte="sgs",resultado="desatualizado"} 2.0' in pedir("/metrics").text


def test_rota_inexistente_nao_multiplica_series(cliente, pedir):
    for i in range(3):
        cliente.get(f"/nada/{i}")
    texto = pedir("/metrics").text
    assert 'series_bcb_pedidos_total{rota="nao-encontrado",status="404"} 3.0' in texto
    assert "/nada/" not in texto


def test_registro_json_por_pedido(cliente, mock_fontes, linhas):
    _mock_indicadores(mock_fontes)
    cliente.get("/v1/indicadores/atuais", headers={"X-Correlation-Id": "pedido-1"})
    cliente.get("/v1/indicadores/atuais", headers={"X-Correlation-Id": "pedido-2"})
    registros = {r["correlacao_id"]: r for r in linhas() if r.get("evento") is None}
    primeiro, segundo = registros["pedido-1"], registros["pedido-2"]
    assert {"correlacao_id", "metodo", "rota", "status", "duracao_ms", "cache"} <= set(primeiro)
    assert (primeiro["metodo"], primeiro["rota"], primeiro["status"]) == ("GET", "/v1/indicadores/atuais", 200)
    assert (primeiro["cache"], segundo["cache"]) == ("falta", "acerto")
    assert primeiro["momento"].endswith("Z")
    texto = json.dumps(list(registros.values()))
    assert "127.0.0.1" not in texto and "testclient" not in texto


def test_406_do_sgs_gera_evento(cliente, mock_fontes, linhas):
    mock_fontes.get(URL_432).mock(return_value=fixture_resp("sgs-432-mais-de-10-anos-406.json", 406))
    mock_fontes.get(URL_13522).mock(return_value=fixture_resp("sgs-13522-ultimo.json"))
    cliente.get("/v1/indicadores/atuais", headers={"X-Correlation-Id": "pedido-406"})
    eventos = [r for r in linhas() if r.get("evento")]
    assert len(eventos) == 1
    assert eventos[0]["correlacao_id"] == "pedido-406"
    assert eventos[0]["status"] == 406 and eventos[0]["fonte"] == "sgs"
    pedidos = [r for r in linhas() if r.get("evento") is None]
    assert len(pedidos) == 1 and pedidos[0]["status"] == 502
