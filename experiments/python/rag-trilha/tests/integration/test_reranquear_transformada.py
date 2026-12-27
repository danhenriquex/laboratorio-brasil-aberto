"""`reranquear` e `rodar` com a busca transformada e o reranker lendo a original ou a transformada (US2 do R5).

O modelo, o embedding e o reranker são falsos; o reranker guarda o que leu, para conferir a pergunta lida e o
reaproveitamento das notas do R4.
"""

from __future__ import annotations

import json
from typing import ClassVar

import pytest
import yaml
from jsonschema import Draft202012Validator

from rag_trilha.__main__ import main
from rag_trilha.reranker.falso import RerankerFalso
from rag_trilha.transformacao.falso import ModeloFalso
from tests.integration.test_rodada_busca import ESQUEMA_RODADA, _fabrica, projeto  # noqa: F401  (fixture)

BASE = {"embedding": {"modelo": "falso"}, "trecho": {"divisao": "dispositivo", "entrega": "artigo"}, "busca": "densa_exata", "k_contexto": 10}
RERANKER = {"modelo": "falso", "fornecedor": "falso", "leitura": "artigo", "candidatos": 3, "limite_tokens": 512}
TRANSFORMACAO = {"prompt": "r5-v1", "modelo": "falso"}
HYDE = {**TRANSFORMACAO, "tecnica": "hyde", "versoes": 1}
MULTIPLAS = {**TRANSFORMACAO, "tecnica": "multiplas", "versoes": 3, "k_rrf": 60}
COM_ESSENCIAIS = ["lit-01", "par-01", "var-a", "var-b"]


class Gravador(RerankerFalso):
    lidas: ClassVar[list[str]] = []

    def avaliar(self, pergunta, textos):
        Gravador.lidas.append(pergunta)
        return super().avaliar(pergunta, textos)


def _fabrica_reranker(config_reranker, _config, **_):
    return Gravador(config_reranker.modelo)


def _main(*argv):
    return main(list(argv), fabrica_embedding=_fabrica, fabrica_modelo=lambda *_: ModeloFalso(), fabrica_reranker=_fabrica_reranker)


def _configurar(raiz, nome, **extra):
    (raiz / "configuracoes" / f"{nome}.yaml").write_text(yaml.safe_dump({"nome": nome, **BASE, **extra}), encoding="utf-8")


@pytest.fixture
def r5(projeto):  # noqa: F811
    Gravador.lidas = []
    _configurar(projeto, "r4-base", reranker=RERANKER)
    _configurar(projeto, "r5-hyde", transformacao=HYDE)
    _configurar(projeto, "r5-multiplas", transformacao=MULTIPLAS)
    _configurar(projeto, "r5-hyde-original", transformacao=HYDE, reranker={**RERANKER, "pergunta": "original", "reaproveitar": "r4-base"})
    _configurar(projeto, "r5-hyde-transformada", transformacao=HYDE, reranker={**RERANKER, "pergunta": "transformada"})
    _configurar(projeto, "r5-multiplas-transformada", transformacao=MULTIPLAS,
                reranker={**RERANKER, "pergunta": "transformada", "reaproveitar": "r4-base"})
    assert _main("indexar", "r4-base") == 0
    assert _main("reranquear", "r4-base") == 0
    Gravador.lidas = []
    return projeto


def _notas(raiz, nome):
    return json.loads((raiz / "notas" / f"{nome}.json").read_text(encoding="utf-8"))


def _transformacoes(raiz, nome):
    dados = json.loads((raiz / "transformacoes" / f"{nome}.json").read_text(encoding="utf-8"))
    return {p["pergunta"]: p["textos"] for p in dados["perguntas"]}


def _rodada(raiz, nome):
    pasta = next(p for p in sorted((raiz / "rodadas").iterdir()) if p.name.endswith(f"-{nome}"))
    rodada = json.loads((pasta / "rodada.json").read_text(encoding="utf-8"))
    linhas = [json.loads(l) for l in (pasta / "perguntas.jsonl").read_text(encoding="utf-8").splitlines()]
    return rodada, linhas


def test_sem_as_transformacoes_recusa(r5, capsys):
    assert _main("reranquear", "r5-hyde-original") == 2
    assert "rode transformar" in capsys.readouterr().err


def test_original_reaproveita_o_r4_e_tira_os_candidatos_da_busca_transformada(r5, capsys):
    assert _main("transformar", "r5-hyde") == 0
    capsys.readouterr()
    assert _main("reranquear", "r5-hyde-original", "--estimar") == 0
    estimativa = capsys.readouterr().out
    assert "reaproveitados de r4-base" in estimativa and "novos" in estimativa and Gravador.lidas == []

    assert _main("reranquear", "r5-hyde-original") == 0
    assert "reaproveitados de r4-base" in capsys.readouterr().out
    notas = _notas(r5, "r5-hyde-original")
    assert notas["reranker"]["pergunta"] == "original" and notas["transformacao"] == "hyde-r5-v1-falso"
    transformados = {t for ts in _transformacoes(r5, "hyde-r5-v1-falso").values() for t in ts}
    assert Gravador.lidas and not set(Gravador.lidas) & transformados
    r4 = {p["pergunta"]: p for p in _notas(r5, "r4-base")["perguntas"]}
    for pergunta in notas["perguntas"]:
        for par in pergunta["pares"]:
            if par.get("reaproveitado"):
                assert par["id"] in r4[pergunta["pergunta"]]["candidatos"]
    # sem essenciais, a busca é a da original: os candidatos são os do R4, e tudo vem reaproveitado
    sem = [p for p in notas["perguntas"] if p["pergunta"] not in COM_ESSENCIAIS]
    assert sem and all(p["candidatos"] == r4[p["pergunta"]]["candidatos"] for p in sem)
    assert all(par["reaproveitado"] for p in sem for par in p["pares"])
    # alguma pergunta transformada trouxe candidato novo, que foi pago
    assert any(not par.get("reaproveitado") for p in notas["perguntas"] for par in p["pares"])


def test_transformada_le_o_texto_transformado(r5):
    assert _main("transformar", "r5-hyde") == 0
    assert _main("reranquear", "r5-hyde-transformada") == 0
    transformados = _transformacoes(r5, "hyde-r5-v1-falso")
    lidos = set(Gravador.lidas)
    assert {ts[0] for ts in transformados.values()} <= lidos
    notas = _notas(r5, "r5-hyde-transformada")
    assert notas["reranker"]["pergunta"] == "transformada"
    assert not any(par.get("reaproveitado") for p in notas["perguntas"] for par in p["pares"])


def test_multiplas_transformada_nota_cada_versao_e_a_rodada_usa_a_maior(r5, capsys):
    assert _main("transformar", "r5-multiplas") == 0
    assert _main("reranquear", "r5-multiplas-transformada") == 0
    notas = _notas(r5, "r5-multiplas-transformada")
    transformados = _transformacoes(r5, "multiplas-r5-v1-falso")
    com = next(p for p in notas["perguntas"] if p["pergunta"] == COM_ESSENCIAIS[0])
    assert sorted({par["versao"] for par in com["pares"]}) == [0, 1, 2, 3]
    assert all(par.get("reaproveitado") is not True for par in com["pares"] if par["versao"] > 0)
    assert set(transformados[COM_ESSENCIAIS[0]]) <= set(Gravador.lidas)

    assert _main("rodar", "r5-multiplas-transformada", "--so-busca") == 0
    rodada, linhas = _rodada(r5, "r5-multiplas-transformada")
    Draft202012Validator(ESQUEMA_RODADA).validate(rodada)
    assert rodada["reranker"]["pergunta"] == "transformada"
    assert rodada["reranker"]["reaproveitados"] > 0
    assert "maior nota entre as versões" in rodada["transformacao"]["regra_multiplas"]
    # a ordem nova é pela maior nota entre as versões
    linha = next(l for l in linhas if l["pergunta"] == COM_ESSENCIAIS[0])
    maior = {}
    for par in com["pares"]:
        maior[par["artigo"]] = max(par["nota"], maior.get(par["artigo"], float("-inf")))
    topo = [d["id"] for d in linha["devolvidos"][:3]]
    assert [maior[a] for a in topo] == sorted((maior[a] for a in topo), reverse=True)


def test_rodar_com_a_original_registra_a_pergunta_e_o_custo(r5):
    assert _main("transformar", "r5-hyde") == 0
    assert _main("reranquear", "r5-hyde-original") == 0
    assert _main("rodar", "r5-hyde-original", "--so-busca") == 0
    rodada, _ = _rodada(r5, "r5-hyde-original")
    Draft202012Validator(ESQUEMA_RODADA).validate(rodada)
    assert rodada["reranker"]["pergunta"] == "original" and rodada["reranker"]["reaproveitados"] > 0
    assert rodada["transformacao"]["custo_mil_perguntas_usd"]["reranker"] == rodada["reranker"]["custo_mil_perguntas_usd"]


def test_reaproveitar_notas_de_outro_reranker_recusa(r5, capsys):
    _configurar(r5, "r4-outro", reranker={**RERANKER, "candidatos": 5})
    assert _main("reranquear", "r4-outro") == 0
    _configurar(r5, "r5-hyde-original", transformacao=HYDE, reranker={**RERANKER, "pergunta": "original", "reaproveitar": "r4-outro"})
    assert _main("transformar", "r5-hyde") == 0
    capsys.readouterr()
    assert _main("reranquear", "r5-hyde-original") == 2
    assert "não dá para reaproveitar" in capsys.readouterr().err


def test_reaproveitar_notas_que_nao_existem_recusa(r5, capsys):
    _configurar(r5, "r5-hyde-original", transformacao=HYDE, reranker={**RERANKER, "pergunta": "original", "reaproveitar": "r4-nada"})
    assert _main("transformar", "r5-hyde") == 0
    capsys.readouterr()
    assert _main("reranquear", "r5-hyde-original") == 2
    assert "r4-nada" in capsys.readouterr().err
