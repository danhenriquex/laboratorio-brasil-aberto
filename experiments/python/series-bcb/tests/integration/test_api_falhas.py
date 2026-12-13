import asyncio
import time

import httpx
import pytest

from series_bcb.api import criar_app
from series_bcb.config import Configuracao
from tests.conftest import SGS
from tests.contrato import validar_resposta
from tests.integration.conftest import COLETADO_EM, assert_problema, atrasada, fixture_resp, json_resp

INDICADORES = "/v1/indicadores/atuais"
OBSERVACOES = "/v1/series/{codigo}/observacoes"
URL_432 = f"{SGS}/bcdata.sgs.432/dados/ultimos/1?formato=json"
URL_13522 = f"{SGS}/bcdata.sgs.13522/dados/ultimos/1?formato=json"
URL_BLOCO_2010 = f"{SGS}/bcdata.sgs.432/dados?formato=json&dataInicial=01/01/2010&dataFinal=31/12/2019"
URL_BLOCO_2020 = f"{SGS}/bcdata.sgs.432/dados?formato=json&dataInicial=01/01/2020&dataFinal=05/12/2026"
PERIODO_2020 = "/v1/series/432/observacoes?inicio=2024-01-01&fim=2024-12-31"
PERIODO_2010_2020 = "/v1/series/432/observacoes?inicio=2018-01-01&fim=2021-12-31"


def _mock_indicadores(mock_fontes):
    return (
        mock_fontes.get(URL_432).mock(return_value=fixture_resp("sgs-432-ultimo.json")),
        mock_fontes.get(URL_13522).mock(return_value=fixture_resp("sgs-13522-ultimo.json")),
    )


# --- cenário 1: cópia válida ---


def test_repetido_dentro_da_validade(pedir, mock_fontes, relogio):
    selic, ipca = _mock_indicadores(mock_fontes)
    bloco = mock_fontes.get(URL_BLOCO_2020).mock(return_value=fixture_resp("sgs-432-2020-a-hoje.json"))
    primeiro = pedir(INDICADORES).json()
    obs = pedir(PERIODO_2020, OBSERVACOES).json()
    relogio.avancar(3599)
    assert pedir(INDICADORES).json()["meta"]["coletado_em"] == primeiro["meta"]["coletado_em"] == COLETADO_EM
    assert pedir(PERIODO_2020, OBSERVACOES).json()["meta"] == obs["meta"]
    assert (selic.call_count, ipca.call_count, bloco.call_count) == (1, 1, 1)


# --- cenário 2: fonte fora ou travada, sem cópia ---


@pytest.mark.parametrize("caminho,modelo", [(INDICADORES, INDICADORES), (PERIODO_2020, OBSERVACOES)])
def test_conexao_recusada(pedir, mock_fontes, caminho, modelo):
    mock_fontes.route(host="api.bcb.gov.br").mock(side_effect=httpx.ConnectError("recusada"))
    assert_problema(pedir(caminho, modelo), 502, "fonte-indisponivel")


@pytest.mark.parametrize("caminho,modelo", [(INDICADORES, INDICADORES), (PERIODO_2020, OBSERVACOES)])
def test_fonte_travada_responde_fonte_lenta_no_prazo(criar_cliente, mock_fontes, caminho, modelo):
    mock_fontes.route(host="api.bcb.gov.br").mock(side_effect=atrasada(httpx.Response(200, json=[]), 1.0))
    with criar_cliente(prazo_fonte_s=0.2) as c:
        inicio = time.monotonic()
        r = c.get(caminho)
        duracao = time.monotonic() - inicio
    validar_resposta("GET", modelo, r)
    corpo = assert_problema(r, 504, "fonte-lenta")
    assert duracao < 0.2 + 2
    assert "432" in corpo["detail"]


# --- cenário 3: cópia vencida com a fonte fora ---


def test_copia_vencida_servida_quando_a_fonte_falha(pedir, mock_fontes, relogio):
    selic, ipca = _mock_indicadores(mock_fontes)
    pedir(INDICADORES)
    relogio.avancar(3601)
    selic.mock(side_effect=httpx.ConnectError("fora"))
    r = pedir(INDICADORES)
    assert r.status_code == 200
    meta = r.json()["meta"]
    assert meta["desatualizado"] is True and meta["coletado_em"] == COLETADO_EM
    consultas = {c["url_fonte"]: c for c in meta["consultas"]}
    assert consultas[URL_432]["desatualizado"] is True and consultas[URL_432]["coletado_em"] == COLETADO_EM
    assert consultas[URL_13522]["desatualizado"] is False and consultas[URL_13522]["coletado_em"] != COLETADO_EM


def test_copia_vencida_servida_quando_a_fonte_trava(criar_cliente, mock_fontes, relogio):
    selic, ipca = _mock_indicadores(mock_fontes)
    with criar_cliente(prazo_fonte_s=0.2) as c:
        c.get(INDICADORES)
        relogio.avancar(3601)
        ipca.mock(side_effect=atrasada(fixture_resp("sgs-13522-ultimo.json"), 1.0))
        r = c.get(INDICADORES)
    validar_resposta("GET", INDICADORES, r)
    assert r.status_code == 200 and r.json()["meta"]["desatualizado"] is True


def test_so_um_bloco_vencido_e_com_falha(pedir, mock_fontes, relogio):
    bloco_2010 = mock_fontes.get(URL_BLOCO_2010).mock(return_value=fixture_resp("sgs-432-2010-a-2019.json"))
    mock_fontes.get(URL_BLOCO_2020).mock(return_value=fixture_resp("sgs-432-2020-a-hoje.json"))
    pedir("/v1/series/432/observacoes?inicio=2015-01-01&fim=2015-12-31", OBSERVACOES)  # bloco 2010
    relogio.avancar(1800)
    pedir(PERIODO_2020, OBSERVACOES)  # bloco 2020, coletado 30 min depois
    relogio.avancar(1801)  # 2010 vencido, 2020 ainda válido
    bloco_2010.mock(side_effect=httpx.ConnectError("fora"))
    r = pedir(PERIODO_2010_2020, OBSERVACOES)
    assert r.status_code == 200
    meta = r.json()["meta"]
    assert meta["desatualizado"] is True and meta["coletado_em"] == COLETADO_EM
    assert [c["desatualizado"] for c in meta["consultas"]] == [True, False]
    datas = [o["data"] for o in r.json()["dados"]["observacoes"]]
    assert datas[0] == "2018-01-01" and datas[-1] == "2021-12-31"


# --- cenário 4: resposta fora do formato ---


@pytest.mark.parametrize(
    "resposta",
    [
        fixture_resp("sgs-pagina-html.html"),
        fixture_resp("sgs-valor-nao-numerico.json"),
        fixture_resp("sgs-data-invalida.json"),
        fixture_resp("sgs-campo-ausente.json"),
        fixture_resp("sgs-432-mais-de-10-anos-406.json", 406),
    ],
)
@pytest.mark.parametrize("caminho,modelo", [(INDICADORES, INDICADORES), (PERIODO_2020, OBSERVACOES)])
def test_resposta_inesperada_sem_valor_parcial(pedir, mock_fontes, resposta, caminho, modelo):
    mock_fontes.route(host="api.bcb.gov.br").mock(return_value=resposta)
    corpo = assert_problema(pedir(caminho, modelo), 502, "resposta-inesperada-da-fonte")
    assert "dados" not in corpo
    for trecho in ("<html", "manutenção", "n/d", "2026-12-01", "janela de consulta"):
        assert trecho not in corpo["detail"].lower()


def test_numero_inexato_e_resposta_inesperada(pedir, mock_fontes):
    mock_fontes.get(URL_432).mock(return_value=json_resp(b'[{"data":"05/12/2026","valor":"0.1234567890123456789"}]'))
    mock_fontes.get(URL_13522).mock(return_value=fixture_resp("sgs-13522-ultimo.json"))
    corpo = assert_problema(pedir(INDICADORES), 502, "resposta-inesperada-da-fonte")
    assert "432" in corpo["detail"]


# --- consulta única e isolamento entre pedidos ---


@pytest.mark.parametrize("falha", [False, True])
def test_pedidos_simultaneos_geram_uma_consulta(mock_fontes, relogio, falha):
    resposta = httpx.Response(503) if falha else fixture_resp("sgs-432-2020-a-hoje.json")
    rota = mock_fontes.get(URL_BLOCO_2020).mock(side_effect=atrasada(resposta, 0.1))
    app = criar_app(Configuracao(), relogio=relogio)

    async def cenario():
        transporte = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transporte, base_url="http://servico") as c:
            return await asyncio.gather(*(c.get(PERIODO_2020) for _ in range(20)))

    respostas = asyncio.run(cenario())
    assert rota.call_count == 1
    assert {r.status_code for r in respostas} == ({502} if falha else {200})
    for r in respostas:
        validar_resposta("GET", OBSERVACOES, r)


def test_falha_num_pedido_nao_afeta_o_seguinte(pedir, mock_fontes):
    selic, ipca = _mock_indicadores(mock_fontes)
    selic.mock(return_value=fixture_resp("sgs-pagina-html.html"))
    assert_problema(pedir(INDICADORES), 502, "resposta-inesperada-da-fonte")
    selic.mock(return_value=fixture_resp("sgs-432-ultimo.json"))
    assert pedir(INDICADORES).status_code == 200
    assert pedir("/health").status_code == 200


def test_falha_das_duas_series_cita_as_duas(pedir, mock_fontes):
    mock_fontes.route(host="api.bcb.gov.br").mock(return_value=httpx.Response(503))
    corpo = assert_problema(pedir(INDICADORES), 502, "fonte-indisponivel")
    assert "série 432" in corpo["detail"] and "série 13522" in corpo["detail"]
