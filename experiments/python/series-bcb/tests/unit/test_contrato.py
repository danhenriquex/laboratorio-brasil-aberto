import jsonschema
import pytest

from tests.contrato import schema_da_resposta, validar_contrato, validar_corpo


def test_contrato_e_openapi_valido():
    validar_contrato()


def test_corpo_sem_meta_e_recusado():
    schema = schema_da_resposta("GET", "/v1/series", 200, "application/json")
    with pytest.raises(jsonschema.ValidationError):
        validar_corpo(schema, {"dados": []})


def test_rota_fora_do_contrato_falha():
    with pytest.raises(AssertionError):
        schema_da_resposta("GET", "/v1/nada", 200, "application/json")
    with pytest.raises(AssertionError):
        schema_da_resposta("GET", "/v1/series", 418, "application/json")
