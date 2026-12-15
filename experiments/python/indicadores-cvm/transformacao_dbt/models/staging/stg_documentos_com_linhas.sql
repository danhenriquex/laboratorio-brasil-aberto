-- Todo documento com alguma linha em alguma demonstração, de qualquer conta.
{% for arquivo in var('demonstracoes') %}
select distinct CD_CVM as cd_cvm, DT_REFER as dt_refer, VERSAO as versao
from {{ ler_csv(arquivo.caminho) }}
{% if not loop.last %}union{% endif %}
{% endfor %}
