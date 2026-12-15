-- Os valores-base de cada documento entregue lado a lado, e cada indicador com o seu motivo de vazio.
with valores as (
    select
        codigo_cvm, ano, formato,
        {% for campo in var('valores') -%}
        max(numero) filter (where campo = '{{ campo }}') as {{ campo }}{{ "," if not loop.last }}
        {% endfor %}
    from {{ ref('int_valores') }}
    group by codigo_cvm, ano, formato
),

motivos as (
    select
        *,
        {% for indicador in var('indicadores') -%}
        {{ motivo_do_indicador(indicador) }} as {{ indicador }}_motivo{{ "," if not loop.last }}
        {% endfor %}
    from valores
)

select
    *,
    {% for indicador in var('indicadores') -%}
    case when {{ indicador }}_motivo is null then {{ formula_do_indicador(indicador) }} end as {{ indicador }}{{ "," if not loop.last }}
    {% endfor %}
from motivos
