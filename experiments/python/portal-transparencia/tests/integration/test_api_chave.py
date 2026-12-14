"""US4: a chave nunca aparece, e a falta e a recusa dela têm erros próprios (FR-019 a FR-022, SC-004)."""

import logging

import pytest

from tests.conftest import CANARIO, fixture_json, ler_fixture, resposta_fonte
from tests.integration.conftest import assert_problema
from tests.integration.test_api_tarefas import esperar_tarefa

IBGE = "2507507"
ROTA_MES = "/v1/municipios/{codigo_ibge}/transferencias/{mes}"
MES = f"/v1/municipios/{IBGE}/transferencias/2024-10"
JP = fixture_json("transferencias-jp-202410.json")
TRECHOS = {CANARIO[i : i + 8] for i in range(len(CANARIO) - 7)}


def sem_canario(texto: str, onde: str) -> None:
    achados = sorted(t for t in TRECHOS if t in texto)
    assert not achados, f"trecho da chave em {onde}: {achados}"


def resposta_sem_canario(r) -> None:
    sem_canario(r.text, f"corpo de {r.request.method} {r.request.url}")
    for nome, valor in r.headers.items():
        sem_canario(f"{nome}: {valor}", f"cabeçalho de {r.request.url}")


# --- sem chave ---


def test_sem_chave(criar_cliente, pedir_em, mock_fonte):
    with criar_cliente(chave=None) as c:
        pedir = pedir_em(c)
        r = pedir("GET", MES, ROTA_MES)
        assert_problema(r, 503, "servico-nao-configurado")
        saude = pedir("GET", "/health").json()
        assert saude == {"status": "ok", "chave_configurada": False}
        r = pedir("POST", "/v1/tarefas", json={"dados": "transferencias", "codigo_ibge": IBGE, "inicio": "2024-05", "fim": "2024-10"})
        assert_problema(r, 503, "servico-nao-configurado")
    assert len(mock_fonte.calls) == 0


# --- chave recusada ---


@pytest.mark.parametrize(
    "resposta, trecho_do_corpo",
    [
        (lambda: resposta_fonte(fixture="erro-chave-errada-401.json", status=401), "inválida"),
        (lambda: resposta_fonte(fixture="erro-sem-chave-401.txt", status=401), "cadastrar-email"),
        (lambda: resposta_fonte({"Erro na API": "Acesso negado"}, status=403), "negado"),
    ],
    ids=["401", "401-iso-8859-1", "403"],
)
def test_chave_recusada(pedir, fonte, resposta, trecho_do_corpo):
    fonte.falhar(IBGE, "202410", 1, resposta())
    r = pedir("GET", MES, ROTA_MES)
    corpo = assert_problema(r, 502, "credenciais-recusadas")
    assert fonte.consultas_transf() == 1
    assert trecho_do_corpo not in corpo["detail"]
    assert "Erro na API" not in r.text


# --- cópia guardada (US4, cenário 4) ---


def _guardar_o_mes(pedir, fonte):
    fonte.mes(IBGE, "202410", JP[:10])
    primeira = pedir("GET", MES, ROTA_MES)
    assert primeira.status_code == 200
    return primeira.json()


def _sem_chave(cliente):
    cliente.app.state.cliente._chave = None


def _chave_recusada(cliente, fonte):
    fonte.falhar(IBGE, "202410", 1, resposta_fonte(fixture="erro-chave-errada-401.json", status=401))


@pytest.mark.parametrize("caso", ["sem chave", "recusada"])
def test_copia_valida_sem_chave_ou_recusada(cliente, pedir, fonte, caso):
    primeira = _guardar_o_mes(pedir, fonte)
    _sem_chave(cliente) if caso == "sem chave" else _chave_recusada(cliente, fonte)
    consultas = fonte.consultas_transf()
    r = pedir("GET", MES, ROTA_MES)
    assert r.status_code == 200, r.text
    assert r.json() == primeira
    assert fonte.consultas_transf() == consultas


@pytest.mark.parametrize("caso", ["sem chave", "recusada"])
def test_copia_vencida_sem_chave_ou_recusada(cliente, pedir, fonte, relogio, caso):
    primeira = _guardar_o_mes(pedir, fonte)
    _sem_chave(cliente) if caso == "sem chave" else _chave_recusada(cliente, fonte)
    relogio.avancar(86400 + 1)
    r = pedir("GET", MES, ROTA_MES)
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["meta"]["desatualizado"] is True
    assert corpo["dados"] == primeira["dados"]
    assert corpo["meta"]["coletado_em"] == primeira["meta"]["coletado_em"]


# --- eco da chave ---


def test_erro_que_ecoa_a_chave(pedir, fonte, caplog):
    caplog.set_level(logging.DEBUG)
    assert CANARIO.encode() in ler_fixture("erro-ecoando-chave-500.json")  # a fixture ecoa mesmo a chave
    fonte.falhar(IBGE, "202410", 1, resposta_fonte(fixture="erro-ecoando-chave-500.json", status=500))
    r = pedir("GET", MES, ROTA_MES)
    assert_problema(r, 502, "fonte-indisponivel")
    resposta_sem_canario(r)
    sem_canario(caplog.text, "registro")


# --- varredura (SC-004) ---


def test_varredura_de_todas_as_rotas(criar_cliente, pedir_em, fonte, caplog):
    caplog.set_level(logging.DEBUG)
    fonte.mes(IBGE, "202410", JP)
    fonte.mes(IBGE, "202409", JP[:20])
    fonte.falhar(IBGE, "202401", 1, resposta_fonte(fixture="erro-chave-errada-401.json", status=401))
    fonte.falhar(IBGE, "202402", 1, resposta_fonte([], status=429, headers={"Retry-After": "1"}))
    fonte.falhar(IBGE, "202403", 1, resposta_fonte(fixture="erro-ecoando-chave-500.json", status=500))
    fonte.falhar(IBGE, "202404", 1, resposta_fonte(fixture="erro-mes-invalido-400.json", status=400))

    respostas = []
    with criar_cliente() as c:
        pedir = pedir_em(c)
        respostas.append(pedir("GET", "/health"))
        respostas.append(pedir("GET", MES, ROTA_MES))  # sucesso
        respostas.append(pedir("GET", f"/v1/municipios/{IBGE}/transferencias/2024-08", ROTA_MES))  # vazio
        respostas.append(pedir("GET", f"/v1/municipios/123/transferencias/2024-13", ROTA_MES))  # erro de entrada
        for mes in ("2024-01", "2024-02", "2024-03", "2024-04"):  # 401, 429, 500, 400
            respostas.append(pedir("GET", f"/v1/municipios/{IBGE}/transferencias/{mes}", ROTA_MES))
        respostas.append(c.get("/nao-existe"))

        concluida = pedir("POST", "/v1/tarefas", json={"dados": "transferencias", "codigo_ibge": IBGE, "inicio": "2024-08", "fim": "2024-10"})
        respostas.append(concluida)
        respostas.append(esperar_tarefa(pedir, concluida.json()["dados"]["id"]))
        falha = pedir("POST", "/v1/tarefas", json={"dados": "transferencias", "codigo_ibge": IBGE, "inicio": "2024-03", "fim": "2024-03"})
        respostas.append(falha)
        final = esperar_tarefa(pedir, falha.json()["dados"]["id"])
        assert final.json()["dados"]["estado"] == "falhou"
        respostas.append(final)
        respostas.append(c.get("/metrics"))

    assert [r.status_code for r in respostas[1:9]] == [200, 200, 400, 502, 502, 502, 502, 404]
    for r in respostas:
        resposta_sem_canario(r)
    sem_canario(caplog.text, "registro")
    for registro in caplog.records:
        sem_canario(repr(registro.args), f"argumentos do registro {registro.name}")
