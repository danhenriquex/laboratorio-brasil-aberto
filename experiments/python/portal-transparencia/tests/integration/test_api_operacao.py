"""US7: saúde, métricas da fila e do backoff, e registro com correlação (research.md, R16; FR-037 a FR-039)."""

import json
import re

import httpx
import pytest
from prometheus_client.parser import text_string_to_metric_families

from tests.conftest import CANARIO, fixture_json, resposta_fonte
from tests.integration.test_api_tarefas import esperar_tarefa

IBGE = "2507507"
ROTA_MES = "/v1/municipios/{codigo_ibge}/transferencias/{mes}"
JP = fixture_json("transferencias-jp-202410.json")


def amostras(texto: str) -> dict[tuple[str, tuple], float]:
    """`{(nome da amostra, rótulos ordenados): valor}` do texto de `/metrics`."""
    return {
        (a.name, tuple(sorted(a.labels.items()))): a.value
        for familia in text_string_to_metric_families(texto)
        for a in familia.samples
    }


def valor(metricas, nome, **rotulos) -> float:
    return metricas.get((nome, tuple(sorted(rotulos.items()))), 0.0)


def linhas_do_registro(texto: str) -> list[dict]:
    return [json.loads(linha) for linha in texto.splitlines() if linha.startswith("{")]


def fora_do_ar(request):
    raise httpx.ConnectError("conexão recusada", request=request)


def uma_vez_429(fonte, mes_fonte):
    def _responder(request):
        del fonte.falhas[(IBGE, mes_fonte, 1)]
        return resposta_fonte([], status=429)

    fonte.falhar(IBGE, mes_fonte, 1, _responder)


def test_saude_sem_consultar_a_fonte(pedir, mock_fonte):
    r = pedir("GET", "/health")
    assert r.json() == {"status": "ok", "chave_configurada": True}
    assert len(mock_fonte.calls) == 0


@pytest.fixture
def cenario(criar_cliente, pedir_em, fonte, relogio, capsys):
    """Acerto, falta, nova tentativa por 429, espera na fila, erro de entrada, tarefa e cópia vencida."""
    for mes in ("202410", "202409", "202407", "202408"):
        fonte.mes(IBGE, mes, JP[:10])
    with criar_cliente(limite_por_minuto=5) as c:
        pedir = pedir_em(c)
        pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-10", ROTA_MES)  # falta: tipos + 1 página
        pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-10", ROTA_MES)  # acerto
        uma_vez_429(fonte, "202409")
        pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-09", ROTA_MES)  # falta, 1 nova tentativa
        pedir("GET", "/v1/municipios/123/transferencias/2024-10", ROTA_MES)  # 400
        # a tarefa cabe na cota (3 de 5), mas a janela já tem 4: a segunda consulta espera a janela andar
        id_ = pedir(
            "POST", "/v1/tarefas", json={"dados": "transferencias", "codigo_ibge": IBGE, "inicio": "2024-07", "fim": "2024-08"}
        ).json()["dados"]["id"]
        assert esperar_tarefa(pedir, id_).json()["dados"]["estado"] == "concluida"
        relogio.avancar(25 * 3600)
        fonte.falhar(IBGE, "202410", 1, fora_do_ar)
        vencida = pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-10", ROTA_MES)  # desatualizado
        assert vencida.json()["meta"]["desatualizado"] is True
        texto = c.get("/metrics").text
    return {"metricas": amostras(texto), "texto": texto, "registro": capsys.readouterr().out, "tarefa": id_}


def test_metricas(cenario):
    m = cenario["metricas"]
    rota = ROTA_MES
    assert valor(m, "transparencia_pedidos_total", rota=rota, status="200") == 4
    assert valor(m, "transparencia_pedidos_total", rota=rota, status="400") == 1
    assert valor(m, "transparencia_pedidos_total", rota="/v1/tarefas", status="202") == 1
    assert valor(m, "transparencia_erros_total", tipo="entrada-invalida") == 1

    assert valor(m, "transparencia_cache_total", recurso="transferencias", resultado="acerto") == 1
    assert valor(m, "transparencia_cache_total", recurso="transferencias", resultado="falta") == 4
    assert valor(m, "transparencia_cache_total", recurso="transferencias", resultado="desatualizado") == 1
    assert valor(m, "transparencia_cache_total", recurso="tipos", resultado="falta") == 1

    assert valor(m, "transparencia_fonte_consultas_total", recurso="transferencias", resultado="ok") == 4
    assert valor(m, "transparencia_fonte_consultas_total", recurso="transferencias", resultado="limite") == 1
    assert valor(m, "transparencia_fonte_consultas_total", recurso="transferencias", resultado="conexao") == 3
    assert valor(m, "transparencia_fonte_consultas_total", recurso="tipos", resultado="ok") == 1
    assert valor(m, "transparencia_fonte_duracao_segundos_count", recurso="transferencias") == 8

    assert valor(m, "transparencia_fila_espera_segundos_count", classe="interativa") == 7
    assert valor(m, "transparencia_fila_espera_segundos_count", classe="tarefa") == 2
    assert valor(m, "transparencia_fila_espera_segundos_sum", classe="tarefa") > 0

    assert valor(m, "transparencia_novas_tentativas_total", motivo="limite") == 1
    assert valor(m, "transparencia_novas_tentativas_total", motivo="conexao") == 2
    assert valor(m, "transparencia_consultas_ultimo_minuto") == 3

    assert valor(m, "transparencia_tarefas", estado="concluida") == 1
    assert valor(m, "transparencia_tarefas", estado="na_fila") == 0
    assert valor(m, "transparencia_tarefa_duracao_segundos_count") == 1


def test_rotulos_sem_cardinalidade_alta(cenario):
    proibidos = re.compile(r"\b\d{7}\b|\b\d{4}-\d{2}\b|\b\d{6}\b|[0-9a-f]{8}-[0-9a-f]{4}-")
    for (_, rotulos), _valor in cenario["metricas"].items():
        for nome, conteudo in rotulos:
            assert not proibidos.search(conteudo), f"rótulo {nome}={conteudo!r}"
    assert cenario["tarefa"] not in cenario["texto"]


def test_registro(cenario):
    linhas = linhas_do_registro(cenario["registro"])
    pedidos = [l for l in linhas if l.get("evento") == "pedido"]
    assert pedidos, cenario["registro"]
    for linha in pedidos:
        assert {"correlacao_id", "metodo", "rota", "status", "duracao_ms"} <= set(linha)
        assert not {"ip", "cliente", "host"} & set(linha)
    assert any(l["rota"] == ROTA_MES and l["status"] == 400 for l in pedidos)
    assert any(l["rota"] == ROTA_MES and l.get("cache") == "desatualizado" for l in pedidos)
    assert "testclient" not in cenario["registro"]  # o "IP" do TestClient
    assert CANARIO not in cenario["registro"]

    tarefas = [l for l in linhas if l.get("evento") == "tarefa"]
    assert len(tarefas) == 1
    tarefa = tarefas[0]
    assert tarefa["estado"] == "concluida"
    assert tarefa["tarefa_id"] == cenario["tarefa"]
    assert tarefa["consultas"] == 2
    assert tarefa["espera_s"] > 0
    assert tarefa["duracao_s"] >= tarefa["espera_s"]
    assert tarefa["correlacao_id"]
