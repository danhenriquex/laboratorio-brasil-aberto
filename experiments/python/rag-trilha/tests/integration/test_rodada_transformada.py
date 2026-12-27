"""`transformar` e `rodar --so-busca` com o modelo e o embedding falsos, de ponta a ponta (fundação do R5)."""

from __future__ import annotations

import json

import pytest
import yaml
from jsonschema import Draft202012Validator

from rag_trilha.__main__ import main
from rag_trilha.transformacao.falso import ModeloFalso
from tests.integration.test_rodada_busca import ESQUEMA_RODADA, _fabrica, projeto  # noqa: F401  (fixture)

BASE = {"embedding": {"modelo": "falso"}, "trecho": {"divisao": "dispositivo", "entrega": "artigo"}, "busca": "densa_exata", "k_contexto": 10}
TRANSFORMACAO = {"prompt": "r5-v1", "modelo": "falso"}
COM_ESSENCIAIS = ["lit-01", "par-01", "var-a", "var-b"]


def _configurar(raiz, nome, **extra):
    (raiz / "configuracoes" / f"{nome}.yaml").write_text(yaml.safe_dump({"nome": nome, **BASE, **extra}), encoding="utf-8")


def _modelo(_definicao, _config):
    return ModeloFalso()


def _main(*argv):
    return main(list(argv), fabrica_embedding=_fabrica, fabrica_modelo=_modelo)


@pytest.fixture
def r5(projeto):  # noqa: F811
    _configurar(projeto, "base")
    _configurar(projeto, "r5-hyde", transformacao={**TRANSFORMACAO, "tecnica": "hyde", "versoes": 1})
    _configurar(projeto, "r5-multiplas", transformacao={**TRANSFORMACAO, "tecnica": "multiplas", "versoes": 3, "k_rrf": 60})
    assert _main("indexar", "base") == 0
    return projeto


def _rodada(raiz, nome):
    pasta = next(p for p in sorted((raiz / "rodadas").iterdir()) if p.name.endswith(f"-{nome}"))
    rodada = json.loads((pasta / "rodada.json").read_text(encoding="utf-8"))
    linhas = [json.loads(l) for l in (pasta / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()]
    return rodada, linhas


def test_rodar_sem_transformacoes_recusa(r5, capsys):
    assert _main("rodar", "r5-hyde", "--so-busca") == 2
    assert "rode transformar r5-hyde" in capsys.readouterr().err


def test_transformar_grava_e_depois_diz_que_ja_esta_completa(r5, capsys):
    assert _main("transformar", "r5-hyde") == 0
    saida = capsys.readouterr().out
    assert "transformações hyde-r5-v1-falso: 4 perguntas, 0 na original" in saida
    dados = json.loads((r5 / "transformacoes" / "hyde-r5-v1-falso.json").read_text(encoding="utf-8"))
    assert dados["estado"] == "completa" and [p["pergunta"] for p in dados["perguntas"]] == COM_ESSENCIAIS
    assert _main("transformar", "r5-hyde") == 0
    assert "já estão completas; use --refazer" in capsys.readouterr().out


def test_transformar_em_partes(r5, capsys):
    assert _main("transformar", "r5-hyde", "--ate", "2") == 0
    dados = json.loads((r5 / "transformacoes" / "hyde-r5-v1-falso.json").read_text(encoding="utf-8"))
    assert dados["estado"] == "incompleta" and len(dados["perguntas"]) == 2 and dados["vetores"] is None
    assert _main("transformar", "r5-hyde") == 0
    assert "retomando hyde-r5-v1-falso da pergunta 3 de 4" in capsys.readouterr().out


def test_sem_o_bloco_recusa(r5, capsys):
    assert _main("transformar", "base") == 2
    assert "não tem o bloco transformacao" in capsys.readouterr().err


@pytest.mark.parametrize("nome", ["r5-hyde", "r5-multiplas"])
def test_rodar_com_a_transformacao(r5, capsys, nome):
    assert _main("transformar", nome) == 0
    assert _main("rodar", "base", "--so-busca") == 0
    assert _main("rodar", nome, "--so-busca") == 0
    assert "transformação" in capsys.readouterr().out

    base, linhas_base = _rodada(r5, "base")
    rodada, linhas = _rodada(r5, nome)
    Draft202012Validator(ESQUEMA_RODADA).validate(rodada)
    bloco = rodada["transformacao"]
    tecnica = nome.removeprefix("r5-")
    assert bloco["tecnica"] == tecnica and bloco["prompt"] == "r5-v1" and bloco["modelo"] == "falso"
    assert bloco["arquivo"] == f"transformacoes/{tecnica}-r5-v1-falso.json" and len(bloco["sha256"]) == 64
    assert bloco["caiu_na_original"] == 0
    assert bloco["custo_mil_perguntas_usd"]["reranker"] is None
    assert ("regra_multiplas" in bloco) == (tecnica == "multiplas")
    assert [l["pergunta"] for l in linhas] == [l["pergunta"] for l in linhas_base]
    # a pergunta sem essenciais não é transformada: busca com a original, e a ordem é a da base
    fora = next(l for l in linhas if l["pergunta"] == "fora-01")
    fora_base = next(l for l in linhas_base if l["pergunta"] == "fora-01")
    if tecnica == "hyde":
        assert [d["id"] for d in fora["devolvidos"]] == [d["id"] for d in fora_base["devolvidos"]]
    # alguma pergunta com essenciais mudou de ordem: a busca usou o texto transformado
    mudou = [l["pergunta"] for l, b in zip(linhas, linhas_base, strict=True)
             if l["pergunta"] in COM_ESSENCIAIS and [d["id"] for d in l["devolvidos"]] != [d["id"] for d in b["devolvidos"]]]
    assert mudou


def test_multiplas_entrega_artigos(r5):
    assert _main("transformar", "r5-multiplas") == 0
    assert _main("rodar", "r5-multiplas", "--so-busca") == 0
    _, linhas = _rodada(r5, "r5-multiplas")
    for linha in linhas:
        ids = [d["id"] for d in linha["devolvidos"]]
        assert all("_" not in i for i in ids) and len(ids) == len(set(ids))  # artigos, sem repetição


def test_vetores_mexidos_recusam_a_rodada(r5, capsys):
    assert _main("transformar", "r5-hyde") == 0
    dados = json.loads((r5 / "transformacoes" / "hyde-r5-v1-falso.json").read_text(encoding="utf-8"))
    (r5 / "dados" / dados["vetores"]["arquivo"]).write_bytes(b"x")
    assert _main("rodar", "r5-hyde", "--so-busca") == 2
    assert "sha256" in capsys.readouterr().err
    assert _main("transformar", "r5-hyde", "--vetorizar") == 0
    assert _main("rodar", "r5-hyde", "--so-busca") == 0
