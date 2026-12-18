-- Índices que não vêm de chave primária; aplicados depois da cópia (research R7).
create index motivos_empresa_ano on motivos (codigo_cvm, ano);
create index premissas_empresa_ano on premissas_aplicadas (codigo_cvm, ano);
create index nomes_anteriores_empresa on nomes_anteriores (codigo_cvm);
