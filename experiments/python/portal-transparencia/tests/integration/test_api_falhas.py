"""US6: falhas previsíveis. Erros distintos, cópia vencida em falha e tarefas sem lacuna silenciosa (FR-033 a FR-036)."""

import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

from tests.conftest import fixture_json, resposta_fonte
from tests.integration.conftest import assert_problema, presa
from tests.integration.test_api_tarefas import esperar_tarefa

IBGE = "2507507"
ROTA_MES = "/v1/municipios/{codigo_ibge}/transferencias/{mes}"
MES = f"/v1/municipios/{IBGE}/transferencias/2024-10"
JP = fixture_json("transferencias-jp-202410.json")  # 164 itens: 11 páginas
CORPOS_DA_FONTE = ("Erro na API", '"erro"', "<html", "Service Unavailable")


def fora_do_ar(request):
    raise httpx.ConnectError("conexão recusada", request=request)


def sem_corpo_da_fonte(corpo: dict) -> None:
    for trecho in CORPOS_DA_FONTE:
        assert trecho not in corpo["detail"], corpo["detail"]


# --- cópia válida ---


def test_copia_valida_sem_consulta(pedir, fonte, relogio):
    fonte.mes(IBGE, "202410", JP)
    primeira = pedir("GET", MES, ROTA_MES).json()
    consultas = len(fonte.instantes)
    relogio.avancar(3600)
    fonte.falhar(IBGE, "202410", 1, fora_do_ar)
    segunda = pedir("GET", MES, ROTA_MES).json()
    assert len(fonte.instantes) == consultas
    assert segunda["meta"]["coletado_em"] == primeira["meta"]["coletado_em"]
    assert segunda["meta"]["desatualizado"] is False


# --- sem cópia ---


def test_fonte_fora_sem_copia(pedir, fonte, relogio):
    fonte.falhar(IBGE, "202410", 1, fora_do_ar)
    inicio = relogio.monotonic()
    r = pedir("GET", MES, ROTA_MES)
    corpo = assert_problema(r, 502, "fonte-indisponivel")
    assert fonte.consultas_transf() == 3  # a primeira e 2 novas tentativas
    assert relogio.monotonic() - inicio <= 10  # PRAZO_S padrão
    sem_corpo_da_fonte(corpo)


def test_consulta_que_estoura_o_prazo(criar_cliente, pedir_em, fonte):
    fonte.falhar(IBGE, "202410", 1, presa)
    with criar_cliente(prazo_s=0.3) as c:
        r = pedir_em(c)("GET", MES, ROTA_MES)
    assert_problema(r, 504, "fonte-lenta")


def test_pagina_html_503(pedir, fonte):
    fonte.falhar(IBGE, "202410", 1, resposta_fonte(fixture="pagina-html-503.html", status=503))
    r = pedir("GET", MES, ROTA_MES)
    sem_corpo_da_fonte(assert_problema(r, 502, "fonte-indisponivel"))


# --- cópia vencida ---


def test_copia_vencida_com_a_fonte_fora(pedir, fonte, relogio):
    fonte.mes(IBGE, "202410", JP)
    primeira = pedir("GET", MES, ROTA_MES).json()
    relogio.avancar(25 * 3600)
    fonte.falhar(IBGE, "202410", 1, fora_do_ar)
    r = pedir("GET", MES, ROTA_MES)
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["meta"]["desatualizado"] is True
    assert corpo["meta"]["coletado_em"] == primeira["meta"]["coletado_em"]
    assert all(c["desatualizado"] for c in corpo["meta"]["consultas"])
    assert corpo["dados"] == primeira["dados"]


# --- resposta fora do formato ---


def test_lixo_da_fonte(pedir, fonte):
    fonte.falhar(IBGE, "202410", 1, resposta_fonte(fixture="transferencias-nao-lista.json"))
    r = pedir("GET", MES, ROTA_MES)
    corpo = assert_problema(r, 502, "resposta-inesperada-da-fonte")
    assert "dados" not in corpo and "total" not in r.text
    assert fonte.consultas_transf() == 1  # sem nova tentativa
    sem_corpo_da_fonte(corpo)


def test_falha_na_pagina_3_de_11(pedir, fonte):
    fonte.mes(IBGE, "202410", JP)
    fonte.falhar(IBGE, "202410", 3, resposta_fonte(fixture="transferencias-nao-lista.json"))
    r = pedir("GET", MES, ROTA_MES)
    corpo = assert_problema(r, 502, "resposta-inesperada-da-fonte")
    assert "página 3" in corpo["detail"]
    assert fonte.consultas_transf() == 3

    # nada foi guardado: com a fonte de volta, o mês é lido inteiro de novo
    del fonte.falhas[(IBGE, "202410", 3)]
    r = pedir("GET", MES, ROTA_MES)
    assert r.status_code == 200
    assert len(r.json()["dados"]["itens"]) == len(JP)
    assert fonte.consultas_transf() == 3 + 11


# --- tarefa ---


def test_tarefa_com_mes_falhando(pedir, fonte):
    fonte.mes(IBGE, "202408", JP[:10])
    fonte.falhar(IBGE, "202409", 1, fora_do_ar)
    fonte.mes(IBGE, "202410", JP[:10])
    r = pedir("POST", "/v1/tarefas", json={"dados": "transferencias", "codigo_ibge": IBGE, "inicio": "2024-08", "fim": "2024-10"})
    final = esperar_tarefa(pedir, r.json()["dados"]["id"]).json()["dados"]
    assert final["estado"] == "falhou", final
    assert final["resultado"] is None
    erro = final["erro"]
    assert erro["type"] == "urn:brasil-aberto:problema:fonte-indisponivel"
    assert "2024-09" in erro["detail"]
    assert final["meses_obtidos"] == 1


def test_tarefa_com_copia_vencida(pedir, fonte, relogio):
    fonte.mes(IBGE, "202408", JP[:10])
    fonte.mes(IBGE, "202409", JP[10:30])
    fonte.mes(IBGE, "202410", JP[30:40])
    guardado = pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-09", ROTA_MES).json()
    relogio.avancar(25 * 3600)
    fonte.falhar(IBGE, "202409", 1, fora_do_ar)

    r = pedir("POST", "/v1/tarefas", json={"dados": "transferencias", "codigo_ibge": IBGE, "inicio": "2024-08", "fim": "2024-10"})
    final = esperar_tarefa(pedir, r.json()["dados"]["id"]).json()["dados"]
    assert final["estado"] == "concluida", final
    serie = final["resultado"]
    assert serie["meses_desatualizados"] == 1
    setembro = serie["meses"][1]
    assert setembro["mes"] == "2024-09"
    assert setembro["meta"]["desatualizado"] is True
    assert setembro["meta"]["coletado_em"] == guardado["meta"]["coletado_em"]
    assert [m["meta"]["desatualizado"] for m in serie["meses"]] == [False, True, False]


def test_tarefa_com_item_fora_do_formato_diz_o_mes(pedir, fonte):
    fonte.mes(IBGE, "202405", JP[:10])
    fonte.mes(IBGE, "202406", [dict(JP[0], valor="1,2,3")])
    r = pedir("POST", "/v1/tarefas", json={"dados": "transferencias", "codigo_ibge": IBGE, "inicio": "2024-05", "fim": "2024-06"})
    final = esperar_tarefa(pedir, r.json()["dados"]["id"]).json()["dados"]
    assert final["estado"] == "falhou", final
    assert final["erro"]["type"] == "urn:brasil-aberto:problema:resposta-inesperada-da-fonte"
    assert f"transferências de {IBGE} em 2024-06" in final["erro"]["detail"]


def test_mes_com_item_fora_do_formato_diz_o_mes(pedir, fonte):
    fonte.mes(IBGE, "202410", [dict(JP[0], valor="1,2,3")])
    r = pedir("GET", MES, ROTA_MES)
    corpo = assert_problema(r, 502, "resposta-inesperada-da-fonte")
    assert f"transferências de {IBGE} em 2024-10" in corpo["detail"]


# --- consulta única por mês ---


def _segurar_a_pagina_1(fonte, resposta):
    """Prende a página 1 até todos os pedidos chegarem; depois responde `resposta()` (ou a página normal)."""
    liberar = threading.Event()
    normal = fonte._transferencias

    async def _segurar(request):
        await asyncio.to_thread(liberar.wait, 5)
        return resposta() if resposta else normal_sem_falha(request)

    def normal_sem_falha(request):
        falha = fonte.falhas.pop((IBGE, "202410", 1))
        try:
            return normal(request)
        finally:
            fonte.falhas[(IBGE, "202410", 1)] = falha

    fonte.falhar(IBGE, "202410", 1, _segurar)
    return liberar


def _dez_pedidos_ao_mesmo_tempo(pedir, liberar):
    with ThreadPoolExecutor(max_workers=10) as executor:
        futuros = [executor.submit(pedir, "GET", MES, ROTA_MES) for _ in range(10)]
        time.sleep(0.3)  # os 10 chegam enquanto a página 1 está presa
        liberar.set()
        return [f.result() for f in futuros]


def test_consulta_unica_por_mes(pedir, fonte):
    fonte.mes(IBGE, "202410", JP)
    liberar = _segurar_a_pagina_1(fonte, None)
    respostas = _dez_pedidos_ao_mesmo_tempo(pedir, liberar)
    assert [r.status_code for r in respostas] == [200] * 10
    assert len({r.json()["meta"]["coletado_em"] for r in respostas}) == 1
    assert fonte.consultas_transf() == 11  # uma sequência de páginas só


def test_consulta_unica_por_mes_quando_falha(pedir, fonte):
    liberar = _segurar_a_pagina_1(fonte, lambda: resposta_fonte(fixture="transferencias-nao-lista.json"))
    respostas = _dez_pedidos_ao_mesmo_tempo(pedir, liberar)
    for r in respostas:
        sem_corpo_da_fonte(assert_problema(r, 502, "resposta-inesperada-da-fonte"))
    assert fonte.consultas_transf() == 1
