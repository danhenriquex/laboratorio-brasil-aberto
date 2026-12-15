-- Documentos do plano geral sem receita, lucro, patrimônio ou ativo total.
{{ config(severity = 'warn') }}
select r.codigo_cvm, r.ano
from {{ ref('resultados') }} r
join {{ ref('documentos') }} d using (codigo_cvm, ano)
where d.formato = 'geral'
  and (r.receita_liquida is null or r.lucro_liquido is null or r.patrimonio_liquido is null or r.ativo_total is null)
