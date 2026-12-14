"""Cliente da API de dados do Portal (research.md, R3, R10 e R13)."""

import asyncio
from decimal import Decimal

import httpx
import pytest
import respx

from portal_transparencia.chave import Chave
from portal_transparencia.config import Configuracao
from portal_transparencia.erros import (
    CredenciaisRecusadas,
    FonteIndisponivel,
    FonteLenta,
    RespostaInesperada,
    ServicoNaoConfigurado,
)
from portal_transparencia.fonte_transparencia import ClienteTransparencia
from tests.conftest import CANARIO, PORTAL, fixture_json, paginas, resposta_fonte

TRANSF = PORTAL + "/despesas/transferencias"


def cliente(relogio, **config):
    config.setdefault("chave", Chave(CANARIO))
    return ClienteTransparencia(Configuracao(**config), relogio)


def servir_paginas(roteador, itens):
    fatias = paginas(itens)
    pedidos = []

    def responder(request):
        pedidos.append(request)
        pagina = int(request.url.params["pagina"])
        return resposta_fonte(fatias[pagina - 1] if pagina <= len(fatias) else [])

    roteador.get(TRANSF).mock(side_effect=responder)
    return pedidos


def rodar(coro):
    return asyncio.run(coro)


@pytest.fixture
def fonte():
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as roteador:
        yield roteador


# --- pedido ---


def test_cabecalho_da_chave_e_url_sem_a_chave(fonte, relogio):
    pedidos = servir_paginas(fonte, fixture_json("transferencias-peq-202410.json"))
    itens, consultas = rodar(cliente(relogio).transferencias("3166600", "202410"))
    assert len(itens) == 20
    for pedido in pedidos:
        assert pedido.headers["chave-api-dados"] == CANARIO
        assert pedido.headers["accept"] == "application/json"
        assert CANARIO not in str(pedido.url)
    assert all(CANARIO not in c.url_fonte for c in consultas)


def test_mes_de_joao_pessoa_em_11_paginas(fonte, relogio):
    pedidos = servir_paginas(fonte, fixture_json("transferencias-jp-202410.json"))
    itens, consultas = rodar(cliente(relogio).transferencias("2507507", "202410"))
    assert len(pedidos) == 11 and len(consultas) == 11
    assert len(itens) == 164 and len({i["id"] for i in itens}) == 164
    assert [int(p.url.params["pagina"]) for p in pedidos] == list(range(1, 12))
    assert dict(pedidos[0].url.params) == {"mesAno": "202410", "codigoIbge": "2507507", "pagina": "1"}
    assert consultas[0].url_fonte == TRANSF + "?mesAno=202410&codigoIbge=2507507&pagina=1"
    assert consultas[0].coletado_em == relogio.agora()


def test_serra_da_saudade_em_2_paginas(fonte, relogio):
    pedidos = servir_paginas(fonte, fixture_json("transferencias-peq-202410.json"))
    itens, consultas = rodar(cliente(relogio).transferencias("3166600", "202410"))
    assert len(itens) == 20
    assert len(consultas) == 2  # só as páginas do mês entram na procedência
    assert len(pedidos) == 3  # ondas 1 e 2-3: a página 3 foi pedida e descartada


def test_multiplo_de_15_termina_na_pagina_vazia(fonte, relogio):
    pedidos = servir_paginas(fonte, fixture_json("transferencias-jp-202410.json")[:30])
    itens, _ = rodar(cliente(relogio).transferencias("2507507", "202410"))
    assert len(pedidos) == 3 and len(itens) == 30


def test_mes_vazio_em_1_consulta(fonte, relogio):
    pedidos = servir_paginas(fonte, [])
    itens, consultas = rodar(cliente(relogio).transferencias("2507507", "202612"))
    assert (itens, len(pedidos), len(consultas)) == ([], 1, 1)


def test_beneficio_so_a_pagina_1_com_decimal(fonte, relogio):
    rota = fonte.get(PORTAL + "/novo-bolsa-familia-por-municipio").mock(
        return_value=resposta_fonte(fixture="beneficio-novo-bolsa-familia-jp-202410.json")
    )
    linhas, consultas = rodar(cliente(relogio).beneficio("/novo-bolsa-familia-por-municipio", "2507507", "202410"))
    assert rota.call_count == 1
    assert dict(rota.calls[0].request.url.params) == {"mesAno": "202410", "codigoIbge": "2507507", "pagina": "1"}
    assert linhas[0]["valor"] == Decimal("53530147.0")
    assert isinstance(linhas[0]["valor"], Decimal)
    assert len(consultas) == 1


def test_tipos(fonte, relogio):
    fonte.get(PORTAL + "/despesas/tipo-transferencia").mock(return_value=resposta_fonte(fixture="tipos-transferencia.json"))
    tipos, consultas = rodar(cliente(relogio).tipos())
    assert [t["id"] for t in tipos] == [1, 2]
    assert consultas[0].url_fonte == PORTAL + "/despesas/tipo-transferencia"


# --- sem chave ---


def test_sem_chave_nao_consulta(fonte, relogio):
    rota = fonte.get(TRANSF).mock(return_value=resposta_fonte([]))
    with pytest.raises(ServicoNaoConfigurado):
        rodar(cliente(relogio, chave=None).transferencias("2507507", "202410"))
    assert rota.call_count == 0


# --- classificação de falhas (R13) ---


def falha(fonte, relogio, resposta):
    fonte.get(TRANSF).mock(side_effect=[resposta] if not callable(resposta) else resposta)
    with pytest.raises(Exception) as erro:
        rodar(cliente(relogio).transferencias("2507507", "202410"))
    return erro.value


@pytest.mark.parametrize(
    "resposta, tipo",
    [
        (resposta_fonte(fixture="erro-mes-invalido-400.json", status=400), RespostaInesperada),
        (resposta_fonte(fixture="erro-chave-errada-401.json", status=401), CredenciaisRecusadas),
        (resposta_fonte(fixture="erro-sem-chave-401.txt", status=401), CredenciaisRecusadas),
        (resposta_fonte({"x": 1}, status=403), CredenciaisRecusadas),
        (resposta_fonte({"x": 1}, status=404), RespostaInesperada),
        (resposta_fonte({"x": 1}, status=418), RespostaInesperada),
        (resposta_fonte(fixture="transferencias-nao-lista.json"), RespostaInesperada),
        (httpx.Response(200, content=b"{nao e json"), RespostaInesperada),
    ],
)
def test_falhas_que_nao_tentam_de_novo(fonte, relogio, resposta, tipo):
    assert isinstance(falha(fonte, relogio, resposta), tipo)


@pytest.mark.parametrize(
    "resposta, motivo",
    [
        (resposta_fonte({}, status=429), "limite"),
        (resposta_fonte({}, status=500), "5xx"),
        (resposta_fonte({}, status=502), "5xx"),
        (resposta_fonte(fixture="pagina-html-503.html", status=503), "5xx"),
        (httpx.ConnectError("recusada"), "conexao"),
    ],
)
def test_fonte_indisponivel_com_motivo(fonte, relogio, resposta, motivo):
    erro = falha(fonte, relogio, resposta)
    assert isinstance(erro, FonteIndisponivel)
    assert erro.motivo == motivo


def test_retry_after_lido(fonte, relogio):
    erro = falha(fonte, relogio, resposta_fonte({}, status=429, headers={"Retry-After": "7"}))
    assert erro.retry_after == 7


def test_retry_after_ilegivel_ignorado(fonte, relogio):
    erro = falha(fonte, relogio, resposta_fonte({}, status=503, headers={"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}))
    assert erro.retry_after is None


def test_tempo_esgotado(fonte, relogio):
    erro = falha(fonte, relogio, httpx.ReadTimeout("lenta"))
    assert isinstance(erro, FonteLenta) and erro.motivo == "tempo"


def test_falha_numa_pagina_do_meio_falha_o_mes(fonte, relogio):
    fatias = paginas(fixture_json("transferencias-jp-202410.json"))

    def responder(request):
        pagina = int(request.url.params["pagina"])
        return resposta_fonte({}, status=500) if pagina == 3 else resposta_fonte(fatias[pagina - 1])

    erro = falha(fonte, relogio, responder)
    assert isinstance(erro, FonteIndisponivel)
    assert "página 3" in erro.detalhe


def test_mensagem_nunca_repassa_o_corpo_nem_a_chave(fonte, relogio):
    erro = falha(fonte, relogio, resposta_fonte(fixture="erro-ecoando-chave-500.json", status=500))
    assert CANARIO not in erro.detalhe and "validar" not in erro.detalhe
    erro = falha(fonte, relogio, resposta_fonte(fixture="erro-chave-errada-401.json", status=401))
    assert "inválida!" not in erro.detalhe


# --- consultas simultâneas ---


def test_semaforo_limita_as_consultas_em_andamento(fonte, relogio):
    em_andamento = 0
    maximo = 0

    async def responder(request):
        nonlocal em_andamento, maximo
        em_andamento += 1
        maximo = max(maximo, em_andamento)
        await asyncio.sleep(0.02)
        em_andamento -= 1
        return resposta_fonte([])

    fonte.get(PORTAL + "/bpc-por-municipio").mock(side_effect=responder)

    async def cenario():
        c = cliente(relogio, consultas_paralelas=2)
        await asyncio.gather(*(c.beneficio("/bpc-por-municipio", "2507507", "202410") for _ in range(5)))

    rodar(cenario())
    assert maximo == 2


# --- observador (US7) ---


def test_ondas_crescem_ate_consultas_paralelas(fonte, relogio):
    pedidos = servir_paginas(fonte, fixture_json("transferencias-sp-202410.json"))  # 147 itens: 10 páginas
    itens, consultas = rodar(cliente(relogio).transferencias("3550308", "202410"))
    assert [i["id"] for i in itens] == [i["id"] for i in fixture_json("transferencias-sp-202410.json")]  # em ordem
    assert [c.url_fonte.rsplit("=", 1)[1] for c in consultas] == [str(p) for p in range(1, 11)]
    assert len(pedidos) == 11  # ondas 1, 2-3, 4-7, 8-11: a página 11 foi descartada


def test_falha_numa_pagina_alem_do_fim_e_ignorada(fonte, relogio):
    itens = fixture_json("transferencias-peq-202410.json")  # 20 itens: o mês acaba na página 2

    def responder(request):
        pagina = int(request.url.params["pagina"])
        if pagina == 3:
            return resposta_fonte({"erro": "x"}, status=500)
        return resposta_fonte(paginas(itens)[pagina - 1])

    fonte.get(TRANSF).mock(side_effect=responder)
    lidos, consultas = rodar(cliente(relogio).transferencias("3166600", "202410"))
    assert len(lidos) == 20 and len(consultas) == 2


def test_observador_recebe_cada_consulta(fonte, relogio):
    servir_paginas(fonte, fixture_json("transferencias-peq-202410.json"))
    vistos = []

    class Observador:
        def consulta(self, recurso, resultado, segundos):
            vistos.append((recurso, resultado))

    c = ClienteTransparencia(Configuracao(chave=Chave(CANARIO)), relogio, observador=Observador())
    rodar(c.transferencias("3166600", "202410"))
    assert vistos == [("transferencias", "ok")] * 3  # a página descartada também foi uma consulta real
