import asyncio
from datetime import date
from decimal import Decimal

import httpx
import pytest
import respx

from series_bcb.config import Configuracao
from series_bcb.dominio import Observacao
from series_bcb.erros import FonteIndisponivel, RespostaInesperada
from series_bcb.fonte_sgs import ClienteSGS
from tests.conftest import SGS, ler_fixture

URL_ULTIMO_432 = f"{SGS}/bcdata.sgs.432/dados/ultimos/1?formato=json"
URL_433_TRIMESTRE = f"{SGS}/bcdata.sgs.433/dados?formato=json&dataInicial=01/01/2024&dataFinal=31/03/2024"


def json_resp(conteudo: bytes, status: int = 200) -> httpx.Response:
    return httpx.Response(status, content=conteudo, headers={"Content-Type": "application/json; charset=utf-8"})


class Observador:
    def __init__(self):
        self.duracoes: list[tuple[str, float]] = []
        self.eventos: list[tuple[str, dict]] = []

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
def chamar(observador):
    def _chamar(metodo, *args):
        async def cenario():
            cliente = ClienteSGS(Configuracao(), ao_medir=observador.medir, ao_evento=observador.evento)
            try:
                return await getattr(cliente, metodo)(*args)
            finally:
                await cliente.fechar()

        return asyncio.run(cenario())

    return _chamar


def test_ultimo(roteador, chamar, observador):
    rota = roteador.get(URL_ULTIMO_432).mock(return_value=json_resp(ler_fixture("sgs-432-ultimo.json")))
    observacao, url = chamar("ultimo", "432")
    assert rota.call_count == 1
    assert observacao == Observacao(date(2026, 12, 5), Decimal("15.00"))
    assert url == URL_ULTIMO_432
    assert observador.duracoes and observador.duracoes[0][0] == "sgs"


def test_periodo(roteador, chamar):
    rota = roteador.get(URL_433_TRIMESTRE).mock(return_value=json_resp(ler_fixture("sgs-433-2024-01-a-03.json")))
    observacoes, url = chamar("periodo", "433", date(2024, 1, 1), date(2024, 3, 31))
    assert rota.call_count == 1
    assert url == URL_433_TRIMESTRE
    assert [o.data for o in observacoes] == [date(2024, 1, 1), date(2024, 2, 1), date(2024, 3, 1)]
    assert [o.valor for o in observacoes] == [Decimal("0.42"), Decimal("0.83"), Decimal("0.16")]


def test_404_valores_nao_encontrados_e_lista_vazia(roteador, chamar):
    roteador.get(URL_433_TRIMESTRE).mock(return_value=json_resp(ler_fixture("sgs-433-futuro-404.json"), 404))
    observacoes, _ = chamar("periodo", "433", date(2024, 1, 1), date(2024, 3, 31))
    assert observacoes == []


def test_404_com_outro_corpo_e_inesperado(roteador, chamar):
    roteador.get(URL_433_TRIMESTRE).mock(return_value=httpx.Response(404, text="Not Found"))
    with pytest.raises(RespostaInesperada):
        chamar("periodo", "433", date(2024, 1, 1), date(2024, 3, 31))


def test_406_e_inesperado_e_registrado(roteador, chamar, observador):
    corpo = ler_fixture("sgs-432-mais-de-10-anos-406.json")
    roteador.get(URL_ULTIMO_432).mock(return_value=json_resp(corpo, 406))
    with pytest.raises(RespostaInesperada) as erro:
        chamar("ultimo", "432")
    assert "janela de consulta" not in erro.value.detalhe
    assert len(observador.eventos) == 1
    assert observador.eventos[0][1]["status"] == 406


@pytest.mark.parametrize(
    "efeito",
    [
        httpx.Response(500, text="erro"),
        httpx.Response(503, text="erro"),
        httpx.ConnectError("recusada"),
        httpx.ConnectError("[Errno 8] nodename nor servname provided"),
    ],
)
def test_falhas_de_disponibilidade(roteador, chamar, efeito):
    rota = roteador.get(URL_ULTIMO_432)
    if isinstance(efeito, Exception):
        rota.mock(side_effect=efeito)
    else:
        rota.mock(return_value=efeito)
    with pytest.raises(FonteIndisponivel):
        chamar("ultimo", "432")


@pytest.mark.parametrize(
    "conteudo",
    [
        ler_fixture("sgs-pagina-html.html"),
        b'{"data":"05/12/2026","valor":"15.00"}',
        ler_fixture("sgs-campo-ausente.json"),
        ler_fixture("sgs-valor-nao-numerico.json"),
        ler_fixture("sgs-data-invalida.json"),
        b"[]",
    ],
)
def test_respostas_fora_do_formato(roteador, chamar, conteudo):
    roteador.get(URL_ULTIMO_432).mock(return_value=json_resp(conteudo))
    with pytest.raises(RespostaInesperada) as erro:
        chamar("ultimo", "432")
    texto = erro.value.detalhe
    assert "<html" not in texto.lower() and "n/d" not in texto and "2026-12-01" not in texto


def test_periodo_vazio_com_200_e_lista_vazia(roteador, chamar):
    roteador.get(URL_433_TRIMESTRE).mock(return_value=json_resp(b"[]"))
    observacoes, _ = chamar("periodo", "433", date(2024, 1, 1), date(2024, 3, 31))
    assert observacoes == []
