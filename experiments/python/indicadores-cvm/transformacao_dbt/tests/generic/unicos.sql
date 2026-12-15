{# Uma linha por combinação repetida das colunas. #}
{% test unicos(model, colunas) %}
select {{ colunas | join(', ') }}, count(*) as vezes
from {{ model }}
group by {{ colunas | join(', ') }}
having count(*) > 1
{% endtest %}
