"""Corpus na versão do conjunto: leitura pelo E10, obtenção da cópia e conferência do SHA-256 (T004)."""

from __future__ import annotations

import hashlib

import httpx
import pytest
import respx

from rag_trilha.__main__ import main
from rag_trilha.corpus import (
    URL_PUBLICA,
    USER_AGENT,
    VERSAO,
    ErroCorpus,
    carregar_corpus,
    conferir_sha256,
    ler_corpus,
    obter_copia,
)
from tests.conftest import ler_fixture

EXTRATO = ler_fixture("compilacao-extrato.html")
SHA_EXTRATO = hashlib.sha256(EXTRATO).hexdigest()
NOME_COPIA = f"ctb-compilacao-{VERSAO}.html"


@pytest.fixture
def corpus():
    return ler_corpus(EXTRATO, versao=VERSAO)


# --- a leitura ---------------------------------------------------------------------------------------------------


def test_so_os_nos_com_texto_viram_trecho(corpus):
    assert len(corpus.trechos) == 146
    assert len(corpus.ids) == 175
    assert all(d.texto for d in corpus.trechos.values())
    # o artigo não tem texto próprio (fica no caput); o revogado não tem texto
    assert corpus.existe("art305") and not corpus.tem_texto("art305")
    assert corpus.existe("art40_cpt_inc4") and not corpus.tem_texto("art40_cpt_inc4")
    assert not corpus.existe("art999")


def test_trecho_com_o_rotulo_de_origem(corpus):
    inciso = corpus.trechos["art176_cpt_inc1"]
    assert inciso.rotulo == "art. 176, inciso I"
    assert inciso.texto == "I - de prestar ou providenciar socorro à vitima, podendo fazê-lo;"
    assert inciso.estado == "em_vigor"
    assert inciso.nivel == "inciso"
    # o caput é escrito na compilação com o rótulo do artigo
    assert corpus.trechos["art305_cpt"].texto.startswith("Art. 305. Afastar-se o condutor")
    assert corpus.trechos["art305_dpg1"].texto == "Penas - detenção, de seis meses a um ano, ou multa."


def test_alteracoes_e_ordem(corpus):
    alterado = corpus.trechos["art40_cpt_inc1"]
    assert any("Lei nº 14.071" in a for a in alterado.alteracoes)
    ordens = [d.ordem for d in corpus.trechos.values()]
    assert ordens == sorted(ordens) and len(set(ordens)) == len(ordens)


def test_contagem_por_nivel(corpus):
    assert sum(corpus.contagem_trechos.values()) == 146
    assert sum(corpus.contagem_dispositivos.values()) == 175
    assert corpus.contagem_dispositivos["artigo"] > 0 and "artigo" not in corpus.contagem_trechos


# --- a obtenção da cópia -----------------------------------------------------------------------------------------


def test_reaproveita_a_copia_do_e10_sem_rede(tmp_path):
    dir_e10 = tmp_path / "e10"
    (dir_e10 / "verificacao").mkdir(parents=True)
    (dir_e10 / "verificacao" / NOME_COPIA).write_bytes(EXTRATO)
    with respx.mock(assert_all_called=False) as rede:
        conteudo, origem = obter_copia(VERSAO, dir_dados=tmp_path / "dados", dir_e10=dir_e10)
    assert conteudo == EXTRATO
    assert origem == dir_e10 / "verificacao" / NOME_COPIA
    assert rede.calls.call_count == 0


def test_baixa_pelo_endereco_publico_e_guarda(tmp_path):
    url = f"{URL_PUBLICA}/binario/{VERSAO}/texto"
    with respx.mock() as rede:
        rota = rede.get(url).mock(return_value=httpx.Response(200, content=EXTRATO))
        conteudo, origem = obter_copia(VERSAO, dir_dados=tmp_path / "dados", dir_e10=tmp_path / "sem-e10")
    assert conteudo == EXTRATO
    assert rota.calls.last.request.headers["User-Agent"] == USER_AGENT
    assert origem == tmp_path / "dados" / "corpus" / NOME_COPIA
    assert origem.read_bytes() == EXTRATO

    # a segunda vez usa a cópia guardada
    with respx.mock(assert_all_called=False) as rede:
        obter_copia(VERSAO, dir_dados=tmp_path / "dados", dir_e10=tmp_path / "sem-e10")
    assert rede.calls.call_count == 0


def test_falha_ao_baixar(tmp_path):
    with respx.mock() as rede:
        rede.get(f"{URL_PUBLICA}/binario/{VERSAO}/texto").mock(return_value=httpx.Response(503))
        with pytest.raises(ErroCorpus, match="não consegui baixar") as erro:
            obter_copia(VERSAO, dir_dados=tmp_path / "dados", dir_e10=tmp_path / "sem-e10")
    assert erro.value.saida == 2
    assert not (tmp_path / "dados" / "corpus" / NOME_COPIA).exists()


# --- a versão ----------------------------------------------------------------------------------------------------


def test_sha256_diferente_e_recusado():
    with pytest.raises(ErroCorpus, match="a cópia do corpus não é a versão do conjunto") as erro:
        conferir_sha256(EXTRATO, "0" * 64)
    assert erro.value.saida == 2
    conferir_sha256(EXTRATO, SHA_EXTRATO)  # igual passa


def test_carregar_corpus_confere_o_sha(tmp_path):
    dir_e10 = tmp_path / "e10"
    (dir_e10 / "verificacao").mkdir(parents=True)
    (dir_e10 / "verificacao" / NOME_COPIA).write_bytes(EXTRATO)
    corpus = carregar_corpus(VERSAO, dir_dados=tmp_path / "dados", dir_e10=dir_e10, sha256_esperado=SHA_EXTRATO)
    assert corpus.sha256 == SHA_EXTRATO and corpus.versao == VERSAO
    with pytest.raises(ErroCorpus):
        carregar_corpus(VERSAO, dir_dados=tmp_path / "dados", dir_e10=dir_e10, sha256_esperado="f" * 64)


# --- o comando ---------------------------------------------------------------------------------------------------


def _projeto(tmp_path, monkeypatch, sha: str | None = None):
    dir_e10 = tmp_path / "e10"
    (dir_e10 / "verificacao").mkdir(parents=True)
    (dir_e10 / "verificacao" / NOME_COPIA).write_bytes(EXTRATO)
    monkeypatch.setenv("RAG_TRILHA_DIR_E10", str(dir_e10))
    monkeypatch.setenv("RAG_TRILHA_DIR_DADOS", str(tmp_path / "dados"))
    monkeypatch.chdir(tmp_path)
    if sha is not None:
        (tmp_path / "conjunto").mkdir()
        (tmp_path / "conjunto" / "perguntas.yaml").write_text(
            f"versao_do_conjunto: 1\ncorpus:\n  norma: CTB\n  versao: {VERSAO}\n  sha256: \"{sha}\"\nperguntas: []\n",
            encoding="utf-8",
        )


def test_comando_corpus_mostra_versao_sha_e_contagem(tmp_path, monkeypatch, capsys):
    _projeto(tmp_path, monkeypatch)
    assert main(["corpus"]) == 0
    saida = capsys.readouterr().out
    assert VERSAO in saida and SHA_EXTRATO in saida
    assert "175 dispositivos" in saida and "146 trechos" in saida
    assert "inciso" in saida


def test_comando_corpus_recusa_sha_do_conjunto(tmp_path, monkeypatch, capsys):
    _projeto(tmp_path, monkeypatch, sha="0" * 64)
    assert main(["corpus"]) == 2
    assert "a cópia do corpus não é a versão do conjunto" in capsys.readouterr().err
