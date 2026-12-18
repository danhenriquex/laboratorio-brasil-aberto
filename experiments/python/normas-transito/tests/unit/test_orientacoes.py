"""Orientações de órgãos públicos: curadoria literal, separada do texto da lei (US4; data-model "Orientacao")."""

from datetime import date

import pytest

from normas_transito.dispositivos import pedido
from normas_transito.leitura import ler_compilacao
from normas_transito.orientacoes import (
    ARQUIVO_ORIENTACOES,
    carregar_orientacoes,
    dominio_oficial,
    montar_orientacoes,
)
from normas_transito.roteiro import ErroCuradoria
from tests.conftest import ler_fixture

COLETA = date(2026, 12, 16)
URL = "https://normas.leg.br/api/public/binario/uuid/texto"
INSTANTE = "2026-12-16T12:00:00.123Z"
CAMPOS = {"orgao", "titulo", "url", "coletado_em", "trecho", "dispositivos_citados", "conferido_em", "nota_divergencia"}


@pytest.fixture(scope="module")
def curadoria():
    return carregar_orientacoes()


@pytest.fixture(scope="module")
def extrato():
    return ler_compilacao(ler_fixture("compilacao-extrato.html"))


def _de_teste(**mudancas):
    orientacao = {
        "orgao": "Órgão de teste",
        "titulo": "Página de teste",
        "url": "https://www.gov.br/teste",
        "coletado_em": "2026-12-16",
        "trecho": "Trecho literal de teste.",
        "dispositivos_citados": [{"artigo": "176"}],
        "conferido_em": None,
        "nota_divergencia": "A página diz “acidente”; o texto vigente do art. 176 diz “sinistro”.",
        **mudancas,
    }
    return {"tema": "acidente-de-transito", "orientacoes": [orientacao]}


def test_curadoria_carrega(curadoria):
    assert ARQUIVO_ORIENTACOES.name == "orientacoes.json"
    assert curadoria["tema"] == "acidente-de-transito"
    assert len(curadoria["orientacoes"]) >= 1
    for o in curadoria["orientacoes"]:
        assert set(o) == CAMPOS
        assert o["orgao"] and o["titulo"] and o["trecho"]
        date.fromisoformat(o["coletado_em"])
        if o["conferido_em"] is not None:
            date.fromisoformat(o["conferido_em"])
        for parametros in o["dispositivos_citados"]:
            pedido("ctb", parametros)


def test_urls_de_dominio_oficial(curadoria):
    assert all(dominio_oficial(o["url"]) for o in curadoria["orientacoes"])


@pytest.mark.parametrize(
    "url, oficial",
    [
        ("https://www.gov.br/pt-br/servicos/x", True),
        ("https://www.prf.gov.br/x", True),
        ("https://gov.br/x", True),
        ("http://www.gov.br/x", False),  # só https
        ("https://gov.br.exemplo.com/x", False),
        ("https://exemplogov.br/x", False),
        ("https://www.exemplo.com.br/x", False),
    ],
)
def test_dominio_oficial(url, oficial):
    assert dominio_oficial(url) is oficial


def test_montagem_rotula_e_traz_o_texto_vigente(extrato):
    [o] = montar_orientacoes(_de_teste(), extrato, COLETA, URL, INSTANTE)
    assert (o["tipo"], o["copia_guardada"]) == ("orientacao_orgao_publico", True)
    assert o["trecho"] == "Trecho literal de teste."
    [citado] = o["dispositivos_citados"]
    assert citado["dispositivo"]["id"] == "art176"
    assert citado["dispositivo"]["subdispositivos"][0]["texto"] == "Deixar o condutor envolvido em sinistro com vítima:"
    assert citado["citacao"]["dispositivo"] == "art. 176" and citado["citacao"]["url"] == URL
    assert o["nota_divergencia"].startswith("A página diz")


def test_sem_nota_sai_nulo(extrato):
    [o] = montar_orientacoes(_de_teste(nota_divergencia=None, dispositivos_citados=[]), extrato, COLETA, URL, INSTANTE)
    assert o["nota_divergencia"] is None and o["dispositivos_citados"] == []


def test_dispositivo_citado_que_nao_existe_derruba_a_montagem(extrato):
    with pytest.raises(ErroCuradoria, match=r"art\. 999"):
        montar_orientacoes(_de_teste(dispositivos_citados=[{"artigo": "999"}]), extrato, COLETA, URL, INSTANTE)
