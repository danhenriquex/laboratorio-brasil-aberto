"""O *late interaction* do R4 (T015, FR-006): o ColBERT do BGE-M3, na máquina.

O BGE-M3 (MIT, multilíngue, sem base Qwen) traz, além do vetor único usado no R1, uma camada `colbert_linear` que
dá um vetor por token. A nota de um par é a média, sobre os tokens da pergunta, do maior produto escalar com algum
token do texto (MaxSim). Diferente do cross-encoder, pergunta e texto são codificados separados: cada texto é
codificado uma vez só e guardado, e uma pergunta nova só codifica a si mesma e os textos que ainda não viu.

- **Codificação** como no `BGEM3FlagModel` do FlagEmbedding: o último estado oculto sem o primeiro token, pela
  `colbert_linear`, mascarado e normalizado.
- **Limite:** 8.192 tokens, o do cartão do modelo; o texto que passar é cortado, e o corte é contado.
- **Calor:** 4 threads e lotes de 8, como o cross-encoder; `torch` e `transformers` só entram ao carregar.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

import numpy as np

from rag_trilha.orcamento import NENHUM
from rag_trilha.reranker import Avaliacao
from rag_trilha.reranker.cross_encoder import LOTE, THREADS, revisao_no_cache


def nota_colbert(pergunta: np.ndarray, texto: np.ndarray) -> float:
    """MaxSim: para cada token da pergunta, o melhor casamento no texto; a nota é a média deles."""
    if len(pergunta) == 0 or len(texto) == 0:
        return 0.0
    return float((pergunta @ texto.T).max(axis=1).mean())


def _carregar_bge_m3(modelo: str, dir_modelos: Path, threads: int):
    import torch  # importado só quando usado
    from huggingface_hub import hf_hub_download
    from transformers import AutoModel, AutoTokenizer

    torch.set_num_threads(threads)
    dir_modelos.mkdir(parents=True, exist_ok=True)
    tokenizador = AutoTokenizer.from_pretrained(modelo, cache_dir=dir_modelos)
    codificador = AutoModel.from_pretrained(modelo, cache_dir=dir_modelos).eval()
    pesos = torch.load(hf_hub_download(modelo, "colbert_linear.pt", cache_dir=dir_modelos), map_location="cpu")
    linear = torch.nn.Linear(codificador.config.hidden_size, pesos["weight"].shape[0])
    linear.load_state_dict(pesos)
    linear.eval()

    def codificar(textos: list[str], limite: int) -> tuple[list[np.ndarray], list[bool]]:
        cortados = [len(ids) > limite for ids in tokenizador(textos, truncation=False)["input_ids"]]
        vetores: list[np.ndarray] = []
        with torch.inference_mode():
            for inicio in range(0, len(textos), LOTE):
                lote = tokenizador(textos[inicio : inicio + LOTE], padding=True, truncation=True, max_length=limite, return_tensors="pt")
                oculto = codificador(**lote).last_hidden_state
                mascara = lote["attention_mask"][:, 1:]
                por_token = linear(oculto[:, 1:]) * mascara[:, :, None].float()
                por_token = torch.nn.functional.normalize(por_token, dim=-1)
                for i in range(len(por_token)):
                    vetores.append(por_token[i][mascara[i].bool()].numpy().astype(np.float32))
        return vetores, cortados

    return codificar


class RerankerColbert:
    def __init__(
        self,
        modelo: str,
        dir_modelos: Path | None,
        *,
        limite_tokens: int,
        threads: int = THREADS,
        carregador: Callable | None = None,
        cronometro: Callable[[], float] = time.perf_counter,
    ) -> None:
        self.nome = modelo
        self.dir_modelos = dir_modelos
        self.limite_tokens = limite_tokens
        self.threads = threads
        self._carregador = carregador or _carregar_bge_m3
        self._cronometro = cronometro
        self._codificar = None
        self._carga_s: float | None = None
        self._guardados: dict[str, tuple[np.ndarray, bool]] = {}

    @property
    def versao(self) -> str | None:
        return None if self.dir_modelos is None else revisao_no_cache(self.dir_modelos, self.nome)

    def _carregar(self):
        if self._codificar is None:
            inicio = self._cronometro()
            self._codificar = self._carregador(self.nome, self.dir_modelos, self.threads)
            self._carga_s = round(self._cronometro() - inicio, 3)
        return self._codificar

    def avaliar(self, pergunta: str, textos: list[str]) -> Avaliacao:
        codificar = self._carregar()
        novos = list(dict.fromkeys(t for t in textos if t not in self._guardados))
        (vetor_pergunta,), _ = codificar([pergunta], self.limite_tokens)
        if novos:
            vetores, cortados = codificar(novos, self.limite_tokens)
            self._guardados.update(zip(novos, zip(vetores, cortados, strict=True), strict=True))
        notas = [nota_colbert(vetor_pergunta, self._guardados[t][0]) for t in textos]
        return Avaliacao(notas=notas, cortados=[self._guardados[t][1] for t in textos], custo=NENHUM)

    def extras(self) -> dict:
        """O que vai para o bloco `reranker` das notas, além da configuração."""
        return {
            "arquitetura": "colbert",
            "threads": self.threads,
            "carga_do_modelo_s": self._carga_s,
            "textos_codificados": len(self._guardados),
        }


__all__ = ["RerankerColbert", "nota_colbert"]
