import time
from datetime import date

from tests.conftest import SGS, fixture_json
from tests.integration.conftest import COLETADO_EM, assert_problema, atrasada, fixture_resp, json_resp

MODELO = "/v1/series/{codigo}/observacoes"


def url_bloco(codigo: str, inicio: str, fim: str) -> str:
    return f"{SGS}/bcdata.sgs.{codigo}/dados?formato=json&dataInicial={inicio}&dataFinal={fim}"


BLOCOS_432 = {
    2000: (url_bloco("432", "01/01/2000", "31/12/2009"), "sgs-432-2000-a-2009.json"),
    2010: (url_bloco("432", "01/01/2010", "31/12/2019"), "sgs-432-2010-a-2019.json"),
    2020: (url_bloco("432", "01/01/2020", "05/12/2026"), "sgs-432-2020-a-hoje.json"),
}


def _mock_432(mock_fontes, atraso: float = 0.0):
    rotas = {}
    for ano, (url, fixture) in BLOCOS_432.items():
        resposta = fixture_resp(fixture)
        rota = mock_fontes.get(url)
        rotas[ano] = rota.mock(side_effect=atrasada(resposta, atraso)) if atraso else rota.mock(return_value=resposta)
    return rotas


def test_trimestre_da_433(pedir, mock_fontes):
    rota = mock_fontes.get(url_bloco("433", "01/01/2020", "05/12/2026")).mock(
        return_value=fixture_resp("sgs-433-2024-01-a-03.json")
    )
    r = pedir("/v1/series/433/observacoes?inicio=2024-01-01&fim=2024-03-31", MODELO)
    assert r.status_code == 200 and rota.call_count == 1
    dados = r.json()["dados"]
    assert dados["serie"] == {"codigo": "433", "nome": "IPCA: variação mensal", "unidade": "% no mês", "periodicidade": "mensal"}
    assert (dados["inicio"], dados["fim"]) == ("2024-01-01", "2024-03-31")
    assert dados["observacoes"] == [
        {"data": "2024-01-01", "valor": 0.42},
        {"data": "2024-02-01", "valor": 0.83},
        {"data": "2024-03-01", "valor": 0.16},
    ]
    meta = r.json()["meta"]
    assert meta["url_fonte"] == url_bloco("433", "01/01/2020", "05/12/2026")
    assert meta["coletado_em"] == COLETADO_EM and len(meta["consultas"]) == 1


def test_25_anos_sem_lacunas_nem_repeticoes(pedir, mock_fontes):
    rotas = _mock_432(mock_fontes)
    r = pedir("/v1/series/432/observacoes?inicio=2000-01-01&fim=2024-12-31", MODELO)
    assert r.status_code == 200
    assert all(rota.call_count == 1 for rota in rotas.values())
    datas = [o["data"] for o in r.json()["dados"]["observacoes"]]
    esperadas = []
    for _, fixture in BLOCOS_432.values():
        for item in fixture_json(fixture):
            dia, mes, ano = item["data"].split("/")
            if f"{ano}-{mes}-{dia}" <= "2024-12-31":
                esperadas.append(f"{ano}-{mes}-{dia}")
    assert datas == esperadas
    assert len(datas) == len(set(datas)) == (date(2024, 12, 31) - date(2000, 1, 1)).days + 1
    assert datas == sorted(datas)
    meta = r.json()["meta"]
    assert meta["url_fonte"] == SGS
    assert [c["url_fonte"] for c in meta["consultas"]] == [url for url, _ in BLOCOS_432.values()]


def test_periodo_no_futuro_nao_consulta_a_fonte(pedir, mock_fontes):
    r = pedir("/v1/series/433/observacoes?inicio=2030-01-01&fim=2030-12-31", MODELO)
    assert r.status_code == 200
    assert r.json()["dados"]["observacoes"] == []
    assert len(mock_fontes.calls) == 0


def test_bloco_sem_valores_vira_lista_vazia(pedir, mock_fontes):
    mock_fontes.get(url_bloco("433", "01/01/2020", "05/12/2026")).mock(
        return_value=fixture_resp("sgs-433-futuro-404.json", 404)
    )
    r = pedir("/v1/series/433/observacoes?inicio=2026-11-01&fim=2026-12-05", MODELO)
    assert r.status_code == 200 and r.json()["dados"]["observacoes"] == []


def test_periodo_antes_do_inicio_da_serie_traz_so_o_que_existe(pedir, mock_fontes):
    mock_fontes.get(url_bloco("433", "01/01/1970", "31/12/1979")).mock(
        return_value=fixture_resp("sgs-433-futuro-404.json", 404)
    )
    mock_fontes.get(url_bloco("433", "01/01/1980", "31/12/1989")).mock(
        return_value=fixture_resp("sgs-433-1970-a-1985.json")
    )
    r = pedir("/v1/series/433/observacoes?inicio=1975-01-01&fim=1980-03-31", MODELO)
    assert r.status_code == 200
    assert [o["data"] for o in r.json()["dados"]["observacoes"]] == ["1980-01-01", "1980-02-01", "1980-03-01"]
    assert len(r.json()["meta"]["consultas"]) == 2


def test_periodo_padrao(pedir, mock_fontes):
    mock_fontes.get(url_bloco("433", "01/01/2020", "05/12/2026")).mock(
        return_value=json_resp(
            b'[{"data":"01/11/2025","valor":"0.18"},{"data":"01/12/2025","valor":"0.33"},{"data":"01/10/2026","valor":"0.14"}]'
        )
    )
    dados = pedir("/v1/series/433/observacoes", MODELO).json()["dados"]
    assert (dados["inicio"], dados["fim"]) == ("2025-12-01", "2026-12-05")
    assert [o["data"] for o in dados["observacoes"]] == ["2025-12-01", "2026-10-01"]


def test_outro_periodo_nos_mesmos_blocos_reaproveita_a_copia(pedir, mock_fontes):
    rotas = _mock_432(mock_fontes)
    pedir("/v1/series/432/observacoes?inicio=2000-01-01&fim=2024-12-31", MODELO)
    r = pedir("/v1/series/432/observacoes?inicio=2005-06-01&fim=2015-06-30", MODELO)
    assert r.status_code == 200
    assert all(rota.call_count == 1 for rota in rotas.values())
    assert len(r.json()["dados"]["observacoes"]) == (date(2015, 6, 30) - date(2005, 6, 1)).days + 1


def test_blocos_em_paralelo(pedir, mock_fontes):
    _mock_432(mock_fontes, atraso=0.3)
    inicio = time.monotonic()
    assert pedir("/v1/series/432/observacoes?inicio=2000-01-01&fim=2024-12-31", MODELO).status_code == 200
    assert time.monotonic() - inicio < 0.6


def test_entrada_invalida_nao_consulta_a_fonte(pedir, mock_fontes):
    for consulta in (
        "inicio=2024-02-31",
        "inicio=2024-03-01&fim=2024-01-01",
        "inicio=1990-01-01&fim=2024-12-31",
        "fim=amanha",
    ):
        corpo = assert_problema(pedir(f"/v1/series/432/observacoes?{consulta}", MODELO), 400, "entrada-invalida")
        if consulta.startswith("inicio=1990"):
            assert "30 anos" in corpo["detail"]
    assert len(mock_fontes.calls) == 0


def test_parametro_desconhecido_e_ignorado(pedir, mock_fontes):
    r = pedir("/v1/series/433/observacoes?inicio=2030-01-01&fim=2030-01-31&x=1", MODELO)
    assert r.status_code == 200


def test_limite_de_periodo_configuravel(criar_cliente, mock_fontes):
    with criar_cliente(periodo_max_anos=1) as c:
        corpo = assert_problema(c.get("/v1/series/432/observacoes?inicio=2020-01-01&fim=2024-01-01"), 400, "entrada-invalida")
    assert "limite de 1 ano por pedido" in corpo["detail"]



def test_taxa_media_mensal_com_data_do_dia_primeiro(pedir, mock_fontes):
    rota = mock_fontes.get(url_bloco("20749", "01/01/2020", "05/12/2026")).mock(
        return_value=fixture_resp("sgs-20749-periodo.json")
    )
    r = pedir("/v1/series/20749/observacoes", MODELO)
    assert r.status_code == 200 and rota.call_count == 1
    dados = r.json()["dados"]
    assert dados["serie"]["unidade"] == "% a.a." and dados["serie"]["periodicidade"] == "mensal"
    assert dados["observacoes"] == [{"data": "2026-09-01", "valor": 26.18}, {"data": "2026-10-01", "valor": 26.32}]


def test_observacoes_fora_de_ordem_saem_em_ordem_cronologica(pedir, mock_fontes):
    """O SGS devolveu 25497 e 25498 em ordem decrescente na sondagem do E5 (2026-12-13)."""
    mock_fontes.get(url_bloco("20749", "01/01/2020", "05/12/2026")).mock(
        return_value=fixture_resp("sgs-20749-desordenado.json")
    )
    datas = [o["data"] for o in pedir("/v1/series/20749/observacoes", MODELO).json()["dados"]["observacoes"]]
    assert datas == ["2026-09-01", "2026-10-01"]


def test_selic_acumulada_no_mes_de_2024(pedir, mock_fontes):
    """As 12 observações reais de 2024 da 4390, que o E9 compõe na Selic do ano (10,888%)."""
    rota = mock_fontes.get(url_bloco("4390", "01/01/2020", "05/12/2026")).mock(
        return_value=fixture_resp("sgs-4390-2024.json")
    )
    r = pedir("/v1/series/4390/observacoes?inicio=2024-01-01&fim=2024-12-31", MODELO)
    assert r.status_code == 200 and rota.call_count == 1
    dados = r.json()["dados"]
    assert dados["serie"]["unidade"] == "% a.m."
    valores = [o["valor"] for o in dados["observacoes"]]
    assert len(valores) == 12 and (valores[0], valores[-1]) == (0.97, 0.93)
    assert dados["observacoes"][0]["data"] == "2024-01-01"
