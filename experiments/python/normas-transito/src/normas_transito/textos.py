"""Todos os textos fixos do serviço, num só lugar, para o teste de expressões proibidas (SC-007; research R11).

Nenhum texto aqui aconselha, interpreta ou diz o que a pessoa deve fazer (Constituição VIII; FR-010).
"""

AVISO = (
    "Texto oficial e orientação publicada, com a fonte. "
    "Não é aconselhamento jurídico nem interpretação para um caso concreto."
)

COBERTURA = (
    "O serviço cobre o Código de Trânsito Brasileiro (Lei nº 9.503, de 23 de setembro de 1997), no texto vigente da "
    "compilação publicada no normas.leg.br, com as alterações anotadas nela; o roteiro do tema acidente-de-transito; "
    "e as orientações de órgãos públicos sobre esse tema. Resoluções do Contran, leis estaduais e municipais, "
    "portarias, jurisprudência e perguntas sobre casos concretos não são cobertas."
)

NAO_ENCONTREI_ROTA = "Não encontrei a rota {metodo} {caminho}."
NAO_ENCONTREI_NORMA = "Não encontrei a norma {norma}: o serviço cobre só o Código de Trânsito Brasileiro."
NAO_ENCONTREI_DISPOSITIVO = "Não encontrei o dispositivo {rotulo} no texto vigente do Código de Trânsito Brasileiro."
NAO_ENCONTREI_TEMA = "Não encontrei o tema {tema}: o serviço tem só o roteiro acidente-de-transito."
NAO_ENCONTREI_ORIENTACOES = "Não encontrei orientações guardadas para o tema {tema}."
NAO_ENCONTREI_FONTE = "Não encontrei uma cópia da compilação para responder, e a fonte falhou: {motivo}"

ERRO_INTERNO = "erro interno do serviço"
PEDIDO_INVALIDO = "pedido inválido"
