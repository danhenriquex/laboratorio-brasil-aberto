"""`indexar` e `rodar` com o índice guardado, pela linha de comando (T002; contracts/cli.md do R1)."""

from __future__ import annotations

import json

import yaml

from rag_trilha.__main__ import main
from rag_trilha.embeddings import EmbeddingFalso
from tests.integration.test_rodada_busca import _unica_rodada, projeto  # noqa: F401 (fixture)


class Fabrica:
    """Devolve sempre o mesmo falso, para contar o que cada comando vetorizou."""

    def __init__(self):
        self.embedding = None

    def __call__(self, modelo, _dir_dados=None):
        self.embedding = EmbeddingFalso(nome=modelo)
        return self.embedding


def _formato(projeto, formato):
    caminho = projeto / "configuracoes" / "teste.yaml"
    configuracao = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    configuracao["embedding"]["formato"] = formato
    caminho.write_text(yaml.safe_dump(configuracao), encoding="utf-8")


def test_rodar_sem_indice_e_recusado(projeto, capsys):  # noqa: F811
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=Fabrica()) == 2
    assert "índice de falso incompleto ou ausente; rode indexar teste" in capsys.readouterr().err


def test_indexar_mostra_as_medidas_e_rodar_nao_vetoriza(projeto, capsys):  # noqa: F811
    fabrica = Fabrica()
    assert main(["indexar", "teste"], fabrica_embedding=fabrica) == 0
    saida = capsys.readouterr().out
    assert "146 trechos" in saida and "dimensão 256" in saida and "latência da pergunta" in saida
    assert (projeto / "indices" / "falso.json").is_file()

    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=fabrica) == 0
    assert fabrica.embedding.textos_vetorizados == 0  # a pergunta vem do índice
    rodada = json.loads((_unica_rodada(projeto) / "rodada.json").read_text(encoding="utf-8"))
    indice = json.loads((projeto / "indices" / "falso.json").read_text(encoding="utf-8"))
    assert rodada["indice"] == {"modelo": "falso", "data": indice["data"], "dimensao": 256}


def test_indexar_de_novo_nao_refaz_e_refazer_forca(projeto, capsys):  # noqa: F811
    fabrica = Fabrica()
    main(["indexar", "teste"], fabrica_embedding=fabrica)
    main(["indexar", "teste"], fabrica_embedding=fabrica)
    assert fabrica.embedding.textos_vetorizados == 0
    assert "já indexado" in capsys.readouterr().out
    main(["indexar", "teste", "--refazer"], fabrica_embedding=fabrica)
    assert fabrica.embedding.textos_vetorizados > 146


def test_rodar_com_outro_formato_e_recusado(projeto, capsys):  # noqa: F811
    main(["indexar", "teste"], fabrica_embedding=Fabrica())
    _formato(projeto, {"pergunta": "query: {texto}", "trecho": "passage: {texto}"})
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=Fabrica()) == 2
    assert "foi feito com outro formato; rode indexar --refazer" in capsys.readouterr().err


def test_formato_sem_texto_e_recusado(projeto, capsys):  # noqa: F811
    _formato(projeto, {"pergunta": "query: "})
    assert main(["indexar", "teste"], fabrica_embedding=Fabrica()) == 2
    assert "o formato de pergunta precisa ter {texto}" in capsys.readouterr().err
