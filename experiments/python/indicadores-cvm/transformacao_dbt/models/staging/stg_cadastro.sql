-- O cadastro, só com as colunas permitidas (research.md R11): nenhuma do responsável, de contato ou de endereço.
select CNPJ_CIA as cnpj_cia, DENOM_SOCIAL as denom_social, DENOM_COMERC as denom_comerc, CD_CVM as cd_cvm, SIT as sit,
       DT_REG as dt_reg, DT_CANCEL as dt_cancel, SETOR_ATIV as setor_ativ, CATEG_REG as categ_reg
from {{ ler_csv(var('cadastro')) }}
