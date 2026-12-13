import pytest

from proposicoes_camara.erros import RespostaInesperada
from proposicoes_camara.resumo import resumir, votos_individuais
from tests.conftest import fixture_json


def _resumo(votos, orientacoes):
    return resumir(fixture_json(votos)["dados"], fixture_json(orientacoes)["dados"])


def _soma(resumo):
    return sum(sum(p["votos"].values()) for p in resumo["resumo_por_partido"])


def test_urgencia_do_pl_2630():
    r = _resumo("votos-2310837-8.json", "orientacoes-2310837-8.json")
    assert r["nominal"] is True and r["total_votos"] == 431
    assert _soma(r) == 431 == sum(p["total"] for p in r["resumo_por_partido"])
    assert sum(p["votos"]["artigo_17"] for p in r["resumo_por_partido"]) == 1
    assert sum(p["votos"]["sim"] for p in r["resumo_por_partido"]) == 238
    assert sum(p["votos"]["nao"] for p in r["resumo_por_partido"]) == 192
    partidos = [p["partido"] for p in r["resumo_por_partido"]]
    assert partidos == sorted(partidos, key=str.casefold)
    assert partidos.index("PATRIOTA") < partidos.index("PCdoB") < partidos.index("PDT")
    assert "S.PART." in partidos  # sigla como publicada (research.md, R9)


def test_segundo_turno_da_pec_45():
    r = _resumo("votos-2196833-373.json", "orientacoes-2196833-373.json")
    assert (r["total_votos"], len(r["resumo_por_partido"])) == (491, 21)
    soma = {k: sum(p["votos"][k] for p in r["resumo_por_partido"]) for k in ("sim", "nao", "abstencao")}
    assert soma == {"sim": 375, "nao": 113, "abstencao": 3}
    por_partido = {p["partido"]: p for p in r["resumo_por_partido"]}
    assert por_partido["PL"]["total"] == 92


def test_orientacao_so_de_partido():
    r = _resumo("votos-2196833-373.json", "orientacoes-2196833-373.json")
    com_orientacao = {p["partido"]: p["orientacao"] for p in r["resumo_por_partido"] if p["orientacao"] is not None}
    assert com_orientacao == {"NOVO": "liberado", "PL": "nao"}
    # PT está na federação "Fdr PT-PCdoB-PV", que orientou Sim, mas o serviço não atribui a orientação (R7)
    assert next(p for p in r["resumo_por_partido"] if p["partido"] == "PT")["orientacao"] is None


def test_lista_de_orientacoes_como_publicada():
    r = _resumo("votos-2196833-373.json", "orientacoes-2196833-373.json")
    orientacoes = r["orientacoes"]
    assert len(orientacoes) == 10
    por_nome = {o["nome"]: o for o in orientacoes}
    assert por_nome["NOVO"] == {"nome": "NOVO", "tipo": "partido", "orientacao": "liberado", "orientacao_fonte": "Liberado"}
    assert por_nome["Fdr PT-PCdoB-PV"]["tipo"] == "bloco_federacao_ou_lideranca"
    assert por_nome["Governo"]["orientacao"] == "sim"
    assert "Bl UniPpFdrPsdbCid..." in por_nome


def test_voto_desconhecido_vira_outro():
    r = _resumo("votos-tipo-desconhecido.json", "orientacoes-vazio.json")
    assert sum(p["votos"]["outro"] for p in r["resumo_por_partido"]) == 1
    assert _soma(r) == r["total_votos"] == 431


def test_deputado_repetido_e_inesperado():
    with pytest.raises(RespostaInesperada):
        _resumo("votos-deputado-repetido.json", "orientacoes-vazio.json")


def test_tipo_de_lideranca_desconhecido_e_inesperado():
    with pytest.raises(RespostaInesperada):
        _resumo("votos-2310837-8.json", "orientacoes-tipo-lideranca-desconhecido.json")


def test_sem_votos_nao_e_nominal():
    r = _resumo("votos-vazio.json", "orientacoes-vazio.json")
    assert (r["nominal"], r["total_votos"], r["resumo_por_partido"], r["orientacoes"]) == (False, None, None, [])


def test_votos_individuais_em_ordem_e_minimos():
    votos = votos_individuais(fixture_json("votos-2196833-373.json")["dados"])
    assert len(votos) == 491
    assert set(votos[0]) == {"deputado_id", "nome", "partido", "uf", "voto", "voto_fonte"}
    chaves = [(v["nome"].casefold(), v["deputado_id"]) for v in votos]
    assert chaves == sorted(chaves)
