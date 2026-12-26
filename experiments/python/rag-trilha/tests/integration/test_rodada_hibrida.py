"""A esparsa e a híbrida de ponta a ponta pela linha de comando (T007 e T010 do R3; research R5 e R6)."""

from __future__ import annotations

import json

import yaml
from jsonschema import Draft202012Validator

from rag_trilha.__main__ import main
from rag_trilha.busca_config import ler_busca
from rag_trilha.corpus import VERSAO, ler_corpus
from rag_trilha.divisao import artigo_de, ler_divisao
from rag_trilha.esparsa import buscar_esparsa, montar_indice, tem_termo
from tests.conftest import PROJETO
from tests.integration.test_rodada_busca import (  # noqa: F401 (fixtures do pytest)
    ESQUEMA_RODADA,
    EXTRATO,
    PERGUNTAS,
    _Contadora,
    _rodada,
    indexado,
    projeto,
)

ESPARSA = ler_busca({"tipo": "esparsa"})
NOME_ARTIGO = "artigo--portugues-k1-1.2-b-0.75"


def _configuracao(pasta, nome, trecho, busca):
    dados = {"nome": nome, "trecho": trecho, "busca": busca, "k_contexto": 10}
    (pasta / "configuracoes" / f"{nome}.yaml").write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")


def _validar(rodada):
    Draft202012Validator(ESQUEMA_RODADA, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(rodada)


def _esperado(divisao_bloco, texto):
    """A ordem da esparsa feita direto pelo módulo, sobre o mesmo corpus."""
    corpus = ler_corpus(EXTRATO, versao=VERSAO)
    divisao = ler_divisao(divisao_bloco)
    indice = montar_indice(divisao.dividir(corpus), divisao=divisao, busca=ESPARSA)
    return indice, [a.id for a in buscar_esparsa(indice, texto)]


# --- a esparsa (T007) ---------------------------------------------------------------------------------------------


def test_indexar_a_esparsa_e_local_e_nao_toca_o_orcamento(projeto, capsys):  # noqa: F811
    _configuracao(projeto, "esparsa-artigo", {"divisao": "artigo"}, {"tipo": "esparsa"})
    fabrica = _Contadora()
    assert main(["indexar", "esparsa-artigo"], fabrica_embedding=fabrica) == 0
    assert fabrica.criados == 0  # nenhum embedding
    saida = capsys.readouterr().out
    assert f"índice esparso {NOME_ARTIGO}" in saida and "palavras distintas" in saida
    dados = json.loads((projeto / "indices" / f"esparso--{NOME_ARTIGO}.json").read_text(encoding="utf-8"))
    assert dados["estado"] == "completo" and dados["divisao"] == "artigo"
    assert not (projeto / "orcamento.json").exists()  # nada lançado


def test_esparsa_sobre_o_artigo_entrega_os_artigos_na_ordem_da_esparsa(projeto, capsys):  # noqa: F811
    _configuracao(projeto, "esparsa-artigo", {"divisao": "artigo"}, {"tipo": "esparsa"})
    assert main(["indexar", "esparsa-artigo"]) == 0
    assert main(["rodar", "esparsa-artigo", "--so-busca"]) == 0
    assert "contexto igualado: recall com 2.000 caracteres" in capsys.readouterr().out  # a medida principal do R3 (T020)
    rodada, linhas = _rodada(projeto, "-esparsa-artigo")
    _validar(rodada)
    assert rodada["indice"]["busca"] == "esparsa" and rodada["indice"]["divisao"] == "artigo"
    assert rodada["indice"]["esparsa"] == {"nome": NOME_ARTIGO, "divisao": "artigo", "preparo": "portugues"}
    assert "modelo" not in rodada["indice"]
    assert set(rodada["latencia_busca_ms"]) == {"p50", "p95"}
    lit = linhas["lit-01"]
    _, esperado = _esperado({"divisao": "artigo"}, lit["texto"])
    assert [d["id"] for d in lit["devolvidos"]] == esperado[:30]
    assert all(d["cobre"] for d in lit["devolvidos"])
    assert lit["metricas"]["recall_30"] is not None and "orcamento" in lit


def test_esparsa_sobre_o_dispositivo_entrega_o_artigo_do_primeiro_achado(projeto):  # noqa: F811
    trecho = {"divisao": "dispositivo", "entrega": "artigo"}
    _configuracao(projeto, "esparsa-dispositivo", trecho, {"tipo": "esparsa"})
    assert main(["indexar", "esparsa-dispositivo"]) == 0
    assert (projeto / "indices" / "esparso--dispositivo--portugues-k1-1.2-b-0.75.json").is_file()
    assert main(["rodar", "esparsa-dispositivo", "--so-busca"]) == 0
    rodada, linhas = _rodada(projeto, "-esparsa-dispositivo")
    _validar(rodada)
    assert rodada["indice"]["divisao"] == "dispositivo" and rodada["indice"]["entrega"] == "artigo"
    lit = linhas["lit-01"]
    _, dispositivos = _esperado("dispositivo", lit["texto"])
    artigos = list(dict.fromkeys(artigo_de(d) for d in dispositivos))
    assert [d["id"] for d in lit["devolvidos"]] == artigos[:30]


def test_a_rodada_conta_as_perguntas_sem_palavra_do_corpus(projeto):  # noqa: F811
    _configuracao(projeto, "esparsa-artigo", {"divisao": "artigo"}, {"tipo": "esparsa"})
    assert main(["indexar", "esparsa-artigo"]) == 0
    assert main(["rodar", "esparsa-artigo", "--so-busca"]) == 0
    rodada, _ = _rodada(projeto, "-esparsa-artigo")
    indice, _ = _esperado({"divisao": "artigo"}, "")
    esperado = sum(not tem_termo(indice, p["texto"]) for p in PERGUNTAS)
    assert rodada["perguntas_sem_termo"] == esperado


def test_a_esparsa_so_roda_com_so_busca(projeto, capsys):  # noqa: F811
    _configuracao(projeto, "esparsa-artigo", {"divisao": "artigo"}, {"tipo": "esparsa"})
    assert main(["indexar", "esparsa-artigo"]) == 0
    assert main(["rodar", "esparsa-artigo"]) == 2
    assert "a busca esparsa só roda com --so-busca até o redator usar o R3" in capsys.readouterr().err


def test_sem_o_indice_esparso_a_rodada_e_recusada(projeto, capsys):  # noqa: F811
    _configuracao(projeto, "esparsa-artigo", {"divisao": "artigo"}, {"tipo": "esparsa"})
    assert main(["rodar", "esparsa-artigo", "--so-busca"]) == 2
    assert f"índice esparso {NOME_ARTIGO} incompleto ou ausente; rode indexar esparsa-artigo" in capsys.readouterr().err
    assert not (projeto / "rodadas").exists() or not any((projeto / "rodadas").iterdir())


def test_as_rodadas_versionadas_seguem_validas_no_schema():
    for caminho in sorted((PROJETO / "rodadas").glob("*/rodada.json")):
        _validar(json.loads(caminho.read_text(encoding="utf-8")))


# --- a híbrida (T010) ---------------------------------------------------------------------------------------------

HIBRIDA = {"tipo": "hibrida", "k_rrf": 60, "esparsa": {"divisao": "artigo"}}
PEQUENO_GRANDE = {"divisao": "dispositivo", "entrega": "artigo"}


def _hibrida(pasta, nome="hibrida", trecho=None, busca=None):
    dados = {"nome": nome, "embedding": {"modelo": "falso"}, "trecho": trecho or PEQUENO_GRANDE, "busca": busca or HIBRIDA,
             "k_contexto": 10}
    (pasta / "configuracoes" / f"{nome}.yaml").write_text(yaml.safe_dump(dados, allow_unicode=True), encoding="utf-8")


def _fundida_esperada(pasta, texto, id_pergunta):
    """A RRF feita direto pelos módulos: a densa pelo índice do falso, a esparsa no artigo, k = 60."""
    from rag_trilha.busca import buscar
    from rag_trilha.conjunto import ler_conjunto
    from rag_trilha.embeddings import Formato
    from rag_trilha.fusao import artigos_na_ordem, rrf
    from rag_trilha.indice import carregar_indice

    corpus = ler_corpus(EXTRATO, versao=VERSAO)
    perguntas = ler_conjunto(pasta / "conjunto" / "perguntas.yaml").aprovadas()
    guardado = carregar_indice(corpus=corpus, perguntas=perguntas, modelo="falso", formato=Formato.da_configuracao(None),
                               dir_dados=pasta / "dados", nome_configuracao="teste")
    pergunta = next(p for p in perguntas if p.id == id_pergunta)
    densa = artigos_na_ordem(buscar(guardado.indice, guardado.vetor_da_pergunta(pergunta), k=len(guardado.indice.ids)))
    artigos = ler_divisao("artigo").dividir(corpus)
    esparsa = buscar_esparsa(montar_indice(artigos, divisao=ler_divisao("artigo"), busca=ESPARSA), texto)
    return [a.id for a in rrf(densa, esparsa, k=60, ordem={t.id: t.ordem for t in artigos})]


def test_hibrida_funde_a_densa_e_a_esparsa_e_entrega_os_artigos(indexado, capsys):  # noqa: F811
    _hibrida(indexado)
    fabrica = _Contadora()
    assert main(["indexar", "hibrida"], fabrica_embedding=fabrica) == 0
    assert fabrica.criados == 0  # a híbrida só monta o índice esparso; o denso já existe
    assert f"índice esparso {NOME_ARTIGO}" in capsys.readouterr().out
    assert main(["rodar", "hibrida", "--so-busca"], fabrica_embedding=fabrica) == 0
    assert fabrica.criados == 0
    rodada, linhas = _rodada(indexado, "-hibrida")
    _validar(rodada)
    indice = rodada["indice"]
    assert indice["busca"] == "hibrida" and indice["k_rrf"] == 60 and indice["modelo"] == "falso"
    assert indice["divisao"] == "dispositivo" and indice["entrega"] == "artigo"
    assert indice["esparsa"] == {"nome": NOME_ARTIGO, "divisao": "artigo", "preparo": "portugues"}
    assert isinstance(rodada["perguntas_sem_termo"], int)
    lit = linhas["lit-01"]
    assert [d["id"] for d in lit["devolvidos"]] == _fundida_esperada(indexado, lit["texto"], "lit-01")[:30]


def test_hibrida_recusa_a_densa_sem_entrega_por_artigo(indexado, capsys):  # noqa: F811
    _hibrida(indexado, trecho="dispositivo")
    assert main(["indexar", "hibrida"]) == 0
    assert main(["rodar", "hibrida", "--so-busca"]) == 2
    assert "a híbrida funde artigos: a densa precisa de entrega: artigo" in capsys.readouterr().err


def test_hibrida_sem_o_indice_denso_e_recusada(projeto, capsys):  # noqa: F811
    _hibrida(projeto)
    assert main(["indexar", "hibrida"]) == 2
    assert "a híbrida usa o índice denso de falso por dispositivo; indexe-o antes" in capsys.readouterr().err
    assert main(["rodar", "hibrida", "--so-busca"]) == 2
    assert "incompleto ou ausente" in capsys.readouterr().err


def test_hibrida_so_roda_com_so_busca(indexado, capsys):  # noqa: F811
    _hibrida(indexado)
    assert main(["rodar", "hibrida"]) == 2
    assert "a busca hibrida só roda com --so-busca até o redator usar o R3" in capsys.readouterr().err
