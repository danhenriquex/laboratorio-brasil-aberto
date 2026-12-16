{# As fórmulas do R9, em DOUBLE, nas mesmas operações e na mesma ordem da forma pandas (calcular_indicadores). #}

{% macro duplo(coluna) -%}
    cast({{ coluna }} as double)
{%- endmacro %}

{# O motivo de cada indicador vazio, ou nulo quando o indicador tem valor. #}
{% macro motivo_do_indicador(indicador) -%}
    case when formato <> 'geral' then 'nao-se-aplica-ao-formato'
    {% if indicador == 'margem_liquida' -%}
         when lucro_liquido is null or receita_liquida is null then 'conta-ausente'
         when receita_liquida <= 0 then 'denominador-zero-ou-negativo'
    {%- elif indicador == 'margem_bruta' -%}
         when resultado_bruto is null or receita_liquida is null then 'conta-ausente'
         when receita_liquida <= 0 then 'denominador-zero-ou-negativo'
    {%- elif indicador == 'roe' -%}
         when lucro_controladores is null or patrimonio_controladores is null then 'conta-ausente'
         when patrimonio_controladores_inicio is null then 'sem-patrimonio-do-inicio'
         when patrimonio_controladores_inicio <= 0 or patrimonio_controladores <= 0 then 'denominador-zero-ou-negativo'
    {%- elif indicador == 'divida_liquida_sobre_pl' -%}
         when divida_bruta is null or caixa is null or patrimonio_liquido is null then 'conta-ausente'
         when patrimonio_liquido <= 0 then 'denominador-zero-ou-negativo'
    {%- elif indicador == 'liquidez_corrente' -%}
         when ativo_circulante is null or passivo_circulante is null then 'conta-ausente'
         when passivo_circulante <= 0 then 'denominador-zero-ou-negativo'
    {%- elif indicador == 'crescimento_receita' -%}
         when receita_liquida is null or receita_anterior is null then 'conta-ausente'
         when receita_anterior <= 0 then 'base-negativa-ou-zero'
    {%- elif indicador == 'crescimento_lucro' -%}
         when lucro_liquido is null or lucro_anterior is null then 'conta-ausente'
         when lucro_anterior <= 0 then 'base-negativa-ou-zero'
    {%- elif indicador == 'giro_do_ativo' -%}
         when receita_liquida is null or ativo_total is null then 'conta-ausente'
         when ativo_total <= 0 then 'denominador-zero-ou-negativo'
    {%- else -%}
         {{ exceptions.raise_compiler_error("indicador sem fórmula: " ~ indicador) }}
    {%- endif %}
    end
{%- endmacro %}

{# A fórmula de cada indicador, sem as condições de vazio. #}
{% macro formula_do_indicador(indicador) -%}
    {% if indicador == 'margem_liquida' -%}
        {{ duplo('lucro_liquido') }} / {{ duplo('receita_liquida') }}
    {%- elif indicador == 'margem_bruta' -%}
        {{ duplo('resultado_bruto') }} / {{ duplo('receita_liquida') }}
    {%- elif indicador == 'roe' -%}
        {{ duplo('lucro_controladores') }}
            / (({{ duplo('patrimonio_controladores_inicio') }} + {{ duplo('patrimonio_controladores') }}) / 2.0::double)
    {%- elif indicador == 'divida_liquida_sobre_pl' -%}
        ({{ duplo('divida_bruta') }} - {{ duplo('caixa') }}) / {{ duplo('patrimonio_liquido') }}
    {%- elif indicador == 'liquidez_corrente' -%}
        {{ duplo('ativo_circulante') }} / {{ duplo('passivo_circulante') }}
    {%- elif indicador == 'crescimento_receita' -%}
        {{ duplo('receita_liquida') }} / {{ duplo('receita_anterior') }} - 1.0::double
    {%- elif indicador == 'crescimento_lucro' -%}
        {{ duplo('lucro_liquido') }} / {{ duplo('lucro_anterior') }} - 1.0::double
    {%- elif indicador == 'giro_do_ativo' -%}
        {{ duplo('receita_liquida') }} / {{ duplo('ativo_total') }}
    {%- else -%}
        {{ exceptions.raise_compiler_error("indicador sem fórmula: " ~ indicador) }}
    {%- endif %}
{%- endmacro %}
