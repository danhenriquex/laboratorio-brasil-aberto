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

FONTE = "normas.leg.br — compilação vigente da Câmara dos Deputados"
NORMA_CTB = "Lei nº 9.503, de 23 de setembro de 1997 (Código de Trânsito Brasileiro)"
LICENCA = "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)"

VIGENCIA_NAO_INFORMADA = "a fonte não informa a vigência desta alteração"
VIGENCIA_ORIGINAL = (
    "texto original da Lei nº 9.503/1997, sem alteração anotada na compilação; a lei foi publicada no "
    "Diário Oficial da União de 24/09/1997 (retificada em 25/09/1997), e o art. 340 diz: "
    "\"Este Código entra em vigor cento e vinte dias após a data de sua publicação.\""
)
AVISO_PRAZO_RELATIVO = (
    "A fonte informa a vigência como um prazo contado da publicação da norma alteradora; a data de "
    "entrada em vigor está nessa norma, e o serviço não calcula a data."
)
AVISO_VIGENCIA_FUTURA = (
    "A fonte informa vigência futura ({texto}): na data da coleta, este texto ainda não estava em vigor."
)
