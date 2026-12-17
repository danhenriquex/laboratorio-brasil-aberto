"""Cliente do normas.leg.br: metadados → versão vigente → binário pelo caminho público (research R3)."""

import asyncio
import json

import httpx
import pytest
import respx

from normas_transito.config import Configuracao
from normas_transito.erros import FonteIndisponivel, FonteLenta, RespostaInesperada
from normas_transito.fonte_normas import URN_CTB, ClienteNormas
from tests.conftest import NORMAS, fixture_json, ler_fixture

UUID = "1bc08fd5-cf68-4863-a4f6-dfd07874aad1"
URL_METADADOS = f"{NORMAS}/normas"
URL_TEXTO = f"{NORMAS}/binario/{UUID}/texto"


def rodar(coro):
    return asyncio.run(coro)


async def com_cliente(func, **config):
    cliente = ClienteNormas(Configuracao(**config))
    try:
        return await func(cliente)
    finally:
        await cliente.fechar()


@respx.mock(assert_all_mocked=True)
def test_versao_vigente_usa_o_caminho_publico():
    rota = respx.get(URL_METADADOS).mock(return_value=httpx.Response(200, json=fixture_json("metadados-maior-detalhe.json")))
    v = rodar(com_cliente(lambda c: c.versao_vigente()))
    assert v.uuid == UUID
    assert v.url_texto == URL_TEXTO  # e não o contentUrl de /api/binario/, que dá 404
    assert v.urn == URN_CTB
    assert v.url_norma == "https://normas.leg.br/?urn=urn:lex:br:federal:lei:1997-09-23;9503"
    pedido = rota.calls.last.request
    assert pedido.url.params["urn"] == URN_CTB and pedido.url.params["tipo_documento"] == "maior-detalhe"
    assert pedido.headers["User-Agent"] == "laboratorio-brasil-aberto/0.1"
    assert v.url_metadados == str(pedido.url)


@respx.mock(assert_all_mocked=True)
def test_baixar_o_texto():
    rota = respx.get(URL_TEXTO).mock(
        return_value=httpx.Response(200, content=ler_fixture("sintetico.html"), headers={"Content-Type": "text/html"})
    )
    assert rodar(com_cliente(lambda c: c.baixar(URL_TEXTO))) == ler_fixture("sintetico.html")
    assert rota.calls.last.request.headers["User-Agent"] == "laboratorio-brasil-aberto/0.1"


@respx.mock(assert_all_mocked=True)
def test_prazo_estourado_e_fonte_lenta():
    async def devagar(request):
        await asyncio.sleep(1)
        return httpx.Response(200, json={})

    respx.get(URL_METADADOS).mock(side_effect=devagar)
    with pytest.raises(FonteLenta):
        rodar(com_cliente(lambda c: c.versao_vigente(), prazo_fonte_s=0.05))


@pytest.mark.parametrize(
    "resposta",
    [httpx.Response(503, text="fora"), httpx.Response(500, json={}), httpx.ConnectError("recusada")],
    ids=["503", "500", "conexao"],
)
@respx.mock(assert_all_mocked=True)
def test_fonte_indisponivel(resposta):
    if isinstance(resposta, Exception):
        respx.get(URL_METADADOS).mock(side_effect=resposta)
    else:
        respx.get(URL_METADADOS).mock(return_value=resposta)
    with pytest.raises(FonteIndisponivel):
        rodar(com_cliente(lambda c: c.versao_vigente()))


def _sem_current():
    dados = fixture_json("metadados-maior-detalhe.json")
    dados["encoding"] = [e for e in dados["encoding"] if e.get("version") != "Current"]
    return dados


@pytest.mark.parametrize(
    "resposta",
    [
        httpx.Response(200, json=_sem_current()),
        httpx.Response(200, text="<html>não é json</html>"),
        httpx.Response(400, json={"status": 400}),
        httpx.Response(200, json={"encoding": [{"version": "Current", "contentUrl": "sem-uuid"}]}),
    ],
    ids=["sem-current", "nao-json", "400", "contentUrl-estranho"],
)
@respx.mock(assert_all_mocked=True)
def test_resposta_inesperada_nos_metadados(resposta):
    respx.get(URL_METADADOS).mock(return_value=resposta)
    with pytest.raises(RespostaInesperada):
        rodar(com_cliente(lambda c: c.versao_vigente()))


@respx.mock(assert_all_mocked=True)
def test_binario_que_nao_e_html():
    respx.get(URL_TEXTO).mock(
        return_value=httpx.Response(200, content=json.dumps({"x": 1}).encode(), headers={"Content-Type": "application/json"})
    )
    with pytest.raises(RespostaInesperada):
        rodar(com_cliente(lambda c: c.baixar(URL_TEXTO)))


def test_medicao_por_recurso():
    medidas = []

    async def func(c):
        return await c.versao_vigente()

    with respx.mock(assert_all_mocked=True):
        respx.get(URL_METADADOS).mock(
            return_value=httpx.Response(200, json=fixture_json("metadados-maior-detalhe.json"))
        )
        cliente = ClienteNormas(Configuracao(), ao_medir=lambda recurso, s: medidas.append(recurso))

        async def tudo():
            try:
                await cliente.versao_vigente()
            finally:
                await cliente.fechar()

        rodar(tudo())
    assert medidas == ["metadados"]
