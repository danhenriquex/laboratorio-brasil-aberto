"""`reranquear` e `rodar --so-busca` com o reranker falso, de ponta a ponta pela linha de comando (fundação do R4)."""

from __future__ import annotations

import json

import pytest
import yaml
from jsonschema import Draft202012Validator

from rag_trilha.__main__ import main
from tests.integration.test_rodada_busca import ESQUEMA_RODADA, _fabrica, projeto  # noqa: F401  (fixture)

BASE = {"embedding": {"modelo": "falso"}, "trecho": {"divisao": "dispositivo", "entrega": "artigo"}, "busca": "densa_exata", "k_contexto": 10}
RERANKER = {"modelo": "falso", "fornecedor": "falso", "leitura": "artigo", "candidatos": 3, "limite_tokens": 512}


def _configurar(raiz, nome, **extra):
    (raiz / "configuracoes" / f"{nome}.yaml").write_text(yaml.safe_dump({"nome": nome, **BASE, **extra}), encoding="utf-8")


@pytest.fixture
def r4(projeto):  # noqa: F811
    _configurar(projeto, "base")
    _configurar(projeto, "r4-artigo", reranker=RERANKER)
    _configurar(projeto, "r4-dispositivo", reranker={**RERANKER, "leitura": "dispositivo"})
    for nome in ("base", "r4-artigo", "r4-dispositivo"):
        assert main(["indexar", nome], fabrica_embedding=_fabrica) == 0
    return projeto


def _rodada(raiz, nome):
    pasta = next(p for p in sorted((raiz / "rodadas").iterdir()) if p.name.endswith(nome))
    rodada = json.loads((pasta / "rodada.json").read_text(encoding="utf-8"))
    linhas = [json.loads(l) for l in (pasta / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()]
    return rodada, linhas


def test_rodar_sem_notas_recusa(r4, capsys):
    assert main(["rodar", "r4-artigo", "--so-busca"], fabrica_embedding=_fabrica) == 2
    assert "reranquear r4-artigo" in capsys.readouterr().err


@pytest.mark.parametrize("nome", ["r4-artigo", "r4-dispositivo"])
def test_reranquear_e_rodar(r4, capsys, nome):
    assert main(["reranquear", nome], fabrica_embedding=_fabrica) == 0
    saida = capsys.readouterr().out
    assert f"notas de {nome}" in saida
    assert (r4 / "notas" / f"{nome}.json").is_file()

    assert main(["rodar", "base", "--so-busca"], fabrica_embedding=_fabrica) == 0
    assert main(["rodar", nome, "--so-busca"], fabrica_embedding=_fabrica) == 0
    assert "reranker falso" in capsys.readouterr().out

    base, linhas_base = _rodada(r4, "base")
    rodada, linhas = _rodada(r4, nome)
    Draft202012Validator(ESQUEMA_RODADA).validate(rodada)
    bloco = rodada["reranker"]
    assert bloco["modelo"] == "falso" and bloco["leitura"] == nome.split("-")[1] and bloco["candidatos"] == 3
    assert bloco["notas"]["arquivo"] == f"notas/{nome}.json" and len(bloco["notas"]["sha256"]) == 64
    assert {"p50", "p95"} <= set(bloco["latencia_ms"])
    # o reranker só reordena: os mesmos 30 entram, e o recall@30 é o mesmo da densa
    assert rodada["metricas"]["total"]["recall_30"] == base["metricas"]["total"]["recall_30"]
    for linha, linha_base in zip(linhas, linhas_base, strict=True):
        ids = [d["id"] for d in linha["devolvidos"]]
        ids_base = [d["id"] for d in linha_base["devolvidos"]]
        assert linha["ordem_densa"] == ids_base[:3]
        assert set(ids[:3]) == set(ids_base[:3])
        assert ids[3:] == ids_base[3:]


def test_repetir_a_rodada_da_as_mesmas_metricas(r4):
    assert main(["reranquear", "r4-artigo"], fabrica_embedding=_fabrica) == 0
    assert main(["rodar", "r4-artigo", "--so-busca"], fabrica_embedding=_fabrica) == 0
    assert main(["rodar", "r4-artigo", "--so-busca"], fabrica_embedding=_fabrica) == 0
    pastas = sorted(p for p in (r4 / "rodadas").iterdir() if "r4-artigo" in p.name)
    metricas = [json.loads((p / "rodada.json").read_text(encoding="utf-8"))["metricas"] for p in pastas]
    assert metricas[0] == metricas[1]


def test_reranker_sem_entrega_do_artigo_recusa(r4, capsys):
    _configurar(r4, "r4-sem-artigo", trecho="dispositivo", reranker=RERANKER)
    assert main(["reranquear", "r4-sem-artigo"], fabrica_embedding=_fabrica) == 2
    assert "entrega: artigo" in capsys.readouterr().err


def test_colbert_de_ponta_a_ponta(r4, capsys):
    """O late interaction (T015) pela linha de comando, com um codificador falso: a arquitetura vai às notas e à rodada."""
    from rag_trilha.reranker.colbert import RerankerColbert
    from tests.unit.test_colbert import _carregador

    _configurar(r4, "r4-colbert", reranker={**RERANKER, "modelo": "BAAI/bge-m3", "fornecedor": "local", "arquitetura": "colbert"})
    assert main(["indexar", "r4-colbert"], fabrica_embedding=_fabrica) == 0

    def fabrica(config_reranker, _config, **_):
        return RerankerColbert(config_reranker.modelo, None, limite_tokens=config_reranker.limite_tokens, carregador=_carregador([]))

    assert main(["reranquear", "r4-colbert"], fabrica_embedding=_fabrica, fabrica_reranker=fabrica) == 0
    notas = json.loads((r4 / "notas" / "r4-colbert.json").read_text(encoding="utf-8"))
    assert notas["reranker"]["arquitetura"] == "colbert" and notas["reranker"]["textos_codificados"] > 0
    assert main(["rodar", "r4-colbert", "--so-busca"], fabrica_embedding=_fabrica) == 0
    rodada, _ = _rodada(r4, "r4-colbert")
    Draft202012Validator(ESQUEMA_RODADA).validate(rodada)
    assert rodada["reranker"]["arquitetura"] == "colbert"
