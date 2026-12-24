"""Índice guardado por modelo: vetores do corpus e das perguntas, estado e medidas (T002; research R4 e R5)."""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime
from itertools import count

import numpy as np
import pytest
from jsonschema import Draft202012Validator

from rag_trilha.busca import buscar
from rag_trilha.conjunto import Marcacao, Pergunta
from rag_trilha.corpus import VERSAO, ler_corpus
from rag_trilha.embeddings import EmbeddingFalso, Formato
from rag_trilha.indice import ESQUEMA_INDICE, ErroIndice, carregar_indice, indexar, pasta_do_indice
from tests.conftest import PROJETO, ler_fixture

SPEC_R2 = PROJETO.parents[2] / "specs" / "016-rag-divisao"
AGORA = datetime(2026, 12, 23, 18, 0, tzinfo=UTC)
TEXTO = Formato.da_configuracao(None)
E5 = Formato.da_configuracao({"pergunta": "query: {texto}", "trecho": "passage: {texto}"})


@pytest.fixture(scope="module")
def corpus():
    return ler_corpus(ler_fixture("compilacao-extrato.html"), versao=VERSAO)


def _pergunta(id_, texto):
    return Pergunta(id=id_, texto=texto, tipo="literal", comportamento="responder", marcacoes=(Marcacao("art305_cpt", "essencial"),))


DISTINTOS = 142  # 146 trechos no extrato, 4 repetem o texto de outro ("Penalidade - multa." três vezes, por exemplo)
PERGUNTAS = [_pergunta("p1", "Posso ir embora do local?"), _pergunta("p2", "Qual a pena do art. 305?"), _pergunta("p3", "Sinal vermelho")]


class Espia(EmbeddingFalso):
    """O falso, contando as chamadas e o tamanho de cada lote; opcionalmente falha depois de n chamadas."""

    def __init__(self, nome="espia/modelo", falhar_depois=None, medidas=None):
        super().__init__(nome=nome)
        self.lotes: list[int] = []
        self.recebidos: list[str] = []
        self._falhar_depois = falhar_depois
        self._medidas = medidas

    def vetorizar(self, textos):
        if self._falhar_depois is not None and len(self.lotes) >= self._falhar_depois:
            raise RuntimeError("o modelo caiu")
        self.lotes.append(len(textos))
        self.recebidos.extend(textos)
        return super().vetorizar(textos)

    def medidas(self):
        return self._medidas or {}


def _indexar(corpus, embedding, tmp_path, formato=TEXTO, **extra):
    relogio = count(start=0.0, step=0.010)  # cada leitura do cronômetro anda 10 ms
    return indexar(
        corpus=corpus,
        perguntas=PERGUNTAS,
        embedding=embedding,
        formato=formato,
        dir_dados=tmp_path / "dados",
        dir_indices=tmp_path / "indices",
        cronometro=lambda: next(relogio),
        agora=AGORA,
        **extra,
    )


def test_indexar_grava_os_vetores_e_o_indice(corpus, tmp_path):
    embedding = Espia()
    dados = _indexar(corpus, embedding, tmp_path)
    pasta = pasta_do_indice(tmp_path / "dados", "espia/modelo", VERSAO)
    assert pasta == tmp_path / "dados" / "vetores" / "espia--modelo" / VERSAO
    assert {p.name for p in pasta.iterdir()} == {"trechos.npz", "perguntas.npz", "indice.json"}
    assert json.loads((pasta / "indice.json").read_text(encoding="utf-8")) == dados
    assert json.loads((tmp_path / "indices" / "espia--modelo.json").read_text(encoding="utf-8")) == dados

    Draft202012Validator(ESQUEMA_INDICE, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(dados)
    assert dados["estado"] == "completo" and dados["motivo"] is None
    assert dados["modelo"] == "espia/modelo" and dados["fornecedor"] == "local" and dados["versao_corpus"] == VERSAO
    assert dados["formato"] == {"pergunta": "{texto}", "trecho": "{texto}"}
    assert dados["data"] == AGORA.isoformat()
    assert dados["dimensao"] == 256 and dados["trechos"] == 146
    assert dados["bytes_trechos"] == (pasta / "trechos.npz").stat().st_size
    assert dados["custo"] == {"usd": 0, "tokens_entrada": 0, "fonte": "nenhum"} and dados["custo_mil_perguntas_usd"] is None


def test_o_schema_do_pacote_e_o_do_contrato():
    # o do R2 estende o do R1 com a divisão, o tamanho dos trechos e as perguntas reaproveitadas
    contrato = json.loads((SPEC_R2 / "contracts" / "indice.schema.json").read_text(encoding="utf-8"))
    assert ESQUEMA_INDICE == contrato


def test_perguntas_vetorizadas_uma_por_vez_com_latencia(corpus, tmp_path):
    embedding = Espia()
    dados = _indexar(corpus, embedding, tmp_path)
    assert embedding.lotes[-3:] == [1, 1, 1]  # as três perguntas, uma por chamada
    assert dados["latencia_pergunta_ms"] == {"p50": pytest.approx(10.0), "p95": pytest.approx(10.0)}


def test_medidas_do_modelo_local_vao_para_o_indice(corpus, tmp_path):
    medidas = {"pico_memoria_bytes": 1_900_000_000, "bytes_modelo": 4_300_000_000, "trechos_cortados": 0, "limite_tokens": 512}
    dados = _indexar(corpus, Espia(medidas=medidas), tmp_path)
    for chave, valor in medidas.items():
        assert dados[chave] == valor


def test_sem_medidas_ficam_nulas(corpus, tmp_path):
    dados = _indexar(corpus, EmbeddingFalso(nome="falso"), tmp_path)
    assert dados["pico_memoria_bytes"] is None and dados["trechos_cortados"] is None


def test_texto_repetido_e_vetorizado_uma_vez_e_empata_exato(corpus, tmp_path):
    embedding = Espia()
    _indexar(corpus, embedding, tmp_path)
    trechos = embedding.recebidos[: embedding.lotes[0]]
    assert len(trechos) == len(set(trechos)) == DISTINTOS  # cada texto distinto uma vez só, num lote
    guardado = _carregar(corpus, tmp_path)
    multas = [i for i, t in zip(guardado.indice.ids, corpus.trechos.values(), strict=True) if t.texto == "Penalidade - multa."]
    assert len(multas) == 3
    linhas = [guardado.indice.ids.index(i) for i in multas]
    assert all(np.array_equal(guardado.indice.matriz[linhas[0]], guardado.indice.matriz[l]) for l in linhas)
    # o empate exato cai na ordem do dispositivo na lei
    achados = [a.id for a in buscar(guardado.indice, guardado.indice.matriz[linhas[0]], k=146) if a.id in multas]
    assert achados == sorted(multas, key=lambda i: corpus.trechos[i].ordem)


def test_o_formato_vai_no_texto_vetorizado(corpus, tmp_path):
    embedding = Espia()
    _indexar(corpus, embedding, tmp_path, formato=E5)
    assert sum(t.startswith("passage: ") for t in embedding.recebidos) == DISTINTOS
    assert [t for t in embedding.recebidos if t.startswith("query: ")] == [f"query: {p.texto}" for p in PERGUNTAS]


def test_indice_completo_nao_e_refeito_e_refazer_forca(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path)
    de_novo = Espia()
    _indexar(corpus, de_novo, tmp_path)
    assert de_novo.lotes == []
    forcado = Espia()
    _indexar(corpus, forcado, tmp_path, refazer=True)
    assert sum(forcado.lotes) == DISTINTOS + 3


def test_outro_formato_invalida_os_vetores(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path, formato=TEXTO)
    outro = Espia()
    dados = _indexar(corpus, outro, tmp_path, formato=E5)
    assert sum(outro.lotes) == DISTINTOS + 3 and dados["formato"]["trecho"] == "passage: {texto}"


def test_falha_no_meio_deixa_o_indice_incompleto(corpus, tmp_path):
    with pytest.raises(RuntimeError, match="o modelo caiu"):
        _indexar(corpus, Espia(falhar_depois=2), tmp_path)
    dados = json.loads((pasta_do_indice(tmp_path / "dados", "espia/modelo", VERSAO) / "indice.json").read_text(encoding="utf-8"))
    assert dados["estado"] == "incompleto" and "o modelo caiu" in dados["motivo"]
    Draft202012Validator(ESQUEMA_INDICE).validate(dados)


def test_texto_alterado_refaz_o_indice(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path)
    trechos = dict(corpus.trechos)
    trechos["art305_cpt"] = dataclasses.replace(trechos["art305_cpt"], texto="Art. 305. Texto alterado.")
    alterado = dataclasses.replace(corpus, trechos=trechos)
    de_novo = Espia()
    _indexar(alterado, de_novo, tmp_path)
    assert sum(de_novo.lotes) == DISTINTOS + 3


def test_indice_separado_por_modelo_e_versao(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path)
    outro = Espia(nome="espia/outro")
    _indexar(corpus, outro, tmp_path)
    outra_versao = dataclasses.replace(corpus, versao="00000000-0000-0000-0000-000000000000")
    terceiro = Espia()
    _indexar(outra_versao, terceiro, tmp_path)
    assert sum(outro.lotes) == sum(terceiro.lotes) == DISTINTOS + 3
    assert pasta_do_indice(tmp_path / "dados", "espia/modelo", "00000000-0000-0000-0000-000000000000").is_dir()


# --- carregar para a rodada --------------------------------------------------------------------------------------


def _carregar(corpus, tmp_path, formato=TEXTO, modelo="espia/modelo"):
    return carregar_indice(
        corpus=corpus, perguntas=PERGUNTAS, modelo=modelo, formato=formato, dir_dados=tmp_path / "dados", nome_configuracao="r1-teste"
    )


def test_carregar_devolve_os_vetores_guardados(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path)
    guardado = _carregar(corpus, tmp_path)
    assert len(guardado.indice.ids) == 146 and guardado.indice.matriz.shape == (146, 256)
    esperado = EmbeddingFalso().vetorizar(["Posso ir embora do local?"])[0]
    assert np.allclose(guardado.vetor_da_pergunta(PERGUNTAS[0]), esperado)
    assert guardado.metadados["estado"] == "completo"


def test_carregar_recusa_indice_ausente(corpus, tmp_path):
    with pytest.raises(ErroIndice, match="índice de espia/modelo incompleto ou ausente; rode indexar r1-teste") as erro:
        _carregar(corpus, tmp_path)
    assert erro.value.saida == 2


def test_carregar_recusa_indice_incompleto(corpus, tmp_path):
    with pytest.raises(RuntimeError):
        _indexar(corpus, Espia(falhar_depois=1), tmp_path)
    with pytest.raises(ErroIndice, match="incompleto ou ausente"):
        _carregar(corpus, tmp_path)


def test_carregar_recusa_outro_formato(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path, formato=TEXTO)
    with pytest.raises(ErroIndice, match="foi feito com outro formato; rode indexar --refazer"):
        _carregar(corpus, tmp_path, formato=E5)


def test_carregar_recusa_pergunta_que_nao_foi_indexada(corpus, tmp_path):
    _indexar(corpus, Espia(), tmp_path)
    nova = _pergunta("p9", "Uma pergunta nova")
    guardado = _carregar(corpus, tmp_path)
    with pytest.raises(ErroIndice, match="p9"):
        guardado.vetor_da_pergunta(nova)
