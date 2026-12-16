"""US2: cargas pela API e o estado da base."""

import threading
import time

import pytest
import respx
from fastapi.testclient import TestClient

from indicadores_cvm import transformacao
from indicadores_cvm.api import criar_app
from indicadores_cvm.config import Configuracao
from tests.conftest import ZIPS_REAIS, ler_fixture, servir_cvm
from tests.integration.conftest import assert_problema
from tests.contrato import validar_resposta

TERMINADOS = ("concluida", "inalterada", "falhou")


@pytest.fixture
def cvm():
    with respx.mock(assert_all_mocked=False, assert_all_called=False) as roteador:
        roteador.route(host="testserver").pass_through()
        yield roteador


class TransformacaoPresa:
    def __init__(self):
        self.liberar = threading.Event()
        self.liberar.set()

    def __call__(self, forma, brutos, cadastro, destino):
        self.liberar.wait(10)
        return transformacao.transformar(forma, brutos, cadastro, destino)


@pytest.fixture
def presa():
    return TransformacaoPresa()


@pytest.fixture
def api(pasta_dados, relogio, presa):
    with TestClient(criar_app(Configuracao(dados=pasta_dados), relogio=relogio, transformar=presa)) as c:
        def pedir(metodo, caminho, modelo=None, **kwargs):
            r = c.request(metodo, caminho, **kwargs)
            validar_resposta(metodo, modelo or caminho, r)
            return r

        yield c, pedir


def aguardar(pedir, local, limite_s=20):
    fim = time.monotonic() + limite_s
    while time.monotonic() < fim:
        carga = pedir("GET", local, "/v1/cargas/{id}").json()["dados"]
        if carga["estado"] in TERMINADOS:
            return carga
        time.sleep(0.02)
    raise AssertionError("a carga não terminou")


def test_carga_e_estado_da_base(cvm, api):
    _, pedir = api
    vazia = pedir("GET", "/v1/base").json()["dados"]
    assert (vazia["anos"], vazia["ultima_carga"]) == ([], None)

    servir_cvm(cvm, ZIPS_REAIS)
    r = pedir("POST", "/v1/cargas", json={"anos": [2023, 2024]})
    assert r.status_code == 202
    local = r.headers["Location"]
    assert local == f"/v1/cargas/{r.json()['dados']['id']}"
    assert aguardar(pedir, local)["estado"] == "concluida"

    estado = pedir("GET", "/v1/base").json()["dados"]
    assert [a["ano"] for a in estado["anos"]] == [2023, 2024]
    assert len(estado["anos"][1]["sha256"]) == 64
    assert estado["anos"][1]["data_arquivo"] == "2026-12-13T10:27:24.000Z"
    assert estado["anos"][1]["empresas"] == 12
    assert estado["transformacao"] == "pandas"
    assert estado["carregada_em"] is not None
    assert {v["teste"] for v in estado["verificacoes"]} >= {"resultados_unicos"}
    assert estado["ultima_carga"]["estado"] == "concluida"
    assert pedir("GET", "/health").json()["base_carregada"] is True


def test_mesma_carga_e_outra_durante_a_carga(cvm, api, presa):
    _, pedir = api
    servir_cvm(cvm, ZIPS_REAIS)
    presa.liberar.clear()
    primeira = pedir("POST", "/v1/cargas", json={"anos": [2023, 2024]})
    assert primeira.status_code == 202
    mesma = pedir("POST", "/v1/cargas", json={"anos": [2024, 2023]})
    assert mesma.status_code == 200
    assert mesma.json()["dados"]["id"] == primeira.json()["dados"]["id"]
    assert mesma.headers["Location"] == primeira.headers["Location"]
    outra = pedir("POST", "/v1/cargas", json={"anos": [2024]})
    assert_problema(outra, 409, "carga-em-andamento")
    assert outra.headers["Location"] == primeira.headers["Location"]
    assert pedir("GET", "/v1/base").json()["dados"]["carga_em_curso"]["id"] == primeira.json()["dados"]["id"]
    presa.liberar.set()
    aguardar(pedir, primeira.headers["Location"])


@pytest.mark.parametrize("corpo", [
    {"anos": []},
    {"anos": [2009]},
    {"anos": [2024, 2024]},
    {"anos": list(range(2005, 2026))},
    {},
    {"anos": [2024], "extra": 1},
])
def test_entradas_invalidas(api, corpo):
    _, pedir = api
    assert_problema(pedir("POST", "/v1/cargas", json=corpo), 400, "entrada-invalida")


def test_corpo_que_nao_e_json(api):
    cliente, _ = api
    r = cliente.post("/v1/cargas", content=b"{", headers={"content-type": "application/json"})
    assert_problema(r, 400, "entrada-invalida")


def test_carga_desconhecida_e_id_mal_formado(api):
    _, pedir = api
    assert_problema(pedir("GET", "/v1/cargas/00000000-0000-0000-0000-000000000000", "/v1/cargas/{id}"), 404,
                    "nao-encontrado")
    assert_problema(pedir("GET", "/v1/cargas/abc", "/v1/cargas/{id}"), 400, "entrada-invalida")


def test_consulta_durante_a_carga_usa_a_base_anterior(cvm, api, presa):
    _, pedir = api
    servir_cvm(cvm, ZIPS_REAIS)
    aguardar(pedir, pedir("POST", "/v1/cargas", json={"anos": [2023, 2024]}).headers["Location"])

    def receita_vivara():
        r = pedir("GET", "/v1/empresas/24805/indicadores?inicio=2024&fim=2024", "/v1/empresas/{codigo_cvm}/indicadores")
        return r.json()["dados"]["anos"][0]

    assert receita_vivara()["situacao"] == "entregue"
    servir_cvm(cvm, {2024: ler_fixture("dfp_2024_moeda_dolar.zip")})
    presa.liberar.clear()
    local = pedir("POST", "/v1/cargas", json={"anos": [2024]}).headers["Location"]
    assert receita_vivara()["situacao"] == "entregue", "durante a carga, a base anterior responde"
    presa.liberar.set()
    assert aguardar(pedir, local)["estado"] == "concluida"
    nova = receita_vivara()
    assert (nova["situacao"], nova["motivo"]) == ("fora_do_padrao", "moeda-diferente-do-real")


def test_carga_com_a_forma_polars_identificada(cvm, pasta_dados, relogio):
    """E11 (FR-006): a base, o registro da carga e as métricas dizem que a forma polars construiu a base."""
    from tests.integration.test_api_operacao import metricas, valor

    servir_cvm(cvm, ZIPS_REAIS)
    with TestClient(criar_app(Configuracao(dados=pasta_dados, transformacao="polars"), relogio=relogio)) as cliente:
        def pedir(metodo, caminho, modelo=None, **kwargs):
            r = cliente.request(metodo, caminho, **kwargs)
            validar_resposta(metodo, modelo or caminho, r)
            return r

        local = pedir("POST", "/v1/cargas", json={"anos": [2023, 2024]}).headers["Location"]
        carga = aguardar(pedir, local, limite_s=60)
        assert (carga["estado"], carga["transformacao"]) == ("concluida", "polars")

        estado = pedir("GET", "/v1/base").json()["dados"]
        assert estado["transformacao"] == "polars"
        assert estado["ultima_carga"]["transformacao"] == "polars"
        assert [a["ano"] for a in estado["anos"]] == [2023, 2024]

        amostras = metricas(cliente)
        assert valor(amostras, "indicadores_cvm_cargas_total", resultado="concluida", transformacao="polars") >= 1
        for etapa in ("download", "extracao", "transformacao", "verificacao"):
            assert valor(amostras, "indicadores_cvm_carga_etapa_segundos_count", etapa=etapa,
                         transformacao="polars") >= 1
