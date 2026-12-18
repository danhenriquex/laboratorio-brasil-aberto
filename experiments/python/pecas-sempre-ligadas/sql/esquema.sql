-- E12: as tabelas da base do E9 (transformacao/tabelas.py e a tabela arquivos) em Postgres (research R7).
-- Tipos: varchar → text, decimal(38,2) → numeric(38,2), double → double precision. As mesmas chaves primárias do E9.
-- motivos e premissas_aplicadas não têm chave no E9: ganham índice em (codigo_cvm, ano), que a pergunta 6 usa.

drop table if exists empresas, nomes_anteriores, documentos, resultados, motivos, premissas_aplicadas,
    verificacoes, arquivos, series_anuais cascade;

create table empresas (
    codigo_cvm varchar(6) primary key, cnpj varchar(14), nome text, nome_comercial text, situacao text,
    data_registro date, data_cancelamento date, setor text, busca text
);
create table nomes_anteriores (codigo_cvm varchar(6), nome text, primeiro_ano integer, ultimo_ano integer);
create table documentos (
    codigo_cvm varchar(6), ano integer, data_fim_exercicio date, versao integer, id_documento text,
    data_entrega date, link_documento text, demonstracao text, formato text, escala_original text,
    situacao text, motivo text, primary key (codigo_cvm, ano)
);
create table resultados (
    codigo_cvm varchar(6), ano integer,
    receita_liquida numeric(38,2),
    resultado_bruto numeric(38,2),
    lucro_liquido numeric(38,2),
    lucro_controladores numeric(38,2),
    patrimonio_liquido numeric(38,2),
    patrimonio_controladores numeric(38,2),
    ativo_total numeric(38,2),
    ativo_circulante numeric(38,2),
    passivo_circulante numeric(38,2),
    divida_bruta numeric(38,2),
    caixa numeric(38,2),
    receita_anterior numeric(38,2),
    lucro_anterior numeric(38,2),
    patrimonio_controladores_inicio numeric(38,2),
    margem_liquida double precision,
    margem_bruta double precision,
    roe double precision,
    divida_liquida_sobre_pl double precision,
    liquidez_corrente double precision,
    crescimento_receita double precision,
    crescimento_lucro double precision,
    giro_do_ativo double precision,
    primary key (codigo_cvm, ano)
);
create table motivos (codigo_cvm varchar(6), ano integer, campo text, motivo text);
create table premissas_aplicadas (codigo_cvm varchar(6), ano integer, campo text, premissa text);
create table verificacoes (teste text primary key, severidade text, falhas integer);
create table arquivos (
    ano integer primary key, url text, sha256 text, etag text, data_arquivo timestamp, coletado_em timestamp,
    empresas integer, documentos integer, linhas_lidas integer
);
-- Selic e IPCA do ano, do SGS do Banco Central, com as regras do cliente_e2.py do E9 (research R8).
create table series_anuais (
    ano integer primary key, selic_ano numeric, ipca_ano numeric, fonte text not null, coletado_em timestamptz not null
);

-- Índices criados depois da carga (copiar_base.py), para não pagar a manutenção linha a linha.
