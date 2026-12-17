"""Verificação de conformidade com o contrato (adaptado do E3).

Sem suíte de caixa-preta separada: cada resposta dos testes de integração passa por `validar_resposta`, que acha
no `openapi.yaml` o schema da rota, do status e do `Content-Type` e valida o corpo com `jsonschema`.
"""

from __future__ import annotations

from functools import cache
from typing import Any
from urllib.parse import urlsplit

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate as validar_especificacao

from tests.conftest import CONTRATO


@cache
def _documento() -> dict[str, Any]:
    return yaml.safe_load(CONTRATO.read_text(encoding="utf-8"))


def validar_contrato() -> None:
    validar_especificacao(_documento())


def _seguir(no: Any, documento: dict[str, Any]) -> Any:
    """Segue os `$ref` locais do próprio nó, sem descer nos filhos."""
    while isinstance(no, dict) and "$ref" in no:
        alvo: Any = documento
        for parte in no["$ref"].removeprefix("#/").split("/"):
            alvo = alvo[parte]
        no = {**alvo, **{k: v for k, v in no.items() if k != "$ref"}}
    return no


def _resolver(no: Any, documento: dict[str, Any]) -> Any:
    """O schema com os `components` do contrato ao lado, para o jsonschema resolver os `$ref`.

    O E3 expandia os `$ref` recursivamente; aqui o `Dispositivo` é recursivo (`subdispositivos`), e a expansão não
    termina.
    """
    return {**_seguir(no, documento), "components": documento["components"]}


_VERIFICADOR = FormatChecker(formats=("date", "date-time"))


@_VERIFICADOR.checks("uri")
def _uri(valor: object) -> bool:
    """`uri` absoluta (o jsonschema só checa esse formato com um pacote extra)."""
    if not isinstance(valor, str):
        return True
    partes = urlsplit(valor)
    return bool(partes.scheme and partes.netloc) and " " not in valor


def schema_da_resposta(metodo: str, modelo_da_rota: str, status: int, tipo: str) -> dict[str, Any]:
    documento = _documento()
    rota = documento["paths"].get(modelo_da_rota)
    if rota is None:
        raise AssertionError(f"rota {modelo_da_rota} não está no contrato")
    operacao = rota.get(metodo.lower())
    if operacao is None:
        raise AssertionError(f"{metodo} {modelo_da_rota} não está no contrato")
    resposta = operacao["responses"].get(str(status))
    if resposta is None:
        raise AssertionError(f"status {status} não está no contrato de {metodo} {modelo_da_rota}")
    resposta = _seguir(resposta, documento)
    conteudo = resposta.get("content", {})
    if tipo not in conteudo:
        raise AssertionError(f"Content-Type {tipo} não está no contrato de {metodo} {modelo_da_rota} {status}")
    return _resolver(conteudo[tipo]["schema"], documento)


def validar_corpo(schema: dict[str, Any], corpo: Any) -> None:
    Draft202012Validator(schema, format_checker=_VERIFICADOR).validate(corpo)


def validar_resposta(metodo: str, modelo_da_rota: str, resposta) -> None:
    tipo = resposta.headers.get("content-type", "").split(";")[0].strip()
    schema = schema_da_resposta(metodo, modelo_da_rota, resposta.status_code, tipo)
    if tipo.endswith("json"):
        validar_corpo(schema, resposta.json())
    else:
        validar_corpo(schema, resposta.text)
