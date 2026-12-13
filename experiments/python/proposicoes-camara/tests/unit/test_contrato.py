import jsonschema
import pytest

from tests.contrato import schema_da_resposta, validar_contrato, validar_corpo

META = {
    "fonte": "Câmara dos Deputados — Dados Abertos",
    "url_fonte": "https://dadosabertos.camara.leg.br/api/v2/votacoes/1-1/votos",
    "url_documentacao": "https://dadosabertos.camara.leg.br/swagger/api.html",
    "licenca": "sem licença formal; dados públicos e gratuitos (FAQ da Câmara)",
    "coletado_em": "2026-12-13T15:00:00.123Z",
    "desatualizado": False,
    "consultas": [
        {
            "url_fonte": "https://dadosabertos.camara.leg.br/api/v2/votacoes/1-1/votos",
            "coletado_em": "2026-12-13T15:00:00.123Z",
            "desatualizado": False,
        }
    ],
}
VOTO = {"deputado_id": 1, "nome": "Fulano", "partido": "PL", "uf": "SP", "voto": "sim", "voto_fonte": "Sim"}


def _votos(voto):
    return {"dados": {"votacao_id": "1-1", "nominal": True, "votos": [voto]}, "meta": META}


def test_contrato_e_openapi_valido():
    validar_contrato()


def test_corpo_sem_meta_e_recusado():
    schema = schema_da_resposta("GET", "/v1/proposicoes/{id}/tramitacao", 200, "application/json")
    with pytest.raises(jsonschema.ValidationError):
        validar_corpo(schema, {"dados": []})


def test_voto_com_dado_pessoal_a_mais_e_recusado():
    schema = schema_da_resposta("GET", "/v1/votacoes/{id}/votos", 200, "application/json")
    validar_corpo(schema, _votos(VOTO))
    with pytest.raises(jsonschema.ValidationError):
        validar_corpo(schema, _votos({**VOTO, "email": "dep.fulano@camara.leg.br"}))


def test_rota_fora_do_contrato_falha():
    with pytest.raises(AssertionError):
        schema_da_resposta("GET", "/v1/nada", 200, "application/json")
    with pytest.raises(AssertionError):
        schema_da_resposta("GET", "/v1/proposicoes", 418, "application/json")
