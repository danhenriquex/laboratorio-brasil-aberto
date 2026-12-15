"""O script de medição das transformações (research.md R16), com as fixtures e uma repetição."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from tests.conftest import ZIPS_REAIS, arquivo_fixture, caminho_fixture, extrair_fixture

_SPEC = importlib.util.spec_from_file_location("medir_transformacoes", Path(__file__).resolve().parents[2] / "scripts" / "medir_transformacoes.py")
medir_transformacoes = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(medir_transformacoes)


@pytest.mark.dbt
def test_mede_as_duas_formas_com_as_fixtures(tmp_path):
    brutos = {ano: extrair_fixture(nome, ano, tmp_path) for ano, nome in ZIPS_REAIS.items()}
    arquivos = {ano: arquivo_fixture(ano, nome) for ano, nome in ZIPS_REAIS.items()}

    resultado = medir_transformacoes.medir(
        brutos, caminho_fixture("cad_cia_aberta.csv"), arquivos, tmp_path / "bases", repeticoes=1
    )

    assert set(resultado) == {"formas", "paridade", "dados", "linhas_de_codigo"}
    for forma in ("pandas", "dbt"):
        medida = resultado["formas"][forma]
        assert len(medida["repeticoes"]) == 1
        rodada = medida["repeticoes"][0]
        assert {"transformacao_s", "verificacao_s", "total_s", "memoria_max_mb", "memoria_processo_mb",
                "memoria_subprocessos_mb", "verificacoes_com_falha"} <= set(rodada)
        assert rodada["total_s"] > 0 and rodada["memoria_max_mb"] > 0
        assert rodada["verificacoes_com_falha"] == {"margem_plausivel": 1}
        assert set(medida["mediana"]) == {"transformacao_s", "verificacao_s", "total_s", "memoria_max_mb"}
    assert resultado["paridade"] == {"identicas": True, "diferencas": [], "total_de_diferencas": 0}
    assert [a["ano"] for a in resultado["dados"]["por_ano"]] == [2023, 2024]
    assert resultado["linhas_de_codigo"]["dbt"]["total"] > 0
    assert resultado["linhas_de_codigo"]["pandas"]["total"] > 0


def test_linhas_python_sem_comentarios_nem_docstrings():
    texto = '''"""Docstring do módulo,
em duas linhas."""

import os  # comentário no fim conta a linha


def f(x):
    """Docstring da função."""
    # comentário sozinho
    return (x +
            1)
'''
    assert medir_transformacoes.linhas_python(texto) == 4  # import, def, return em duas linhas


def test_linhas_sql_e_yaml_sem_comentarios():
    sql = "{# comentário\nde Jinja #}\n-- comentário\nselect 1\n\n  from t -- fim\n"
    assert medir_transformacoes.linhas_sql(sql) == 2
    assert medir_transformacoes.linhas_yaml("# comentário\nchave: valor\n\n  outra: 1\n") == 2


def test_intervalo_de_anos():
    assert medir_transformacoes._intervalo("2024") == [2024]
    assert medir_transformacoes._intervalo("2010-2012") == [2010, 2011, 2012]
