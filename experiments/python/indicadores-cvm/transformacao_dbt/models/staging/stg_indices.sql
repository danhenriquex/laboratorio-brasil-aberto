-- O índice de cada ano (dfp_cia_aberta_{ano}.csv), com o ano do arquivo.
{% for arquivo in var('indices') %}
select
    {{ arquivo.ano }} as ano_arquivo,
    CD_CVM as cd_cvm, DT_REFER as dt_refer, VERSAO as versao, DENOM_CIA as denom_cia, CNPJ_CIA as cnpj_cia,
    ID_DOC as id_doc, DT_RECEB as dt_receb, LINK_DOC as link_doc
from {{ ler_csv(arquivo.caminho) }}
{% if not loop.last %}union all{% endif %}
{% endfor %}
