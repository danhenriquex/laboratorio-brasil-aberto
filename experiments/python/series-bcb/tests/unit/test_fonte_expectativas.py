import asyncio
from datetime import date
from decimal import Decimal

import httpx
import pytest
import respx

from series_bcb.config import Configuracao
from series_bcb.erros import FonteIndisponivel, RespostaInesperada
from series_bcb.fonte_expectativas import ClienteExpectativas, LinhaExpectativa
from tests.conftest import EXPECTATIVAS, ler_fixture

ENTIDADE = f"{EXPECTATIVAS}/ExpectativasMercadoAnuais"
PARAMETROS = {
    "$filter": "(Indicador eq 'IPCA' or Indicador eq 'Selic') and baseCalculo eq 0",
    "$orderby": "Data desc",
    "$top": "40",
    "$select": "Indicador,Data,DataReferencia,Mediana,numeroRespondentes",
    "$format": "json",
}


class Observador:
    def __init__(self):
        self.duracoes, self.eventos = [], []

    def medir(self, fonte, segundos):
        self.duracoes.append((fonte, segundos))

    def evento(self, mensagem, campos):
        self.eventos.append((mensagem, campos))


@pytest.fixture
def observador():
    return Observador()


@pytest.fixture
def roteador():
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as r:
        yield r


@pytest.fixture
def anuais(observador):
    def _chamar():
        async def cenario():
            cliente = ClienteExpectativas(Configuracao(), ao_medir=observador.medir, ao_evento=observador.evento)
            try:
                return await cliente.anuais()
            finally:
                await cliente.fechar()

        return asyncio.run(cenario())

    return _chamar


def json_resp(conteudo: bytes, status: int = 200) -> httpx.Response:
    return httpx.Response(status, content=conteudo, headers={"Content-Type": "application/json;charset=utf-8"})


def test_consulta_estreita(roteador, anuais, observador):
    rota = roteador.get(ENTIDADE).mock(return_value=json_resp(ler_fixture("focus-anuais-ipca-e-selic-top40.json")))
    linhas, url = anuais()
    pedido = rota.calls.last.request
    assert dict(pedido.url.params) == PARAMETROS
    consulta = pedido.url.query.decode()
    assert "+" not in consulta and "  " not in consulta  # espaços como %20, nunca como "+"
    assert url == str(pedido.url)
    assert len(linhas) == 40
    assert linhas[0] == LinhaExpectativa("IPCA", date(2026, 11, 27), "2026", Decimal("5.1715"), 147)
    assert isinstance(linhas[0].mediana, Decimal)
    assert observador.duracoes[0][0] == "expectativas"


@pytest.mark.parametrize(
    "resposta",
    [
        json_resp(ler_fixture("focus-sem-value.json")),
        json_resp(b"{nao e json"),
        httpx.Response(400, content=ler_fixture("focus-filtro-malformado-400.txt")),
        json_resp(b'{"value":[{"Indicador":"IPCA","Data":"2026-11-27","DataReferencia":"2026","numeroRespondentes":1}]}'),
        json_resp(b'{"value":[{"Indicador":"IPCA","Data":"27/11/2026","DataReferencia":"2026","Mediana":1.5}]}'),
        json_resp(b'{"value":[{"Indicador":"IPCA","Data":"2026-11-27","DataReferencia":"26","Mediana":1.5}]}'),
        json_resp(b'{"value":[{"Indicador":"IPCA","Data":"2026-11-27","DataReferencia":"2026","Mediana":"1.5"}]}'),
        json_resp(b'{"value":[{"Indicador":"IPCA","Data":"2026-11-27","DataReferencia":"2026","Mediana":1.5,"numeroRespondentes":-1}]}'),
        json_resp(b'{"value":"x"}'),
    ],
)
def test_respostas_inesperadas(roteador, anuais, resposta):
    roteador.get(ENTIDADE).mock(return_value=resposta)
    with pytest.raises(RespostaInesperada) as erro:
        anuais()
    assert "malformed" not in erro.value.detalhe and "/*" not in erro.value.detalhe


def test_4xx_e_registrado(roteador, anuais, observador):
    roteador.get(ENTIDADE).mock(return_value=httpx.Response(400, content=ler_fixture("focus-filtro-malformado-400.txt")))
    with pytest.raises(RespostaInesperada):
        anuais()
    assert len(observador.eventos) == 1 and observador.eventos[0][1]["status"] == 400


@pytest.mark.parametrize("efeito", [httpx.Response(500), httpx.Response(503), httpx.ConnectError("recusada")])
def test_indisponivel(roteador, anuais, efeito):
    rota = roteador.get(ENTIDADE)
    rota.mock(side_effect=efeito) if isinstance(efeito, Exception) else rota.mock(return_value=efeito)
    with pytest.raises(FonteIndisponivel):
        anuais()


def test_respondentes_nulos_sao_aceitos(roteador, anuais):
    roteador.get(ENTIDADE).mock(
        return_value=json_resp(
            b'{"value":[{"Indicador":"Selic","Data":"2026-11-27","DataReferencia":"2026","Mediana":13.75,"numeroRespondentes":null}]}'
        )
    )
    linhas, _ = anuais()
    assert linhas[0].respondentes is None and linhas[0].mediana == Decimal("13.75")
