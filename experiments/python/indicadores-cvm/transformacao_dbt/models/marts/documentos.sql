select
    codigo_cvm, ano, data_fim_exercicio, versao, id_documento, data_entrega, link_documento, demonstracao, formato,
    escala_original, situacao, motivo
from {{ ref('int_documentos') }}
