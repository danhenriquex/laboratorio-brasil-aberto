"""Forma `dbt`: o projeto em `transformacao_dbt/` roda em subprocesso (research.md R4).

A transformação roda `dbt build` sem os testes; a etapa de verificação roda `dbt test` e lê o `run_results.json`
(com a severidade de cada teste no `manifest.json`), como a carga faz.
"""

from __future__ import annotations

import shutil
import subprocess

import duckdb
import pytest

from indicadores_cvm.transformacao import Verificacao, dbt_
from indicadores_cvm.transformacao.verificacoes import VERIFICACOES, verificar
from tests.conftest import ZIPS_REAIS, caminho_fixture, extrair_fixture

pytestmark = pytest.mark.dbt


@pytest.fixture
def chamadas(monkeypatch):
    """Registra os argumentos e o ambiente de cada subprocesso, e roda o dbt de verdade."""
    registro = []
    original = subprocess.run

    def espiao(argumentos, **kwargs):
        registro.append((list(argumentos), kwargs.get("env") or {}))
        return original(argumentos, **kwargs)

    monkeypatch.setattr(dbt_.subprocess, "run", espiao)
    return registro


def brutos_das_fixtures(pasta):
    return {ano: extrair_fixture(nome, ano, pasta) for ano, nome in ZIPS_REAIS.items()}


def test_build_e_test_em_subprocesso(tmp_path, chamadas):
    destino = tmp_path / "base.duckdb"
    dbt_.transformar(brutos_das_fixtures(tmp_path), caminho_fixture("cad_cia_aberta.csv"), destino)
    verificacoes = verificar(destino, "dbt")

    assert [c[0][1] for c in chamadas] == ["build", "test"]
    for argumentos, ambiente in chamadas:
        assert argumentos[0].endswith("dbt")
        assert argumentos[argumentos.index("--project-dir") + 1] == str(dbt_.PROJETO)
        assert argumentos[argumentos.index("--profiles-dir") + 1] == str(dbt_.PROJETO)
        assert str(destino) in argumentos[argumentos.index("--vars") + 1]
        assert ambiente["DBT_SEND_ANONYMOUS_USAGE_STATS"] == "false"
    build = chamadas[0][0]
    assert build[build.index("--exclude-resource-type") + 1] == "test"
    variaveis = build[build.index("--vars") + 1]
    assert "dfp_cia_aberta_BPA_con_2024.csv" in variaveis and "cad_cia_aberta.csv" in variaveis

    # as verificações do dbt têm os nomes e as severidades das verificações da forma pandas
    assert {(v.teste, v.severidade) for v in verificacoes} == {(t, s) for t, s, _ in VERIFICACOES}
    with duckdb.connect(str(destino), read_only=True) as conexao:
        gravadas = conexao.execute("select teste, severidade, falhas from verificacoes order by teste").fetchall()
    assert gravadas == sorted((v.teste, v.severidade, v.falhas) for v in verificacoes)
    # a margem da PDG em 2023 (1.119.394 / 91.747) é o único aviso nas fixtures
    assert [v.teste for v in verificacoes if v.falhas] == ["margem_plausivel"]

    # a pasta de trabalho do dbt (target e logs) não fica para trás
    assert sorted(p.name for p in tmp_path.iterdir()) == ["base.duckdb", "brutos"]


def test_o_servico_abre_a_base_logo_depois(tmp_path):
    """A conexão do dbt morre com o subprocesso: a base abre só leitura em seguida (R4)."""
    destino = tmp_path / "base.duckdb"
    dbt_.transformar(brutos_das_fixtures(tmp_path), caminho_fixture("cad_cia_aberta.csv"), destino)
    verificar(destino, "dbt")
    with duckdb.connect(str(destino), read_only=True) as conexao:
        assert conexao.execute("select count(*) from empresas").fetchone()[0] == 12
        # o esquema de trabalho do dbt (staging e intermediate) não fica na base
        esquemas = {e for (e,) in conexao.execute(
            "select distinct table_schema from information_schema.tables").fetchall()}
    assert esquemas == {"main"}


def test_resultados_do_dbt_viram_verificacoes(tmp_path):
    """`run_results.json` dá o estado e as falhas; o `manifest.json`, a severidade (`error`/`warn`)."""
    alvo = tmp_path / "target"
    alvo.mkdir()
    (alvo / "run_results.json").write_text("""{"results": [
        {"unique_id": "test.transformacao_dbt.resultados_unicos", "status": "pass", "failures": 0},
        {"unique_id": "test.transformacao_dbt.roe_plausivel", "status": "warn", "failures": 3},
        {"unique_id": "model.transformacao_dbt.empresas", "status": "success", "failures": null}
    ]}""")
    (alvo / "manifest.json").write_text("""{"nodes": {
        "test.transformacao_dbt.resultados_unicos": {"name": "resultados_unicos", "config": {"severity": "ERROR"}},
        "test.transformacao_dbt.roe_plausivel": {"name": "roe_plausivel", "config": {"severity": "warn"}},
        "model.transformacao_dbt.empresas": {"name": "empresas", "config": {}}
    }}""")
    assert dbt_.ler_verificacoes(alvo) == [
        Verificacao("resultados_unicos", "erro", 0),
        Verificacao("roe_plausivel", "aviso", 3),
    ]


def test_teste_com_erro_de_execucao_falha(tmp_path):
    alvo = tmp_path / "target"
    alvo.mkdir()
    (alvo / "run_results.json").write_text("""{"results": [
        {"unique_id": "test.transformacao_dbt.roe_plausivel", "status": "error", "failures": null,
         "message": "Binder Error: coluna roe2 não existe"}
    ]}""")
    (alvo / "manifest.json").write_text("""{"nodes": {
        "test.transformacao_dbt.roe_plausivel": {"name": "roe_plausivel", "config": {"severity": "warn"}}
    }}""")
    with pytest.raises(dbt_.ErroDbt, match="roe_plausivel"):
        dbt_.ler_verificacoes(alvo)


def test_modelo_quebrado_falha_sem_deixar_base(tmp_path):
    projeto = tmp_path / "projeto"
    shutil.copytree(dbt_.PROJETO, projeto, ignore=shutil.ignore_patterns("target", "logs", ".user.yml"))
    modelo = projeto / "models" / "marts" / "empresas.sql"
    modelo.write_text(modelo.read_text() + "\nselect coluna_que_nao_existe from")
    destino = tmp_path / "dados" / "base.duckdb"
    destino.parent.mkdir()

    with pytest.raises(dbt_.ErroDbt) as erro:
        dbt_.transformar(brutos_das_fixtures(tmp_path), caminho_fixture("cad_cia_aberta.csv"), destino, projeto=projeto)

    assert "dbt build falhou" in str(erro.value)
    assert "empresas" in str(erro.value)  # o fim do log do dbt vai no detalhe
    assert list(destino.parent.iterdir()) == []


def test_sementes_iguais_ao_catalogo():
    """A semente `termos.csv` do dbt repete as contas do `catalogo.py`, que a forma pandas usa."""
    import csv

    from indicadores_cvm import catalogo

    esperado = []
    for valor in catalogo.VALORES:
        for demonstracao in ("consolidada", "individual"):
            for termo in valor.termos(demonstracao):
                esperado.append({
                    "valor": valor.id, "demonstracao": demonstracao, "grupo": termo.demonstracao,
                    "conta": termo.conta, "sinal": str(termo.sinal), "ordem_exerc": valor.coluna_da_cvm,
                    "vale_em_todos_os_formatos": str(valor.vale_em_todos_os_formatos).lower(),
                })
    with (dbt_.PROJETO / "seeds" / "termos.csv").open(encoding="utf-8") as arquivo:
        assert list(csv.DictReader(arquivo)) == esperado


def test_listas_do_projeto_iguais_ao_catalogo():
    import yaml

    from indicadores_cvm import catalogo

    projeto = yaml.safe_load((dbt_.PROJETO / "dbt_project.yml").read_text(encoding="utf-8"))
    assert projeto["vars"]["valores"] == [v.id for v in catalogo.VALORES]
    assert projeto["vars"]["indicadores"] == [i.id for i in catalogo.INDICADORES]
