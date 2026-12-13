import uuid

import httpx

from tests.integration.conftest import assert_problema


def test_health_nao_consulta_fonte(pedir, mock_fonte):
    mock_fonte.route().mock(side_effect=httpx.ConnectError("fora"))
    r = pedir("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}
    assert len(mock_fonte.calls) == 0


def test_correlacao_valida_e_devolvida(cliente):
    r = cliente.get("/health", headers={"X-Correlation-Id": "pedido-1.a_b"})
    assert r.headers["X-Correlation-Id"] == "pedido-1.a_b"


def test_correlacao_gerada_quando_ausente_ou_invalida(cliente):
    for cabecalhos in ({}, {"X-Correlation-Id": "a" * 65}, {"X-Correlation-Id": "a b"}):
        gerada = cliente.get("/health", headers=cabecalhos).headers["X-Correlation-Id"]
        assert uuid.UUID(gerada).version == 4


def test_rota_inexistente(cliente):
    corpo = assert_problema(cliente.get("/v1/nada"), 404, "nao-encontrado")
    assert "/v1/nada" in corpo["detail"]


def test_metodo_nao_permitido(cliente):
    assert cliente.post("/health").headers["content-type"].startswith("application/problem+json")


def test_caminho_mal_formado_nunca_e_texto_puro(cliente):
    r = cliente.get("/v1/proposicoes/%ZZ")
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["status"] in (400, 404)
    r = cliente.get("/v1/proposicoes/%ZZ/tramitacao")
    assert r.headers["content-type"].startswith("application/problem+json")
    r = cliente.get("/v1/votacoes/1%ZZ")
    assert r.headers["content-type"].startswith("application/problem+json")
    r = cliente.get("/v1/votacoes/1%ZZ/votos")
    assert r.headers["content-type"].startswith("application/problem+json")


def test_openapi_automatico_desligado(cliente):
    for caminho in ("/openapi.json", "/docs", "/redoc"):
        assert_problema(cliente.get(caminho), 404, "nao-encontrado")


def test_excecao_inesperada_vira_500_sem_rastro(criar_cliente):
    with criar_cliente() as c:

        @c.app.get("/explodir")
        async def explodir():
            raise RuntimeError("segredo interno")

        r = c.get("/explodir", headers={"X-Correlation-Id": "x-1"})
    corpo = assert_problema(r, 500, "erro-interno")
    assert "segredo" not in r.text and corpo["correlacao_id"] == "x-1"
