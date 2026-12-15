select
    codigo_cvm, ano,
    {% for campo in var('valores') -%}
    {{ campo }},
    {% endfor %}
    {% for indicador in var('indicadores') -%}
    {{ indicador }}{{ "," if not loop.last }}
    {% endfor %}
from {{ ref('int_indicadores') }}
