"""Verificações nos dados da base nova, antes da troca (FR-023; data-model.md, `verificacoes`).

Cada verificação é uma consulta que conta falhas. Um `erro` com falhas aborta a troca (a carga falha); um `aviso` só
é registrado, porque dados publicados podem ser estranhos e verdadeiros (Constituição III). O resultado vai para a
tabela `verificacoes` da própria base.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from indicadores_cvm import catalogo
from indicadores_cvm.transformacao import Verificacao

COLUNAS_DE_EMPRESAS = (
    "codigo_cvm", "cnpj", "nome", "nome_comercial", "situacao", "data_registro", "data_cancelamento", "setor", "busca",
)
_CAMPOS = [v.id for v in catalogo.VALORES] + [i.id for i in catalogo.INDICADORES]
_NULO_SEM_MOTIVO = " + ".join(
    f"""(select count(*) from resultados r where r.{c} is null and not exists (
            select 1 from motivos m where m.codigo_cvm = r.codigo_cvm and m.ano = r.ano and m.campo = '{c}'))"""
    for c in _CAMPOS
)
_LISTA_DE_COLUNAS = ", ".join(f"'{c}'" for c in COLUNAS_DE_EMPRESAS)

VERIFICACOES: tuple[tuple[str, str, str], ...] = (
    ("resultados_unicos", "erro",
     "select count(*) from (select codigo_cvm, ano from resultados group by all having count(*) > 1)"),
    ("documentos_unicos", "erro",
     "select count(*) from (select codigo_cvm, ano from documentos group by all having count(*) > 1)"),
    ("motivo_para_cada_nulo", "erro", f"select {_NULO_SEM_MOTIVO}"),
    ("empresas_sem_colunas_de_pessoa", "erro",
     f"""select count(*) from information_schema.columns
         where table_name = 'empresas' and column_name not in ({_LISTA_DE_COLUNAS})"""),
    ("contas_obrigatorias_geral", "aviso",
     """select count(*) from resultados r join documentos d using (codigo_cvm, ano)
        where d.formato = 'geral' and (r.receita_liquida is null or r.lucro_liquido is null
              or r.patrimonio_liquido is null or r.ativo_total is null)"""),
    ("roe_plausivel", "aviso", "select count(*) from resultados where abs(roe) > 10"),
    ("liquidez_plausivel", "aviso", "select count(*) from resultados where liquidez_corrente > 100"),
    ("margem_plausivel", "aviso", "select count(*) from resultados where abs(margem_liquida) > 10"),
)


def verificar(destino: Path, forma: str = "pandas") -> list[Verificacao]:
    """Roda as verificações na base `destino` e grava o resultado na tabela `verificacoes`.

    Nas formas `pandas` e `polars`, as consultas acima; na forma `dbt`, os testes do projeto dbt, com os mesmos nomes e
    severidades (E11, research R7).
    """
    if forma == "dbt":
        from indicadores_cvm.transformacao import dbt_

        return dbt_.verificar(destino)
    with duckdb.connect(str(destino), read_only=True) as conexao:
        resultado = [
            Verificacao(teste, severidade, int(conexao.execute(consulta).fetchone()[0]))
            for teste, severidade, consulta in VERIFICACOES
        ]
    gravar(destino, resultado)
    return resultado


def gravar(destino: Path, verificacoes: list[Verificacao]) -> None:
    with duckdb.connect(str(destino)) as conexao:
        conexao.execute("create or replace table verificacoes (teste varchar primary key, severidade varchar, falhas integer)")
        conexao.executemany(
            "insert into verificacoes values (?, ?, ?)",
            [(v.teste, v.severidade, v.falhas) for v in sorted(verificacoes, key=lambda v: v.teste)],
        )


def erros(verificacoes: list[Verificacao]) -> list[Verificacao]:
    return [v for v in verificacoes if v.severidade == "erro" and v.falhas > 0]
