"""O reranker aberto na máquina: o `bge-reranker-v2-m3` pelo `CrossEncoder` do `sentence-transformers` (research R3).

- **Limite:** `max_length` 1.024, o recomendado no cartão do modelo; o `CrossEncoder` corta o par no limite, e o
  adaptador conta os pares cortados pelo tokenizador do próprio modelo.
- **Calor (research R6):** 4 threads e lotes de 8 pares; o modelo carrega uma vez, e a carga é medida à parte.
- **Sem import no topo:** `torch` e `sentence_transformers` só entram ao carregar, para os testes e o resto do
  projeto não dependerem deles.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from rag_trilha.orcamento import NENHUM
from rag_trilha.reranker import Avaliacao

THREADS = 4
LOTE = 8


def contar_cortes(tokenizador, pergunta: str, textos: list[str], limite: int) -> list[bool]:
    """Quais pares (pergunta, texto) passam do limite de tokens do modelo, com as marcações do par."""
    return [len(tokenizador(pergunta, texto)["input_ids"]) > limite for texto in textos]


def revisao_no_cache(dir_modelos: Path, modelo: str) -> str | None:
    """A revisão do modelo no cache do Hugging Face: a de `refs/main`, que é a que o carregamento usa, ou, sem ela,
    o nome da pasta em `snapshots/` quando há uma só."""
    pasta = dir_modelos / ("models--" + modelo.replace("/", "--"))
    main = pasta / "refs" / "main"
    if main.is_file() and (pasta / "snapshots" / main.read_text(encoding="utf-8").strip()).is_dir():
        return main.read_text(encoding="utf-8").strip()
    snapshots = pasta / "snapshots"
    if not snapshots.is_dir():
        return None
    revisoes = sorted(p.name for p in snapshots.iterdir() if p.is_dir())
    return revisoes[0] if len(revisoes) == 1 else None


def _carregar_cross_encoder(modelo: str, dir_modelos: Path, limite: int, threads: int):
    import torch  # importado só quando usado
    from sentence_transformers import CrossEncoder

    torch.set_num_threads(threads)
    dir_modelos.mkdir(parents=True, exist_ok=True)
    return CrossEncoder(modelo, device="cpu", max_length=limite, cache_folder=str(dir_modelos))


class RerankerCrossEncoder:
    def __init__(
        self,
        modelo: str,
        dir_modelos: Path,
        *,
        limite_tokens: int,
        threads: int = THREADS,
        lote: int = LOTE,
        carregador: Callable | None = None,
        cronometro: Callable[[], float] = time.perf_counter,
    ) -> None:
        self.nome = modelo
        self.dir_modelos = dir_modelos
        self.limite_tokens = limite_tokens
        self.threads = threads
        self.lote = lote
        self._carregador = carregador or _carregar_cross_encoder
        self._cronometro = cronometro
        self._modelo = None
        self._carga_s: float | None = None

    @property
    def versao(self) -> str | None:
        return revisao_no_cache(self.dir_modelos, self.nome)

    def _carregar(self):
        if self._modelo is None:
            inicio = self._cronometro()
            self._modelo = self._carregador(self.nome, self.dir_modelos, self.limite_tokens, self.threads)
            self._carga_s = round(self._cronometro() - inicio, 3)
        return self._modelo

    def avaliar(self, pergunta: str, textos: list[str]) -> Avaliacao:
        modelo = self._carregar()
        cortados = contar_cortes(modelo.tokenizer, pergunta, textos, self.limite_tokens)
        notas = modelo.predict([[pergunta, t] for t in textos], batch_size=self.lote, show_progress_bar=False)
        return Avaliacao(notas=[float(n) for n in notas], cortados=cortados, custo=NENHUM)

    def extras(self) -> dict:
        """O que vai para o bloco `reranker` das notas, além da configuração."""
        return {"threads": self.threads, "carga_do_modelo_s": self._carga_s}


__all__ = ["RerankerCrossEncoder", "contar_cortes", "revisao_no_cache"]
