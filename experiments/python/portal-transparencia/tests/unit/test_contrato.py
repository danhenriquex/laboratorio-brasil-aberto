"""O contrato em si: válido, e rígido onde a Constituição pede (procedência, dados pessoais)."""

import pytest
from jsonschema import ValidationError

from tests.contrato import schema_da_resposta, schema_do_componente, validar_contrato, validar_corpo

ROTA_MES = "/v1/municipios/{codigo_ibge}/transferencias/{mes}"
NOME = {"codigo": "1", "nome": "x"}
ITEM = {
    "id": 1,
    "tipo": "Constitucionais e Royalties",
    "valor": "10.00",
    "orgao": NOME,
    "tipo_favorecido": "Administração Pública Municipal",
    "favorecido": NOME,
    "funcao": NOME,
    "programa": NOME,
    "acao": NOME,
    "modalidade": NOME,
}


def test_contrato_valido():
    validar_contrato()


def test_mes_sem_meta_recusado():
    schema = schema_da_resposta("GET", ROTA_MES, 200, "application/json")
    with pytest.raises(ValidationError):
        validar_corpo(schema, {"dados": {}})


def test_item_com_cpf_recusado():
    schema = schema_do_componente("ItemTransferencia")
    validar_corpo(schema, ITEM)
    with pytest.raises(ValidationError):
        validar_corpo(schema, {**ITEM, "cpf": "***.456.789-**"})


def test_favorecido_pode_ser_nulo():
    validar_corpo(schema_do_componente("ItemTransferencia"), {**ITEM, "favorecido": None})


def test_problema_servico_no_limite_aceito():
    validar_corpo(
        schema_do_componente("Problema"),
        {
            "type": "urn:brasil-aberto:problema:servico-no-limite",
            "title": "Serviço no limite de consultas à fonte",
            "status": 503,
            "detail": "tente de novo",
            "correlacao_id": "abc",
        },
    )
