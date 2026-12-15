{{ config(severity = 'warn') }}
select codigo_cvm, ano, margem_liquida from {{ ref('resultados') }} where abs(margem_liquida) > 10
