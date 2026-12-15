-- As linhas das contas usadas (as da semente termos), de BPA, BPP e DRE, consolidadas (con) e individuais (ind).
{% for arquivo in var('demonstracoes') %}
select
    '{{ arquivo.grupo }}' as grupo, '{{ arquivo.tipo }}' as tipo,
    CD_CVM as cd_cvm, DT_REFER as dt_refer, VERSAO as versao, ORDEM_EXERC as ordem_exerc, CD_CONTA as cd_conta,
    DS_CONTA as ds_conta, VL_CONTA as vl_conta, MOEDA as moeda, ESCALA_MOEDA as escala_moeda
from {{ ler_csv(arquivo.caminho) }}
where CD_CONTA in (select conta from {{ ref('termos') }})
{% if not loop.last %}union all{% endif %}
{% endfor %}
