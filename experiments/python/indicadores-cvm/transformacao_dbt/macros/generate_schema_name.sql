{# O esquema configurado é usado como está (trabalho), sem o prefixo do alvo; as tabelas finais ficam em main. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name is not none else target.schema }}
{%- endmacro %}
