"""O que as formas pandas e polars têm em comum: as tabelas finais e as listas tiradas do catálogo (E11).

Fica fora de `pandas_.py` para a forma polars não importar o pandas (a memória medida seria a dos dois).
"""

from __future__ import annotations

from decimal import Decimal

from indicadores_cvm import catalogo

COLUNAS_CADASTRO = [
    "CNPJ_CIA", "DENOM_SOCIAL", "DENOM_COMERC", "CD_CVM", "SIT", "DT_REG", "DT_CANCEL", "SETOR_ATIV", "CATEG_REG",
]  # lista permitida (R11): nenhuma coluna do responsável, de contato ou de endereço
GRUPOS = ("BPA", "BPP", "DRE")
TIPOS = {"con": "consolidada", "ind": "individual"}
ULTIMO, PENULTIMO = "ÚLTIMO", "PENÚLTIMO"
ESCALAS = {"MIL": Decimal(1000), "UNIDADE": Decimal(1)}
CONTAS_USADAS = sorted({t.conta for v in catalogo.VALORES for d in ("consolidada", "individual") for t in v.termos(d)})
VALORES = [v.id for v in catalogo.VALORES]
INDICADORES = [i.id for i in catalogo.INDICADORES]

DDL = f"""
create or replace table empresas (
    codigo_cvm varchar(6) primary key, cnpj varchar(14), nome varchar, nome_comercial varchar, situacao varchar,
    data_registro date, data_cancelamento date, setor varchar, busca varchar
);
create or replace table nomes_anteriores (codigo_cvm varchar(6), nome varchar, primeiro_ano integer, ultimo_ano integer);
create or replace table documentos (
    codigo_cvm varchar(6), ano integer, data_fim_exercicio date, versao integer, id_documento varchar,
    data_entrega date, link_documento varchar, demonstracao varchar, formato varchar, escala_original varchar,
    situacao varchar, motivo varchar, primary key (codigo_cvm, ano)
);
create or replace table resultados (
    codigo_cvm varchar(6), ano integer,
    {", ".join(f"{v} decimal(38,2)" for v in VALORES)},
    {", ".join(f"{i} double" for i in INDICADORES)},
    primary key (codigo_cvm, ano)
);
create or replace table motivos (codigo_cvm varchar(6), ano integer, campo varchar, motivo varchar);
create or replace table premissas_aplicadas (codigo_cvm varchar(6), ano integer, campo varchar, premissa varchar);
create or replace table verificacoes (teste varchar primary key, severidade varchar, falhas integer);
"""
