-- Um documento por empresa e ano (R7): o de maior DT_REFER e, nele, o de maior versão; no empate, o entregue por
-- último e o de maior número. Com a demonstração escolhida: a consolidada quando há DRE consolidada.
with escolhidos as (
    select *
    from {{ ref('int_indices') }}
    qualify row_number() over (
        partition by cd_cvm, ano
        order by dt_refer desc, versao_n desc, dt_receb desc, {{ id_ordenavel('id_doc') }} desc
    ) = 1
)
select
    e.*,
    case when exists (
        select 1 from {{ ref('stg_contas') }} c
        where c.cd_cvm = e.cd_cvm and c.dt_refer = e.dt_refer and c.versao = e.versao
          and c.tipo = 'con' and c.grupo = 'DRE'
    ) then 'con' else 'ind' end as tipo,
    exists (
        select 1 from {{ ref('stg_documentos_com_linhas') }} l
        where l.cd_cvm = e.cd_cvm and l.dt_refer = e.dt_refer and l.versao = e.versao
    ) as com_linhas
from escolhidos e
