-- As empresas com documento na base: do cadastro, ou, sem cadastro, do índice mais recente (situação DESCONHECIDA).
-- A coluna busca junta o nome, o nome comercial e os nomes anteriores, sem acentos e em minúsculas.
with codigos as (
    select distinct codigo_cvm from {{ ref('int_documentos') }}
),

cadastro as (
    select
        case when length({{ aparar('cd_cvm') }}) >= 6 then {{ aparar('cd_cvm') }}
             else lpad({{ aparar('cd_cvm') }}, 6, '0') end as codigo_cvm,
        *
    from {{ ref('stg_cadastro') }}
    -- linhas repetidas do mesmo código são iguais nas colunas permitidas (conferido nos dados reais)
    qualify row_number() over (
        partition by codigo_cvm
        order by cnpj_cia, denom_social, denom_comerc, sit, dt_reg, dt_cancel, setor_ativ
    ) = 1
),

recentes as (
    select *
    from {{ ref('int_indices') }}
    qualify row_number() over (
        partition by cd_cvm
        order by ano desc, dt_refer desc, versao_n desc, dt_receb desc, {{ id_ordenavel('id_doc') }} desc
    ) = 1
),

empresas as (
    select
        c.codigo_cvm,
        {{ digitos('coalesce(k.cnpj_cia, r.cnpj_cia)') }} as cnpj,
        case when k.codigo_cvm is not null then {{ aparar('k.denom_social') }} else {{ aparar('r.denom_cia') }} end as nome,
        {{ ou_nulo('k.denom_comerc') }} as nome_comercial,
        case when k.codigo_cvm is not null then coalesce({{ ou_nulo('k.sit') }}, 'DESCONHECIDA')
             else 'DESCONHECIDA' end as situacao,
        {{ data_iso('k.dt_reg') }} as data_registro,
        {{ data_iso('k.dt_cancel') }} as data_cancelamento,
        {{ ou_nulo('k.setor_ativ') }} as setor
    from codigos c
    left join cadastro k on k.codigo_cvm = c.codigo_cvm
    left join recentes r on r.cd_cvm = c.codigo_cvm
),

termos as (
    select codigo_cvm, 0 as posicao, nome as termo from empresas
    union all
    select codigo_cvm, 1, nome_comercial from empresas
    union all
    select codigo_cvm, 1 + row_number() over (partition by codigo_cvm order by primeiro_ano, nome), nome
    from {{ ref('nomes_anteriores') }}
),

busca as (
    select codigo_cvm, string_agg(termo, '|' order by posicao) as busca
    from (
        select codigo_cvm, {{ sem_acentos('termo') }} as termo, min(posicao) as posicao
        from termos
        where termo is not null and termo <> ''
        group by all
    )
    group by codigo_cvm
)

select e.*, coalesce(b.busca, '') as busca
from empresas e
left join busca b using (codigo_cvm)
