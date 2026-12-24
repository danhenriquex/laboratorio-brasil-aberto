"""A busca na configuração (T002 do R3; data-model "Configuração"; contracts/cli.md do R3)."""

from __future__ import annotations

import pytest
import yaml

from rag_trilha.busca_config import Busca, ErroBusca, ler_busca
from rag_trilha.rodada import ErroRodada, ler_configuracao

EMBEDDING = {"modelo": "google/gemini-embedding-2", "fornecedor": "openrouter"}


def test_densa_exata_e_o_mesmo_que_o_bloco_densa():
    assert ler_busca("densa_exata") == ler_busca({"tipo": "densa"}) == Busca("densa")
    assert ler_busca(None) == Busca("densa")  # sem o campo, a busca do R0 ao R2


def test_esparsa_com_os_parametros_do_plano():
    busca = ler_busca({"tipo": "esparsa", "preparo": "portugues", "k1": 1.2, "b": 0.75})
    assert busca.tipo == "esparsa"
    assert (busca.preparo, busca.k1, busca.b) == ("portugues", 1.2, 0.75)
    assert busca.esparsa is None and busca.k_rrf is None


def test_esparsa_sem_parametros_usa_os_padroes_do_plano():
    busca = ler_busca({"tipo": "esparsa"})
    assert (busca.preparo, busca.k1, busca.b) == ("portugues", 1.2, 0.75)


def test_hibrida_le_o_k_e_a_esparsa_com_a_divisao_dela():
    busca = ler_busca({"tipo": "hibrida", "k_rrf": 60, "esparsa": {"divisao": "artigo", "preparo": "portugues", "k1": 1.2, "b": 0.75}})
    assert busca.tipo == "hibrida" and busca.k_rrf == 60
    assert busca.esparsa.tipo == "esparsa" and busca.esparsa.divisao.nome == "artigo"


@pytest.mark.parametrize(
    ("bloco", "mensagem"),
    [
        ("vetorial", "busca desconhecida: vetorial"),
        ({"tipo": "bm42"}, "busca desconhecida: bm42"),
        ({"tipo": "esparsa", "preparo": "ingles"}, "a busca esparsa precisa de preparo portugues"),
        ({"tipo": "esparsa", "k1": 0}, "a busca esparsa precisa de k1 maior que 0"),
        ({"tipo": "esparsa", "b": 1.5}, "a busca esparsa precisa de b entre 0 e 1"),
        ({"tipo": "hibrida", "k_rrf": 0, "esparsa": {"divisao": "artigo"}}, "a busca hibrida precisa de k_rrf maior que 0"),
        ({"tipo": "hibrida", "k_rrf": 60}, "a busca hibrida precisa do bloco esparsa"),
        ({"tipo": "hibrida", "esparsa": {"divisao": "capitulo"}}, "divisão desconhecida: capitulo"),
    ],
)
def test_recusas(bloco, mensagem):
    with pytest.raises(ErroBusca, match=mensagem) as erro:
        ler_busca(bloco)
    assert erro.value.saida == 2


def _gravar(pasta, dados):
    (pasta / f"{dados['nome']}.yaml").write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")


def test_a_esparsa_nao_exige_o_embedding(tmp_path):
    _gravar(tmp_path, {"nome": "r3-esparsa-artigo", "trecho": {"divisao": "artigo"}, "busca": {"tipo": "esparsa"}})
    assert ler_configuracao("r3-esparsa-artigo", tmp_path)["nome"] == "r3-esparsa-artigo"


@pytest.mark.parametrize("busca", ["densa_exata", {"tipo": "hibrida", "esparsa": {"divisao": "artigo"}}])
def test_densa_e_hibrida_exigem_o_embedding(tmp_path, busca):
    _gravar(tmp_path, {"nome": "sem-embedding", "trecho": "dispositivo", "busca": busca})
    with pytest.raises(ErroRodada, match="falta embedding.modelo"):
        ler_configuracao("sem-embedding", tmp_path)


def test_a_configuracao_recusa_a_busca_invalida(tmp_path):
    _gravar(tmp_path, {"nome": "ruim", "embedding": EMBEDDING, "trecho": "dispositivo", "busca": {"tipo": "esparsa", "k1": -1}})
    with pytest.raises(ErroRodada, match="a busca esparsa precisa de k1 maior que 0"):
        ler_configuracao("ruim", tmp_path)
