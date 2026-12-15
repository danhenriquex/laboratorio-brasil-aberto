-- A tabela empresas só tem as colunas previstas: nenhuma do responsável, de contato ou de endereço (R11).
{{ config(severity = 'error') }}
-- depends_on: {{ ref('empresas') }}
select column_name
from information_schema.columns
where table_name = 'empresas'
  and column_name not in ('codigo_cvm', 'cnpj', 'nome', 'nome_comercial', 'situacao', 'data_registro',
                          'data_cancelamento', 'setor', 'busca')
