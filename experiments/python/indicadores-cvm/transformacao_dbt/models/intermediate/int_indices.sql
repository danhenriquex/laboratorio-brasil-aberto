-- Cada linha do índice com a data de referência, o ano (o de DT_REFER; com a data inválida, o do arquivo) e a versão.
with indices as (
    select *, {{ data_iso('dt_refer') }} as data from {{ ref('stg_indices') }}
)
select
    *,
    cast(coalesce(year(data), ano_arquivo) as integer) as ano,
    cast(versao as integer) as versao_n
from indices
