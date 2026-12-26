"""A busca esparsa: preparo do texto, BM25 e índice esparso (T005 do R3; research R2, R3 e R6)."""

from __future__ import annotations

import json
import math

import pytest
from jsonschema import Draft202012Validator

from rag_trilha.busca_config import ler_busca
from rag_trilha.corpus import VERSAO, ler_corpus
from rag_trilha.divisao import Cobertura, Trecho, ler_divisao
from rag_trilha.esparsa import (
    ESQUEMA_INDICE_ESPARSO,
    ErroEsparsa,
    buscar_esparsa,
    carregar_indice_esparso,
    gravar_indice_esparso,
    montar_indice,
    nome_do_indice,
    preparar,
    tem_termo,
)
from tests.conftest import ler_fixture
from tests.unit.test_indice import PROJETO

ESPARSA = ler_busca({"tipo": "esparsa"})
ARTIGO = ler_divisao({"divisao": "artigo"})
DISPOSITIVO = ler_divisao("dispositivo")


def _trecho(id_, texto, ordem):
    return Trecho(id=id_, texto=texto, ordem=ordem, cobre=(Cobertura(id_, True),))


# Números passam pelo preparo sem mudança: a conta à mão fica só com o BM25.
NUMEROS = [_trecho("d0", "305 306", 0), _trecho("d1", "305 305 307", 1), _trecho("d2", "308", 2)]
IDF_305 = math.log(1 + (3 - 2 + 0.5) / (2 + 0.5))  # N = 3, df = 2: ln(1,6)


# --- preparo ------------------------------------------------------------------------------------------------------


def test_preparo_minusculas_palavras_vazias_e_numeros():
    assert preparar("Art. 165-A") == ["art", "165"]  # o "a" é palavra vazia; o número fica
    assert preparar("O condutor DE veículo") == preparar("condutor veículo")
    assert "305" in preparar("o que diz o art. 305?")


def test_preparo_plural_e_singular_dao_o_mesmo_radical():
    assert preparar("multas") == preparar("multa")
    assert preparar("veículos") == preparar("veículo")


def test_preparo_sem_palavra_nenhuma():
    assert preparar("de a o que") == []
    assert preparar("") == []


# --- BM25 ---------------------------------------------------------------------------------------------------------


def test_bm25_bate_com_a_conta_a_mao():
    indice = montar_indice(NUMEROS, divisao=DISPOSITIVO, busca=ESPARSA)
    notas = {a.id: a.score for a in buscar_esparsa(indice, "305")}
    # tamanho médio 2; d0: tf 1, tamanho 2 → idf; d1: tf 2, tamanho 3 → idf × 2 × 2,2 / (2 + 1,2 × 1,375)
    assert notas["d0"] == pytest.approx(IDF_305, abs=1e-6)
    assert notas["d1"] == pytest.approx(IDF_305 * 2 * 2.2 / 3.65, abs=1e-6)
    assert notas["d2"] == 0


def test_palavra_repetida_na_pergunta_conta_a_cada_repeticao():
    indice = montar_indice(NUMEROS, divisao=DISPOSITIVO, busca=ESPARSA)
    uma = {a.id: a.score for a in buscar_esparsa(indice, "305")}
    duas = {a.id: a.score for a in buscar_esparsa(indice, "305 305")}
    assert duas["d0"] == pytest.approx(2 * uma["d0"])


def test_trecho_mais_longo_com_a_mesma_frequencia_fica_abaixo():
    trechos = [_trecho("curto", "305 306", 0), _trecho("longo", "305 306 307 308 309 310", 1)]
    achados = buscar_esparsa(montar_indice(trechos, divisao=DISPOSITIVO, busca=ESPARSA), "305")
    assert [a.id for a in achados] == ["curto", "longo"] and achados[0].score > achados[1].score


def test_todos_ordenados_empate_pela_ordem_e_zeros_no_fim():
    trechos = [_trecho("z", "999", 0), _trecho("b", "305", 1), _trecho("a", "305", 2), _trecho("y", "998", 3)]
    achados = buscar_esparsa(montar_indice(trechos, divisao=DISPOSITIVO, busca=ESPARSA), "305")
    assert [a.id for a in achados] == ["b", "a", "z", "y"]  # empate pela ordem no corpus; os de nota zero no fim


def test_pergunta_sem_palavra_do_corpus():
    indice = montar_indice(NUMEROS, divisao=DISPOSITIVO, busca=ESPARSA)
    assert tem_termo(indice, "305") and not tem_termo(indice, "777 de")
    assert [a.id for a in buscar_esparsa(indice, "777")] == ["d0", "d1", "d2"]


# --- índice -------------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def corpus():
    return ler_corpus(ler_fixture("compilacao-extrato.html"), versao=VERSAO)


def test_nome_junta_divisao_preparo_e_parametros():
    assert nome_do_indice(ARTIGO, ESPARSA) == "artigo--portugues-k1-1.2-b-0.75"
    assert nome_do_indice(DISPOSITIVO, ler_busca({"tipo": "esparsa", "k1": 1.5, "b": 0.5})) == "dispositivo--portugues-k1-1.5-b-0.5"


def _gravar(corpus, tmp_path, busca=ESPARSA):
    indice = montar_indice(ARTIGO.dividir(corpus), divisao=ARTIGO, busca=busca)
    return gravar_indice_esparso(indice, dir_dados=tmp_path / "dados", dir_indices=tmp_path / "indices", versao_corpus=VERSAO, tempo_s=0.1)


def test_grava_na_pasta_do_esparso_com_a_copia_versionada(corpus, tmp_path):
    dados = _gravar(corpus, tmp_path)
    pasta = tmp_path / "dados" / "esparso" / VERSAO / "artigo--portugues-k1-1.2-b-0.75"
    assert {p.name for p in pasta.iterdir()} == {"indice.npz", "indice.json"}
    copia = tmp_path / "indices" / "esparso--artigo--portugues-k1-1.2-b-0.75.json"
    assert json.loads(copia.read_text(encoding="utf-8")) == dados
    Draft202012Validator(ESQUEMA_INDICE_ESPARSO, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(dados)
    assert dados["estado"] == "completo" and dados["divisao"] == "artigo"
    assert dados["trechos"] == len(ARTIGO.dividir(corpus))
    assert dados["preparo"]["nome"] == "portugues" and dados["preparo"]["radical"].startswith("snowballstemmer ")
    assert dados["bm25"]["k1"] == 1.2 and dados["bm25"]["b"] == 0.75
    assert dados["palavras_distintas"] > 0 and dados["bytes_indice"] > 0


def test_carregar_devolve_o_mesmo_indice(corpus, tmp_path):
    _gravar(corpus, tmp_path)
    trechos = ARTIGO.dividir(corpus)
    guardado = carregar_indice_esparso(trechos, divisao=ARTIGO, busca=ESPARSA, dir_dados=tmp_path / "dados",
                                       versao_corpus=VERSAO, nome_configuracao="r3-teste")
    novo = montar_indice(trechos, divisao=ARTIGO, busca=ESPARSA)
    pergunta = "penalidade multa"
    assert [(a.id, round(a.score, 9)) for a in buscar_esparsa(guardado, pergunta)] == [
        (a.id, round(a.score, 9)) for a in buscar_esparsa(novo, pergunta)
    ]


def test_indice_ausente_ou_de_outros_textos_e_recusado(corpus, tmp_path):
    trechos = ARTIGO.dividir(corpus)
    argumentos = {"divisao": ARTIGO, "busca": ESPARSA, "dir_dados": tmp_path / "dados", "versao_corpus": VERSAO,
                  "nome_configuracao": "r3-teste"}
    with pytest.raises(ErroEsparsa, match="índice esparso artigo--portugues-k1-1.2-b-0.75 incompleto ou ausente; rode indexar r3-teste"):
        carregar_indice_esparso(trechos, **argumentos)
    _gravar(corpus, tmp_path)
    outro = [Trecho(t.id, t.texto + " alterado", t.ordem, t.cobre) if i == 0 else t for i, t in enumerate(trechos)]
    with pytest.raises(ErroEsparsa, match="não bate com os trechos"):
        carregar_indice_esparso(outro, **argumentos)


def test_indice_de_outro_preparo_e_recusado(corpus, tmp_path):
    """FR-005 (T025): o radical atualizado no uv.lock não pode reaproveitar o índice montado com o antigo."""
    _gravar(corpus, tmp_path)
    caminho = tmp_path / "dados" / "esparso" / VERSAO / "artigo--portugues-k1-1.2-b-0.75" / "indice.json"
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados["preparo"]["radical"] = "snowballstemmer 2.2.0, português"
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    with pytest.raises(ErroEsparsa, match="montado com outro preparo .snowballstemmer 2.2.0, português.; rode indexar r3-teste --refazer"):
        carregar_indice_esparso(ARTIGO.dividir(corpus), divisao=ARTIGO, busca=ESPARSA, dir_dados=tmp_path / "dados",
                                versao_corpus=VERSAO, nome_configuracao="r3-teste")


def test_mudar_k1_da_outro_indice_sem_sobrescrever(corpus, tmp_path):
    _gravar(corpus, tmp_path)
    _gravar(corpus, tmp_path, ler_busca({"tipo": "esparsa", "k1": 1.5}))
    nomes = sorted(p.name for p in (tmp_path / "dados" / "esparso" / VERSAO).iterdir())
    assert nomes == ["artigo--portugues-k1-1.2-b-0.75", "artigo--portugues-k1-1.5-b-0.75"]


def test_esquema_do_pacote_igual_ao_do_contrato():
    contrato = PROJETO.parents[2] / "specs" / "017-rag-busca-hibrida" / "contracts" / "indice-esparso.schema.json"
    assert ESQUEMA_INDICE_ESPARSO == json.loads(contrato.read_text(encoding="utf-8"))
