"""`indexar` e `rodar` com o índice guardado, pela linha de comando (T002; contracts/cli.md do R1)."""

from __future__ import annotations

import json

import yaml

from rag_trilha.__main__ import main
from rag_trilha.embeddings import EmbeddingFalso
from tests.integration.test_rodada_busca import _unica_rodada, projeto  # noqa: F401 (fixture)


class Fabrica:
    """Guarda cada falso que cria, para contar o que os comandos vetorizaram (rodar e "já indexado" nem criam)."""

    def __init__(self):
        self.criados: list[EmbeddingFalso] = []

    def __call__(self, modelo, _dir_dados=None):
        self.criados.append(EmbeddingFalso(nome=modelo))
        return self.criados[-1]

    @property
    def vetorizados(self) -> int:
        return sum(e.textos_vetorizados for e in self.criados)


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

    antes = fabrica.vetorizados
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=fabrica) == 0
    assert fabrica.vetorizados == antes  # a pergunta vem do índice
    rodada = json.loads((_unica_rodada(projeto) / "rodada.json").read_text(encoding="utf-8"))
    indice = json.loads((projeto / "indices" / "falso.json").read_text(encoding="utf-8"))
    assert rodada["indice"] == {
        "modelo": "falso",
        "data": indice["data"],
        "dimensao": 256,
        "latencia_pergunta_ms": indice["latencia_pergunta_ms"],  # FR-007: a vetorização da pergunta, medida no índice
        "custo_mil_perguntas_usd": None,  # modelo local
        "divisao": "dispositivo",  # R2: a divisão do índice usado
        "busca": "densa",  # R3: a busca da rodada
    }


def test_indexar_de_novo_nao_refaz_e_refazer_forca(projeto, capsys):  # noqa: F811
    fabrica = Fabrica()
    main(["indexar", "teste"], fabrica_embedding=fabrica)
    antes = fabrica.vetorizados
    main(["indexar", "teste"], fabrica_embedding=fabrica)
    assert fabrica.vetorizados == antes
    assert "já indexado" in capsys.readouterr().out
    main(["indexar", "teste", "--refazer"], fabrica_embedding=fabrica)
    assert fabrica.vetorizados - antes > 146


def test_rodar_com_outro_formato_e_recusado(projeto, capsys):  # noqa: F811
    main(["indexar", "teste"], fabrica_embedding=Fabrica())
    _formato(projeto, {"pergunta": "query: {texto}", "trecho": "passage: {texto}"})
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=Fabrica()) == 2
    assert "foi feito com outro formato; rode indexar --refazer" in capsys.readouterr().err


def test_falha_no_meio_sai_com_3_e_rodar_recusa(projeto, capsys):  # noqa: F811
    class Caiu(EmbeddingFalso):
        def vetorizar(self, textos):
            raise RuntimeError("o modelo caiu")

    assert main(["indexar", "teste"], fabrica_embedding=lambda modelo, _d=None: Caiu(nome=modelo)) == 3
    assert "índice de falso incompleto: RuntimeError: o modelo caiu" in capsys.readouterr().err
    assert main(["rodar", "teste", "--so-busca"], fabrica_embedding=Fabrica()) == 2


def test_formato_sem_texto_e_recusado(projeto, capsys):  # noqa: F811
    _formato(projeto, {"pergunta": "query: "})
    assert main(["indexar", "teste"], fabrica_embedding=Fabrica()) == 2
    assert "o formato de pergunta precisa ter {texto}" in capsys.readouterr().err
