"""O filtro, a junção e a latência no banco, de ponta a ponta com o banco falso (T013 do S1; research R6 e R7; FR-010 e FR-011)."""

from __future__ import annotations

import json

from rag_trilha.__main__ import main
from tests.banco_falso import fabrica
from tests.integration.test_rodada_banco import (  # noqa: F401 (fixtures do pytest)
    EXATO,
    _carregado,
    _configuracao,
    _rodada,
    indexado,
    projeto,
)

# no extrato (146 dispositivos): a 14.599 alterou 25; 1% são 1,46, e entre as leis com 1 dispositivo vale a mais recente
AMPLA, SELETIVA = "lei-14599", "lei-14440"


def _filtro(pasta, lei, nome="banco"):
    return json.loads((pasta / "bancos" / "filtros" / f"{nome}--{lei}.json").read_text(encoding="utf-8"))


def test_o_filtro_sem_lei_roda_o_amplo_e_o_seletivo(indexado, capsys):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    assert main(["filtro", "banco"], fabrica_banco=fabrica(estado)) == 0
    saida = capsys.readouterr().out
    assert "filtro lei-14599 (25 dispositivos, amplo): vieram em média 25,0 de 25, todos com o atributo: sim; vizinhos em comum: 1,000" in saida
    assert "filtro lei-14440 (1 dispositivos, seletivo): vieram em média 1,0 de 1" in saida
    amplo = _filtro(indexado, AMPLA)
    assert amplo["configuracao"] == "banco" and amplo["banco"]["nome"] == "pgvector"
    assert amplo["filtro"] == {"lei": AMPLA, "dispositivos": 25, "tipo": "amplo"}
    assert amplo["consulta"] == "falso: alteracoes contém lei-14599"
    [variante] = amplo["variantes"]
    assert variante["nome"] == "padrao"
    assert len(variante["por_pergunta"]) == 5  # as aprovadas
    assert variante["resumo"]["todos_com_atributo"] is True and variante["resumo"]["vizinhos_em_comum_media"] == 1.0
    assert _filtro(indexado, SELETIVA)["filtro"]["tipo"] == "seletivo"


def test_o_banco_que_devolve_fora_do_filtro_e_apontado(indexado, capsys):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    assert main(["filtro", "banco", "--lei", AMPLA], fabrica_banco=fabrica(estado, vazar=True)) == 0
    assert "todos com o atributo: não" in capsys.readouterr().out
    resumo = _filtro(indexado, AMPLA)["variantes"][0]["resumo"]
    assert resumo["todos_com_atributo"] is False and resumo["perguntas_com_fora_do_filtro"] == 5
    assert _filtro(indexado, AMPLA)["filtro"]["tipo"] == "escolhida"


def test_cada_variante_do_banco_vira_um_registro(indexado):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    assert main(["filtro", "banco", "--lei", AMPLA], fabrica_banco=fabrica(estado, variantes=["strict_order", "off"])) == 0
    assert [v["nome"] for v in _filtro(indexado, AMPLA)["variantes"]] == ["strict_order", "off"]


def test_a_carga_sem_as_alteracoes_e_recusada(indexado, capsys):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    caminho = indexado / "bancos" / "cargas" / "banco.json"
    carga = json.loads(caminho.read_text(encoding="utf-8"))
    carga.pop("metadados")  # como as cargas da US1, feitas antes do filtro
    caminho.write_text(json.dumps(carga), encoding="utf-8")
    assert main(["filtro", "banco"], fabrica_banco=fabrica(estado)) == 2
    assert "a carga de banco não tem as alteracoes; rode indexar banco --refazer" in capsys.readouterr().err


def test_a_carga_registra_os_metadados_enviados(indexado):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    carga = json.loads((indexado / "bancos" / "cargas" / "banco.json").read_text(encoding="utf-8"))
    assert carga["metadados"] == ["artigo", "ordem", "alteracoes"]
    com_lei = [m for m in estado["pgvector"]["metadados"] if AMPLA in m["alteracoes"]]
    assert len(com_lei) == 25


def test_a_latencia_no_banco_entra_quando_o_banco_informa(indexado, capsys):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    assert main(["rodar", "banco", "--so-busca"], fabrica_banco=fabrica(estado)) == 0
    assert "latencia_no_banco_ms" not in _rodada(indexado, "banco")[0]
    _configuracao(indexado, "banco-2", EXATO)
    assert main(["indexar", "banco-2"], fabrica_banco=fabrica(estado)) == 0
    assert main(["rodar", "banco-2", "--so-busca"], fabrica_banco=fabrica(estado, latencia_no_banco=1.5)) == 0
    assert _rodada(indexado, "banco-2")[0]["latencia_no_banco_ms"] == {"p50": 1.5, "p95": 1.5}
    assert "latência dentro do banco: p50 1.5 ms" in capsys.readouterr().out


def test_a_juncao_no_banco_que_junta(indexado, capsys):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    assert main(["juncao", "banco"], fabrica_banco=fabrica(estado, junta=True)) == 0
    assert "junção numa consulta: sim" in capsys.readouterr().out
    juncao = json.loads((indexado / "bancos" / "filtros" / "banco--juncao.json").read_text(encoding="utf-8"))
    assert juncao["juncao"] is True and juncao["consulta"] == "falso: vizinhos JOIN fonte"
    assert all(p["iguais_aos_vizinhos"] and p["mesmo_conjunto"] and p["fonte"]["versao"] for p in juncao["por_pergunta"])
    assert set(juncao["latencia_ms"]) == {"com_fonte", "sem_fonte"}


def test_a_juncao_no_banco_que_nao_junta_diz_o_que_falta(indexado, capsys):  # noqa: F811
    estado = {}
    _carregado(indexado, estado)
    assert main(["juncao", "banco"], fabrica_banco=fabrica(estado)) == 0
    saida = capsys.readouterr().out
    assert "junção numa consulta: não" in saida
    juncao = json.loads((indexado / "bancos" / "filtros" / "banco--juncao.json").read_text(encoding="utf-8"))
    assert juncao["juncao"] is False and juncao["consulta"] is None
    assert "segunda consulta" in juncao["fora_do_banco"]
