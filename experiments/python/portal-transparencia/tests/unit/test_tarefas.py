"""Gerenciador de tarefas de período (research.md, R9; data-model.md, Tarefa)."""

import asyncio
import uuid
from datetime import date

import pytest

from portal_transparencia.config import Configuracao
from portal_transparencia.dominio import validar_pedido_tarefa
from portal_transparencia.erros import EntradaInvalida, FonteIndisponivel, NaoEncontrado, ServicoNoLimite
from portal_transparencia.tarefas import GerenciadorTarefas

def pedido(inicio="2024-01", fim="2024-03", dados="transferencias", ibge="2507507"):
    return validar_pedido_tarefa({"dados": dados, "codigo_ibge": ibge, "inicio": inicio, "fim": fim}, date(2026, 12, 13), 120)


def mes_falso(mes, total="10.00", desatualizado=False):
    return {"mes": mes, "total": total, "meta": {"desatualizado": desatualizado}}


class Fonte:
    """`executar_mes` e `mes_guardado` falsos, com registro das chamadas."""

    def __init__(self, relogio):
        self.relogio = relogio
        self.guardados: set[str] = set()
        self.chamadas: list[str] = []
        self.falhar: dict[str, Exception] = {}
        self.espera = 0.0
        self.portao: asyncio.Event | None = None
        self.limites: list = []

    async def executar_mes(self, dados, ibge, mes, limite):
        self.chamadas.append(mes)
        self.limites.append(limite)
        if self.portao is not None:
            await self.portao.wait()
        if self.espera:
            await self.relogio.dormir(self.espera)
        if mes in self.falhar:
            raise self.falhar[mes]
        self.guardados.add(mes)
        return mes_falso(mes)

    def mes_guardado(self, dados, ibge, mes):
        return mes in self.guardados


def gerenciador(relogio, fonte, **config):
    return GerenciadorTarefas(Configuracao(**config), relogio, fonte.executar_mes, fonte.mes_guardado)


def rodar(coro):
    return asyncio.run(coro)


async def ate(condicao, voltas=500):
    for _ in range(voltas):
        if condicao():
            return
        await asyncio.sleep(0)
    raise AssertionError("condição não atingida")


def test_criacao_na_fila(relogio):
    fonte = Fonte(relogio)
    fonte.guardados.add("2024-02")

    async def cenario():
        g = gerenciador(relogio, fonte)
        tarefa, criada = await g.criar(pedido())
        return tarefa.para_dict(), criada

    t, criada = rodar(cenario())
    assert criada is True
    assert uuid.UUID(t["id"]).version == 4
    assert t["estado"] == "na_fila"
    assert (t["meses_total"], t["meses_obtidos"]) == (3, 1)
    assert t["criada_em"] == "2026-12-13T15:00:00.123Z"
    assert (t["iniciada_em"], t["concluida_em"], t["expira_em"], t["resultado"], t["erro"]) == (None,) * 5
    assert (t["dados"], t["codigo_ibge"], t["inicio"], t["fim"]) == ("transferencias", "2507507", "2024-01", "2024-03")


def test_pedido_igual_devolve_a_mesma_tarefa(relogio):
    fonte = Fonte(relogio)

    async def cenario():
        g = gerenciador(relogio, fonte)
        primeira, _ = await g.criar(pedido())
        segunda, criada = await g.criar(pedido())
        outra, criada_outra = await g.criar(pedido(fim="2024-04"))
        return primeira.id, segunda.id, criada, outra.id, criada_outra

    primeira, segunda, criada, outra, criada_outra = rodar(cenario())
    assert primeira == segunda and criada is False
    assert outra != primeira and criada_outra is True


def test_depois_de_concluida_cria_outra(relogio):
    fonte = Fonte(relogio)

    async def cenario():
        g = gerenciador(relogio, fonte)
        await g.iniciar()
        primeira, _ = await g.criar(pedido())
        await ate(lambda: g.obter(primeira.id).estado == "concluida")
        fonte.guardados.clear()
        segunda, criada = await g.criar(pedido())
        await g.parar()
        return primeira.id, segunda.id, criada

    primeira, segunda, criada = rodar(cenario())
    assert primeira != segunda and criada is True


def test_tudo_guardado_nasce_concluida(relogio):
    fonte = Fonte(relogio)
    fonte.guardados.update({"2024-01", "2024-02", "2024-03"})

    async def cenario():
        g = gerenciador(relogio, fonte)
        tarefa, _ = await g.criar(pedido())
        return tarefa.para_dict()

    t = rodar(cenario())
    assert t["estado"] == "concluida"
    assert t["meses_obtidos"] == 3
    assert [m["mes"] for m in t["resultado"]["meses"]] == ["2024-01", "2024-02", "2024-03"]
    assert t["resultado"]["total"] == "30.00"
    assert t["concluida_em"] is not None and t["expira_em"] is not None


def test_maximo_de_tarefas(relogio):
    fonte = Fonte(relogio)

    async def cenario():
        g = gerenciador(relogio, fonte, tarefas_max=2)
        await g.criar(pedido(fim="2024-02"))
        await g.criar(pedido(fim="2024-03"))
        with pytest.raises(ServicoNoLimite) as erro:
            await g.criar(pedido(fim="2024-04"))
        return erro.value, g.contagem()

    erro, contagem = rodar(cenario())
    assert erro.retry_after >= 1
    assert contagem["na_fila"] == 2


def test_execucao_em_ordem_com_estados_e_progresso(relogio):
    fonte = Fonte(relogio)

    async def cenario():
        fonte.portao = asyncio.Event()
        g = gerenciador(relogio, fonte, validade_tarefa_s=3600)
        await g.iniciar()
        a, _ = await g.criar(pedido("2024-01", "2024-03"))
        b, _ = await g.criar(pedido("2023-01", "2023-02"))
        await ate(lambda: g.obter(a.id).estado == "em_andamento")
        estados = (g.obter(a.id).estado, g.obter(b.id).estado, g.obter(a.id).para_dict()["iniciada_em"])
        fonte.portao.set()
        await ate(lambda: g.obter(b.id).estado == "concluida")
        resultado = (g.obter(a.id).para_dict(), g.obter(b.id).para_dict())
        await g.parar()
        return estados, resultado

    (estado_a, estado_b, iniciada), (a, b) = rodar(cenario())
    assert (estado_a, estado_b) == ("em_andamento", "na_fila") and iniciada is not None
    assert fonte.chamadas == ["2024-01", "2024-02", "2024-03", "2023-01", "2023-02"]
    assert a["estado"] == "concluida" and a["meses_obtidos"] == 3
    assert a["resultado"]["dados"] == "transferencias" and a["resultado"]["meses_desatualizados"] == 0
    assert a["expira_em"] == "2026-12-13T16:00:00.123Z"


def test_limite_da_tarefa_passado_aos_meses(relogio):
    fonte = Fonte(relogio)

    async def cenario():
        g = gerenciador(relogio, fonte, prazo_tarefa_s=600)
        await g.iniciar()
        a, _ = await g.criar(pedido())
        await ate(lambda: g.obter(a.id).estado == "concluida")
        await g.parar()

    rodar(cenario())
    assert fonte.limites == [1000.0 + 600] * 3


def test_falha_de_um_mes(relogio):
    fonte = Fonte(relogio)
    fonte.falhar["2024-02"] = FonteIndisponivel("fora", parte="transferências de 2507507 em 2024-02, página 1")

    async def cenario():
        g = gerenciador(relogio, fonte)
        await g.iniciar()
        a, _ = await g.criar(pedido())
        await ate(lambda: g.obter(a.id).estado == "falhou")
        await g.parar()
        return g.obter(a.id).para_dict()

    t = rodar(cenario())
    assert t["resultado"] is None
    assert t["erro"]["type"] == "urn:brasil-aberto:problema:fonte-indisponivel"
    assert t["erro"]["status"] == 502 and "2024-02" in t["erro"]["detail"]
    assert t["erro"]["correlacao_id"]
    assert t["meses_obtidos"] == 1 and fonte.chamadas == ["2024-01", "2024-02"]
    assert t["concluida_em"] is not None


def test_prazo_da_tarefa(relogio):
    fonte = Fonte(relogio)
    fonte.espera = 100

    async def cenario():
        g = gerenciador(relogio, fonte, prazo_tarefa_s=250)
        await g.iniciar()
        a, _ = await g.criar(pedido("2024-01", "2024-06"))
        await ate(lambda: g.obter(a.id).estado == "falhou", voltas=5000)
        await g.parar()
        return g.obter(a.id).para_dict()

    t = rodar(cenario())
    assert t["erro"]["type"] == "urn:brasil-aberto:problema:servico-no-limite"
    assert len(fonte.chamadas) == 3


def test_validade_do_resultado(relogio):
    fonte = Fonte(relogio)

    async def cenario():
        g = gerenciador(relogio, fonte, validade_tarefa_s=3600)
        await g.iniciar()
        a, _ = await g.criar(pedido())
        await ate(lambda: g.obter(a.id).estado == "concluida")
        relogio.avancar(3599)
        g.obter(a.id)
        relogio.avancar(2)
        with pytest.raises(NaoEncontrado, match="1 h|3600|validade"):
            g.obter(a.id)
        await g.parar()

    rodar(cenario())


def test_id_desconhecido_e_mal_formado(relogio):
    g = gerenciador(relogio, Fonte(relogio))
    with pytest.raises(NaoEncontrado):
        g.obter(str(uuid.uuid4()))
    with pytest.raises(EntradaInvalida):
        g.obter("abc")
