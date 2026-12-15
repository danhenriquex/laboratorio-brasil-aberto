"""US7: métricas `indicadores_cvm_*`, registro por pedido e por carga, e a correlação até o E2 (research.md R14)."""

from __future__ import annotations

import json

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from prometheus_client.parser import text_string_to_metric_families

from indicadores_cvm.api import criar_app
from indicadores_cvm.config import Configuracao
from tests.conftest import ZIPS_REAIS, servir_cvm
from tests.contrato import validar_resposta
from tests.e2_simulado import servir_e2
from tests.integration.test_api_cargas import aguardar

ROTA = "/v1/empresas/{codigo_cvm}/indicadores"


@pytest.fixture
def externos():
    """A CVM e o E2 simulados."""
    with respx.mock(assert_all_mocked=False, assert_all_called=False) as roteador:
        roteador.route(host="testserver").pass_through()
        yield roteador


@pytest.fixture
def servico(pasta_dados, relogio, externos):
    with TestClient(criar_app(Configuracao(dados=pasta_dados), relogio=relogio)) as cliente:
        def pedir(metodo, caminho, modelo=None, **kwargs):
            r = cliente.request(metodo, caminho, **kwargs)
            validar_resposta(metodo, modelo or caminho, r)
            return r

        yield cliente, pedir


def metricas(cliente) -> dict[str, list]:
    """As amostras de `/metrics`, por nome."""
    r = cliente.get("/metrics")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    amostras: dict[str, list] = {}
    for familia in text_string_to_metric_families(r.text):
        for amostra in familia.samples:
            amostras.setdefault(amostra.name, []).append(amostra)
    return amostras


def valor(amostras, nome, **rotulos) -> float:
    achadas = [a.value for a in amostras.get(nome, []) if all(a.labels.get(k) == v for k, v in rotulos.items())]
    assert achadas, f"{nome} {rotulos} não está em /metrics"
    return sum(achadas)


def carregar(pedir, anos=(2023, 2024)):
    r = pedir("POST", "/v1/cargas", json={"anos": list(anos)})
    return aguardar(pedir, r.headers["Location"])


def test_metricas_de_pedidos_e_de_cargas(servico, externos):
    cliente, pedir = servico
    servir_cvm(externos, ZIPS_REAIS)
    assert carregar(pedir)["estado"] == "concluida"
    assert carregar(pedir)["estado"] == "inalterada"

    pedir("GET", "/v1/empresas/9512/indicadores?inicio=2023&fim=2024", ROTA)
    pedir("GET", "/v1/empresas/9512/indicadores?inicio=2023&fim=2024", ROTA)
    pedir("GET", "/v1/empresas/999999/indicadores", ROTA)  # 404
    pedir("GET", "/v1/empresas/abc/indicadores", ROTA)  # 400
    pedir("GET", "/v1/empresas/9512/indicadores?inicio=2010&fim=2011", ROTA)  # 404 ano-nao-carregado
    cliente.get("/v1/rota-que-nao-existe")

    amostras = metricas(cliente)
    assert valor(amostras, "indicadores_cvm_pedidos_total", rota=ROTA, status="200") == 2
    assert valor(amostras, "indicadores_cvm_pedidos_total", rota=ROTA, status="404") == 2
    assert valor(amostras, "indicadores_cvm_pedidos_total", rota=ROTA, status="400") == 1
    assert valor(amostras, "indicadores_cvm_pedidos_total", rota="nao-encontrado", status="404") == 1
    assert valor(amostras, "indicadores_cvm_pedido_segundos_count", rota=ROTA) == 5
    # FR-030: erros por tipo, e não só por status (o 404 mistura nao-encontrado e ano-nao-carregado)
    assert valor(amostras, "indicadores_cvm_erros_total", tipo="nao-encontrado") == 2
    assert valor(amostras, "indicadores_cvm_erros_total", tipo="ano-nao-carregado") == 1
    assert valor(amostras, "indicadores_cvm_erros_total", tipo="entrada-invalida") == 1
    # nenhum rótulo leva o valor pedido
    assert not any("9512" in str(a.labels) or "abc" in str(a.labels) for lista in amostras.values() for a in lista)

    assert valor(amostras, "indicadores_cvm_cargas_total", resultado="concluida", transformacao="pandas") == 1
    assert valor(amostras, "indicadores_cvm_cargas_total", resultado="inalterada", transformacao="pandas") == 1
    for etapa in ("download", "extracao", "transformacao", "verificacao"):
        assert valor(amostras, "indicadores_cvm_carga_etapa_segundos_count", etapa=etapa, transformacao="pandas") >= 1
    # a carga inalterada só baixa: as outras etapas contam uma vez
    assert valor(amostras, "indicadores_cvm_carga_etapa_segundos_count", etapa="download") == 2
    assert valor(amostras, "indicadores_cvm_carga_etapa_segundos_count", etapa="transformacao") == 1
    assert valor(amostras, "indicadores_cvm_anos_carregados") == 2
    # a margem da PDG em 2023 (1.119.394 / 91.747) é o único aviso nas fixtures
    assert valor(amostras, "indicadores_cvm_verificacao_falhas", teste="margem_plausivel") == 1
    assert valor(amostras, "indicadores_cvm_verificacao_falhas", teste="resultados_unicos") == 0


def test_metricas_do_e2(servico, externos):
    cliente, pedir = servico
    servir_cvm(externos, ZIPS_REAIS)
    carregar(pedir)
    rotas = servir_e2(externos, 2023, 2024)
    for _ in range(2):  # a segunda vem da cópia
        r = pedir("GET", "/v1/empresas/22470/indicadores?inicio=2023&fim=2024&comparar=true", ROTA)
        assert r.json()["dados"]["anos"][1]["comparacao"] is not None
    assert rotas["4390"].call_count == 1 and rotas["13522"].call_count == 1

    amostras = metricas(cliente)
    assert valor(amostras, "indicadores_cvm_e2_consultas_total", resultado="ok") == 2
    assert valor(amostras, "indicadores_cvm_e2_copia_total", resultado="falta") == 2
    assert valor(amostras, "indicadores_cvm_e2_copia_total", resultado="acerto") == 2


def test_metricas_do_e2_fora(servico, externos, relogio):
    """O E2 fora: falha sem cópia; depois de vencida, a cópia servida conta como `vencida_servida`."""
    cliente, pedir = servico
    servir_cvm(externos, ZIPS_REAIS)
    carregar(pedir)
    rotas = servir_e2(externos, 2023, 2024)
    pedir("GET", "/v1/empresas/22470/indicadores?inicio=2023&fim=2024&comparar=true", ROTA)
    relogio.avancar(Configuracao().validade_e2_s + 1)
    for rota in rotas.values():
        rota.side_effect = httpx.ConnectError("fora")
    r = pedir("GET", "/v1/empresas/22470/indicadores?inicio=2023&fim=2024&comparar=true", ROTA)
    assert r.json()["dados"]["anos"][1]["comparacao"]["meta"]["desatualizado"] is True

    amostras = metricas(cliente)
    assert valor(amostras, "indicadores_cvm_e2_consultas_total", resultado="falha") == 2
    assert valor(amostras, "indicadores_cvm_e2_copia_total", resultado="vencida_servida") == 2


def test_registro_por_pedido_e_por_carga(servico, externos, capsys):
    _, pedir = servico
    servir_cvm(externos, ZIPS_REAIS)
    capsys.readouterr()
    carregar(pedir)
    pedir("GET", "/v1/empresas/9512/indicadores?inicio=2024&fim=2024", ROTA, headers={"X-Correlation-Id": "pedido-1"})
    pedir("GET", "/v1/empresas/abc/indicadores", ROTA, headers={"X-Correlation-Id": "pedido-2"})

    saida = capsys.readouterr().out
    linhas = [json.loads(linha) for linha in saida.splitlines() if linha.startswith("{")]
    pedidos = {p["correlacao_id"]: p for p in linhas if p["evento"] == "pedido"}
    assert pedidos["pedido-1"]["rota"] == ROTA and pedidos["pedido-1"]["status"] == 200
    assert pedidos["pedido-2"]["status"] == 400
    assert all(set(p) == {"momento", "nivel", "evento", "correlacao_id", "metodo", "rota", "status", "duracao_ms"}
               for p in pedidos.values())
    assert "testclient" not in saida and "9512" not in saida  # sem IP nem valores pedidos

    cargas = [linha for linha in linhas if linha["evento"] == "carga"]
    assert len(cargas) == 1
    carga = cargas[0]
    assert carga["estado"] == "concluida" and carga["transformacao"] == "pandas"
    assert set(carga["etapas"]) == {"download_s", "extracao_s", "transformacao_s", "verificacao_s"}
    assert carga["violacoes"] == ["margem_plausivel"]


def test_correlacao_vai_ao_e2(servico, externos):
    _, pedir = servico
    servir_cvm(externos, ZIPS_REAIS)
    carregar(pedir)
    rotas = servir_e2(externos, 2023, 2024)
    r = pedir("GET", "/v1/empresas/22470/indicadores?inicio=2023&fim=2024&comparar=true", ROTA,
              headers={"X-Correlation-Id": "correlacao-ate-o-e2"})
    assert r.headers["X-Correlation-Id"] == "correlacao-ate-o-e2"
    for rota in rotas.values():
        assert rota.calls.last.request.headers["X-Correlation-Id"] == "correlacao-ate-o-e2"


@pytest.mark.parametrize(("efeito", "resultado"), [
    (httpx.Response(200, json={"dados": "fora do contrato"}), "inesperada"),
    (httpx.Response(503), "inesperada"),
    (httpx.ReadTimeout("demorou"), "lenta"),
])
def test_tipos_de_falha_do_e2(servico, externos, efeito, resultado):
    cliente, pedir = servico
    servir_cvm(externos, ZIPS_REAIS)
    carregar(pedir)
    for rota in servir_e2(externos, 2023, 2024).values():
        if isinstance(efeito, Exception):
            rota.side_effect = efeito
        else:
            rota.return_value = efeito
    pedir("GET", "/v1/empresas/22470/indicadores?inicio=2023&fim=2024&comparar=true", ROTA)
    assert valor(metricas(cliente), "indicadores_cvm_e2_consultas_total", resultado=resultado) == 2
