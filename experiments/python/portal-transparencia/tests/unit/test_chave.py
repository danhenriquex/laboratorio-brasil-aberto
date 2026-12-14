"""A chave da fonte: mascarada em toda representação (research.md, R10; FR-020)."""

import json
import pickle

import pytest

from portal_transparencia.chave import Chave
from tests.conftest import CANARIO


def test_representacoes_mascaradas():
    chave = Chave(CANARIO)
    assert repr(chave) == "***"
    assert str(chave) == "***"
    assert format(chave) == "***"
    assert f"{chave}" == "***"
    assert f"{chave!r}" == "***"
    assert "%s" % chave == "***"


def test_valor_devolve_o_texto():
    assert Chave(CANARIO).valor() == CANARIO


def test_igualdade():
    assert Chave(CANARIO) == Chave(CANARIO)
    assert Chave(CANARIO) != Chave("outra")
    assert hash(Chave(CANARIO)) == hash(Chave(CANARIO))


def test_vazia_recusada_sem_citar_valor():
    with pytest.raises(ValueError) as erro:
        Chave("")
    assert "''" not in str(erro.value)


def test_nao_serializa():
    objeto = {"chave": Chave(CANARIO)}
    with pytest.raises(Exception):
        pickle.dumps(objeto)
    texto = json.dumps(objeto, default=str)
    assert CANARIO not in texto


def test_dentro_de_outras_estruturas():
    assert CANARIO not in repr([Chave(CANARIO)])
    assert CANARIO not in repr({"k": Chave(CANARIO)})
