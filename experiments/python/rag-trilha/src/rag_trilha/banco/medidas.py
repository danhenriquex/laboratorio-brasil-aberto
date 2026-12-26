"""As medidas do banco que não dependem do cliente (data-model "A rodada" e "A carga" do S1).

- os vizinhos em comum com a busca exata em NumPy, por conjunto e não por ordem;
- quantos vizinhos o banco devolveu, porque um índice aproximado pode devolver menos que os pedidos;
- a memória do contêiner, pelo `docker stats`.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable, Sequence

import numpy as np

_UNIDADES = {"B": 1e-6, "KiB": 1024 / 1e6, "MiB": 1024**2 / 1e6, "GiB": 1024**3 / 1e6, "kB": 1e-3, "MB": 1.0, "GB": 1e3}


def vizinhos_em_comum(banco: Sequence[str], exato: Sequence[str], n: int) -> float:
    """A fração dos n primeiros da busca exata que estão nos n primeiros do banco; o que não veio conta como perdido."""
    return len(set(banco[:n]) & set(exato[:n])) / n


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
