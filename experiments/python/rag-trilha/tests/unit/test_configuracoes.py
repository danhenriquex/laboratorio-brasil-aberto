"""As configurações versionadas são válidas, e cada modelo do R1 tem o formato do research R3 (T008).

As do gate do R7 não são de busca: o test_gate as confere.
"""

from __future__ import annotations

import pytest
import yaml

from rag_trilha.busca_config import ler_busca
from rag_trilha.embeddings import Formato
from rag_trilha.rodada import ler_configuracao
from tests.conftest import PROJETO

PASTA = PROJETO / "configuracoes"
NOMES = sorted(p.stem for p in PASTA.glob("*.yaml") if "gate" not in (yaml.safe_load(p.read_text(encoding="utf-8")) or {}))


@pytest.mark.parametrize("nome", NOMES)
def test_cada_configuracao_le_e_tem_formato_valido(nome):
    configuracao = ler_configuracao(nome, PASTA)
    if ler_busca(configuracao.get("busca")).tipo == "esparsa":
        assert "embedding" not in configuracao  # R3: a esparsa roda sem modelo
        return
    Formato.da_configuracao(configuracao["embedding"].get("formato"))


@pytest.mark.parametrize(
    ("nome", "modelo", "pergunta", "trecho"),
    [
        ("r1-bge-m3", "BAAI/bge-m3", "{texto}", "{texto}"),
        ("r1-e5-large", "intfloat/multilingual-e5-large", "query: {texto}", "passage: {texto}"),
        ("r1-arctic-l-v2", "Snowflake/snowflake-arctic-embed-l-v2.0", "query: {texto}", "{texto}"),
    ],
)
def test_formato_de_cada_modelo_aberto(nome, modelo, pergunta, trecho):
    configuracao = ler_configuracao(nome, PASTA)
    assert configuracao["embedding"]["modelo"] == modelo
    assert Formato.da_configuracao(configuracao["embedding"].get("formato")) == Formato(pergunta=pergunta, trecho=trecho)
