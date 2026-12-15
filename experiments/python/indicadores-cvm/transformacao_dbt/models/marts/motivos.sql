-- Uma linha por coluna vazia de resultados, com o motivo.
select codigo_cvm, ano, campo, motivo
from {{ ref('int_valores') }}
where motivo is not null
{% for indicador in var('indicadores') %}
union all
select codigo_cvm, ano, '{{ indicador }}' as campo, {{ indicador }}_motivo as motivo
from {{ ref('int_indicadores') }}
where {{ indicador }}_motivo is not null
{% endfor %}
