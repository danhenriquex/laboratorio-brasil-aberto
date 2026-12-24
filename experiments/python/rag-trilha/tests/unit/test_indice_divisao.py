"""O índice por divisão: pasta, nome, validade e perguntas reaproveitadas (T007 do R2; research R7 e R8)."""

from __future__ import annotations

import json
import statistics

import numpy as np
import pytest
from jsonschema import Draft202012Validator

from rag_trilha.corpus import VERSAO, ler_corpus
from rag_trilha.divisao import ler_divisao
from rag_trilha.indice import (
    ESQUEMA_INDICE,
    ErroIndice,
    carregar_indice,
    pasta_do_indice,
)
from tests.conftest import ler_fixture
from tests.unit.test_indice import E5, PERGUNTAS, TEXTO, Espia, _indexar

ARTIGO = ler_divisao({"divisao": "artigo"})
FIXO = ler_divisao({"divisao": "tamanho_fixo", "palavras": 40, "sobreposicao": 8})


@pytest.fixture(scope="module")
def corpus():
    return ler_corpus(ler_fixture("compilacao-extrato.html"), versao=VERSAO)


def _carregar(corpus, tmp_path, divisao, formato=TEXTO):
    return carregar_indice(
        corpus=corpus, perguntas=PERGUNTAS, modelo="espia/modelo", formato=formato,
        dir_dados=tmp_path / "dados", nome_configuracao="r2-teste", divisao=divisao,
    )


def test_dispositivo_continua_na_pasta_do_r1(tmp_path):
    base = tmp_path / "dados" / "vetores" / "espia--modelo" / VERSAO
    assert pasta_do_indice(tmp_path / "dados", "espia/modelo", VERSAO) == base
    assert pasta_do_indice(tmp_path / "dados", "espia/modelo", VERSAO, ler_divisao("dispositivo")) == base
    assert pasta_do_indice(tmp_path / "dados", "espia/modelo", VERSAO, ARTIGO) == base / "divisoes" / "artigo"


def test_artigo_grava_na_pasta_da_divisao_com_a_copia_versionada(corpus, tmp_path):
    dados = _indexar(corpus, Espia(), tmp_path, divisao=ARTIGO)
    pasta = pasta_do_indice(tmp_path / "dados", "espia/modelo", VERSAO, ARTIGO)
    assert {p.name for p in pasta.iterdir()} == {"trechos.npz", "perguntas.npz", "indice.json"}
    assert json.loads((tmp_path / "indices" / "espia--modelo--artigo.json").read_text(encoding="utf-8")) == dados
    assert not (tmp_path / "indices" / "espia--modelo.json").exists()

    Draft202012Validator(ESQUEMA_INDICE, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(dados)
    trechos = ARTIGO.dividir(corpus)
    assert dados["divisao"] == {"nome": "artigo", "regra": "artigo", "parametros": {}}
    assert dados["trechos"] == len(trechos)
    tamanhos = [len(t.texto) for t in trechos]
    assert dados["tamanho_trechos"] == {
        "media": pytest.approx(statistics.mean(tamanhos), abs=0.1),
        "mediana": pytest.approx(statistics.median(tamanhos), abs=0.1),
        "maximo": max(tamanhos),
    }


def test_dispositivo_tambem_registra_a_divisao_e_o_tamanho(corpus, tmp_path):
    dados = _indexar(corpus, Espia(), tmp_path)
    assert dados["divisao"]["nome"] == "dispositivo"
    assert dados["tamanho_trechos"]["maximo"] == max(len(d.texto) for d in corpus.trechos.values())
    assert dados["perguntas_reaproveitadas"] is None


def test_perguntas_copiadas_do_indice_por_dispositivo(corpus, tmp_path):
    base = _indexar(corpus, Espia(), tmp_path)
    espia = Espia()
    dados = _indexar(corpus, espia, tmp_path, divisao=ARTIGO)
    assert not set(espia.recebidos) & {p.texto for p in PERGUNTAS}  # nenhuma pergunta vetorizada de novo
    assert len(espia.recebidos) == len({t.texto for t in ARTIGO.dividir(corpus)})
    assert dados["perguntas_reaproveitadas"] == f"vetores/espia--modelo/{VERSAO}"
    assert dados["latencia_pergunta_ms"] == base["latencia_pergunta_ms"]
    assert dados["custo_mil_perguntas_usd"] == base["custo_mil_perguntas_usd"]
    origem = np.load(pasta_do_indice(tmp_path / "dados", "espia/modelo", VERSAO) / "perguntas.npz")
    copia = np.load(pasta_do_indice(tmp_path / "dados", "espia/modelo", VERSAO, ARTIGO) / "perguntas.npz")
    assert list(copia["ids"]) == list(origem["ids"])
    assert np.array_equal(copia["matriz"], origem["matriz"])


@pytest.mark.parametrize("antes", [None, E5])
def test_sem_o_indice_por_dispositivo_do_mesmo_formato_as_perguntas_sao_vetorizadas(corpus, tmp_path, antes):
    if antes is not None:
        _indexar(corpus, Espia(), tmp_path, formato=antes)
    espia = Espia()
    dados = _indexar(corpus, espia, tmp_path, divisao=ARTIGO)
    assert {p.texto for p in PERGUNTAS} <= set(espia.recebidos)
    assert dados["perguntas_reaproveitadas"] is None


def test_outro_parametro_e_outro_indice_sem_sobrescrever(corpus, tmp_path):
    outro = ler_divisao({"divisao": "tamanho_fixo", "palavras": 30, "sobreposicao": 8})
    _indexar(corpus, Espia(), tmp_path, divisao=FIXO)
    _indexar(corpus, Espia(), tmp_path, divisao=outro)
    assert (tmp_path / "indices" / "espia--modelo--tamanho_fixo-40-8.json").is_file()
    assert (tmp_path / "indices" / "espia--modelo--tamanho_fixo-30-8.json").is_file()
    assert _carregar(corpus, tmp_path, FIXO).metadados["divisao"]["nome"] == "tamanho_fixo-40-8"


def test_indice_da_divisao_nao_e_refeito(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path, divisao=ARTIGO)
    espia = Espia()
    _indexar(corpus, espia, tmp_path, divisao=ARTIGO)
    assert espia.lotes == []


def test_carregar_o_indice_da_divisao(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path, divisao=ARTIGO)
    guardado = _carregar(corpus, tmp_path, ARTIGO)
    trechos = ARTIGO.dividir(corpus)
    assert guardado.indice.ids == [t.id for t in trechos]
    assert guardado.indice.ordens == [t.ordem for t in trechos]
    assert all(guardado.vetor_da_pergunta(p) is not None for p in PERGUNTAS)


def test_rodar_recusa_o_indice_ausente_com_o_nome_da_divisao(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path)  # só o por dispositivo
    with pytest.raises(ErroIndice, match=r"índice de espia/modelo \(artigo\) incompleto ou ausente; rode indexar r2-teste") as erro:
        _carregar(corpus, tmp_path, ARTIGO)
    assert erro.value.saida == 2


def test_rodar_recusa_o_indice_incompleto_da_divisao(corpus, tmp_path):
    with pytest.raises(RuntimeError):
        _indexar(corpus, Espia(falhar_depois=0), tmp_path, divisao=ARTIGO)
    with pytest.raises(ErroIndice, match=r"\(artigo\) incompleto ou ausente"):
        _carregar(corpus, tmp_path, ARTIGO)


def test_rodar_recusa_indice_de_outra_divisao_na_mesma_pasta(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path, divisao=ARTIGO)
    pasta = pasta_do_indice(tmp_path / "dados", "espia/modelo", VERSAO, ARTIGO)
    metadados = json.loads((pasta / "indice.json").read_text(encoding="utf-8"))
    metadados["divisao"] = {"nome": "outra", "regra": "artigo", "parametros": {}}
    (pasta / "indice.json").write_text(json.dumps(metadados), encoding="utf-8")
    with pytest.raises(ErroIndice, match=r"\(artigo\)"):
        _carregar(corpus, tmp_path, ARTIGO)
