-- Situação, demonstração, formato e escala de cada documento escolhido (R7, R8).
with resumo as (
    select
        cd_cvm, ano,
        bool_or(moeda <> 'REAL') as moeda_diferente,
        count(distinct escala_moeda) as escalas,
        min(escala_moeda) as escala,
        bool_or(grupo = 'BPA' and cd_conta = '1.01' and ordem_exerc = 'ÚLTIMO'
                and {{ aparar('ds_conta') }} = 'Ativo Circulante') as geral,
        bool_or(grupo = 'DRE' and cd_conta = '3.01' and ordem_exerc = 'ÚLTIMO'
                and contains(ds_conta, 'Intermediação Financeira')) as financeira,
        bool_or(grupo = 'DRE' and cd_conta = '3.01' and ordem_exerc = 'ÚLTIMO'
                and contains(ds_conta, 'Seguradoras')) as seguradora
    from {{ ref('int_contas_escolhidas') }}
    group by cd_cvm, ano
),

repetidas as (
    select distinct cd_cvm, ano
    from {{ ref('int_contas_escolhidas') }}
    group by cd_cvm, ano, grupo, ordem_exerc, cd_conta
    having count(distinct valor) > 1
),

documentos as (
    select
        e.cd_cvm, e.ano, e.data, e.versao_n, e.id_doc, e.dt_receb, e.link_doc, e.com_linhas,
        case when e.com_linhas then case e.tipo when 'con' then 'consolidada' else 'individual' end end as demonstracao,
        case when e.com_linhas then
            case when coalesce(r.geral, false) then 'geral'
                 when coalesce(r.financeira, false) then 'instituicao_financeira'
                 when coalesce(r.seguradora, false) then 'seguradora'
                 else 'outro' end
        end as formato,
        case when e.com_linhas and r.escalas = 1 and r.escala in ('MIL', 'UNIDADE') then r.escala end as escala_original,
        coalesce(r.moeda_diferente, false) as moeda_diferente,
        p.cd_cvm is not null as repetida
    from {{ ref('int_documentos_escolhidos') }} e
    left join resumo r on r.cd_cvm = e.cd_cvm and r.ano = e.ano
    left join repetidas p on p.cd_cvm = e.cd_cvm and p.ano = e.ano
),

com_motivo as (
    select
        *,
        case when not com_linhas then 'sem-demonstracoes'
             when data is null then 'data-invalida'
             when moeda_diferente then 'moeda-diferente-do-real'
             when escala_original is null then 'escala-desconhecida'
             when repetida then 'conta-repetida-com-valores-diferentes'
        end as motivo
    from documentos
)

select
    cd_cvm as codigo_cvm,
    ano,
    data as data_fim_exercicio,
    versao_n as versao,
    {{ ou_nulo('id_doc') }} as id_documento,
    {{ data_iso('dt_receb') }} as data_entrega,
    {{ ou_nulo('link_doc') }} as link_documento,
    demonstracao,
    formato,
    escala_original,
    case when motivo is null then 'entregue' else 'fora_do_padrao' end as situacao,
    motivo,
    case escala_original when 'MIL' then 1000 when 'UNIDADE' then 1 end as fator
from com_motivo
