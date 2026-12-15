-- As linhas usadas de cada documento escolhido, só da demonstração escolhida, com o valor como número exato.
select
    e.cd_cvm, e.ano, c.grupo, c.ordem_exerc, c.cd_conta, c.ds_conta, c.moeda, c.escala_moeda,
    cast(c.vl_conta as decimal(38, 10)) as valor
from {{ ref('int_documentos_escolhidos') }} e
join {{ ref('stg_contas') }} c
  on c.cd_cvm = e.cd_cvm and c.dt_refer = e.dt_refer and c.versao = e.versao and c.tipo = e.tipo
