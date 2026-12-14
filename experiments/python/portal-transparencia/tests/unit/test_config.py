"""Configuração por `TRANSPARENCIA_*` (research.md, R15)."""

import pytest

from portal_transparencia.chave import Chave
from portal_transparencia.config import Configuracao
from tests.conftest import CANARIO


def test_padroes():
    c = Configuracao.do_ambiente({})
    assert (c.host, c.porta) == ("127.0.0.1", 8006)
    assert c.url == "https://api.portaldatransparencia.gov.br/api-de-dados"
    assert c.chave is None
    assert c.prazo_s == 10
    assert c.validade_s == 86400
    assert (c.limite_por_minuto, c.limite_madrugada_por_minuto) == (120, 120)
    assert c.fracao_tarefas == 0.75
    assert c.consultas_paralelas == 4
    assert (c.tentativas_interativo, c.tentativas_tarefa) == (2, 4)
    assert c.tarefas_max == 20
    assert c.prazo_tarefa_s == 1800
    assert c.validade_tarefa_s == 3600
    assert c.periodo_max_meses == 120


def test_leitura_de_cada_variavel():
    env = {
        "TRANSPARENCIA_HOST": "0.0.0.0",
        "TRANSPARENCIA_PORTA": "9006",
        "TRANSPARENCIA_URL": "http://127.0.0.1:9/api/",
        "TRANSPARENCIA_API_KEY": f"  {CANARIO}  ",
        "TRANSPARENCIA_PRAZO_S": "2.5",
        "TRANSPARENCIA_VALIDADE_S": "60",
        "TRANSPARENCIA_LIMITE_POR_MINUTO": "20",
        "TRANSPARENCIA_LIMITE_MADRUGADA_POR_MINUTO": "300",
        "TRANSPARENCIA_FRACAO_TAREFAS": "0.5",
        "TRANSPARENCIA_CONSULTAS_PARALELAS": "2",
        "TRANSPARENCIA_TENTATIVAS_INTERATIVO": "0",
        "TRANSPARENCIA_TENTATIVAS_TAREFA": "10",
        "TRANSPARENCIA_TAREFAS_MAX": "1",
        "TRANSPARENCIA_PRAZO_TAREFA_S": "60",
        "TRANSPARENCIA_VALIDADE_TAREFA_S": "30",
        "TRANSPARENCIA_PERIODO_MAX_MESES": "24",
    }
    c = Configuracao.do_ambiente(env)
    assert (c.host, c.porta, c.url) == ("0.0.0.0", 9006, "http://127.0.0.1:9/api")
    assert c.chave == Chave(CANARIO)
    assert (c.prazo_s, c.validade_s) == (2.5, 60)
    assert (c.limite_por_minuto, c.limite_madrugada_por_minuto, c.fracao_tarefas) == (20, 300, 0.5)
    assert (c.consultas_paralelas, c.tentativas_interativo, c.tentativas_tarefa) == (2, 0, 10)
    assert (c.tarefas_max, c.prazo_tarefa_s, c.validade_tarefa_s, c.periodo_max_meses) == (1, 60, 30, 24)


@pytest.mark.parametrize("valor", ["", "   "])
def test_chave_vazia_conta_como_ausente(valor):
    assert Configuracao.do_ambiente({"TRANSPARENCIA_API_KEY": valor}).chave is None


def test_repr_da_configuracao_nao_mostra_a_chave():
    c = Configuracao.do_ambiente({"TRANSPARENCIA_API_KEY": CANARIO})
    assert CANARIO not in repr(c)
    assert CANARIO not in str(c)


@pytest.mark.parametrize(
    "nome", ["PRAZO_S", "VALIDADE_S", "PRAZO_TAREFA_S", "VALIDADE_TAREFA_S"]
)
@pytest.mark.parametrize("valor", ["abc", "0", "-1", "NaN", "inf", "infinity"])
def test_prazos_e_validades_recusados(nome, valor):
    with pytest.raises(ValueError, match=f"TRANSPARENCIA_{nome}"):
        Configuracao.do_ambiente({f"TRANSPARENCIA_{nome}": valor})


@pytest.mark.parametrize("nome", ["LIMITE_POR_MINUTO", "LIMITE_MADRUGADA_POR_MINUTO"])
@pytest.mark.parametrize("valor", ["0", "401", "1.5", "abc"])
def test_limites_recusados(nome, valor):
    with pytest.raises(ValueError, match=f"TRANSPARENCIA_{nome}"):
        Configuracao.do_ambiente({f"TRANSPARENCIA_{nome}": valor})


def test_limite_acima_do_publicado_cita_o_motivo():
    with pytest.raises(ValueError, match="400"):
        Configuracao.do_ambiente({"TRANSPARENCIA_LIMITE_POR_MINUTO": "401"})


@pytest.mark.parametrize("valor", ["0", "1.01", "NaN", "inf", "-0.5", "abc"])
def test_fracao_recusada(valor):
    with pytest.raises(ValueError, match="TRANSPARENCIA_FRACAO_TAREFAS"):
        Configuracao.do_ambiente({"TRANSPARENCIA_FRACAO_TAREFAS": valor})


@pytest.mark.parametrize("nome", ["TENTATIVAS_INTERATIVO", "TENTATIVAS_TAREFA"])
@pytest.mark.parametrize("valor", ["-1", "11", "abc"])
def test_tentativas_recusadas(nome, valor):
    with pytest.raises(ValueError, match=f"TRANSPARENCIA_{nome}"):
        Configuracao.do_ambiente({f"TRANSPARENCIA_{nome}": valor})


@pytest.mark.parametrize("nome", ["CONSULTAS_PARALELAS", "TAREFAS_MAX", "PERIODO_MAX_MESES"])
@pytest.mark.parametrize("valor", ["0", "1.5"])
def test_inteiros_positivos_recusados(nome, valor):
    with pytest.raises(ValueError, match=f"TRANSPARENCIA_{nome}"):
        Configuracao.do_ambiente({f"TRANSPARENCIA_{nome}": valor})


def test_url_recusada():
    with pytest.raises(ValueError, match="TRANSPARENCIA_URL"):
        Configuracao.do_ambiente({"TRANSPARENCIA_URL": "ftp://x"})


@pytest.mark.parametrize("valor", ["abc", "99999"])
def test_porta_recusada(valor):
    with pytest.raises(ValueError, match="TRANSPARENCIA_PORTA"):
        Configuracao.do_ambiente({"TRANSPARENCIA_PORTA": valor})


def test_erro_de_configuracao_nunca_cita_a_chave():
    with pytest.raises(ValueError) as erro:
        Configuracao.do_ambiente({"TRANSPARENCIA_API_KEY": CANARIO, "TRANSPARENCIA_PORTA": "x"})
    assert CANARIO not in str(erro.value)
