import json
import logging
import time
import uuid

import httpx
import pytest

from proposicoes_camara.registro import LOGGER, FormatoJSON
from tests.conftest import CAMARA, fixture_json


@pytest.fixture
def linhas(caplog):
    caplog.set_level(logging.INFO, logger=LOGGER.name)
    LOGGER.addHandler(caplog.handler)
    yield lambda: [json.loads(FormatoJSON().format(r)) for r in caplog.records if r.name == LOGGER.name]
    LOGGER.removeHandler(caplog.handler)


def _servir_votacao(servir):
    servir("/votacoes/2310837-8", "votacao-2310837-8.json")
    servir("/votacoes/2310837-8/votos", "votos-2310837-8.json")
    servir("/votacoes/2310837-8/orientacoes", "orientacoes-2310837-8.json")
    servir("/orgaos/180", "orgao-180.json")


def test_cenario_1_health_imediato_sem_consulta(pedir, mock_fonte):
    inicio = time.monotonic()
    r = pedir("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}
    assert time.monotonic() - inicio < 1 and len(mock_fonte.calls) == 0


def test_cenario_2_metricas(pedir, servir, mock_fonte):
    _servir_votacao(servir)
    mock_fonte.get(f"{CAMARA}/proposicoes/2256735/tramitacoes").mock(return_value=httpx.Response(503))
    pedir("/v1/votacoes/2310837-8", "/v1/votacoes/{id}")  # falta
    pedir("/v1/votacoes/2310837-8", "/v1/votacoes/{id}")  # acerto
    pedir("/v1/proposicoes/2256735/tramitacao", "/v1/proposicoes/{id}/tramitacao")  # fonte-indisponivel
    pedir("/v1/votacoes/abc", "/v1/votacoes/{id}")  # entrada-invalida

    r = pedir("/metrics")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    texto = r.text
    for esperado in (
        'proposicoes_camara_pedidos_total{rota="/v1/votacoes/{id}",status="200"} 2.0',
        'proposicoes_camara_pedidos_total{rota="/v1/votacoes/{id}",status="400"} 1.0',
        'proposicoes_camara_pedidos_total{rota="/v1/proposicoes/{id}/tramitacao",status="502"} 1.0',
        'proposicoes_camara_cache_total{recurso="votos",resultado="falta"} 1.0',
        'proposicoes_camara_cache_total{recurso="votos",resultado="acerto"} 1.0',
        'proposicoes_camara_erros_total{tipo="fonte-indisponivel"} 1.0',
        'proposicoes_camara_erros_total{tipo="entrada-invalida"} 1.0',
        'proposicoes_camara_fonte_duracao_segundos_count{recurso="votos"} 1.0',
        'proposicoes_camara_fonte_duracao_segundos_count{recurso="tramitacao"} 1.0',
    ):
        assert esperado in texto, esperado
    # 4 consultas no primeiro pedido, 0 no segundo, 1 no 502, 0 no 400
    assert "proposicoes_camara_consultas_por_pedido_count 4.0" in texto
    assert "proposicoes_camara_consultas_por_pedido_sum 5.0" in texto
    assert "/v1/votacoes/2310837-8" not in texto and "/v1/votacoes/abc" not in texto


def test_cache_desatualizado_conta_por_recurso(pedir, servir, mock_fonte, relogio):
    servir("/proposicoes/2256735/tramitacoes", "tramitacoes-2256735.json")
    pedir("/v1/proposicoes/2256735/tramitacao", "/v1/proposicoes/{id}/tramitacao")
    relogio.avancar(3601)
    for rota in mock_fonte.routes:
        rota.mock(side_effect=httpx.ConnectError("fora"))
    pedir("/v1/proposicoes/2256735/tramitacao", "/v1/proposicoes/{id}/tramitacao")
    assert 'proposicoes_camara_cache_total{recurso="tramitacao",resultado="desatualizado"} 1.0' in pedir("/metrics").text


def test_rota_inexistente_nao_multiplica_series(cliente, pedir):
    for i in range(3):
        cliente.get(f"/nada/{i}")
    texto = pedir("/metrics").text
    assert 'proposicoes_camara_pedidos_total{rota="nao-encontrado",status="404"} 3.0' in texto
    assert "/nada/" not in texto


def test_cenario_3_correlacao_na_resposta_e_no_registro(cliente, servir, linhas):
    _servir_votacao(servir)
    r = cliente.get("/v1/votacoes/2310837-8", headers={"X-Correlation-Id": "pedido-1"})
    assert r.headers["X-Correlation-Id"] == "pedido-1"
    sem = cliente.get("/v1/votacoes/2310837-8")
    gerado = sem.headers["X-Correlation-Id"]
    assert uuid.UUID(gerado).version == 4
    registros = {l["correlacao_id"]: l for l in linhas() if l.get("evento") is None}
    primeiro, segundo = registros["pedido-1"], registros[gerado]
    assert {"correlacao_id", "metodo", "rota", "status", "duracao_ms", "cache", "consultas"} <= set(primeiro)
    assert (primeiro["metodo"], primeiro["rota"], primeiro["status"]) == ("GET", "/v1/votacoes/{id}", 200)
    assert (primeiro["cache"], segundo["cache"]) == ("falta", "acerto")
    assert (primeiro["consultas"], segundo["consultas"]) == (4, 0)
    assert primeiro["momento"].endswith("Z")
    texto = json.dumps(list(registros.values()))
    assert "127.0.0.1" not in texto and "testclient" not in texto


def test_registro_dos_votos_sem_nomes_nem_ip(cliente, servir, linhas):
    servir("/votacoes/2196833-373/votos", "votos-2196833-373.json")
    assert cliente.get("/v1/votacoes/2196833-373/votos").status_code == 200
    texto = json.dumps(linhas(), ensure_ascii=False)
    nomes = {v["deputado_"]["nome"] for v in fixture_json("votos-2196833-373.json")["dados"]}
    assert not [nome for nome in nomes if nome in texto]
    assert "127.0.0.1" not in texto and "testclient" not in texto


def test_400_da_fonte_gera_evento_so_com_o_caminho(cliente, mock_fonte, linhas):
    url = f"{CAMARA}/proposicoes?autor=Fulano%20de%20Tal&pagina=1&itens=100&ordem=DESC&ordenarPor=id"
    mock_fonte.get(url).mock(return_value=httpx.Response(400, content=b"<html>erro</html>"))
    r = cliente.get("/v1/proposicoes?autor=Fulano de Tal", headers={"X-Correlation-Id": "pedido-400"})
    assert r.status_code == 502
    eventos = [l for l in linhas() if l.get("evento")]
    assert len(eventos) == 1 and eventos[0]["correlacao_id"] == "pedido-400" and eventos[0]["status"] == 400
    assert "Fulano" not in json.dumps(linhas())
