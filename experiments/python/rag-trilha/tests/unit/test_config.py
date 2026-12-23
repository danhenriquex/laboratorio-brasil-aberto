from pathlib import Path

import pytest

from rag_trilha.config import Configuracao, Segredo, ler_env


def test_padroes_sem_env(tmp_path):
    config = Configuracao.carregar(env={}, arquivo_env=tmp_path / ".env")
    assert config.chave_openrouter is None
    assert config.dir_dados == Path("dados")
    assert config.dir_e10 == Path("../normas-transito/dados")
    assert config.prazo_modelo_s == 60.0


def test_le_o_env_e_o_ambiente_vale_mais(tmp_path):
    arquivo = tmp_path / ".env"
    arquivo.write_text(
        "# comentário\nexport OPENROUTER_API_KEY='sk-do-arquivo'\nRAG_TRILHA_DIR_DADOS=/tmp/a\nRAG_TRILHA_PRAZO_MODELO_S=30\n",
        encoding="utf-8",
    )
    config = Configuracao.carregar(env={"RAG_TRILHA_DIR_DADOS": "/tmp/b"}, arquivo_env=arquivo)
    assert config.chave_openrouter == Segredo("sk-do-arquivo")
    assert config.dir_dados == Path("/tmp/b")
    assert config.prazo_modelo_s == 30.0


def test_a_chave_nao_aparece(tmp_path):
    config = Configuracao.do_ambiente({"OPENROUTER_API_KEY": "sk-segredo-123"})
    assert "sk-segredo-123" not in repr(config)
    assert "sk-segredo-123" not in str(config.chave_openrouter)
    assert "sk-segredo-123" not in f"{config.chave_openrouter}"
    assert config.chave_openrouter.revelar() == "sk-segredo-123"


@pytest.mark.parametrize("valor", ["abc", "0", "-1", "inf", "nan"])
def test_prazo_invalido(valor):
    with pytest.raises(ValueError, match="RAG_TRILHA_PRAZO_MODELO_S"):
        Configuracao.do_ambiente({"RAG_TRILHA_PRAZO_MODELO_S": valor})


def test_ler_env_inexistente(tmp_path):
    assert ler_env(tmp_path / "nada") == {}
