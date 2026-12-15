-- Os valores-base de cada documento entregue, um por linha (R7): a soma dos termos presentes, na escala, em reais
-- com centavos (meio para cima). Sem nenhum termo, vazio com conta-ausente; com só parte, a premissa soma-parcial.
with documentos as (
    select * from {{ ref('int_documentos') }} where situacao = 'entregue'
),

contas as (
    -- linhas idênticas repetidas contam uma vez; valores diferentes já tiraram o documento (conta repetida)
    select cd_cvm, ano, grupo, ordem_exerc, cd_conta, min(valor) as valor
    from {{ ref('int_contas_escolhidas') }}
    group by all
),

termos as (
    select
        d.codigo_cvm, d.ano, d.formato, d.fator, t.valor as campo, t.vale_em_todos_os_formatos,
        count(*) as termos,
        count(c.valor) as presentes,
        sum(t.sinal * c.valor) as soma
    from documentos d
    join {{ ref('termos') }} t on t.demonstracao = d.demonstracao
    left join contas c
      on c.cd_cvm = d.codigo_cvm and c.ano = d.ano
     and c.grupo = t.grupo and c.ordem_exerc = t.ordem_exerc and c.cd_conta = t.conta
    group by all
)

select
    codigo_cvm,
    ano,
    formato,
    campo,
    case when formato <> 'geral' and not vale_em_todos_os_formatos then null
         when presentes = 0 then null
         else cast(round(soma * fator, 2) as decimal(38, 2))
    end as numero,
    case when formato <> 'geral' and not vale_em_todos_os_formatos then 'nao-se-aplica-ao-formato'
         when presentes = 0 then 'conta-ausente'
    end as motivo,
    case when (formato = 'geral' or vale_em_todos_os_formatos) and 0 < presentes and presentes < termos
         then 'soma-parcial'
    end as premissa
from termos
