"""US3: o serviço respeita o limite da fonte sob carga, tenta de novo nas falhas passageiras e dá prioridade ao
pedido interativo (FR-013 a FR-018, SC-003, SC-003b)."""

import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from tests.conftest import fixture_json, resposta_fonte
from tests.integration.conftest import assert_problema, presa
from tests.integration.test_api_tarefas import esperar_tarefa

IBGE = "2507507"
ROTA_MES = "/v1/municipios/{codigo_ibge}/transferencias/{mes}"
JP = fixture_json("transferencias-jp-202410.json")


def maximo_em_janela(instantes, janela=60.0):
    """O maior número de consultas em qualquer janela semiaberta (t - 60, t]."""
    return max((sum(1 for x in instantes if t - janela < x <= t) for t in instantes), default=0)


def consultas_do_mes(fonte, mes_fonte):
    return sum(1 for c in fonte.rota_transf.calls if c.request.url.params["mesAno"] == mes_fonte)


def em_sequencia(*respostas):
    """Uma falha que responde em ordem e, depois da última, deixa a página normal (devolve None → página do mês)."""
    fila = list(respostas)

    def _responder(request):
        return fila.pop(0) if fila else None

    return _responder


def preparar_falha(fonte, mes_fonte, *respostas):
    responder = em_sequencia(*respostas)
    normal = fonte._transferencias

    def _falha(request):
        resposta = responder(request)
        if resposta is not None:
            return resposta
        del fonte.falhas[(IBGE, mes_fonte, 1)]
        return normal(request)

    fonte.falhar(IBGE, mes_fonte, 1, _falha)


def esperar(condicao, tentativas=5000):
    for _ in range(tentativas):
        if condicao():
            return
        time.sleep(0.001)
    raise AssertionError("a condição não chegou a valer")


# --- limite sob carga (SC-003) ---


def test_limite_sob_carga(criar_cliente, pedir_em, fonte, relogio):
    interativos = [f"2023-0{i}" for i in range(1, 6)]
    tarefa = [f"2024-{m:02d}" for m in range(1, 13)]
    for i, mes in enumerate(interativos + tarefa):
        fonte.mes(IBGE, mes.replace("-", ""), JP[i : i + 20])  # 2 páginas por mês

    with criar_cliente(limite_por_minuto=20, prazo_s=600) as c:
        pedir = pedir_em(c)
        id_ = pedir(
            "POST", "/v1/tarefas", json={"dados": "transferencias", "codigo_ibge": IBGE, "inicio": "2024-01", "fim": "2024-12"}
        ).json()["dados"]["id"]
        with ThreadPoolExecutor(max_workers=5) as executor:
            respostas = list(
                executor.map(lambda mes: pedir("GET", f"/v1/municipios/{IBGE}/transferencias/{mes}", ROTA_MES), interativos)
            )
        final = esperar_tarefa(pedir, id_).json()["dados"]

    assert len(fonte.instantes) == 1 + 3 * 17  # tipos + 3 consultas por mês (2 páginas e 1 descartada)
    assert maximo_em_janela(fonte.instantes) <= 20
    for i, (mes, r) in enumerate(zip(interativos, respostas)):
        assert r.status_code == 200, r.text
        dados = r.json()["dados"]
        assert dados["mes"] == mes and len(dados["itens"]) == 20
    assert final["estado"] == "concluida", final
    assert [m["mes"] for m in final["resultado"]["meses"]] == tarefa
    assert all(sum(t["itens"] for t in m["por_tipo"]) == 20 for m in final["resultado"]["meses"])


# --- novas tentativas (FR-015 a FR-017) ---


def test_429_passageiro(pedir, fonte):
    fonte.mes(IBGE, "202410", JP[:10])
    preparar_falha(fonte, "202410", resposta_fonte([], status=429))
    r = pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-10", ROTA_MES)
    assert r.status_code == 200, r.text
    assert len(r.json()["dados"]["itens"]) == 10
    assert fonte.consultas_transf() == 2  # 1 nova tentativa


def test_429_permanente(pedir, fonte, relogio):
    fonte.falhar(IBGE, "202410", 1, resposta_fonte([], status=429))
    inicio = relogio.monotonic()
    r = pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-10", ROTA_MES)
    assert_problema(r, 502, "fonte-indisponivel")
    assert fonte.consultas_transf() == 3  # a primeira e 2 novas tentativas
    assert relogio.monotonic() - inicio <= 10  # dentro do prazo (PRAZO_S)


def test_retry_after_respeitado(pedir, fonte, relogio):
    fonte.mes(IBGE, "202410", JP[:10])
    instantes = []
    falhou = []

    def _responder(request):
        instantes.append(relogio.monotonic())
        if not falhou:
            falhou.append(True)
            return resposta_fonte([], status=429, headers={"Retry-After": "3"})
        return resposta_fonte(JP[:10])

    fonte.falhar(IBGE, "202410", 1, _responder)
    r = pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-10", ROTA_MES)
    assert r.status_code == 200, r.text
    assert len(instantes) == 2
    assert instantes[1] - instantes[0] >= 3


def test_401_uma_consulta_so(pedir, fonte):
    fonte.falhar(IBGE, "202410", 1, resposta_fonte(fixture="erro-chave-errada-401.json", status=401))
    r = pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-10", ROTA_MES)
    assert_problema(r, 502, "credenciais-recusadas")
    assert fonte.consultas_transf() == 1


def test_400_uma_consulta_so(pedir, fonte):
    fonte.falhar(IBGE, "202410", 1, resposta_fonte(fixture="erro-mes-invalido-400.json", status=400))
    r = pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-10", ROTA_MES)
    assert_problema(r, 502, "resposta-inesperada-da-fonte")
    assert fonte.consultas_transf() == 1


# --- fila cheia (FR-018) ---


def test_fila_cheia_responde_503(criar_cliente, pedir_em, fonte, relogio):
    fonte.mes(IBGE, "202401", JP[:30])  # 3 páginas (15, 15 e a vazia)
    fonte.falhar(IBGE, "202402", 1, presa)  # a 5ª consulta da tarefa fica presa
    with criar_cliente(limite_por_minuto=5, fracao_tarefas=1.0, prazo_s=2) as c:
        pedir = pedir_em(c)
        pedir("POST", "/v1/tarefas", json={"dados": "transferencias", "codigo_ibge": IBGE, "inicio": "2024-01", "fim": "2024-02"})
        esperar(lambda: len(fonte.instantes) == 5)

        r = pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2023-06", ROTA_MES)
        corpo = assert_problema(r, 503, "servico-no-limite")
        assert int(r.headers["Retry-After"]) >= 1
        assert corpo["detail"]

        relogio.avancar(120)
        time.sleep(0.05)
        assert consultas_do_mes(fonte, "202306") == 0  # nenhuma consulta depois do prazo


# --- prioridade do pedido interativo (SC-003b) ---


def test_pedido_interativo_passa_durante_tarefa_longa(criar_cliente, pedir_em, fonte, relogio):
    chegou, liberar = threading.Event(), threading.Event()

    async def segurar(request):
        chegou.set()
        await asyncio.to_thread(liberar.wait, 10)
        return resposta_fonte([])

    # 60 meses de 1 página; o 14º mês prende a tarefa com a cota dela cheia (tipos + 14 meses = 15 = 0,75 × 20)
    fonte.falhar(IBGE, "201902", 1, segurar)
    fonte.mes(IBGE, "202506", JP[:5])
    with criar_cliente(limite_por_minuto=20, prazo_s=5) as c:
        pedir = pedir_em(c)
        id_ = pedir(
            "POST", "/v1/tarefas", json={"dados": "transferencias", "codigo_ibge": IBGE, "inicio": "2018-01", "fim": "2022-12"}
        ).json()["dados"]["id"]
        assert chegou.wait(10)

        r = pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2025-06", ROTA_MES)
        assert r.status_code == 200, r.text
        assert len(r.json()["dados"]["itens"]) == 5
        estado = pedir("GET", f"/v1/tarefas/{id_}", "/v1/tarefas/{id}").json()["dados"]["estado"]
        assert estado == "em_andamento"

        liberar.set()
        final = esperar_tarefa(pedir, id_, tentativas=20000).json()["dados"]

    assert final["estado"] == "concluida", final
    assert final["meses_total"] == 60
    assert maximo_em_janela(fonte.instantes) <= 20
