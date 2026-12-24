"""`rodar --so-busca` de ponta a ponta pela linha de comando, com o embedding falso (T019)."""

from __future__ import annotations

import hashlib
import json

import pytest
import yaml
from jsonschema import Draft202012Validator

from rag_trilha.__main__ import main
from rag_trilha.corpus import VERSAO
from rag_trilha.embeddings import EmbeddingFalso
from tests.conftest import SPEC, ler_fixture

EXTRATO = ler_fixture("compilacao-extrato.html")
ESQUEMA_RODADA = json.loads((SPEC / "contracts" / "rodada.schema.json").read_text(encoding="utf-8"))
APROVADA = {"conferida_por": "Fulano", "conferida_em": "2026-12-23"}


def _pergunta(id_, texto, tipo="literal", comportamento="responder", marcacoes=(), **extra):
    return {
        "id": id_, "texto": texto, "tipo": tipo, "comportamento": comportamento,
        "marcacoes": [{"dispositivo": d, "nivel": n} for d, n in marcacoes], **APROVADA, **extra,
    }


PERGUNTAS = [
    _pergunta("lit-01", "Afastar-se o condutor do veículo do local do sinistro", marcacoes=[("art305_cpt", "essencial"), ("art305_dpg1", "relacionado")]),
    _pergunta("par-01", "deixar de prestar socorro à vítima", tipo="parafrase", marcacoes=[("art304_cpt", "essencial"), ("art176_cpt_inc1", "essencial")]),
    _pergunta("fora-01", "prazo do IPVA em São Paulo", tipo="fora_do_escopo", comportamento="nao_encontrei"),
    _pergunta("var-a", "sinistro sem vítima remover o veículo", tipo="parafrase", grupo="var", fato="sem vítima",
              marcacoes=[("art178_cpt", "essencial"), ("art304_cpt", "nao_se_aplica")]),
    _pergunta("var-b", "sinistro com vítima socorro", tipo="parafrase", grupo="var", fato="com vítima",
              marcacoes=[("art304_cpt", "essencial"), ("art178_cpt", "nao_se_aplica")]),
]
NAO_APROVADA = {"id": "lit-02", "texto": "O que diz o art. 302?", "tipo": "literal", "comportamento": "responder",
                "marcacoes": [{"dispositivo": "art302_cpt", "nivel": "essencial"}]}


def _fabrica(modelo: str, _dir_dados=None):
    return EmbeddingFalso(nome=modelo)


@pytest.fixture
def projeto(tmp_path, monkeypatch):
    dir_e10 = tmp_path / "e10"
    (dir_e10 / "verificacao").mkdir(parents=True)
    (dir_e10 / "verificacao" / f"ctb-compilacao-{VERSAO}.html").write_bytes(EXTRATO)
    monkeypatch.setenv("RAG_TRILHA_DIR_E10", str(dir_e10))
    monkeypatch.setenv("RAG_TRILHA_DIR_DADOS", str(tmp_path / "dados"))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "conjunto").mkdir()
    conjunto = {
        "versao_do_conjunto": 3,
        "corpus": {"norma": "CTB", "versao": VERSAO, "sha256": hashlib.sha256(EXTRATO).hexdigest()},
        "perguntas": [*PERGUNTAS, NAO_APROVADA],
    }
    (tmp_path / "conjunto" / "perguntas.yaml").write_text(yaml.safe_dump(conjunto, allow_unicode=True), encoding="utf-8")
    (tmp_path / "configuracoes").mkdir()
    configuracao = {"nome": "teste", "embedding": {"modelo": "falso"}, "trecho": "dispositivo", "busca": "densa_exata", "k_contexto": 10}
    (tmp_path / "configuracoes" / "teste.yaml").write_text(yaml.safe_dump(configuracao), encoding="utf-8")
    return tmp_path


@pytest.fixture
def indexado(projeto):
    """O projeto com o índice do falso já gravado: a rodada só lê o índice (R1)."""
    assert main(["indexar", "teste"], fabrica_embedding=_fabrica) == 0
    return projeto


def _unica_rodada(projeto):
    pastas = sorted((projeto / "rodadas").iterdir())
    assert len(pastas) == 1
    return pastas[0]


def test_indexar(projeto, capsys):
    assert main(["indexar", "teste"], fabrica_embedding=_fabrica) == 0
    assert "146 trechos" in capsys.readouterr().out


def test_rodar_so_busca_grava_a_rodada(indexado):
    projeto = indexado
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=_fabrica) == 0
    pasta = _unica_rodada(projeto)
    assert pasta.name.endswith("-teste")

    rodada = json.loads((pasta / "rodada.json").read_text(encoding="utf-8"))
    Draft202012Validator(ESQUEMA_RODADA, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(rodada)
    assert rodada["estado"] == "completa" and rodada["so_busca"] is True
    assert rodada["versao_do_conjunto"] == 3
    assert rodada["corpus"] == {"versao": VERSAO, "sha256": hashlib.sha256(EXTRATO).hexdigest()}
    assert rodada["configuracao"]["embedding"]["modelo"] == "falso"
    assert rodada["custo"] == {"usd": 0, "fonte": "nenhum"}
    assert set(rodada["latencia_busca_ms"]) == {"p50", "p95"}
    assert 0 <= rodada["latencia_busca_ms"]["p50"] <= rodada["latencia_busca_ms"]["p95"]

    metricas = rodada["metricas"]
    assert metricas["total"]["perguntas"] == 4
    assert set(metricas["por_tipo"]) == {"literal", "parafrase"}
    assert metricas["por_tipo"]["parafrase"]["perguntas"] == 3
    assert metricas["excluidas_da_busca"][0]["pergunta"] == "fora-01"
    assert set(metricas["grupos"]["var"]) == {"var-a", "var-b"}
    # R1: sanções separadas; no extrato do teste nenhum essencial é sanção (o art305_dpg1 é só relacionado)
    assert metricas["total"]["sancoes"] == {"essenciais": 0, "nos_30": 0, "recall_30": None}
    assert metricas["total"]["outros"]["essenciais"] == 5

    linhas = [json.loads(l) for l in (pasta / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [l["pergunta"] for l in linhas] == ["lit-01", "par-01", "fora-01", "var-a", "var-b"]  # só as aprovadas
    lit = linhas[0]
    assert len(lit["devolvidos"]) == 30
    assert lit["devolvidos"][0]["id"] == "art305_cpt" and lit["devolvidos"][0]["nivel"] == "essencial"
    assert all(set(d) == {"id", "nivel", "score"} for d in lit["devolvidos"])
    assert lit["metricas"]["recall_30"] == 1.0
    assert linhas[2]["metricas"] is None and "sem essenciais" in linhas[2]["motivo_exclusao"]
    assert not (projeto / "orcamento.json").exists()  # nada lançado no orçamento


def test_duas_rodadas_no_mesmo_dia_nao_se_sobrepoem(indexado):
    projeto = indexado
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=_fabrica) == 0
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=_fabrica) == 0
    assert len(list((projeto / "rodadas").iterdir())) == 2


def test_conjunto_sem_aprovadas_e_recusado(projeto, capsys):
    caminho = projeto / "conjunto" / "perguntas.yaml"
    dados = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    for pergunta in dados["perguntas"]:
        pergunta.pop("conferida_por", None)
        pergunta.pop("conferida_em", None)
    caminho.write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=_fabrica) == 2
    assert "nenhuma pergunta aprovada; rode aprovar" in capsys.readouterr().err
    assert not (projeto / "rodadas").exists()


def test_configuracao_inexistente(projeto, capsys):
    assert main(["rodar", "nao-existe", "--so-busca"], fabrica_embedding=_fabrica) == 2
    assert "nao-existe" in capsys.readouterr().err


# --- R2: a divisão na rodada (T005 do R2) ------------------------------------------------------------------------


def test_por_dispositivo_as_metricas_sobre_a_cobertura_sao_as_do_r0(indexado):
    """A rodada conta os dispositivos cobertos pelos trechos; por dispositivo, isso é exatamente a conta do R0."""
    from rag_trilha.metricas import metricas_da_pergunta

    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=_fabrica) == 0
    pasta = _unica_rodada(indexado)
    rodada = json.loads((pasta / "rodada.json").read_text(encoding="utf-8"))
    assert rodada["indice"]["divisao"] == "dispositivo"
    assert rodada["configuracao"]["trecho"] == "dispositivo"
    marcacoes = {p["id"]: p["marcacoes"] for p in PERGUNTAS}
    for linha in map(json.loads, (pasta / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()):
        if linha["metricas"] is None:
            continue
        ganhos = {m["dispositivo"]: {"essencial": 2, "relacionado": 1, "nao_se_aplica": 0}[m["nivel"]] for m in marcacoes[linha["pergunta"]]}
        essenciais = {m["dispositivo"] for m in marcacoes[linha["pergunta"]] if m["nivel"] == "essencial"}
        r0 = metricas_da_pergunta([d["id"] for d in linha["devolvidos"]], essenciais=essenciais, ganhos=ganhos)
        assert linha["metricas"] == pytest.approx(r0.metricas)


@pytest.mark.parametrize(
    ("trecho", "mensagem"),
    [({"divisao": "paragrafo"}, "divisão desconhecida: paragrafo"), ({"divisao": "artigo", "palavras": 3}, "não aceita palavras")],
)
def test_rodar_recusa_divisao_invalida(indexado, capsys, trecho, mensagem):
    caminho = indexado / "configuracoes" / "teste.yaml"
    configuracao = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    caminho.write_text(yaml.safe_dump({**configuracao, "trecho": trecho}), encoding="utf-8")
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=_fabrica) == 2
    assert mensagem in capsys.readouterr().err
    assert not (indexado / "rodadas").exists() or not any((indexado / "rodadas").iterdir())


# --- US2: orçamento de contexto e citação na rodada (T011 do R2) ---------------------------------------------------


def test_rodada_registra_o_orcamento_o_texto_entregue_e_a_citacao(indexado):
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=_fabrica) == 0
    pasta = _unica_rodada(indexado)
    rodada = json.loads((pasta / "rodada.json").read_text(encoding="utf-8"))
    Draft202012Validator(ESQUEMA_RODADA, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(rodada)
    total = rodada["metricas"]["total"]
    assert set(total["orcamento"]) == {"2000", "4000", "8000"}
    assert total["orcamento"]["2000"] <= total["orcamento"]["4000"] <= total["orcamento"]["8000"]
    assert total["entregue_30_chars"] > 0
    assert total["citacao_exata"] == 1.0  # por dispositivo, a citação é sempre exata
    assert total["dispositivos_por_achado"] == 1.0
    assert set(rodada["metricas"]["por_tipo"]["literal"]["orcamento"]) == {"2000", "4000", "8000"}

    linhas = [json.loads(l) for l in (pasta / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()]
    com_metricas = [l for l in linhas if l["metricas"]]
    assert all(set(l["orcamento"]) == {"2000", "4000", "8000"} for l in com_metricas)
    assert all(len(l["devolvidos"]) == 30 for l in com_metricas)  # os 30 primeiros não mudam
    assert any(l["orcamento"]["8000"]["trechos"] > 30 for l in com_metricas)  # o orçamento olha além dos 30
    assert all("orcamento" not in l for l in linhas if not l["metricas"])


# --- opcionais: entrega por artigo e semântica (T014 do R2) ---------------------------------------------------------


def _configuracao(projeto, nome, trecho):
    base = yaml.safe_load((projeto / "configuracoes" / "teste.yaml").read_text(encoding="utf-8"))
    (projeto / "configuracoes" / f"{nome}.yaml").write_text(yaml.safe_dump({**base, "nome": nome, "trecho": trecho}), encoding="utf-8")


class _Contadora:
    """A fábrica do falso, contando quantos embeddings foram criados (rodar não deveria criar nenhum)."""

    def __init__(self):
        self.criados = 0

    def __call__(self, modelo, _dir_dados=None):
        self.criados += 1
        return EmbeddingFalso(nome=modelo)


def _rodada(projeto, sufixo):
    pasta = next(p for p in sorted((projeto / "rodadas").iterdir()) if p.name.endswith(sufixo))
    linhas = [json.loads(l) for l in (pasta / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()]
    return json.loads((pasta / "rodada.json").read_text(encoding="utf-8")), {l["pergunta"]: l for l in linhas}


def test_entrega_por_artigo_busca_no_dispositivo_e_entrega_os_artigos(indexado):
    from rag_trilha.divisao import artigo_de

    _configuracao(indexado, "pequeno-grande", {"divisao": "dispositivo", "entrega": "artigo"})
    fabrica = _Contadora()
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=fabrica) == 0
    assert main(["rodar", "pequeno-grande", "--so-busca"], fabrica_embedding=fabrica) == 0
    assert fabrica.criados == 0  # nada indexado, nada vetorizado: só o índice por dispositivo

    rodada, linhas = _rodada(indexado, "-pequeno-grande")
    _, base = _rodada(indexado, "-teste")
    Draft202012Validator(ESQUEMA_RODADA, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(rodada)
    assert rodada["indice"]["divisao"] == "dispositivo" and rodada["indice"]["entrega"] == "artigo"
    lit = linhas["lit-01"]
    # os artigos na ordem do primeiro dispositivo achado de cada um
    esperados = list(dict.fromkeys(artigo_de(d["id"]) for d in base["lit-01"]["devolvidos"]))
    assert [d["id"] for d in lit["devolvidos"]][: len(esperados)] == esperados[: len(lit["devolvidos"])]
    assert all("_" not in d["id"] and d["cobre"] for d in lit["devolvidos"])
    assert lit["metricas"]["recall_30"] >= base["lit-01"]["metricas"]["recall_30"]


def test_entrega_por_artigo_sem_o_indice_por_dispositivo_e_recusada(projeto, capsys):
    _configuracao(projeto, "pequeno-grande", {"divisao": "dispositivo", "entrega": "artigo"})
    assert main(["rodar", "pequeno-grande", "--so-busca"], fabrica_embedding=_fabrica) == 2
    assert "incompleto ou ausente" in capsys.readouterr().err


def test_semantica_indexa_com_os_vetores_do_dispositivo_e_roda(indexado, capsys):
    _configuracao(indexado, "semantica", {"divisao": "semantica", "trechos": 20})
    assert main(["indexar", "semantica"], fabrica_embedding=_fabrica) == 0
    assert "20 trechos indexados" in capsys.readouterr().out
    indice = json.loads((indexado / "indices" / "falso--semantica-20.json").read_text(encoding="utf-8"))
    assert indice["divisao"]["nome"] == "semantica-20" and indice["perguntas_reaproveitadas"] is not None

    assert main(["rodar", "semantica", "--so-busca"], fabrica_embedding=_fabrica) == 0
    rodada, linhas = _rodada(indexado, "-semantica")
    assert rodada["indice"]["divisao"] == "semantica-20"
    assert all(d["id"].startswith("sem-") for d in linhas["lit-01"]["devolvidos"])
    assert len(linhas["lit-01"]["devolvidos"]) == 20  # só há 20 trechos


def test_semantica_sem_o_indice_por_dispositivo_e_recusada(projeto, capsys):
    _configuracao(projeto, "semantica", {"divisao": "semantica", "trechos": 20})
    assert main(["indexar", "semantica"], fabrica_embedding=_fabrica) == 2
    assert "a divisão semântica usa os vetores do índice por dispositivo de falso" in capsys.readouterr().err
