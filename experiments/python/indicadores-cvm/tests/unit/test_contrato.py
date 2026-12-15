"""O contrato em si: válido, e rígido onde a Constituição pede (campos fechados, sem dados pessoais)."""

import pytest
from jsonschema import ValidationError

from tests.contrato import schema_do_componente, validar_contrato, validar_corpo

VALOR = {"valor": "490829000000.00", "motivo": None, "premissas": ["consolidada-quando-existe"]}
RESULTADO = {
    "ano": 2024,
    "situacao": "entregue",
    "possivelmente_incompleto": False,
    "motivo": None,
    "documento": {
        "versao": 1,
        "data_entrega": "2025-03-05",
        "data_fim_exercicio": "2024-12-31",
        "demonstracao": "consolidada",
        "formato": "geral",
        "escala_original": "MIL",
        "link": "https://www.rad.cvm.gov.br/ENET/frmExibirArquivoIPEExterno.aspx?NumeroProtocoloEntrega=1",
    },
    "valores": {"receita_liquida": VALOR},
    "indicadores": {"margem_liquida": {"valor": "7.54", "unidade": "%", "motivo": None}},
    "comparacao": None,
    "motivo_comparacao": "nao-pedida",
}
EMPRESA = {
    "codigo_cvm": "009512",
    "cnpj": "33000167000101",
    "nome": "PETROLEO BRASILEIRO S.A. PETROBRAS",
    "nome_comercial": None,
    "nomes_anteriores": [],
    "situacao": "ATIVO",
    "setor": "Petróleo e Gás",
    "anos": [2023, 2024],
}


def test_contrato_valido():
    validar_contrato()


def test_resultado_com_valor_inexistente_recusado():
    schema = schema_do_componente("ResultadoAno")
    validar_corpo(schema, RESULTADO)
    with pytest.raises(ValidationError):
        validar_corpo(schema, {**RESULTADO, "valores": {**RESULTADO["valores"], "roe": VALOR}})


def test_empresa_com_email_recusada():
    schema = schema_do_componente("Empresa")
    validar_corpo(schema, EMPRESA)
    with pytest.raises(ValidationError):
        validar_corpo(schema, {**EMPRESA, "email": "ri@exemplo.invalid"})


def test_problema_carga_em_andamento_aceito():
    validar_corpo(
        schema_do_componente("Problema"),
        {
            "type": "urn:brasil-aberto:problema:carga-em-andamento",
            "title": "Carga em andamento",
            "status": 409,
            "detail": "já há uma carga em andamento",
            "correlacao_id": "abc",
        },
    )
