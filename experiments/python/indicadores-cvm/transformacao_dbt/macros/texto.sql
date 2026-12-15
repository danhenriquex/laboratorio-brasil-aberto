{# As mesmas regras de texto da forma pandas (pandas_.py). #}

{# Um CSV da CVM: ISO-8859-1, ";", tudo como texto. Campos vazios ficam como texto vazio, como no pandas
   (keep_default_na=False): o marcador de nulo é um texto que não aparece nos arquivos. Aspas são texto, como no
   pandas (QUOTE_NONE): nenhum campo traz ";", e há descrições como `"Senior Notes" Reestruturados` (DFP 2018). #}
{% macro ler_csv(caminho) -%}
    read_csv('{{ caminho | replace("'", "''") }}', encoding = 'latin-1', delim = ';', header = true,
             all_varchar = true, quote = '', escape = '', nullstr = '<<nulo-inexistente>>')
{%- endmacro %}

{# Tira os espaços ASCII das pontas (_aparar). #}
{% macro aparar(coluna) -%}
    regexp_replace({{ coluna }}, '^[ \t\n\r\f\v]+|[ \t\n\r\f\v]+$', '', 'g')
{%- endmacro %}

{# Nulo quando vazio depois de aparar (_ou_nulo). #}
{% macro ou_nulo(coluna) -%}
    nullif({{ aparar(coluna) }}, '')
{%- endmacro %}

{# Data AAAA-MM-DD válida, ou nulo (_data). #}
{% macro data_iso(coluna) -%}
    case when regexp_full_match({{ coluna }}, '[0-9]{4}-[0-9]{2}-[0-9]{2}') then try_cast({{ coluna }} as date) end
{%- endmacro %}

{# Só os dígitos (_digitos). #}
{% macro digitos(coluna) -%}
    regexp_replace({{ coluna }}, '[^0-9]', '', 'g')
{%- endmacro %}

{# Minúsculas e sem acentos (entradas.sem_acentos). #}
{% macro sem_acentos(coluna) -%}
    strip_accents(lower({{ coluna }}))
{%- endmacro %}

{# Chave de desempate pelo número do documento (_id_ordenavel). #}
{% macro id_ordenavel(coluna) -%}
    lpad({{ coluna }}, 20, '0')
{%- endmacro %}
