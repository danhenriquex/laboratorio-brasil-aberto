"""Memória de um contêiner lida do cgroup v2 (research R4).

O uso é `memory.current − inactive_file`: tira o cache de arquivos que o kernel devolve sob pressão, o mesmo
critério do `docker stats`. Assim o número é a memória que o processo de fato ocupa, não a reservada.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field

MB = 1024 * 1024


def uso_mb(corrente: int, stat: str) -> float:
    inativo = 0
    for linha in stat.splitlines():
        partes = linha.split()
        if len(partes) == 2 and partes[0] == "inactive_file":
            inativo = int(partes[1])
    return max(corrente - inativo, 0) / MB


def ler_contenedor(nome: str) -> float:
    """Lê o uso atual do contêiner `nome`, em MB, com `docker exec`."""
    saida = subprocess.run(
        ["docker", "exec", nome, "sh", "-c", "cat /sys/fs/cgroup/memory.current; echo ---; cat /sys/fs/cgroup/memory.stat"],
        check=True, capture_output=True, text=True,
    ).stdout
    corrente, stat = saida.split("---", 1)
    return uso_mb(int(corrente.strip()), stat)


@dataclass
class Amostrador:
    """Lê a memória quando chamado e guarda todas as amostras; quem chama decide o intervalo (1 s na carga)."""

    ler: Callable[[], float]
    amostras: list[float] = field(default_factory=list)

    def amostrar(self) -> float:
        valor = self.ler()
        self.amostras.append(valor)
        return valor

    @property
    def maximo(self) -> float | None:
        return max(self.amostras) if self.amostras else None
