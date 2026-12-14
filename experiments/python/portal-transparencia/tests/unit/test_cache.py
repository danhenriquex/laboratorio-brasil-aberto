"""Cópia guardada com validade, consulta única por chave e cópia vencida em falha (research.md, R11). Do E3."""

import asyncio
import time
from datetime import UTC, datetime

import pytest

from portal_transparencia.cache import CacheComValidade
from portal_transparencia.dominio import Consulta
from portal_transparencia.erros import (
    CredenciaisRecusadas,
    FonteIndisponivel,
    FonteLenta,
    RespostaInesperada,
    ServicoNaoConfigurado,
    ServicoNoLimite,
)


class BuscarFalso:
    """Busca falsa: devolve `valor` e duas consultas (como duas páginas da fonte)."""

    def __init__(self, relogio):
        self.relogio = relogio
        self.chamadas = 0
        self.erro: Exception | None = None
        self.valor = "dados-1"
        self.espera = 0.0

    async def __call__(self):
        self.chamadas += 1
        if self.espera:
            await asyncio.sleep(self.espera)
        if self.erro is not None:
            raise self.erro
        agora = self.relogio.agora()
        return self.valor, (Consulta("https://portal/p1", agora), Consulta("https://portal/p2", agora))


def rodar(coro):
    return asyncio.run(coro)


def test_copia_valida_servida_sem_nova_busca(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso(relogio)
        primeira = await cache.obter("k", buscar)
        relogio.avancar(59)
        segunda = await cache.obter("k", buscar)
        return primeira, segunda, buscar.chamadas

    primeira, segunda, chamadas = rodar(cenario())
    assert chamadas == 1
    assert (primeira.resultado, segunda.resultado) == ("falta", "acerto")
    assert segunda.consultas == primeira.consultas
    assert len(segunda.consultas) == 2
    assert segunda.dados == "dados-1"
    assert not any(c.desatualizado for c in segunda.consultas)


def test_copia_vencida_substituida(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso(relogio)
        primeira = await cache.obter("k", buscar)
        relogio.avancar(61)
        buscar.valor = "dados-2"
        segunda = await cache.obter("k", buscar)
        return primeira, segunda, buscar.chamadas

    primeira, segunda, chamadas = rodar(cenario())
    assert chamadas == 2
    assert segunda.dados == "dados-2" and segunda.resultado == "falta"
    assert segunda.consultas[0].coletado_em > primeira.consultas[0].coletado_em


@pytest.mark.parametrize(
    "erro",
    [
        FonteIndisponivel("x"),
        FonteLenta("x"),
        RespostaInesperada("x"),
        ServicoNaoConfigurado("x"),
        CredenciaisRecusadas("x"),
        ServicoNoLimite("x", retry_after=5),
    ],
)
def test_vencida_com_falha_serve_copia_desatualizada(relogio, erro):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso(relogio)
        primeira = await cache.obter("k", buscar)
        relogio.avancar(3600)
        buscar.erro = erro
        segunda = await cache.obter("k", buscar)
        return primeira, segunda

    primeira, segunda = rodar(cenario())
    assert segunda.resultado == "desatualizado"
    assert all(c.desatualizado for c in segunda.consultas)
    assert [c.coletado_em for c in segunda.consultas] == [c.coletado_em for c in primeira.consultas]
    assert segunda.dados == "dados-1"


def test_erro_sem_copia_propaga_e_nada_e_guardado(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso(relogio)
        buscar.erro = FonteIndisponivel("fora")
        with pytest.raises(FonteIndisponivel):
            await cache.obter("k", buscar)
        assert cache.guardada("k") is None
        buscar.erro = None
        ok = await cache.obter("k", buscar)
        return ok, buscar.chamadas

    ok, chamadas = rodar(cenario())
    assert chamadas == 2 and ok.resultado == "falta"


def test_consulta_unica_por_chave(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso(relogio)
        buscar.espera = 0.05
        resultados = await asyncio.gather(*(cache.obter("k", buscar) for _ in range(10)))
        return resultados, buscar.chamadas

    resultados, chamadas = rodar(cenario())
    assert chamadas == 1
    assert sorted(r.resultado for r in resultados) == ["acerto"] * 9 + ["falta"]


def test_erro_compartilhado_por_quem_esperava(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso(relogio)
        buscar.espera, buscar.erro = 0.05, FonteLenta("lenta")
        resultados = await asyncio.gather(*(cache.obter("k", buscar) for _ in range(10)), return_exceptions=True)
        return resultados, buscar.chamadas

    resultados, chamadas = rodar(cenario())
    assert chamadas == 1
    assert all(isinstance(r, FonteLenta) for r in resultados)


def test_chaves_diferentes_nao_se_bloqueiam(relogio):
    async def cenario():
        cache = CacheComValidade(relogio, validade_s=60)
        lenta, rapida = BuscarFalso(relogio), BuscarFalso(relogio)
        lenta.espera = 0.3
        tarefa = asyncio.ensure_future(cache.obter("lenta", lenta))
        await asyncio.sleep(0)
        inicio = time.monotonic()
        await cache.obter("rapida", rapida)
        duracao = time.monotonic() - inicio
        await tarefa
        return duracao

    assert rodar(cenario()) < 0.1


def test_validade_por_chave(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=86400), BuscarFalso(relogio)
        await cache.obter("mes", buscar)
        await cache.obter("tipos", buscar, validade_s=7 * 86400)
        relogio.avancar(2 * 86400)
        mes = await cache.obter("mes", buscar)
        tipos = await cache.obter("tipos", buscar)
        return mes.resultado, tipos.resultado, buscar.chamadas

    assert rodar(cenario()) == ("falta", "acerto", 3)


def test_valida_e_guardada(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso(relogio)
        antes = (cache.valida("k"), cache.guardada("k"))
        await cache.obter("k", buscar)
        dentro = cache.valida("k")
        relogio.avancar(120)
        return antes, dentro, cache.valida("k"), cache.guardada("k")

    antes, dentro, depois, guardada = rodar(cenario())
    assert antes == (False, None)
    assert dentro is True and depois is False
    assert guardada == "dados-1"


def test_cancelar_um_pedido_nao_cancela_a_busca_compartilhada(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso(relogio)
        buscar.espera = 0.05
        primeiro = asyncio.ensure_future(cache.obter("k", buscar))
        segundo = asyncio.ensure_future(cache.obter("k", buscar))
        await asyncio.sleep(0.01)
        primeiro.cancel()
        resultado = await segundo
        return resultado, buscar.chamadas, primeiro.cancelled()

    resultado, chamadas, cancelado = rodar(cenario())
    assert cancelado and chamadas == 1 and resultado.dados == "dados-1"


def test_consulta_guarda_o_instante(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso(relogio)
        return await cache.obter("k", buscar)

    entrada = rodar(cenario())
    assert entrada.consultas[0].coletado_em == datetime(2026, 12, 13, 15, 0, 0, 123000, tzinfo=UTC)
