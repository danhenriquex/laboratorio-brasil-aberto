"""O adaptador do `CrossEncoder` (research R3 e R6 do R4), sem carregar o modelo real."""

from __future__ import annotations

import sys
from pathlib import Path

from rag_trilha.config import Configuracao
from rag_trilha.reranker import ConfigReranker
from rag_trilha.reranker.cross_encoder import (
    RerankerCrossEncoder,
    contar_cortes,
    revisao_no_cache,
)
from rag_trilha.reranker.fabrica import criar_reranker


class TokenizadorFalso:
    """Um token por palavra, mais 2 de marcação, como um par (pergunta, texto)."""

    def __call__(self, pergunta: str, texto: str) -> dict:
        return {"input_ids": list(range(len(pergunta.split()) + len(texto.split()) + 2))}


class ModeloFalso:
    def __init__(self) -> None:
        self.tokenizer = TokenizadorFalso()
        self.chamadas: list[tuple[list, int]] = []

    def predict(self, pares, batch_size, show_progress_bar=False):
        self.chamadas.append((pares, batch_size))
        return [float(len(t)) for _q, t in pares]


def _reranker(carregados: list, relogio=None):
    modelo = ModeloFalso()

    def carregador(nome, dir_modelos, limite, threads):
        carregados.append((nome, dir_modelos, limite, threads))
        return modelo

    tempos = iter(relogio or [0.0, 2.5])
    reranker = RerankerCrossEncoder(
        "BAAI/bge-reranker-v2-m3", Path("/tmp/modelos"), limite_tokens=5, carregador=carregador, cronometro=lambda: next(tempos)
    )
    return reranker, modelo


def test_contar_cortes():
    assert contar_cortes(TokenizadorFalso(), "duas palavras", ["a", "um dois três quatro"], limite=5) == [False, True]


def test_avaliar_envia_os_pares_em_lotes_de_8_e_conta_os_cortes():
    carregados: list = []
    reranker, modelo = _reranker(carregados)
    avaliacao = reranker.avaliar("multa grave", ["curto", "um texto bem mais longo que o limite"])
    assert modelo.chamadas == [([["multa grave", "curto"], ["multa grave", "um texto bem mais longo que o limite"]], 8)]
    assert avaliacao.notas == [5.0, 36.0]
    assert avaliacao.cortados == [False, True]
    assert avaliacao.custo.usd == 0 and avaliacao.custo.fonte == "nenhum"


def test_carrega_uma_vez_com_4_threads_e_mede_a_carga():
    carregados: list = []
    reranker, _ = _reranker(carregados)
    reranker.avaliar("a", ["b"])
    reranker.avaliar("c", ["d"])
    assert carregados == [("BAAI/bge-reranker-v2-m3", Path("/tmp/modelos"), 5, 4)]
    assert reranker.extras() == {"threads": 4, "carga_do_modelo_s": 2.5}


def test_nao_importa_o_sentence_transformers_sem_carregar():
    carregados: list = []
    reranker, _ = _reranker(carregados)
    reranker.avaliar("a", ["b"])
    assert "sentence_transformers" not in sys.modules
    assert "torch" not in sys.modules


def test_revisao_no_cache(tmp_path):
    assert revisao_no_cache(tmp_path, "BAAI/bge-reranker-v2-m3") is None
    (tmp_path / "models--BAAI--bge-reranker-v2-m3" / "snapshots" / "953dc6f").mkdir(parents=True)
    assert revisao_no_cache(tmp_path, "BAAI/bge-reranker-v2-m3") == "953dc6f"


def test_revisao_no_cache_com_duas_revisoes_usa_a_main(tmp_path):
    pasta = tmp_path / "models--BAAI--bge-m3"
    for revisao in ("5617a9f", "9a0624b"):
        (pasta / "snapshots" / revisao).mkdir(parents=True)
    assert revisao_no_cache(tmp_path, "BAAI/bge-m3") is None
    (pasta / "refs").mkdir()
    (pasta / "refs" / "main").write_text("5617a9f", encoding="utf-8")
    assert revisao_no_cache(tmp_path, "BAAI/bge-m3") == "5617a9f"


def test_fabrica_local_nao_carrega(tmp_path):
    config = Configuracao.do_ambiente({"RAG_TRILHA_DIR_DADOS": str(tmp_path)})
    config_reranker = ConfigReranker.da_configuracao(
        {"modelo": "BAAI/bge-reranker-v2-m3", "fornecedor": "local", "leitura": "artigo", "candidatos": 30, "limite_tokens": 1024}
    )
    reranker = criar_reranker(config_reranker, config)
    assert isinstance(reranker, RerankerCrossEncoder)
    assert reranker.limite_tokens == 1024
    assert "sentence_transformers" not in sys.modules
