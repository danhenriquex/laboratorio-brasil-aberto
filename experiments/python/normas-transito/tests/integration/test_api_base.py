"""Casca da API: 404 com "não encontrei" e cobertura, correlação e erro interno (T005)."""

from normas_transito import textos
from tests.integration.conftest import assert_problema


def test_rota_inexistente_nao_encontrei_com_cobertura(cliente):
    r = cliente.get("/v1/nada")
    corpo = assert_problema(r, 404, "nao-encontrado")
    assert corpo["detail"].startswith("Não encontrei")
    assert corpo["cobertura"] == textos.COBERTURA


def test_correlacao_devolvida(cliente):
    r = cliente.get("/health", headers={"X-Correlation-Id": "abc-123"})
    assert r.headers["X-Correlation-Id"] == "abc-123"


def test_correlacao_invalida_e_trocada(cliente):
    r = cliente.get("/health", headers={"X-Correlation-Id": "invalido com espaco"})
    assert r.headers["X-Correlation-Id"] != "invalido com espaco"
    assert len(r.headers["X-Correlation-Id"]) == 36


def test_erro_interno_sem_detalhes(cliente):
    async def explode():
        raise RuntimeError("segredo interno")

    cliente.app.add_api_route("/explode", explode)
    r = cliente.get("/explode")
    corpo = assert_problema(r, 500, "erro-interno")
    assert "segredo" not in r.text
    assert "cobertura" not in corpo


def test_registro_sem_parametros_do_pedido(cliente, capsys):
    cliente.get("/v1/nada?artigo=176&placa=ABC1234")
    saida = capsys.readouterr().out
    assert "ABC1234" not in saida and "artigo=176" not in saida
