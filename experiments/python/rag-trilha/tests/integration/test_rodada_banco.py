"""A densa pelo banco de ponta a ponta, com o banco falso em NumPy (T004 do S1; contracts/cli.md e carga.schema.json do S1)."""

from __future__ import annotations

import json

import yaml
from jsonschema import Draft202012Validator

from rag_trilha.__main__ import main
from rag_trilha.banco import mensagem_desligado
from rag_trilha.divisao import artigo_de
from tests.banco_falso import fabrica
from tests.conftest import PROJETO
from tests.integration.test_rodada_busca import (  # noqa: F401 (fixtures do pytest)
    ESQUEMA_RODADA,
    PERGUNTAS,
    _fabrica,
    indexado,
    projeto,
)

SPEC_S1 = PROJETO.parents[2] / "specs" / "018-rag-banco-vetorial"
ESQUEMA_CARGA = json.loads((SPEC_S1 / "contracts" / "carga.schema.json").read_text(encoding="utf-8"))
PEQUENO_GRANDE = {"divisao": "dispositivo", "entrega": "artigo"}
EXATO = {"nome": "pgvector", "indice": "exato"}


def _configuracao(pasta, nome, banco=None):
    busca = {"tipo": "densa", **({"banco": banco} if banco else {})}
    dados = {"nome": nome, "embedding": {"modelo": "falso"}, "trecho": PEQUENO_GRANDE, "busca": busca, "k_contexto": 10}
    (pasta / "configuracoes" / f"{nome}.yaml").write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")


def _validar(esquema, dados):
    Draft202012Validator(esquema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(dados)


def _rodada(pasta, nome):
    [caminho] = [p for p in (pasta / "rodadas").iterdir() if p.name.endswith(f"-{nome}")]
    rodada = json.loads((caminho / "rodada.json").read_text(encoding="utf-8"))
    linhas = {l["pergunta"]: l for l in map(json.loads, (caminho / "perguntas.jsonl").read_text(encoding="utf-8").splitlines())}
    return rodada, linhas


def _sem_rodadas(pasta):
    return not (pasta / "rodadas").exists() or not any((pasta / "rodadas").iterdir())


def _carregado(pasta, estado, nome="banco", banco=EXATO):
    _configuracao(pasta, nome, banco)
    assert main(["indexar", nome], fabrica_banco=fabrica(estado)) == 0


# --- a carga -------------------------------------------------------------------------------------------------------


def test_indexar_carrega_o_banco_e_grava_a_carga(indexado, capsys):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    saida = capsys.readouterr().out
    assert "banco pgvector falso 1: 146 vetores, índice exato vector" in saida
    carga = json.loads((indexado / "bancos" / "cargas" / "banco.json").read_text(encoding="utf-8"))
    _validar(ESQUEMA_CARGA, carga)
    assert carga["configuracao"] == "banco"
    assert carga["vetores"] == {"enviados": 146, "no_banco": 146, "no_grafo": None}
    assert carga["indice"]["parametros"] == {"ef_search": 40, "m": 16, "ef_construction": 64}  # os efetivos, do banco
    assert carga["memoria_repouso_mb"] is None
    # o banco recebe, de cada vetor, o artigo e a ordem do dispositivo
    metadados = estado["pgvector"]["metadados"]
    ids = estado["pgvector"]["indice"].ids
    assert all(m["artigo"] == artigo_de(i) for i, m in zip(ids, metadados, strict=True))


def test_a_carga_ja_feita_nao_e_refeita_sem_refazer(indexado, capsys):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    capsys.readouterr()
    assert main(["indexar", "banco"], fabrica_banco=fabrica(estado)) == 0
    assert "banco pgvector já carregado com o índice exato; use --refazer para refazer" in capsys.readouterr().out
    assert estado["cargas"] == 1
    assert main(["indexar", "banco", "--refazer"], fabrica_banco=fabrica(estado)) == 0
    assert estado["cargas"] == 2


def test_a_carga_precisa_do_indice_denso(projeto, capsys):  # noqa: F811
    _configuracao(projeto, "banco", EXATO)
    assert main(["indexar", "banco"], fabrica_banco=fabrica({})) == 2
    assert "o banco usa o índice denso de falso por dispositivo; indexe-o antes" in capsys.readouterr().err


def test_o_schema_da_carga_do_pacote_e_o_do_contrato():
    pacote = PROJETO / "src" / "rag_trilha" / "esquemas" / "carga.schema.json"
    assert json.loads(pacote.read_text(encoding="utf-8")) == ESQUEMA_CARGA


# --- a rodada ------------------------------------------------------------------------------------------------------


def test_o_banco_exato_reproduz_a_densa(indexado, capsys):  # noqa: F811
    # no extrato, 146 dispositivos em poucos artigos: 100 vizinhos não enchem 30 artigos, então o teste pede todos.
    # No CTB inteiro, o 30º artigo aparece no máximo na posição 80 (research R1 do S1), e a T007 confere a régua.
    estado = {}
    _carregado(indexado, estado, banco={**EXATO, "vizinhos": 146})
    _configuracao(indexado, "numpy")
    assert main(["rodar", "numpy", "--so-busca"]) == 0
    assert main(["rodar", "banco", "--so-busca"], fabrica_banco=fabrica(estado)) == 0
    saida = capsys.readouterr().out
    assert "vizinhos em comum com a exata: 30 1,000  100 1,000" in saida
    assert "vizinhos devolvidos: menor 146, mediana 146" in saida

    densa, linhas_densa = _rodada(indexado, "numpy")
    banco, linhas_banco = _rodada(indexado, "banco")
    for pergunta, linha in linhas_densa.items():
        assert [d["id"] for d in linhas_banco[pergunta]["devolvidos"]] == [d["id"] for d in linha["devolvidos"]]
        assert linhas_banco[pergunta]["vizinhos_em_comum"] == {"30": 1.0, "100": 1.0}
        assert linhas_banco[pergunta]["vizinhos_em_comum_cru"] == {"30": 1.0, "100": 1.0}
        assert linhas_banco[pergunta]["vizinhos_devolvidos"] == 146
    assert banco["metricas"]["total"] == densa["metricas"]["total"]
    assert banco["indice"]["vizinhos_em_comum"] == {"30": 1.0, "100": 1.0}
    assert banco["indice"]["vizinhos_em_comum_cru"] == {"30": 1.0, "100": 1.0}
    assert banco["indice"]["tolerancia_empate"] == 1e-6
    assert banco["indice"]["vizinhos_devolvidos"] == {"menor": 146, "mediana": 146}


def test_o_banco_que_perde_vizinhos_baixa_os_em_comum_e_muda_a_entrega(indexado):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    _configuracao(indexado, "numpy")
    assert main(["rodar", "numpy", "--so-busca"]) == 0
    assert main(["rodar", "banco", "--so-busca"], fabrica_banco=fabrica(estado, perder=frozenset({"art305"}))) == 0
    _, linhas_densa = _rodada(indexado, "numpy")
    banco, linhas_banco = _rodada(indexado, "banco")
    assert "art305" in [d["id"] for d in linhas_densa["lit-01"]["devolvidos"]]
    assert "art305" not in [d["id"] for d in linhas_banco["lit-01"]["devolvidos"]]
    assert linhas_banco["lit-01"]["vizinhos_em_comum"]["30"] < 1.0
    assert banco["indice"]["vizinhos_em_comum"]["30"] < 1.0
    assert linhas_banco["lit-01"]["metricas"]["recall_30"] < linhas_densa["lit-01"]["metricas"]["recall_30"]


def test_a_rodada_registra_o_banco_a_carga_e_a_latencia_do_cliente(indexado):  # noqa: F811
    estado = {}
    _carregado(indexado, estado, banco={"nome": "pgvector", "indice": "hnsw", "precisao": "halfvec", "parametros": {"ef_search": 100}})
    assert main(["rodar", "banco", "--so-busca"], fabrica_banco=fabrica(estado)) == 0
    rodada, _ = _rodada(indexado, "banco")
    _validar(ESQUEMA_RODADA, rodada)
    assert rodada["indice"]["busca"] == "densa" and rodada["indice"]["modelo"] == "falso"
    banco = rodada["indice"]["banco"]
    assert (banco["nome"], banco["indice"], banco["precisao"], banco["vizinhos"]) == ("pgvector", "hnsw", "halfvec", 100)
    assert banco["versao"] == "falso 1"
    assert banco["parametros"] == {"ef_search": 100, "m": 16, "ef_construction": 64}  # os efetivos, lidos da carga
    assert banco["latencia"] == "cliente" and banco["aquecimento"] == 5
    assert estado["consultas"] == 5 + len(PERGUNTAS)  # 5 de aquecimento descartadas, e uma por pergunta aprovada
    assert set(rodada["latencia_busca_ms"]) == {"p50", "p95"}


# --- as recusas ----------------------------------------------------------------------------------------------------


def test_o_banco_so_roda_com_so_busca(indexado, capsys):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    assert main(["rodar", "banco"], fabrica_banco=fabrica(estado)) == 2
    assert "a busca pelo banco só roda com --so-busca no S1" in capsys.readouterr().err
    assert _sem_rodadas(indexado)


def test_banco_desligado_diz_como_subir(indexado, capsys):  # noqa: F811
    _configuracao(indexado, "banco", EXATO)
    assert main(["indexar", "banco"], fabrica_banco=fabrica({}, ligado=False)) == 2
    assert mensagem_desligado("pgvector") in capsys.readouterr().err
    estado = {}
    _carregado(indexado, estado)
    assert main(["rodar", "banco", "--so-busca"], fabrica_banco=fabrica(estado, ligado=False)) == 2
    assert mensagem_desligado("pgvector") in capsys.readouterr().err
    assert _sem_rodadas(indexado)


def test_a_carga_de_outra_configuracao_e_recusada(indexado, capsys):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    _configuracao(indexado, "banco-halfvec", {"nome": "pgvector", "indice": "exato", "precisao": "halfvec"})
    assert main(["rodar", "banco-halfvec", "--so-busca"], fabrica_banco=fabrica(estado)) == 2
    assert "o banco pgvector tem a carga de banco; rode indexar banco-halfvec" in capsys.readouterr().err
    assert _sem_rodadas(indexado)


def test_o_banco_sem_carga_e_recusado(indexado, capsys):  # noqa: F811
    _configuracao(indexado, "banco", EXATO)
    assert main(["rodar", "banco", "--so-busca"], fabrica_banco=fabrica({})) == 2
    assert "o banco pgvector não tem carga; rode indexar banco" in capsys.readouterr().err
    assert _sem_rodadas(indexado)
