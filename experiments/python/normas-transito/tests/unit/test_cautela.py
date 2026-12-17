"""Nenhum texto do serviço aconselha ou interpreta um caso concreto (SC-007, Constituição VIII)."""

import json

import pytest
import yaml

from normas_transito import textos
from tests.conftest import CONTRATO, PROJETO

PROIBIDAS = [
    "você deve",
    "recomendamos",
    "recomenda-se",
    "o certo é",
    "procure um advogado",
    "você será",
    "você tem direito",
]


def _textos_do_modulo() -> list[str]:
    return [v for k, v in vars(textos).items() if not k.startswith("_") and isinstance(v, str)]


def _textos_json(valor) -> list[str]:
    if isinstance(valor, str):
        return [valor]
    if isinstance(valor, dict):
        return [t for v in valor.values() for t in _textos_json(v)]
    if isinstance(valor, list):
        return [t for v in valor for t in _textos_json(v)]
    return []


def _textos_da_curadoria() -> list[str]:
    return [
        t
        for arquivo in sorted((PROJETO / "curadoria").glob("*.json"))
        for t in _textos_json(json.loads(arquivo.read_text(encoding="utf-8")))
    ]


def test_ha_textos_para_conferir():
    assert len(_textos_do_modulo()) >= 10


@pytest.mark.parametrize("expressao", PROIBIDAS)
def test_sem_expressao_proibida(expressao):
    achados = [t for t in _textos_do_modulo() + _textos_da_curadoria() if expressao in t.lower()]
    assert achados == []


def test_aviso_igual_ao_contrato():
    contrato = yaml.safe_load(CONTRATO.read_text(encoding="utf-8"))
    assert textos.AVISO == contrato["components"]["schemas"]["Aviso"]["const"]
