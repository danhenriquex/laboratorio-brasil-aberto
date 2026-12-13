import asyncio
import time

import pytest

from proposicoes_camara.cache import CacheComValidade
from proposicoes_camara.erros import FonteIndisponivel, FonteLenta, RespostaInesperada


class BuscarFalso:
    def __init__(self):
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
        return self.valor, "https://camara/recurso"


def rodar(coro):
    return asyncio.run(coro)


def test_copia_valida_servida_sem_nova_busca(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso()
        primeira = await cache.obter("k", buscar)
        relogio.avancar(59)
        segunda = await cache.obter("k", buscar)
        return primeira, segunda, buscar.chamadas

    primeira, segunda, chamadas = rodar(cenario())
    assert chamadas == 1
    assert (primeira.resultado, segunda.resultado) == ("falta", "acerto")
    assert segunda.consulta.coletado_em == primeira.consulta.coletado_em
    assert segunda.dados == "dados-1" and segunda.consulta.url_fonte == "https://camara/recurso"
    assert segunda.consulta.desatualizado is False


def test_copia_vencida_substituida(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso()
        primeira = await cache.obter("k", buscar)
        relogio.avancar(61)
        buscar.valor = "dados-2"
        segunda = await cache.obter("k", buscar)
        return primeira, segunda, buscar.chamadas

    primeira, segunda, chamadas = rodar(cenario())
    assert chamadas == 2
    assert segunda.dados == "dados-2" and segunda.resultado == "falta"
    assert segunda.consulta.coletado_em > primeira.consulta.coletado_em


@pytest.mark.parametrize("erro", [FonteIndisponivel("x"), FonteLenta("x"), RespostaInesperada("x")])
def test_vencida_com_falha_serve_copia_desatualizada(relogio, erro):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso()
        primeira = await cache.obter("k", buscar)
        relogio.avancar(3600)
        buscar.erro = erro
        segunda = await cache.obter("k", buscar)
        terceira = await cache.obter("k", buscar)
        return primeira, segunda, terceira, buscar.chamadas

    primeira, segunda, terceira, chamadas = rodar(cenario())
    assert segunda.consulta.desatualizado is True and segunda.resultado == "desatualizado"
    assert segunda.consulta.coletado_em == primeira.consulta.coletado_em
    assert segunda.dados == "dados-1"
    assert terceira.consulta.desatualizado is True
    assert chamadas == 3


def test_erro_sem_copia_propaga_e_nada_e_guardado(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso()
        buscar.erro = FonteIndisponivel("fora")
        with pytest.raises(FonteIndisponivel):
            await cache.obter("k", buscar)
        buscar.erro = None
        ok = await cache.obter("k", buscar)
        return ok, buscar.chamadas

    ok, chamadas = rodar(cenario())
    assert chamadas == 2 and ok.resultado == "falta"


def test_consulta_unica_por_chave(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso()
        buscar.espera = 0.05
        resultados = await asyncio.gather(*(cache.obter("k", buscar) for _ in range(10)))
        return resultados, buscar.chamadas

    resultados, chamadas = rodar(cenario())
    assert chamadas == 1
    assert sorted(r.resultado for r in resultados) == ["acerto"] * 9 + ["falta"]
    assert len({r.consulta.coletado_em for r in resultados}) == 1


def test_erro_compartilhado_por_quem_esperava(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso()
        buscar.espera, buscar.erro = 0.05, FonteLenta("lenta")
        resultados = await asyncio.gather(*(cache.obter("k", buscar) for _ in range(10)), return_exceptions=True)
        return resultados, buscar.chamadas

    resultados, chamadas = rodar(cenario())
    assert chamadas == 1
    assert all(isinstance(r, FonteLenta) for r in resultados)


def test_chaves_diferentes_nao_se_bloqueiam(relogio):
    async def cenario():
        cache = CacheComValidade(relogio, validade_s=60)
        lenta, rapida = BuscarFalso(), BuscarFalso()
        lenta.espera = 0.3
        tarefa = asyncio.ensure_future(cache.obter("lenta", lenta))
        await asyncio.sleep(0)
        inicio = time.monotonic()
        await cache.obter("rapida", rapida)
        duracao = time.monotonic() - inicio
        await tarefa
        return duracao

    assert rodar(cenario()) < 0.1


def test_vencida_disponivel(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso()
        assert cache.vencida("k") is None
        await cache.obter("k", buscar)
        relogio.avancar(61)
        return cache.vencida("k")

    entrada = rodar(cenario())
    assert entrada is not None and entrada.resultado == "desatualizado" and entrada.consulta.desatualizado


# --- validade por chave (research.md, R10) ---


def test_validade_por_chave(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=3600), BuscarFalso()
        await cache.obter("curta", buscar)
        await cache.obter("longa", buscar, validade_s=86400)
        relogio.avancar(7200)
        curta = await cache.obter("curta", buscar)
        longa = await cache.obter("longa", buscar)
        return curta.resultado, longa.resultado, buscar.chamadas

    assert rodar(cenario()) == ("falta", "acerto", 3)


def test_validade_decidida_pelos_dados(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=3600), BuscarFalso()
        buscar.valor = {"data": "2023-04-25"}
        await cache.obter("v", buscar, validade_s=lambda dados: 86400 if dados["data"] < "2026-12-13" else 3600)
        relogio.avancar(7200)
        return (await cache.obter("v", buscar)).resultado, buscar.chamadas

    assert rodar(cenario()) == ("acerto", 1)


def test_guardada_devolve_os_dados_mesmo_vencidos(relogio):
    async def cenario():
        cache, buscar = CacheComValidade(relogio, validade_s=60), BuscarFalso()
        antes = cache.guardada("k")
        await cache.obter("k", buscar)
        relogio.avancar(120)
        return antes, cache.guardada("k")

    assert rodar(cenario()) == (None, "dados-1")
