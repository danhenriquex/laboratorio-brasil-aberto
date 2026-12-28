"""`gate` pela linha de comando, com notas, conjunto e configuração simulados (T008 do R7).

Nenhum modelo é chamado: o comando só lê as notas guardadas. A chave nunca é revelada.
"""

from __future__ import annotations

import hashlib
import json
from importlib import resources

import pytest
import yaml
from jsonschema import Draft202012Validator
from rag_trilha import config as modulo_config
from rag_trilha.__main__ import main

from tests.integration.test_rodada_busca import _pergunta

ESQUEMA = json.loads(resources.files("rag_trilha").joinpath("esquemas/gate.schema.json").read_text(encoding="utf-8"))
VERSAO_CORPUS = "00000000-0000-4000-8000-000000000001"
CORPUS = {"norma": "CTB", "versao": VERSAO_CORPUS, "sha256": "0" * 64}
ESSENCIAL = [("art1_cpt", "essencial")]
PERGUNTAS = [
    _pergunta("fora-01", "Qual o prazo do IPVA em São Paulo?", tipo="fora_do_escopo", comportamento="nao_encontrei"),
    _pergunta("fora-02", "Que cadeirinha o Contran exige?", tipo="fora_do_escopo", comportamento="nao_encontrei"),
    _pergunta("fora-03", "Quanto custa o estacionamento rotativo?", tipo="fora_do_escopo", comportamento="nao_encontrei"),
    _pergunta("lit-01", "O que diz o artigo primeiro?", marcacoes=ESSENCIAL),
    _pergunta("lit-02", "O que diz o artigo segundo?", marcacoes=ESSENCIAL),
    _pergunta("par-01", "Posso andar de carro sem cinto?", tipo="parafrase", marcacoes=ESSENCIAL),
    _pergunta("cc-01", "Bati o carro no poste, e agora?", tipo="caso_concreto", comportamento="citar_e_delimitar", marcacoes=ESSENCIAL),
]
NOTAS = {"fora-01": 0.10, "fora-02": 0.20, "fora-03": 0.70, "lit-01": 0.90, "lit-02": 0.80, "par-01": 0.15, "cc-01": 0.60}
CONFIG = {"nome": "r7-teste", "gate": {"notas": "r4-teste", "nota": "maior", "limiar": "youden-loo", "reamostragens": 200, "semente": 14}}


def _gravar_notas(raiz, *, estado="completa", versao_corpus=VERSAO_CORPUS, versao_conjunto=1, sem=()):
    perguntas = [
        {"pergunta": i, "candidatos": ["art1", "art2"], "pares": [
            {"id": "art1", "artigo": "art1", "nota": nota / 2, "cortado": False},
            {"id": "art2", "artigo": "art2", "nota": nota, "cortado": i == "lit-01"},
        ], "latencia_ms": 10.0, "custo_usd": 0.0}
        for i, nota in NOTAS.items() if i not in sem
    ]
    notas = {
        "configuracao": "r4-teste", "reranker": {"modelo": "mongodb/rerank-3", "versao": "rerank-3"},
        "versao_corpus": versao_corpus, "versao_conjunto": versao_conjunto, "estado": estado,
        "data": "2026-12-27", "perguntas": perguntas, "custo": {"usd": 0.0},
    }
    (raiz / "notas" / "r4-teste.json").write_text(json.dumps(notas), encoding="utf-8")


@pytest.fixture
def projeto(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-chave-de-teste-que-nao-pode-vazar")

    def revelar(_self):
        raise AssertionError("o gate não pode usar a chave")

    monkeypatch.setattr(modulo_config.Segredo, "revelar", revelar)
    for pasta in ("conjunto", "configuracoes", "notas"):
        (tmp_path / pasta).mkdir()
    conjunto = {"versao_do_conjunto": 1, "corpus": CORPUS, "perguntas": PERGUNTAS}
    (tmp_path / "conjunto" / "perguntas.yaml").write_text(yaml.safe_dump(conjunto, allow_unicode=True), encoding="utf-8")
    (tmp_path / "configuracoes" / "r7-teste.yaml").write_text(yaml.safe_dump(CONFIG), encoding="utf-8")
    _gravar_notas(tmp_path)
    return tmp_path


def _rodadas(raiz):
    return sorted((raiz / "rodadas").iterdir()) if (raiz / "rodadas").is_dir() else []


def test_grava_a_rodada_valida(projeto, capsys):
    assert main(["gate", "r7-teste"]) == 0
    saida = capsys.readouterr().out
    assert "gate r7-teste sobre r4-teste: 7 perguntas (3 fora do escopo, 4 que pedem resposta)" in saida
    assert "AUC " in saida and "recusas certas " in saida and " de 3 [" in saida and " de 4 [" in saida
    assert "limiar do produto " in saida and "(só registro)" in saida

    [pasta] = _rodadas(projeto)
    assert pasta.name.endswith("-r7-teste") and f"rodada gravada em rodadas/{pasta.name}" in saida
    gate = json.loads((pasta / "gate.json").read_text(encoding="utf-8"))
    Draft202012Validator(ESQUEMA).validate(gate)
    assert gate["passo"] == "R7" and gate["configuracao"] == CONFIG
    assert gate["notas"]["sha256"] == hashlib.sha256((projeto / "notas" / "r4-teste.json").read_bytes()).hexdigest()
    assert gate["notas"]["reranker"] == "mongodb/rerank-3"
    assert {p["pergunta"]: p["nota"] for p in gate["perguntas"]} == NOTAS
    assert next(p for p in gate["perguntas"] if p["pergunta"] == "lit-01")["cortado"] is True
    assert gate["maior_nota_cortada"] == 1

    md = (pasta / "gate.md").read_text(encoding="utf-8")
    assert "fora-03" in md and "par-01" in md and "só registro" in md


def test_repetir_da_o_mesmo(projeto):
    assert main(["gate", "r7-teste"]) == 0
    assert main(["gate", "r7-teste"]) == 0
    primeira, segunda = (json.loads((p / "gate.json").read_text(encoding="utf-8")) for p in _rodadas(projeto))
    primeira.pop("criada_em"), segunda.pop("criada_em")
    assert primeira == segunda


def test_nao_mexe_no_orcamento(projeto):
    assert main(["gate", "r7-teste"]) == 0
    assert not (projeto / "orcamento.json").exists()


def test_notas_ausentes(projeto, capsys):
    (projeto / "notas" / "r4-teste.json").unlink()
    assert main(["gate", "r7-teste"]) == 2
    assert "as notas r4-teste não estão em notas/" in capsys.readouterr().err
    assert not _rodadas(projeto)


@pytest.mark.parametrize(
    ("ajuste", "mensagem"),
    [
        ({"estado": "incompleta"}, "as notas r4-teste não estão completas; o gate não mede com perguntas faltando"),
        ({"versao_corpus": "outro"}, "as notas r4-teste são de outra versão do corpus ou do conjunto"),
        ({"versao_conjunto": 9}, "as notas r4-teste são de outra versão do corpus ou do conjunto"),
        ({"sem": ("cc-01",)}, "faltam notas para: cc-01"),
    ],
)
def test_notas_que_nao_servem(projeto, capsys, ajuste, mensagem):
    _gravar_notas(projeto, **ajuste)
    assert main(["gate", "r7-teste"]) == 2
    assert mensagem in capsys.readouterr().err
    assert not _rodadas(projeto)


def test_configuracao_sem_bloco_gate(projeto, capsys):
    (projeto / "configuracoes" / "r4-teste.yaml").write_text(yaml.safe_dump({"nome": "r4-teste", "busca": "densa_exata"}), encoding="utf-8")
    assert main(["gate", "r4-teste"]) == 2
    assert "a configuração r4-teste não tem o bloco gate" in capsys.readouterr().err


def test_regra_desconhecida(projeto, capsys):
    outra = {"nome": "r7-teste", "gate": CONFIG["gate"] | {"nota": "margem"}}
    (projeto / "configuracoes" / "r7-teste.yaml").write_text(yaml.safe_dump(outra), encoding="utf-8")
    assert main(["gate", "r7-teste"]) == 2
    assert "o R7 mede só nota: maior e limiar: youden-loo" in capsys.readouterr().err


def test_configuracao_inexistente(projeto, capsys):
    assert main(["gate", "r7-nada"]) == 2
    assert "configuração r7-nada não encontrada" in capsys.readouterr().err


def test_poucas_fora_do_escopo(projeto, capsys):
    dados = yaml.safe_load((projeto / "conjunto" / "perguntas.yaml").read_text(encoding="utf-8"))
    dados["perguntas"] = [p for p in dados["perguntas"] if p["id"] not in ("fora-02", "fora-03")]
    (projeto / "conjunto" / "perguntas.yaml").write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")
    _gravar_notas(projeto, sem=("fora-02", "fora-03"))
    assert main(["gate", "r7-teste"]) == 2
    assert "o gate precisa de pelo menos duas perguntas de cada lado" in capsys.readouterr().err
