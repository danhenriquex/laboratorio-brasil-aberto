-- Toda coluna vazia de resultados tem uma linha em motivos.
{{ config(severity = 'error') }}
{% for campo in var('valores') + var('indicadores') %}
select r.codigo_cvm, r.ano, '{{ campo }}' as campo
from {{ ref('resultados') }} r
where r.{{ campo }} is null
  and not exists (
      select 1 from {{ ref('motivos') }} m
      where m.codigo_cvm = r.codigo_cvm and m.ano = r.ano and m.campo = '{{ campo }}'
  )
{% if not loop.last %}union all{% endif %}
{% endfor %}
