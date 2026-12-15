"""Verificações nos dados da base nova, antes da troca (FR-023; data-model.md, `verificacoes`)."""

import shutil

import duckdb
import pytest

from indicadores_cvm.transformacao import Verificacao
from indicadores_cvm.transformacao.verificacoes import verificar
from tests.conftest import ZIPS_REAIS, construir_base

ERROS = ("resultados_unicos", "documentos_unicos", "motivo_para_cada_nulo", "empresas_sem_colunas_de_pessoa")
AVISOS = ("contas_obrigatorias_geral", "roe_plausivel", "liquidez_plausivel", "margem_plausivel")


@pytest.fixture(scope="module")
def base_original(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("dados")
    return construir_base(pasta / "base.duckdb", pasta, ZIPS_REAIS)


@pytest.fixture
def base(base_original, tmp_path):
    copia = tmp_path / "base.duckdb"
    shutil.copy(base_original, copia)
    return copia


def adulterar(caminho, *comandos):
    with duckdb.connect(str(caminho)) as conexao:
        for comando in comandos:
            conexao.execute(comando)


def por_teste(verificacoes):
    return {v.teste: v for v in verificacoes}


def test_base_das_fixtures(base):
    resultado = por_teste(verificar(base))
    assert set(resultado) == set(ERROS + AVISOS)
    assert {t: resultado[t].severidade for t in ERROS} == dict.fromkeys(ERROS, "erro")
    assert {t: resultado[t].severidade for t in AVISOS} == dict.fromkeys(AVISOS, "aviso")
    assert {t: resultado[t].falhas for t in ERROS} == dict.fromkeys(ERROS, 0)
    # PDG 2023: lucro 1119394 / receita 91747 = 12,2 (1220%): o único aviso
    assert {t: resultado[t].falhas for t in AVISOS} == {
        "contas_obrigatorias_geral": 0, "roe_plausivel": 0, "liquidez_plausivel": 0, "margem_plausivel": 1,
    }


def test_grava_a_tabela_verificacoes(base):
    verificacoes = verificar(base)
    with duckdb.connect(str(base), read_only=True) as conexao:
        linhas = conexao.execute("select teste, severidade, falhas from verificacoes order by teste").fetchall()
    assert linhas == sorted((v.teste, v.severidade, v.falhas) for v in verificacoes)
    assert all(isinstance(v, Verificacao) for v in verificacoes)


@pytest.mark.parametrize(("teste", "comandos", "falhas"), [
    ("resultados_unicos", [
        "create or replace table resultados as select * from resultados",
        "insert into resultados select * from resultados where codigo_cvm = '009512' and ano = 2024",
    ], 1),
    ("documentos_unicos", [
        "create or replace table documentos as select * from documentos",
        "insert into documentos select * from documentos where codigo_cvm = '005410'",
    ], 2),
    ("motivo_para_cada_nulo", ["delete from motivos where codigo_cvm = '022470' and ano = 2024"], 1),
    ("empresas_sem_colunas_de_pessoa", ["alter table empresas add column email_resp varchar"], 1),
    ("contas_obrigatorias_geral", ["update resultados set receita_liquida = null where codigo_cvm = '005410'"], 2),
    ("roe_plausivel", ["update resultados set roe = 11 where codigo_cvm = '005410' and ano = 2024"], 1),
    ("liquidez_plausivel", ["update resultados set liquidez_corrente = 101 where codigo_cvm = '005410'"], 2),
    ("margem_plausivel", ["update resultados set margem_liquida = -10.5 where codigo_cvm = '005410' and ano = 2024"], 2),
])
def test_base_adulterada(base, teste, comandos, falhas):
    adulterar(base, *comandos)
    assert por_teste(verificar(base))[teste].falhas == falhas
