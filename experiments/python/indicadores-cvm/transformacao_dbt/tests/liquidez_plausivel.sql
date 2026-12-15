{{ config(severity = 'warn') }}
select codigo_cvm, ano, liquidez_corrente from {{ ref('resultados') }} where liquidez_corrente > 100
