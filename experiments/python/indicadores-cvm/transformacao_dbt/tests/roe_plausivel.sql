{{ config(severity = 'warn') }}
select codigo_cvm, ano, roe from {{ ref('resultados') }} where abs(roe) > 10
