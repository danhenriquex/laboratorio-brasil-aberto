"""US2: um período como tarefa, acompanhada até a série ficar pronta."""

import time
import uuid
from decimal import Decimal

import pytest

from tests.conftest import fixture_json
from tests.integration.conftest import assert_problema, presa

ROTA_MES = "/v1/municipios/{codigo_ibge}/transferencias/{mes}"
CORPO = {"dados": "transferencias", "codigo_ibge": "2507507", "inicio": "2024-05", "fim": "2024-10"}


def esperar_tarefa(pedir, id_, estados=("concluida", "falhou"), tentativas=3000):
    for _ in range(tentativas):
        r = pedir("GET", f"/v1/tarefas/{id_}", "/v1/tarefas/{id}")
        if r.json()["dados"]["estado"] in estados:
            return r
        time.sleep(0.001)
    raise AssertionError(f"a tarefa não chegou a {estados}: {r.json()['dados']}")


def preparar_meses(fonte):
    jp = fixture_json("transferencias-jp-202410.json")
    fonte.mes("2507507", "202405", jp[:40])
    fonte.mes("2507507", "202406", jp[40:41])
    # 2024-07 sem transferências publicadas
    fonte.mes("2507507", "202408", jp[41:100])
    fonte.mes("2507507", "202409", jp[100:130])
    fonte.mes("2507507", "202410", jp)


def test_tarefa_ate_a_serie(pedir, fonte, mock_fonte):
    preparar_meses(fonte)
    r = pedir("POST", "/v1/tarefas", json=CORPO)
    assert r.status_code == 202
    tarefa = r.json()["dados"]
    assert r.headers["Location"] == f"/v1/tarefas/{tarefa['id']}"
    assert tarefa["estado"] in ("na_fila", "em_andamento") and tarefa["meses_total"] == 6

    final = esperar_tarefa(pedir, tarefa["id"]).json()["dados"]
    assert final["estado"] == "concluida", final
    serie = final["resultado"]
    assert [m["mes"] for m in serie["meses"]] == ["2024-05", "2024-06", "2024-07", "2024-08", "2024-09", "2024-10"]
    assert serie["total"] == str(sum(Decimal(m["total"]) for m in serie["meses"]))
    assert serie["meses_desatualizados"] == 0
    assert serie["meses"][2]["publicado"] is False and serie["meses"][2]["total"] == "0.00"

    consultas = len(mock_fonte.calls)
    for mes in serie["meses"]:
        isolado = pedir("GET", f"/v1/municipios/2507507/transferencias/{mes['mes']}", ROTA_MES).json()
        assert {k: v for k, v in mes.items() if k != "meta"} == isolado["dados"]
        assert mes["meta"]["coletado_em"] == isolado["meta"]["coletado_em"]
    assert len(mock_fonte.calls) == consultas  # os meses da tarefa ficaram guardados


def test_pedido_igual_devolve_a_mesma(pedir, fonte, criar_cliente):
    preparar_meses(fonte)
    primeira = pedir("POST", "/v1/tarefas", json=CORPO)
    segunda = pedir("POST", "/v1/tarefas", json=CORPO)
    if segunda.json()["dados"]["estado"] in ("na_fila", "em_andamento"):
        assert segunda.status_code == 200
        assert segunda.json()["dados"]["id"] == primeira.json()["dados"]["id"]
        assert segunda.headers["Location"] == primeira.headers["Location"]


def test_acompanhar_nao_consulta_a_fonte(pedir, fonte, mock_fonte):
    preparar_meses(fonte)
    id_ = pedir("POST", "/v1/tarefas", json=CORPO).json()["dados"]["id"]
    esperar_tarefa(pedir, id_)
    consultas = len(mock_fonte.calls)
    for _ in range(5):
        pedir("GET", f"/v1/tarefas/{id_}", "/v1/tarefas/{id}")
    assert len(mock_fonte.calls) == consultas


@pytest.mark.parametrize(
    "corpo, campo",
    [
        ({**CORPO, "inicio": "2024-11"}, "fim"),
        ({**CORPO, "inicio": "2014-10"}, "fim"),
        ({**CORPO, "dados": "x"}, "dados"),
        ({**CORPO, "extra": 1}, "extra"),
        ({**CORPO, "codigo_ibge": "25"}, "codigo_ibge"),
        ({**CORPO, "fim": "2027-01"}, "fim"),
    ],
)
def test_entradas_invalidas(pedir, fonte, mock_fonte, corpo, campo):
    r = pedir("POST", "/v1/tarefas", json=corpo)
    problema = assert_problema(r, 400, "entrada-invalida")
    assert campo in {e["campo"] for e in problema["erros"]}
    assert len(mock_fonte.calls) == 0


def test_periodo_acima_do_maximo_cita_o_maximo(pedir, fonte):
    r = pedir("POST", "/v1/tarefas", json={**CORPO, "inicio": "2014-10"})
    assert "120" in r.json()["detail"]


@pytest.mark.parametrize("conteudo", [b"{nao e json", b"[]", b"null"])
def test_corpo_que_nao_e_objeto(cliente, conteudo):
    r = cliente.post("/v1/tarefas", content=conteudo, headers={"Content-Type": "application/json"})
    assert_problema(r, 400, "entrada-invalida")


def test_tarefa_desconhecida(pedir):
    assert_problema(pedir("GET", f"/v1/tarefas/{uuid.uuid4()}", "/v1/tarefas/{id}"), 404, "nao-encontrado")
    assert_problema(pedir("GET", "/v1/tarefas/abc", "/v1/tarefas/{id}"), 400, "entrada-invalida")


def test_maximo_de_tarefas(criar_cliente, pedir_em, fonte):
    preparar_meses(fonte)
    fonte.falhar("2507507", "202405", 1, presa)
    with criar_cliente(tarefas_max=1) as c:
        pedir = pedir_em(c)
        pedir("POST", "/v1/tarefas", json=CORPO)
        r = pedir("POST", "/v1/tarefas", json={**CORPO, "fim": "2024-09"})
        assert_problema(r, 503, "servico-no-limite")
        assert int(r.headers["Retry-After"]) >= 1


def test_so_os_meses_que_faltam(pedir, fonte):
    preparar_meses(fonte)
    pedir("GET", "/v1/municipios/2507507/transferencias/2024-10", ROTA_MES)
    pedir("GET", "/v1/municipios/2507507/transferencias/2024-09", ROTA_MES)
    antes = fonte.consultas_transf()
    id_ = pedir("POST", "/v1/tarefas", json=CORPO).json()["dados"]["id"]
    esperar_tarefa(pedir, id_)
    paginas_dos_que_faltavam = 3 + 1 + 1 + 7  # 2024-05 (40), 06 (1), 07 (0), 08 (59: ondas 1, 2-3, 4-7)
    assert fonte.consultas_transf() - antes == paginas_dos_que_faltavam


def test_tudo_guardado_nasce_concluida(pedir, fonte):
    preparar_meses(fonte)
    for mes in ("2024-09", "2024-10"):
        pedir("GET", f"/v1/municipios/2507507/transferencias/{mes}", ROTA_MES)
    r = pedir("POST", "/v1/tarefas", json={**CORPO, "inicio": "2024-09"})
    assert r.status_code == 202
    assert r.json()["dados"]["estado"] == "concluida"
    assert len(r.json()["dados"]["resultado"]["meses"]) == 2
