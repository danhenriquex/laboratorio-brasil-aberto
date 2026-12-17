"""Cópia guardada da compilação: validade, renovação pela versão (UUID), falhas e disco (research R6; FR-011)."""

import asyncio
import hashlib
import json

import pytest

from normas_transito.config import Configuracao
from normas_transito.copia import CopiaGuardada
from normas_transito.erros import FonteIndisponivel, FonteLenta
from normas_transito.fonte_normas import VersaoVigente
from tests.conftest import ler_fixture

EXTRATO = ler_fixture("compilacao-extrato.html")
SINTETICO = ler_fixture("sintetico.html")


class FonteFalsa:
    def __init__(self, uuid="uuid-1", html=EXTRATO):
        self.uuid, self.html = uuid, html
        self.falha: Exception | None = None
        self.metadados = 0
        self.downloads = 0
        self.portao: asyncio.Event | None = None

    def versao(self):
        return VersaoVigente(
            uuid=self.uuid,
            url_texto=f"https://normas.leg.br/api/public/binario/{self.uuid}/texto",
            url_metadados="https://normas.leg.br/api/public/normas?urn=x&tipo_documento=maior-detalhe",
            urn="urn:lex:br:federal:lei:1997-09-23;9503",
            url_norma="https://normas.leg.br/?urn=urn:lex:br:federal:lei:1997-09-23;9503",
        )

    async def versao_vigente(self):
        self.metadados += 1
        if self.portao is not None:
            await self.portao.wait()
        if self.falha:
            raise self.falha
        return self.versao()

    async def baixar(self, url):
        self.downloads += 1
        return self.html


@pytest.fixture
def config(tmp_path):
    return Configuracao(dir_dados=tmp_path, minimo_artigos=0)


def rodar(coro):
    return asyncio.run(coro)


def test_primeira_coleta_grava_no_disco(config, relogio):
    fonte = FonteFalsa()
    estado = rodar(CopiaGuardada(config, fonte, relogio).obter())
    assert (estado.resultado, estado.desatualizado) == ("renovada", False)
    assert "art176" in estado.compilacao.indice
    meta = json.loads((config.dir_dados / "copias" / "ctb-compilacao.json").read_text(encoding="utf-8"))
    assert meta["uuid"] == "uuid-1"
    assert meta["sha256"] == hashlib.sha256(EXTRATO).hexdigest() == estado.info.sha256
    assert meta["tamanho"] == len(EXTRATO)
    assert meta["coletado_em"] == "2026-12-16T12:00:00.123Z"
    assert meta["url"].endswith("/binario/uuid-1/texto")
    assert (config.dir_dados / "copias" / "ctb-compilacao.html").read_bytes() == EXTRATO


def test_estados_valida_vencida_e_mesma_versao(config, relogio):
    fonte = FonteFalsa()
    copia = CopiaGuardada(config, fonte, relogio)

    async def cenario():
        await copia.obter()
        relogio.avancar(23 * 3600)
        valida = await copia.obter()
        relogio.avancar(2 * 3600)
        vencida = await copia.obter()
        return valida, vencida

    valida, vencida = rodar(cenario())
    assert valida.resultado == "acerto"
    assert vencida.resultado == "mesma_versao" and not vencida.desatualizado
    assert (fonte.metadados, fonte.downloads) == (2, 1)  # o UUID igual não baixa de novo
    assert vencida.info.coletado_em == valida.info.coletado_em  # a cópia servida é a mesma


def test_versao_nova_troca_disco_e_memoria(config, relogio):
    fonte = FonteFalsa()
    copia = CopiaGuardada(config, fonte, relogio)

    async def cenario():
        await copia.obter()
        fonte.uuid, fonte.html = "uuid-2", SINTETICO
        relogio.avancar(25 * 3600)
        return await copia.obter()

    estado = rodar(cenario())
    assert estado.resultado == "renovada" and estado.info.uuid == "uuid-2"
    assert "art2-1" in estado.compilacao.indice
    assert (config.dir_dados / "copias" / "ctb-compilacao.html").read_bytes() == SINTETICO


@pytest.mark.parametrize("falha", [FonteIndisponivel("fora"), FonteLenta("lenta")])
def test_falha_da_fonte_mantem_a_anterior_marcada(config, relogio, falha):
    fonte = FonteFalsa()
    copia = CopiaGuardada(config, fonte, relogio)

    async def cenario():
        await copia.obter()
        fonte.falha = falha
        relogio.avancar(25 * 3600)
        primeiro = await copia.obter()
        relogio.avancar(60)
        segundo = await copia.obter()  # dentro da espera entre tentativas: não consulta a fonte
        return primeiro, segundo

    primeiro, segundo = rodar(cenario())
    assert (primeiro.resultado, primeiro.desatualizado) == ("desatualizado", True)
    assert (segundo.resultado, segundo.desatualizado) == ("desatualizado", True)
    assert fonte.metadados == 2
    assert (config.dir_dados / "copias" / "ctb-compilacao.html").read_bytes() == EXTRATO


def test_leitura_que_falha_mantem_a_anterior(config, relogio):
    fonte = FonteFalsa()
    copia = CopiaGuardada(config, fonte, relogio)

    async def cenario():
        await copia.obter()
        fonte.uuid, fonte.html = "uuid-2", ler_fixture("quebrado-rotulo-repetido.html")
        relogio.avancar(25 * 3600)
        return await copia.obter()

    estado = rodar(cenario())
    assert estado.desatualizado and estado.info.uuid == "uuid-1"
    assert (config.dir_dados / "copias" / "ctb-compilacao.html").read_bytes() == EXTRATO


def test_sem_copia_e_fonte_fora_levanta(config, relogio):
    fonte = FonteFalsa()
    fonte.falha = FonteIndisponivel("fora")
    with pytest.raises(FonteIndisponivel):
        rodar(CopiaGuardada(config, fonte, relogio).obter())


def test_reinicio_le_do_disco(config, relogio):
    rodar(CopiaGuardada(config, FonteFalsa(), relogio).obter())
    nova_fonte = FonteFalsa()
    estado = rodar(CopiaGuardada(config, nova_fonte, relogio).obter())
    assert estado.resultado == "acerto" and nova_fonte.metadados == 0
    assert estado.info.coletado_em.isoformat().startswith("2026-12-16T12:00:00.123")


def test_reinicio_com_copia_vencida_e_fonte_fora(config, relogio):
    rodar(CopiaGuardada(config, FonteFalsa(), relogio).obter())
    relogio.avancar(48 * 3600)
    fonte = FonteFalsa()
    fonte.falha = FonteIndisponivel("fora")
    estado = rodar(CopiaGuardada(config, fonte, relogio).obter())
    assert estado.desatualizado and "art176" in estado.compilacao.indice


def test_pedidos_simultaneos_aguardam_uma_so_renovacao(config, relogio):
    fonte = FonteFalsa()
    fonte.portao = asyncio.Event()
    copia = CopiaGuardada(config, fonte, relogio)

    async def cenario():
        tarefas = [asyncio.create_task(copia.obter()) for _ in range(5)]
        await asyncio.sleep(0.01)
        fonte.portao.set()
        return await asyncio.gather(*tarefas)

    estados = rodar(cenario())
    assert fonte.metadados == 1 and fonte.downloads == 1
    assert len({id(e.compilacao) for e in estados}) == 1


def test_atualizar_forca_a_renovacao(config, relogio):
    fonte = FonteFalsa()
    copia = CopiaGuardada(config, fonte, relogio)

    async def cenario():
        resultados = [await copia.atualizar(), await copia.atualizar()]
        fonte.falha = FonteIndisponivel("fora")
        resultados.append(await copia.atualizar())
        return resultados

    assert rodar(cenario()) == ["renovada", "mesma_versao", "falhou_mantida_anterior"]


def test_validade_zero_renova_a_cada_pedido(tmp_path, relogio):
    config = Configuracao(dir_dados=tmp_path, minimo_artigos=0, validade_h=0)
    fonte = FonteFalsa()
    copia = CopiaGuardada(config, fonte, relogio)

    async def cenario():
        return [(await copia.obter()).resultado for _ in range(3)]

    assert rodar(cenario()) == ["renovada", "mesma_versao", "mesma_versao"]
