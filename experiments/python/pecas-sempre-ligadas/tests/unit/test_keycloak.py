import base64
import json

import pytest

from pecas.keycloak import papeis_do_token


def token_com(payload: dict) -> str:
    def b64(dados: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(dados).encode()).decode().rstrip("=")

    return f"{b64({'alg': 'RS256', 'typ': 'JWT'})}.{b64(payload)}.assinatura"


def test_extrai_os_papeis_de_realm():
    token = token_com({"realm_access": {"roles": ["default-roles-produto", "usuario", "admin"]}})
    assert papeis_do_token(token) == {"default-roles-produto", "usuario", "admin"}


def test_token_sem_papeis_devolve_conjunto_vazio():
    assert papeis_do_token(token_com({"sub": "x"})) == set()


def test_token_malformado_e_erro():
    with pytest.raises(ValueError):
        papeis_do_token("nao-e-um-jwt")
