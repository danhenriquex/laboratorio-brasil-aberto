"""As medidas do banco que não dependem do cliente (data-model "A rodada" e "A carga" do S1).

- os vizinhos em comum com a busca exata em NumPy, por conjunto e não por ordem, com e sem a tolerância de empate;
- quantos vizinhos o banco devolveu, porque um índice aproximado pode devolver menos que os pedidos;
- a memória do contêiner, pelo `docker stats`.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable, Mapping, Sequence

import numpy as np

_UNIDADES = {"B": 1e-6, "KiB": 1024 / 1e6, "MiB": 1024**2 / 1e6, "GiB": 1024**3 / 1e6, "kB": 1e-3, "MB": 1.0, "GB": 1e3}


# T007 do S1: o NumPy e o pgvector somam o produto em ordens diferentes, e notas que diferem em 1 ULP do float32 (cerca
# de 6e-8 perto de 0,7) trocam de lugar na fronteira. Com a tolerância, quem empata com a última posição da exata conta
# como em comum: a medida conta o que o índice perde, e não o arredondamento. Fixada antes de medir as aproximadas.
TOLERANCIA_EMPATE = 1e-6


def vizinhos_em_comum(
    banco: Sequence[str], exato: Sequence[str], n: int, notas: Mapping[str, float] | None = None, tolerancia: float = 0.0
) -> float:
    """A fração dos n primeiros do banco que estão nos n primeiros da busca exata; o que não veio conta como perdido.

    Com as `notas` da busca exata (id → cosseno) e uma `tolerancia`, um vizinho de fora também conta quando a nota dele
    está a até `tolerancia` da nota da n-ésima posição da exata, isto é, quando ele empata na fronteira.
    """
    dentro = set(exato[:n])
    if notas is None or tolerancia <= 0:
        return len(set(banco[:n]) & dentro) / n
    fronteira = notas[exato[n - 1]] - tolerancia
    return sum(1 for b in dict.fromkeys(banco[:n]) if b in dentro or notas[b] >= fronteira) / n


def resumo_devolvidos(contagens: Sequence[int]) -> dict:
    mediana = float(np.median(contagens))
    return {"menor": int(min(contagens)), "mediana": int(mediana) if mediana.is_integer() else mediana}


def megabytes_do_docker(uso: str) -> float:
    """A memória usada da coluna `MemUsage` do `docker stats` ("123.4MiB / 7.6GiB"), em MB."""
    achado = re.match(r"\s*([\d.]+)\s*([A-Za-z]+)", uso)
    if not achado or achado.group(2) not in _UNIDADES:
        raise ValueError(f"memória do docker stats ilegível: {uso!r}")
    return round(float(achado.group(1)) * _UNIDADES[achado.group(2)], 1)


def memoria_do_conteiner(servico: str, executar: Callable = subprocess.run) -> float | None:
    """A memória do contêiner do serviço no compose do S1 (projeto `rag-trilha-s1`); None se não der para ler."""
    resultado = executar(
        ["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", f"rag-trilha-s1-{servico}-1"],
        capture_output=True, text=True, check=False,
    )
    if resultado.returncode != 0 or not resultado.stdout.strip():
        return None
    return megabytes_do_docker(resultado.stdout)


def tamanho_do_diretorio(pasta) -> int:
    """Os bytes ocupados no disco por um diretório de dados do banco (Qdrant e ChromaDB, research R6 do S1).

    Conta os blocos alocados, como o `du`, e não o tamanho aparente: o Qdrant pré-aloca arquivos esparsos de 32 MB (o WAL
    e as páginas de payload), e o tamanho aparente dava 587 MB para uns 60 MB ocupados (T011).
    """
    from pathlib import Path

    return sum(f.stat().st_blocks * 512 for f in Path(pasta).rglob("*") if f.is_file())
