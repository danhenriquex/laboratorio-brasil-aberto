"""Conjunto de avaliação: schema, regras entre campos, conferência contra o corpus, grupos, aprovação e contagem (T006)."""

from __future__ import annotations

import copy
import hashlib
import json

import pytest
import yaml

from rag_trilha.__main__ import main
from rag_trilha.conjunto import ErroConjunto, conferir_contra_corpus, contagens, ler_conjunto
from rag_trilha.corpus import VERSAO, ler_corpus
from tests.conftest import SPEC, ler_fixture

EXTRATO = ler_fixture("compilacao-extrato.html")
SHA = hashlib.sha256(EXTRATO).hexdigest()


def _pergunta(id_: str, **campos) -> dict:
    base = {
        "id": id_,
        "texto": "Deixar de prestar socorro é crime?",
        "tipo": "literal",
        "comportamento": "responder",
        "marcacoes": [{"dispositivo": "art304_cpt", "nivel": "essencial"}],
    }
    base.update(campos)
    return base


def _conjunto(*perguntas: dict) -> dict:
    return {
        "versao_do_conjunto": 1,
        "corpus": {"norma": "Lei nº 9.503/1997 (CTB)", "versao": VERSAO, "sha256": SHA},
        "perguntas": list(perguntas) or [_pergunta("lit-01")],
    }


def _gravar(tmp_path, dados: dict):
    caminho = tmp_path / "perguntas.yaml"
    caminho.write_text(yaml.safe_dump(dados, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return caminho


def _ler(tmp_path, dados: dict):
    return ler_conjunto(_gravar(tmp_path, dados))


@pytest.fixture
def corpus():
    return ler_corpus(EXTRATO, versao=VERSAO)


# --- schema ------------------------------------------------------------------------------------------------------


def test_o_schema_do_pacote_e_o_do_contrato():
    from rag_trilha.conjunto import ESQUEMA

    assert ESQUEMA == json.loads((SPEC / "contracts" / "conjunto.schema.json").read_text(encoding="utf-8"))


def test_conjunto_valido(tmp_path):
    conjunto = _ler(tmp_path, _conjunto())
    assert conjunto.versao == 1
    assert conjunto.corpus["sha256"] == SHA
    pergunta = conjunto.perguntas[0]
    assert pergunta.id == "lit-01" and pergunta.essenciais == {"art304_cpt"}


@pytest.mark.parametrize("tipo", ["literal", "parafrase", "varias_normas", "fora_do_escopo", "caso_concreto", "varios_saltos"])
def test_os_seis_tipos(tmp_path, tipo):
    comportamento = {"fora_do_escopo": "nao_encontrei", "caso_concreto": "citar_e_delimitar"}.get(tipo, "responder")
    _ler(tmp_path, _conjunto(_pergunta("p-1", tipo=tipo, comportamento=comportamento)))


@pytest.mark.parametrize(
    "campos",
    [
        {"tipo": "opiniao"},
        {"comportamento": "aconselhar"},
        {"marcacoes": [{"dispositivo": "art304_cpt", "nivel": "importante"}]},
        {"tipo": "fora_do_escopo", "comportamento": "responder"},
        {"tipo": "fora_do_escopo", "comportamento": "citar_e_delimitar"},
        {"tipo": "caso_concreto", "comportamento": "responder"},
        {"grupo": "var-x"},
        {"conferida_por": "Fulano"},
        {"campo_novo": 1},
    ],
)
def test_schema_recusa(tmp_path, campos):
    with pytest.raises(ErroConjunto) as erro:
        _ler(tmp_path, _conjunto(_pergunta("p-1", **campos)))
    assert erro.value.saida == 2
    assert "p-1" in str(erro.value) or "perguntas" in str(erro.value)


def test_id_com_hifen_e_aceito(tmp_path):
    marcacoes = [{"dispositivo": "art312-1_cpt", "nivel": "essencial"}]
    _ler(tmp_path, _conjunto(_pergunta("p-1", marcacoes=marcacoes)))


def test_data_de_aprovacao_sem_aspas_no_yaml(tmp_path):
    caminho = tmp_path / "perguntas.yaml"
    caminho.write_text(
        f"versao_do_conjunto: 1\ncorpus: {{norma: CTB, versao: {VERSAO}, sha256: '{SHA}'}}\n"
        "perguntas:\n- id: lit-01\n  texto: Deixar de prestar socorro é crime?\n  tipo: literal\n"
        "  comportamento: responder\n  marcacoes: [{dispositivo: art304_cpt, nivel: essencial}]\n"
        "  conferida_por: Fulano\n  conferida_em: 2026-12-23\n",
        encoding="utf-8",
    )
    pergunta = ler_conjunto(caminho).perguntas[0]
    assert pergunta.conferida_em == "2026-12-23" and pergunta.aprovada


def test_ids_de_pergunta_repetidos(tmp_path):
    with pytest.raises(ErroConjunto, match="lit-01"):
        _ler(tmp_path, _conjunto(_pergunta("lit-01"), _pergunta("lit-01")))


def test_dispositivo_repetido_na_mesma_pergunta(tmp_path):
    marcacoes = [{"dispositivo": "art304_cpt", "nivel": "essencial"}, {"dispositivo": "art304_cpt", "nivel": "relacionado"}]
    with pytest.raises(ErroConjunto, match="p-1.*art304_cpt"):
        _ler(tmp_path, _conjunto(_pergunta("p-1", marcacoes=marcacoes)))


# --- conferência contra o corpus ---------------------------------------------------------------------------------


def test_id_inexistente_recusa_o_conjunto_inteiro(tmp_path, corpus):
    conjunto = _ler(
        tmp_path,
        _conjunto(_pergunta("lit-01"), _pergunta("lit-02", marcacoes=[{"dispositivo": "art999_cpt", "nivel": "essencial"}])),
    )
    with pytest.raises(ErroConjunto) as erro:
        conferir_contra_corpus(conjunto, corpus)
    assert f"pergunta lit-02: dispositivo art999_cpt não existe na versão {VERSAO}" in str(erro.value)
    assert erro.value.saida == 2


def test_id_sem_texto_proprio_e_recusado(tmp_path, corpus):
    conjunto = _ler(tmp_path, _conjunto(_pergunta("lit-01", marcacoes=[{"dispositivo": "art305", "nivel": "essencial"}])))
    with pytest.raises(ErroConjunto, match="pergunta lit-01: dispositivo art305 não tem texto próprio"):
        conferir_contra_corpus(conjunto, corpus)


def test_versao_do_corpus_diferente(tmp_path, corpus):
    dados = _conjunto()
    dados["corpus"]["versao"] = "00000000-0000-0000-0000-000000000000"
    with pytest.raises(ErroConjunto, match="versão"):
        conferir_contra_corpus(_ler(tmp_path, dados), corpus)


def test_todas_as_marcacoes_existem(tmp_path, corpus):
    conferir_contra_corpus(_ler(tmp_path, _conjunto()), corpus)


# --- grupos ------------------------------------------------------------------------------------------------------


def _grupo(essenciais_b: list[str]) -> dict:
    return _conjunto(
        _pergunta("var-sem-vitima", grupo="var", fato="sem vítima", marcacoes=[{"dispositivo": "art178_cpt", "nivel": "essencial"}]),
        _pergunta(
            "var-com-vitima",
            grupo="var",
            fato="com vítima",
            marcacoes=[{"dispositivo": d, "nivel": "essencial"} for d in essenciais_b],
        ),
    )


def test_grupo_com_essenciais_diferentes(tmp_path):
    conjunto = _ler(tmp_path, _grupo(["art176_cpt", "art304_cpt"]))
    assert contagens(conjunto).grupos == {"var": ["var-sem-vitima", "var-com-vitima"]}


def test_grupo_com_os_mesmos_essenciais_e_recusado(tmp_path):
    with pytest.raises(ErroConjunto, match="grupo var"):
        _ler(tmp_path, _grupo(["art178_cpt"]))


def test_grupo_de_uma_pergunta_so_e_recusado(tmp_path):
    with pytest.raises(ErroConjunto, match="grupo solo"):
        _ler(tmp_path, _conjunto(_pergunta("p-1", grupo="solo", fato="sem vítima")))


# --- aprovação e contagem ----------------------------------------------------------------------------------------


def test_so_as_aprovadas_entram_para_rodar(tmp_path):
    conjunto = _ler(
        tmp_path,
        _conjunto(_pergunta("lit-01", conferida_por="Fulano", conferida_em="2026-12-23"), _pergunta("lit-02")),
    )
    assert [p.id for p in conjunto.aprovadas()] == ["lit-01"]


def test_contagem_por_tipo_grupos_e_faltam_aprovar(tmp_path):
    dados = _grupo(["art176_cpt", "art304_cpt"])
    dados["perguntas"].append(_pergunta("fora-01", tipo="fora_do_escopo", comportamento="nao_encontrei", marcacoes=[]))
    dados["perguntas"][0].update(conferida_por="Fulano", conferida_em="2026-12-23")
    resumo = contagens(_ler(tmp_path, dados))
    assert resumo.por_tipo == {"literal": 2, "fora_do_escopo": 1}
    assert resumo.faltam_aprovar == ["var-com-vitima", "fora-01"]
    assert resumo.total == 3 and resumo.aprovadas == 1
    assert resumo.sem_essenciais == ["fora-01"]


def test_comando_conferir(tmp_path, monkeypatch, capsys):
    dir_e10 = tmp_path / "e10"
    (dir_e10 / "verificacao").mkdir(parents=True)
    (dir_e10 / "verificacao" / f"ctb-compilacao-{VERSAO}.html").write_bytes(EXTRATO)
    monkeypatch.setenv("RAG_TRILHA_DIR_E10", str(dir_e10))
    monkeypatch.setenv("RAG_TRILHA_DIR_DADOS", str(tmp_path / "dados"))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "conjunto").mkdir()
    dados = _grupo(["art176_cpt", "art304_cpt"])
    _gravar(tmp_path / "conjunto", dados)

    assert main(["conferir"]) == 0
    saida = capsys.readouterr().out
    assert "literal: 2" in saida
    assert "var: var-sem-vitima, var-com-vitima" in saida
    assert "faltam aprovar 2" in saida

    ruim = copy.deepcopy(dados)
    ruim["perguntas"][0]["marcacoes"][0]["dispositivo"] = "art999_cpt"
    _gravar(tmp_path / "conjunto", ruim)
    assert main(["conferir"]) == 2
    assert "pergunta var-sem-vitima: dispositivo art999_cpt não existe" in capsys.readouterr().err
