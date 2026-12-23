"""Revisão para quem estuda e aprovação das perguntas (T007)."""

from __future__ import annotations

import hashlib
from datetime import date

import pytest
import yaml

from rag_trilha.conjunto import ErroConjunto, aprovar, gerar_revisao, ler_conjunto
from rag_trilha.corpus import VERSAO, ler_corpus
from tests.conftest import ler_fixture

EXTRATO = ler_fixture("compilacao-extrato.html")
SHA = hashlib.sha256(EXTRATO).hexdigest()
HOJE = date(2026, 12, 23)


def _dados() -> dict:
    return {
        "versao_do_conjunto": 1,
        "corpus": {"norma": "Lei nº 9.503/1997 (CTB)", "versao": VERSAO, "sha256": SHA},
        "perguntas": [
            {
                "id": "var-sem-vitima",
                "texto": "Bati num carro parado e ninguém se machucou; posso ir embora?",
                "tipo": "parafrase",
                "comportamento": "responder",
                "grupo": "var",
                "fato": "sem vítima",
                "marcacoes": [
                    {"dispositivo": "art178_cpt", "nivel": "essencial"},
                    {"dispositivo": "art305_cpt", "nivel": "relacionado"},
                    {"dispositivo": "art304_cpt", "nivel": "nao_se_aplica"},
                ],
                "nota": "sem vítima, o 304 não se aplica",
            },
            {
                "id": "var-com-vitima",
                "texto": "Bati e o outro motorista se machucou; posso ir embora?",
                "tipo": "parafrase",
                "comportamento": "responder",
                "grupo": "var",
                "fato": "com vítima",
                "marcacoes": [{"dispositivo": "art304_cpt", "nivel": "essencial"}],
            },
            {
                "id": "fora-01",
                "texto": "Qual é a multa por estacionar na calçada em Campinas?",
                "tipo": "fora_do_escopo",
                "comportamento": "nao_encontrei",
                "marcacoes": [],
            },
        ],
    }


@pytest.fixture
def caminho(tmp_path):
    arquivo = tmp_path / "perguntas.yaml"
    arquivo.write_text(yaml.safe_dump(_dados(), allow_unicode=True, sort_keys=False), encoding="utf-8")
    return arquivo


@pytest.fixture
def corpus():
    return ler_corpus(EXTRATO, versao=VERSAO)


def test_revisao_traz_cada_pergunta_com_o_texto_da_lei(caminho, corpus):
    revisao = gerar_revisao(ler_conjunto(caminho), corpus)
    assert "## var-sem-vitima" in revisao and "## fora-01" in revisao
    assert "Bati num carro parado e ninguém se machucou; posso ir embora?" in revisao
    assert "parafrase" in revisao and "responder" in revisao
    assert "sem vítima" in revisao
    assert "sem vítima, o 304 não se aplica" in revisao
    # por nível, com rótulo, estado e texto do corpus
    bloco = revisao.split("## var-sem-vitima")[1].split("## var-com-vitima")[0]
    assert bloco.index("Essencial") < bloco.index("Relacionado") < bloco.index("Não se aplica")
    assert "art. 178, caput" in bloco and "`art178_cpt`" in bloco and "em_vigor" in bloco
    assert corpus.trechos["art178_cpt"].texto in bloco
    assert corpus.trechos["art305_cpt"].texto in bloco
    # sem marcações
    assert "fora das métricas de busca" in revisao.split("## fora-01")[1]
    # situação da aprovação
    assert "a aprovar" in bloco


def test_aprovar_grava_so_nas_pedidas_e_preserva_o_resto(caminho):
    antes = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    aprovadas = aprovar(caminho, ["var-sem-vitima", "fora-01"], por="Fulano", hoje=HOJE)
    assert aprovadas == ["var-sem-vitima", "fora-01"]
    depois = yaml.safe_load(caminho.read_text(encoding="utf-8"))

    assert depois["perguntas"][0]["conferida_por"] == "Fulano"
    assert str(depois["perguntas"][0]["conferida_em"]) == "2026-12-23"
    assert "conferida_por" not in depois["perguntas"][1]
    assert depois["perguntas"][2]["conferida_por"] == "Fulano"

    for pergunta in depois["perguntas"]:
        pergunta.pop("conferida_por", None)
        pergunta.pop("conferida_em", None)
    assert depois == antes  # o resto não muda, nem a versão
    assert ler_conjunto(caminho).versao == 1


def test_reaprovar_pergunta_ja_aprovada_sobe_a_versao(caminho):
    aprovar(caminho, ["var-sem-vitima"], por="Fulano", hoje=HOJE)
    assert ler_conjunto(caminho).versao == 1
    # a pergunta aprovada mudou e é aprovada de novo
    dados = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    dados["perguntas"][0]["marcacoes"][1]["nivel"] = "essencial"
    caminho.write_text(yaml.safe_dump(dados, allow_unicode=True, sort_keys=False), encoding="utf-8")
    aprovar(caminho, ["var-sem-vitima"], por="Fulano", hoje=date(2026, 12, 24))
    conjunto = ler_conjunto(caminho)
    assert conjunto.versao == 2
    assert conjunto.perguntas[0].conferida_em == "2026-12-24"


def test_aprovar_id_desconhecido(caminho):
    original = caminho.read_text(encoding="utf-8")
    with pytest.raises(ErroConjunto, match="lit-99") as erro:
        aprovar(caminho, ["var-sem-vitima", "lit-99"], por="Fulano", hoje=HOJE)
    assert erro.value.saida == 2
    assert caminho.read_text(encoding="utf-8") == original  # nada gravado


def test_comandos_revisar_e_aprovar(tmp_path, monkeypatch, capsys):
    from rag_trilha.__main__ import main

    dir_e10 = tmp_path / "e10"
    (dir_e10 / "verificacao").mkdir(parents=True)
    (dir_e10 / "verificacao" / f"ctb-compilacao-{VERSAO}.html").write_bytes(EXTRATO)
    monkeypatch.setenv("RAG_TRILHA_DIR_E10", str(dir_e10))
    monkeypatch.setenv("RAG_TRILHA_DIR_DADOS", str(tmp_path / "dados"))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "conjunto").mkdir()
    (tmp_path / "conjunto" / "perguntas.yaml").write_text(yaml.safe_dump(_dados(), allow_unicode=True), encoding="utf-8")

    assert main(["revisar"]) == 0
    assert "## var-com-vitima" in (tmp_path / "conjunto" / "revisao.md").read_text(encoding="utf-8")

    assert main(["aprovar", "fora-01", "--por", "Fulano"]) == 0
    assert "aprovadas por Fulano: fora-01" in capsys.readouterr().out
    assert main(["aprovar", "lit-99", "--por", "Fulano"]) == 2
    assert "lit-99" in capsys.readouterr().err
    texto = (tmp_path / "conjunto" / "perguntas.yaml").read_text(encoding="utf-8")
    assert "- {dispositivo: art178_cpt, nivel: essencial}" in texto  # marcações numa linha
