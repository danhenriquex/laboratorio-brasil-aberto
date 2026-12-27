"""A posição dos essenciais antes e depois do reranker (T009 do R4; FR-010)."""

from __future__ import annotations

from rag_trilha.posicao import formatar_posicoes, posicoes


def _linha(ids, essenciais, ordem_densa=None):
    linha = {"pergunta": "cc-10", "devolvidos": [{"id": i, "nivel": "essencial" if i in essenciais else None} for i in ids]}
    if ordem_densa is not None:
        linha["ordem_densa"] = ordem_densa
    return linha


def test_posicao_depois_e_antes_do_reranker():
    linha = _linha(["a", "art252", "b", "c"], {"art252"}, ordem_densa=["a", "b", "art252"])
    assert posicoes(linha) == [("art252", 2, 3)]


def test_fora_dos_candidatos_a_posicao_e_a_mesma_da_densa():
    linha = _linha(["b", "a", "art252"], {"art252"}, ordem_densa=["a", "b"])
    assert posicoes(linha) == [("art252", 3, 3)]


def test_rodada_sem_reranker_nao_tem_posicao_densa():
    assert posicoes(_linha(["a", "art252"], {"art252"})) == [("art252", 2, None)]


def test_varios_essenciais_na_ordem_em_que_aparecem():
    linha = _linha(["x", "e2", "y", "e1"], {"e1", "e2"}, ordem_densa=["e1", "x", "y", "e2"])
    assert posicoes(linha) == [("e2", 2, 4), ("e1", 4, 1)]


def test_nenhum_essencial_devolvido():
    assert posicoes(_linha(["a", "b"], set())) == []


def test_formatar():
    linhas = formatar_posicoes("cc-10", "2026-12-27-142757-r4-bge-artigo", [("art252", 2, 9)])
    assert linhas == ["cc-10  2026-12-27-142757-r4-bge-artigo  essencial art252 na posição 2 (densa: 9)"]
    assert formatar_posicoes("cc-10", "base", [("art252", 9, None)]) == ["cc-10  base  essencial art252 na posição 9"]
    assert formatar_posicoes("cc-10", "base", []) == ["cc-10  base  nenhum essencial entre os devolvidos"]
