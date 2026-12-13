import asyncio
import json
from datetime import date

import httpx
import pytest
import respx

from proposicoes_camara.config import Configuracao
from proposicoes_camara.dominio import validar_filtros
from proposicoes_camara.erros import FonteIndisponivel, NaoEncontrado, RespostaInesperada
from proposicoes_camara.fonte_camara import ClienteCamara
from tests.conftest import CAMARA, ler_fixture, resposta_camara

HOJE = date(2026, 12, 13)


def rodar(coro):
    return asyncio.run(coro)


class Eventos:
    def __init__(self):
        self.lista = []
        self.medidas = []

    def evento(self, mensagem, campos):
        self.lista.append((mensagem, campos))

    def medir(self, recurso, segundos):
        self.medidas.append(recurso)


@pytest.fixture
def eventos():
    return Eventos()


@pytest.fixture
def cliente(eventos):
    return ClienteCamara(Configuracao(), ao_medir=eventos.medir, ao_evento=eventos.evento)


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False, assert_all_mocked=True) as roteador:
        yield roteador


def chamar(cliente, metodo, *args):
    async def cenario():
        try:
            return await getattr(cliente, metodo)(*args)
        finally:
            await cliente.fechar()

    return rodar(cenario())


# --- URLs e leitura ---


def test_busca_monta_a_url_e_le_o_total(cliente, mock, eventos):
    filtros = validar_filtros({"tipo": "PL", "numero": "2630", "ano": "2020"}, HOJE)
    url = f"{CAMARA}/proposicoes?siglaTipo=PL&numero=2630&ano=2020&pagina=1&itens=100&ordem=DESC&ordenarPor=id"
    rota = mock.get(url).mock(return_value=resposta_camara("busca-pl-2630-2020.json", total=1))
    (itens, total), consultada = chamar(cliente, "buscar", filtros, 1, 100)
    assert rota.called and consultada == url
    assert rota.calls.last.request.headers["Accept"] == "application/json"
    assert total == 1 and itens[0]["id"] == 2256735
    assert eventos.medidas == ["busca"]


def test_busca_codifica_acentos_com_porcento(cliente, mock):
    filtros = validar_filtros({"palavra_chave": "notícia falsa", "autor": "José"}, HOJE)
    url = (
        f"{CAMARA}/proposicoes?keywords=not%C3%ADcia%20falsa&autor=Jos%C3%A9"
        "&pagina=2&itens=100&ordem=DESC&ordenarPor=id"
    )
    rota = mock.get(url).mock(return_value=resposta_camara("busca-palavra-chave.json", total=8))
    chamar(cliente, "buscar", filtros, 2, 100)
    assert rota.called
    assert str(rota.calls.last.request.url) == url


def test_busca_sem_total_e_inesperada(cliente, mock):
    filtros = validar_filtros({"ano": "2020"}, HOJE)
    mock.get(url__startswith=f"{CAMARA}/proposicoes").mock(return_value=resposta_camara("busca-pl-2630-2020.json"))
    with pytest.raises(RespostaInesperada):
        chamar(cliente, "buscar", filtros, 1, 100)


@pytest.mark.parametrize(
    "metodo,arg,caminho,fixture",
    [
        ("proposicao", 2256735, "/proposicoes/2256735", "proposicao-2256735.json"),
        ("autores", 2256735, "/proposicoes/2256735/autores", "autores-2256735.json"),
        ("tramitacoes", 2256735, "/proposicoes/2256735/tramitacoes", "tramitacoes-2256735.json"),
        ("votacoes_da_proposicao", 2256735, "/proposicoes/2256735/votacoes", "votacoes-2256735.json"),
        ("votacao", "2310837-8", "/votacoes/2310837-8", "votacao-2310837-8.json"),
        ("orientacoes", "2310837-8", "/votacoes/2310837-8/orientacoes", "orientacoes-2310837-8.json"),
        ("orgao", 180, "/orgaos/180", "orgao-180.json"),
    ],
)
def test_recursos(cliente, mock, metodo, arg, caminho, fixture):
    mock.get(CAMARA + caminho).mock(return_value=resposta_camara(fixture))
    dados, url = chamar(cliente, metodo, arg)
    assert url == CAMARA + caminho
    assert dados == json.loads(ler_fixture(fixture))["dados"]


def test_votos_descartam_dados_pessoais(cliente, mock):
    corpo = json.loads(ler_fixture("votos-2310837-8.json"))
    for voto in corpo["dados"]:
        voto["deputado_"]["email"] = "dep.fulano@camara.leg.br"
        voto["deputado_"]["urlFoto"] = "https://www.camara.leg.br/internet/deputado/bandep/1.jpg"
    mock.get(f"{CAMARA}/votacoes/2310837-8/votos").mock(return_value=httpx.Response(200, json=corpo))
    votos, _ = chamar(cliente, "votos", "2310837-8")
    assert len(votos) == 431
    texto = json.dumps(votos, ensure_ascii=False)
    assert "email" not in texto and "urlFoto" not in texto and "camara.leg.br" not in texto
    assert set(votos[0]) == {"tipoVoto", "deputado_"}
    assert set(votos[0]["deputado_"]) == {"id", "nome", "siglaPartido", "siglaUf"}


# --- falhas ---


def test_404_com_codigo_6_e_nao_encontrado(cliente, mock):
    mock.get(f"{CAMARA}/proposicoes/999999999").mock(return_value=resposta_camara("nao-encontrado-404.json", status=404))
    with pytest.raises(NaoEncontrado):
        chamar(cliente, "proposicao", 999999999)


def test_404_com_outro_corpo_e_inesperado(cliente, mock):
    mock.get(f"{CAMARA}/proposicoes/1").mock(return_value=httpx.Response(404, json={"erro": "x"}))
    with pytest.raises(RespostaInesperada):
        chamar(cliente, "proposicao", 1)


def test_400_em_html_e_inesperado_e_registrado(cliente, mock, eventos):
    mock.get(f"{CAMARA}/proposicoes/1").mock(
        return_value=resposta_camara("busca-acento-sem-codificacao-400.html", status=400)
    )
    with pytest.raises(RespostaInesperada) as erro:
        chamar(cliente, "proposicao", 1)
    assert "Tomcat" not in erro.value.detalhe and "<" not in erro.value.detalhe
    assert len(eventos.lista) == 1 and eventos.lista[0][1]["status"] == 400


def test_evento_nao_registra_a_query(cliente, mock, eventos):
    filtros = validar_filtros({"autor": "Fulano de Tal"}, HOJE)
    mock.get(url__startswith=f"{CAMARA}/proposicoes").mock(return_value=httpx.Response(400, text="x"))
    with pytest.raises(RespostaInesperada):
        chamar(cliente, "buscar", filtros, 1, 100)
    assert "Fulano" not in json.dumps(eventos.lista, ensure_ascii=False)


@pytest.mark.parametrize(
    "resposta",
    [
        httpx.Response(500, text="erro"),
        httpx.Response(429, text="calma"),
        resposta_camara("pagina-html-503.html", status=503),
        httpx.ConnectError("recusada"),
        httpx.ConnectError("[Errno 8] nodename nor servname provided"),
    ],
)
def test_fonte_indisponivel(cliente, mock, resposta):
    rota = mock.get(f"{CAMARA}/proposicoes/1")
    if isinstance(resposta, Exception):
        rota.mock(side_effect=resposta)
    else:
        rota.mock(return_value=resposta)
    with pytest.raises(FonteIndisponivel) as erro:
        chamar(cliente, "proposicao", 1)
    assert "<" not in erro.value.detalhe


@pytest.mark.parametrize(
    "resposta",
    [
        httpx.Response(200, text="não é json"),
        resposta_camara("envelope-sem-dados.json"),
        httpx.Response(200, json=[1, 2]),
    ],
)
def test_resposta_inesperada(cliente, mock, resposta):
    mock.get(f"{CAMARA}/proposicoes/1").mock(return_value=resposta)
    with pytest.raises(RespostaInesperada) as erro:
        chamar(cliente, "proposicao", 1)
    assert "não é json" not in erro.value.detalhe


# --- semáforo (FR-031) ---


def test_no_maximo_n_consultas_ao_mesmo_tempo(mock):
    cliente = ClienteCamara(Configuracao(consultas_paralelas=2))
    em_andamento, maximo = 0, 0

    async def lenta(request):
        nonlocal em_andamento, maximo
        em_andamento += 1
        maximo = max(maximo, em_andamento)
        await asyncio.sleep(0.05)
        em_andamento -= 1
        return resposta_camara("orgao-180.json")

    mock.get(url__startswith=f"{CAMARA}/orgaos/").mock(side_effect=lenta)

    async def cenario():
        try:
            await asyncio.gather(*(cliente.orgao(i) for i in range(1, 6)))
        finally:
            await cliente.fechar()

    rodar(cenario())
    assert maximo == 2


@pytest.mark.parametrize("params,prazo", [({"autor": "Alessandro Vieira"}, 30.0), ({"tipo": "PL", "ano": "2020"}, 15.0)])
def test_tempo_limite_do_http_segue_o_prazo_da_busca(params, prazo):
    """Sem isto, o httpx cortaria a busca por autor no prazo comum, mesmo com o prazo do pedido maior."""
    cliente = ClienteCamara(Configuracao())
    filtros = validar_filtros(params, date(2026, 12, 13))
    vistos = []

    def responder(request):
        vistos.append(request.extensions["timeout"]["read"])
        return resposta_camara("busca-pl-2630-2020.json", total=1)

    with respx.mock(assert_all_mocked=True) as roteador:
        roteador.get(url__startswith=f"{CAMARA}/proposicoes?").mock(side_effect=responder)
        rodar(cliente.buscar(filtros, 1))
    assert cliente.prazo_da_busca(filtros) == prazo and vistos == [prazo]
