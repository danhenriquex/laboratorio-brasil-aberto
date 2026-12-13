import asyncio
import time

import httpx
import pytest

from proposicoes_camara.api import criar_app
from proposicoes_camara.config import Configuracao
from tests.conftest import CAMARA, resposta_camara
from tests.contrato import validar_resposta
from tests.integration.conftest import COLETADO_EM, assert_problema, atrasada

PROPOSICAO = "/v1/proposicoes/2256735"
VOTACAO = "/v1/votacoes/2310837-8"
BUSCA = "/v1/proposicoes?tipo=PL&ano=2020&itens=30&pagina=4"
MODELOS = {PROPOSICAO: "/v1/proposicoes/{id}", VOTACAO: "/v1/votacoes/{id}", BUSCA: "/v1/proposicoes"}
ROTAS = list(MODELOS)


def _url_busca(pagina: int) -> str:
    return f"{CAMARA}/proposicoes?siglaTipo=PL&ano=2020&pagina={pagina}&itens=100&ordem=DESC&ordenarPor=id"


def _servir_tudo(mock_fonte) -> dict[str, httpx.Route]:
    """Todas as URLs das três rotas, com as fixtures; devolve as rotas do respx por nome."""
    rotas = {}
    for nome, url, fixture, total in (
        ("proposicao", f"{CAMARA}/proposicoes/2256735", "proposicao-2256735.json", None),
        ("autores", f"{CAMARA}/proposicoes/2256735/autores", "autores-2256735.json", None),
        ("orgao", f"{CAMARA}/orgaos/180", "orgao-180.json", None),
        ("votacao", f"{CAMARA}/votacoes/2310837-8", "votacao-2310837-8.json", None),
        ("votos", f"{CAMARA}/votacoes/2310837-8/votos", "votos-2310837-8.json", None),
        ("orientacoes", f"{CAMARA}/votacoes/2310837-8/orientacoes", "orientacoes-2310837-8.json", None),
        ("busca1", _url_busca(1), "busca-pl-2020-pagina-1.json", 4757),
        ("busca2", _url_busca(2), "busca-pl-2020-pagina-2.json", 4757),
    ):
        rotas[nome] = mock_fonte.get(url).mock(return_value=resposta_camara(fixture, total=total))
    return rotas


def _pedir(pedir, caminho):
    return pedir(caminho, MODELOS[caminho])


# --- cenário 1: cópia válida ---


@pytest.mark.parametrize("caminho", ROTAS)
def test_repetido_dentro_da_validade(pedir, mock_fonte, relogio, caminho):
    rotas = _servir_tudo(mock_fonte)
    primeiro = _pedir(pedir, caminho).json()
    relogio.avancar(3599)
    segundo = _pedir(pedir, caminho).json()
    assert segundo["meta"] == primeiro["meta"] and segundo["meta"]["coletado_em"] == COLETADO_EM
    assert all(r.call_count <= 1 for r in rotas.values())


# --- cenário 2: fonte fora ou travada, sem cópia ---


@pytest.mark.parametrize("caminho", ROTAS)
def test_fonte_fora_sem_copia(pedir, mock_fonte, caminho):
    mock_fonte.route(host="dadosabertos.camara.leg.br").mock(return_value=httpx.Response(503))
    assert_problema(_pedir(pedir, caminho), 502, "fonte-indisponivel")


@pytest.mark.parametrize("caminho", ROTAS)
def test_conexao_recusada(pedir, mock_fonte, caminho):
    mock_fonte.route(host="dadosabertos.camara.leg.br").mock(side_effect=httpx.ConnectError("recusada"))
    assert_problema(_pedir(pedir, caminho), 502, "fonte-indisponivel")


@pytest.mark.parametrize("caminho", ROTAS)
def test_fonte_travada_responde_fonte_lenta_no_prazo(criar_cliente, mock_fonte, caminho):
    mock_fonte.route(host="dadosabertos.camara.leg.br").mock(side_effect=atrasada(httpx.Response(200, json={}), 1.0))
    with criar_cliente(prazo_fonte_s=0.2) as c:
        inicio = time.monotonic()
        r = c.get(caminho)
        duracao = time.monotonic() - inicio
    validar_resposta("GET", MODELOS[caminho], r)
    corpo = assert_problema(r, 504, "fonte-lenta")
    assert duracao < 0.2 + 2
    assert "0.2 s" in corpo["detail"]


# --- cenário 3: cópia vencida com a fonte fora ---


@pytest.mark.parametrize("caminho", [PROPOSICAO, BUSCA])
def test_copia_vencida_servida_quando_a_fonte_falha(pedir, mock_fonte, relogio, caminho):
    rotas = _servir_tudo(mock_fonte)
    original = _pedir(pedir, caminho).json()
    relogio.avancar(3601)
    for rota in rotas.values():
        rota.mock(return_value=httpx.Response(503))
    r = _pedir(pedir, caminho)
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["dados"] == original["dados"]
    assert corpo["meta"]["desatualizado"] is True and corpo["meta"]["coletado_em"] == COLETADO_EM
    if caminho == PROPOSICAO:
        # o órgão tem validade longa: continua válido e não fica marcado
        assert [c["desatualizado"] for c in corpo["meta"]["consultas"]] == [True, True, False]
    else:
        assert all(c["desatualizado"] for c in corpo["meta"]["consultas"])


def test_copia_vencida_servida_quando_a_fonte_trava(criar_cliente, mock_fonte, relogio):
    rotas = _servir_tudo(mock_fonte)
    with criar_cliente(prazo_fonte_s=0.2) as c:
        assert c.get(PROPOSICAO).status_code == 200
        relogio.avancar(3601)
        for rota in rotas.values():
            rota.mock(side_effect=atrasada(httpx.Response(503), 1.0))
        r = c.get(PROPOSICAO)
    assert r.status_code == 200 and r.json()["meta"]["desatualizado"] is True


# --- cenário 4: uma parte falha ---


def test_autores_falham_e_a_proposicao_nao_sai_pela_metade(pedir, mock_fonte):
    rotas = _servir_tudo(mock_fonte)
    rotas["autores"].mock(return_value=httpx.Response(503))
    corpo = assert_problema(_pedir(pedir, PROPOSICAO), 502, "fonte-indisponivel")
    assert "autores da proposição 2256735" in corpo["detail"]


def test_so_os_votos_falham(pedir, mock_fonte):
    rotas = _servir_tudo(mock_fonte)
    rotas["votos"].mock(return_value=httpx.Response(503))
    corpo = assert_problema(_pedir(pedir, VOTACAO), 502, "fonte-indisponivel")
    assert "votos da votação 2310837-8" in corpo["detail"]


def test_pagina_2_da_busca_falha(pedir, mock_fonte):
    rotas = _servir_tudo(mock_fonte)
    rotas["busca2"].mock(return_value=httpx.Response(503))
    corpo = assert_problema(_pedir(pedir, BUSCA), 502, "fonte-indisponivel")
    assert "página 2" in corpo["detail"]


def test_so_os_autores_vencidos_e_com_falha(pedir, mock_fonte, relogio):
    rotas = _servir_tudo(mock_fonte)
    _pedir(pedir, PROPOSICAO)
    relogio.avancar(3601)
    rotas["autores"].mock(return_value=httpx.Response(503))
    r = _pedir(pedir, PROPOSICAO)
    assert r.status_code == 200
    meta = r.json()["meta"]
    assert meta["desatualizado"] is True
    assert [c["desatualizado"] for c in meta["consultas"]] == [False, True, False]
    assert meta["coletado_em"] == COLETADO_EM  # a mais antiga: a dos autores


def test_varias_partes_falham_e_o_detalhe_cita_todas(pedir, mock_fonte):
    rotas = _servir_tudo(mock_fonte)
    rotas["proposicao"].mock(return_value=httpx.Response(503))
    rotas["autores"].mock(return_value=httpx.Response(503))
    corpo = assert_problema(_pedir(pedir, PROPOSICAO), 502, "fonte-indisponivel")
    assert "proposição 2256735" in corpo["detail"] and "autores da proposição 2256735" in corpo["detail"]


# --- cenário 5: resposta fora do formato ---


@pytest.mark.parametrize("caminho", ROTAS)
@pytest.mark.parametrize("conteudo", ["envelope", "json-invalido"])
def test_resposta_inesperada_sem_o_corpo_da_fonte(pedir, mock_fonte, caminho, conteudo):
    rotas = _servir_tudo(mock_fonte)
    for rota in rotas.values():
        if conteudo == "envelope":
            rota.mock(return_value=resposta_camara("envelope-sem-dados.json", total=4757))
        else:
            rota.mock(return_value=httpx.Response(200, content=b'{"dados": [segredo-da-fonte', headers={"X-Total-Count": "1"}))
    corpo = assert_problema(_pedir(pedir, caminho), 502, "resposta-inesperada-da-fonte")
    assert "segredo-da-fonte" not in corpo["detail"] and "links" not in corpo["detail"]


# --- validade longa de votação encerrada ---


def test_votacao_encerrada_tem_validade_longa(pedir, mock_fonte, relogio):
    rotas = _servir_tudo(mock_fonte)
    _pedir(pedir, VOTACAO)
    _pedir(pedir, PROPOSICAO)
    relogio.avancar(2 * 3600)
    assert _pedir(pedir, VOTACAO).json()["meta"]["coletado_em"] == COLETADO_EM
    _pedir(pedir, PROPOSICAO)
    assert (rotas["votacao"].call_count, rotas["votos"].call_count, rotas["orientacoes"].call_count) == (1, 1, 1)
    assert (rotas["proposicao"].call_count, rotas["autores"].call_count) == (2, 2)
    assert rotas["orgao"].call_count == 1  # órgão: validade longa
    relogio.avancar(22 * 3600 + 1)
    _pedir(pedir, VOTACAO)
    assert rotas["votacao"].call_count == 2


# --- consulta única e isolamento entre pedidos ---


@pytest.mark.parametrize("falha", [False, True])
def test_pedidos_simultaneos_geram_uma_consulta_por_chave(mock_fonte, relogio, falha):
    rotas = _servir_tudo(mock_fonte)
    for nome in ("proposicao", "autores", "orgao"):
        resposta = httpx.Response(503) if falha and nome == "proposicao" else rotas[nome].return_value
        rotas[nome].mock(side_effect=atrasada(resposta, 0.1))
    app = criar_app(Configuracao(), relogio=relogio)

    async def cenario():
        transporte = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transporte, base_url="http://servico") as c:
            return await asyncio.gather(*(c.get(PROPOSICAO) for _ in range(10)))

    respostas = asyncio.run(cenario())
    assert (rotas["proposicao"].call_count, rotas["autores"].call_count) == (1, 1)
    assert rotas["orgao"].call_count == (0 if falha else 1)
    assert {r.status_code for r in respostas} == ({502} if falha else {200})
    for r in respostas:
        validar_resposta("GET", MODELOS[PROPOSICAO], r)


def test_falha_num_pedido_nao_afeta_o_seguinte(pedir, mock_fonte):
    rotas = _servir_tudo(mock_fonte)
    rotas["proposicao"].mock(return_value=resposta_camara("pagina-html-503.html", status=503))
    assert_problema(_pedir(pedir, PROPOSICAO), 502, "fonte-indisponivel")
    rotas["proposicao"].mock(return_value=resposta_camara("proposicao-2256735.json"))
    assert _pedir(pedir, PROPOSICAO).status_code == 200
    assert pedir("/health").status_code == 200
