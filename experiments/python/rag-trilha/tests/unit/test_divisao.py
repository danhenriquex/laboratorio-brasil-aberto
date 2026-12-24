"""A divisão do corpus em trechos (T002; research R1 e R2 do R2; data-model "Configuração" e "Trecho")."""

from __future__ import annotations

from collections import Counter

import numpy as np
import pytest

from rag_trilha.corpus import Corpus, Dispositivo
from rag_trilha.divisao import Cobertura, ErroDivisao, artigo_de, ler_divisao


def _dispositivo(id_: str, texto: str, ordem: int) -> Dispositivo:
    return Dispositivo(id=id_, nivel="x", rotulo="", texto=texto, estado="em vigor", alteracoes=(), ordem=ordem)


def corpus_pequeno() -> Corpus:
    """Três artigos, um com letra (art10-1 é o 10-A), sanções repetidas e um revogado sem texto (art11_par1)."""
    textos = [
        ("art10_cpt", "Art. 10. O Conselho tem a seguinte composição:"),
        ("art10_cpt_inc1", "I - um presidente;"),
        ("art10-1_cpt", "Art. 10-A. Poderão ser convidados a participar."),
        ("art11_cpt", "Art. 11. Dirigir sem possuir habilitação:"),
        ("art11_dpg1", "Infração - gravíssima;"),
        ("art11_dpg2", "Penalidade - multa."),
        ("art11_par2", "§ 2º Aplica-se em dobro a multa quando houver reincidência no período de doze meses."),
    ]
    trechos = {id_: _dispositivo(id_, texto, ordem) for ordem, (id_, texto) in enumerate(textos)}
    ids = frozenset(trechos) | {"art11_par1"}
    return Corpus(
        versao="v-teste",
        sha256="0" * 64,
        trechos=trechos,
        ids=ids,
        contagem_dispositivos=Counter(),
        contagem_trechos=Counter(),
    )


# --- configuração e nome -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("bloco", [None, "dispositivo", {"divisao": "dispositivo"}])
def test_dispositivo_pelo_texto_pelo_bloco_ou_sem_nada(bloco):
    divisao = ler_divisao(bloco)
    assert divisao.regra == "dispositivo"
    assert divisao.nome == "dispositivo"


@pytest.mark.parametrize(
    ("bloco", "nome"),
    [
        ({"divisao": "artigo"}, "artigo"),
        ({"divisao": "tamanho_fixo", "palavras": 110, "sobreposicao": 22}, "tamanho_fixo-110-22"),
        ({"divisao": "semantica", "trechos": 364}, "semantica-364"),
    ],
)
def test_o_nome_traz_os_parametros(bloco, nome):
    assert ler_divisao(bloco).nome == nome


def test_o_dict_da_divisao_vai_para_o_indice():
    divisao = ler_divisao({"divisao": "tamanho_fixo", "palavras": 110, "sobreposicao": 22})
    assert divisao.como_dict() == {
        "nome": "tamanho_fixo-110-22",
        "regra": "tamanho_fixo",
        "parametros": {"palavras": 110, "sobreposicao": 22},
    }


@pytest.mark.parametrize(
    ("bloco", "mensagem"),
    [
        ({"divisao": "paragrafo"}, "divisão desconhecida: paragrafo"),
        ("frase", "divisão desconhecida: frase"),
        ({"divisao": "tamanho_fixo", "sobreposicao": 22}, "a divisão tamanho_fixo precisa de palavras"),
        ({"divisao": "tamanho_fixo", "palavras": 110}, "a divisão tamanho_fixo precisa de sobreposicao"),
        ({"divisao": "tamanho_fixo", "palavras": 0, "sobreposicao": 0}, "a divisão tamanho_fixo precisa de palavras"),
        ({"divisao": "tamanho_fixo", "palavras": 20, "sobreposicao": 20}, "sobreposicao menor que palavras"),
        ({"divisao": "tamanho_fixo", "palavras": "cem", "sobreposicao": 2}, "a divisão tamanho_fixo precisa de palavras"),
        ({"divisao": "semantica"}, "a divisão semantica precisa de trechos"),
        ({"divisao": "semantica", "trechos": 0}, "a divisão semantica precisa de trechos"),
        ({"divisao": "artigo", "palavras": 10}, "a divisão artigo não aceita palavras"),
    ],
)
def test_configuracao_invalida_e_recusada(bloco, mensagem):
    with pytest.raises(ErroDivisao, match=mensagem) as erro:
        ler_divisao(bloco)
    assert erro.value.saida == 2


# --- dispositivo ---------------------------------------------------------------------------------------------------


def test_dispositivo_um_trecho_por_dispositivo_com_texto():
    corpus = corpus_pequeno()
    trechos = ler_divisao("dispositivo").dividir(corpus)
    assert [t.id for t in trechos] == list(corpus.trechos)
    assert [t.texto for t in trechos] == [d.texto for d in corpus.trechos.values()]
    assert [t.ordem for t in trechos] == [d.ordem for d in corpus.trechos.values()]
    assert all(t.cobre == (Cobertura(t.id, True),) for t in trechos)


# --- artigo --------------------------------------------------------------------------------------------------------


def test_artigo_junta_os_dispositivos_na_ordem_comecando_pelo_caput():
    trechos = ler_divisao({"divisao": "artigo"}).dividir(corpus_pequeno())
    assert [t.id for t in trechos] == ["art10", "art10-1", "art11"]
    art10 = trechos[0]
    assert art10.texto == "Art. 10. O Conselho tem a seguinte composição:\nI - um presidente;"
    assert art10.cobre == (Cobertura("art10_cpt", True), Cobertura("art10_cpt_inc1", True))


def test_artigo_com_letra_fica_separado_e_o_revogado_nao_entra():
    trechos = {t.id: t for t in ler_divisao({"divisao": "artigo"}).dividir(corpus_pequeno())}
    assert trechos["art10-1"].texto.startswith("Art. 10-A.")
    assert [c.id for c in trechos["art11"].cobre] == ["art11_cpt", "art11_dpg1", "art11_dpg2", "art11_par2"]
    assert all(c.inteiro for c in trechos["art11"].cobre)


def test_artigo_a_sancao_fica_junto_do_caput():
    art11 = {t.id: t for t in ler_divisao({"divisao": "artigo"}).dividir(corpus_pequeno())}["art11"]
    assert "Dirigir sem possuir habilitação" in art11.texto and "Penalidade - multa." in art11.texto


def test_artigo_ordem_crescente_para_o_desempate():
    trechos = ler_divisao({"divisao": "artigo"}).dividir(corpus_pequeno())
    assert [t.ordem for t in trechos] == sorted(t.ordem for t in trechos)


# --- tamanho fixo --------------------------------------------------------------------------------------------------


def _palavras(corpus: Corpus) -> list[str]:
    return [p for d in corpus.trechos.values() for p in d.texto.split()]


def test_tamanho_fixo_janelas_com_passo_e_sobreposicao():
    corpus = corpus_pequeno()
    todas = _palavras(corpus)
    trechos = ler_divisao({"divisao": "tamanho_fixo", "palavras": 10, "sobreposicao": 3}).dividir(corpus)
    assert [t.id for t in trechos] == [f"fixo-{i:04d}" for i in range(len(trechos))]
    for i, trecho in enumerate(trechos):
        assert trecho.texto.split() == todas[i * 7 : i * 7 + 10]
        assert trecho.ordem == i


def test_tamanho_fixo_a_ultima_janela_pega_o_fim_do_corpus():
    corpus = corpus_pequeno()
    todas = _palavras(corpus)
    trechos = ler_divisao({"divisao": "tamanho_fixo", "palavras": 10, "sobreposicao": 3}).dividir(corpus)
    assert trechos[-1].texto.split()[-1] == todas[-1]
    assert len(trechos[-2].texto.split()) == 10  # só a última pode ser menor
    assert (len(trechos) - 1) * 7 < len(todas) <= (len(trechos) - 1) * 7 + 10


def test_tamanho_fixo_quebra_de_linha_entre_dispositivos():
    trechos = ler_divisao({"divisao": "tamanho_fixo", "palavras": 12, "sobreposicao": 0}).dividir(corpus_pequeno())
    # "Art. 10. O Conselho tem a seguinte composição:" (8 palavras) e "I - um presidente;" (4)
    assert trechos[0].texto == "Art. 10. O Conselho tem a seguinte composição:\nI - um presidente;"


def test_tamanho_fixo_inteiro_so_com_todas_as_palavras_do_dispositivo():
    trechos = ler_divisao({"divisao": "tamanho_fixo", "palavras": 10, "sobreposicao": 3}).dividir(corpus_pequeno())
    primeiro = trechos[0]
    # 10 palavras: as 8 do caput do art. 10 e 2 das 4 do inciso
    assert primeiro.cobre == (Cobertura("art10_cpt", True), Cobertura("art10_cpt_inc1", False))


def test_tamanho_fixo_dispositivo_maior_que_a_janela_aparece_em_partes():
    corpus = corpus_pequeno()
    trechos = ler_divisao({"divisao": "tamanho_fixo", "palavras": 5, "sobreposicao": 1}).dividir(corpus)
    com_par2 = [t for t in trechos if any(c.id == "art11_par2" for c in t.cobre)]
    assert len(com_par2) > 1
    assert all(not c.inteiro for t in com_par2 for c in t.cobre if c.id == "art11_par2")


def test_tamanho_fixo_janela_maior_que_o_corpus_da_um_trecho_so():
    corpus = corpus_pequeno()
    trechos = ler_divisao({"divisao": "tamanho_fixo", "palavras": 1000, "sobreposicao": 100}).dividir(corpus)
    assert len(trechos) == 1
    assert [c.id for c in trechos[0].cobre] == list(corpus.trechos)
    assert all(c.inteiro for c in trechos[0].cobre)


# --- determinismo --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bloco", ["dispositivo", {"divisao": "artigo"}, {"divisao": "tamanho_fixo", "palavras": 6, "sobreposicao": 2}]
)
def test_a_divisao_e_deterministica(bloco):
    divisao = ler_divisao(bloco)
    assert divisao.dividir(corpus_pequeno()) == divisao.dividir(corpus_pequeno())


# --- opcionais: semântica e entrega por artigo (T014 do R2) -------------------------------------------------------

# 7 dispositivos no corpus pequeno, 6 fronteiras; a semelhança vizinha de cada fronteira é escolhida à mão
IDS = ["art10_cpt", "art10_cpt_inc1", "art10-1_cpt", "art11_cpt", "art11_dpg1", "art11_dpg2", "art11_par2"]


def _vetores(semelhancas: list[float]) -> dict[str, np.ndarray]:
    """Vetores unitários no plano em que o cosseno entre vizinhos é o dado (ângulos somados)."""
    angulos = np.concatenate([[0.0], np.cumsum(np.arccos(np.clip(semelhancas, -1, 1)))])
    return {id_: np.array([np.cos(a), np.sin(a)], dtype=np.float32) for id_, a in zip(IDS, angulos, strict=True)}


def test_semantica_corta_nas_menores_semelhancas_vizinhas():
    # fronteiras: 0-1 0,9 | 1-2 0,2 | 2-3 0,95 | 3-4 0,1 | 4-5 0,99 | 5-6 0,8
    vetores = _vetores([0.9, 0.2, 0.95, 0.1, 0.99, 0.8])
    trechos = ler_divisao({"divisao": "semantica", "trechos": 3}).dividir(corpus_pequeno(), vetores=vetores)
    assert [t.id for t in trechos] == ["sem-0000", "sem-0001", "sem-0002"]
    assert [t.dispositivos for t in trechos] == [IDS[:2], IDS[2:4], IDS[4:]]
    assert all(c.inteiro for t in trechos for c in t.cobre)
    assert trechos[1].texto == "Art. 10-A. Poderão ser convidados a participar.\nArt. 11. Dirigir sem possuir habilitação:"


def test_semantica_os_cortes_podem_cruzar_artigos():
    # art10-1_cpt e art11_cpt são de artigos diferentes, mas parecidos: ficam juntos (como no teste acima)
    vetores = _vetores([0.9, 0.2, 0.95, 0.1, 0.99, 0.8])
    trechos = ler_divisao({"divisao": "semantica", "trechos": 3}).dividir(corpus_pequeno(), vetores=vetores)
    assert {artigo_de(d) for d in trechos[1].dispositivos} == {"art10-1", "art11"}


def test_semantica_empate_corta_primeiro_a_fronteira_mais_cedo():
    vetores = _vetores([0.5] * 6)
    trechos = ler_divisao({"divisao": "semantica", "trechos": 3}).dividir(corpus_pequeno(), vetores=vetores)
    assert [t.dispositivos for t in trechos] == [IDS[:1], IDS[1:2], IDS[2:]]


@pytest.mark.parametrize(("n", "tamanhos"), [(1, [7]), (7, [1] * 7)])
def test_semantica_nos_extremos(n, tamanhos):
    vetores = _vetores([0.9, 0.2, 0.95, 0.1, 0.99, 0.8])
    trechos = ler_divisao({"divisao": "semantica", "trechos": n}).dividir(corpus_pequeno(), vetores=vetores)
    assert [len(t.cobre) for t in trechos] == tamanhos


def test_semantica_com_mais_trechos_que_dispositivos_e_recusada():
    vetores = _vetores([0.5] * 6)
    with pytest.raises(ErroDivisao, match="a divisão semantica precisa de trechos entre 1 e 7"):
        ler_divisao({"divisao": "semantica", "trechos": 8}).dividir(corpus_pequeno(), vetores=vetores)


def test_semantica_sem_os_vetores_e_recusada():
    with pytest.raises(ErroDivisao, match="vetores do índice por dispositivo") as erro:
        ler_divisao({"divisao": "semantica", "trechos": 3}).dividir(corpus_pequeno())
    assert erro.value.saida == 2


def test_semantica_e_deterministica():
    vetores = _vetores([0.9, 0.2, 0.95, 0.1, 0.99, 0.8])
    divisao = ler_divisao({"divisao": "semantica", "trechos": 4})
    assert divisao.dividir(corpus_pequeno(), vetores=vetores) == divisao.dividir(corpus_pequeno(), vetores=vetores)


def test_entrega_por_artigo_busca_por_dispositivo():
    divisao = ler_divisao({"divisao": "dispositivo", "entrega": "artigo"})
    assert divisao.regra == "dispositivo" and divisao.entrega == "artigo"
    assert divisao.nome == "dispositivo"  # o índice é o por dispositivo
    assert divisao.rotulo == "dispositivo, entrega artigo"
    assert ler_divisao("dispositivo").entrega is None


@pytest.mark.parametrize(
    ("bloco", "mensagem"),
    [
        ({"divisao": "artigo", "entrega": "artigo"}, "a entrega por artigo só vale com a busca por dispositivo"),
        ({"divisao": "dispositivo", "entrega": "paragrafo"}, "entrega desconhecida: paragrafo"),
    ],
)
def test_entrega_invalida_e_recusada(bloco, mensagem):
    with pytest.raises(ErroDivisao, match=mensagem):
        ler_divisao(bloco)
