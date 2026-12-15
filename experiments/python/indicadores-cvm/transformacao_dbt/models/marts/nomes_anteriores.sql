-- Cada nome que a empresa usou nos índices, com o primeiro e o último ano.
select
    i.cd_cvm as codigo_cvm,
    {{ aparar('i.denom_cia') }} as nome,
    min(i.ano) as primeiro_ano,
    max(i.ano) as ultimo_ano
from {{ ref('int_indices') }} i
where i.cd_cvm in (select codigo_cvm from {{ ref('int_documentos') }})
group by 1, 2
