"""A busca da configuração (R3): densa, esparsa (BM25) ou híbrida (RRF da densa com uma esparsa).

`busca: densa_exata` continua valendo, e é o mesmo que `{tipo: densa}`. Os parâmetros da esparsa e o k da RRF têm os
padrões do plano do R3 (research R2 a R4), fixados antes de medir. No S1, a densa ganha o bloco `banco`: os vizinhos vêm
de um banco de vetores em vez do NumPy.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from rag_trilha.banco import ConfigBanco, ErroBanco, ler_banco
from rag_trilha.divisao import Divisao, ErroDivisao, ler_divisao

TIPOS = ("densa", "esparsa", "hibrida")
PREPAROS = ("portugues",)
K1, B, K_RRF = 1.2, 0.75, 60


class ErroBusca(Exception):
    saida = 2


@dataclass(frozen=True)
class Busca:
    tipo: str
    preparo: str | None = None
    k1: float | None = None
    b: float | None = None
    k_rrf: int | None = None
    esparsa: Busca | None = None
    divisao: Divisao | None = None  # só na esparsa de dentro da híbrida; a de fora usa a do bloco `trecho`
    banco: ConfigBanco | None = None  # S1: só na densa; sem ele, a densa roda em NumPy


def _numero(valor) -> bool:
    return isinstance(valor, int | float) and not isinstance(valor, bool)


def _esparsa(bloco: Mapping, *, com_divisao: bool) -> Busca:
    preparo, k1, b = bloco.get("preparo", PREPAROS[0]), bloco.get("k1", K1), bloco.get("b", B)
    if preparo not in PREPAROS:
        raise ErroBusca(f"a busca esparsa precisa de preparo {' ou '.join(PREPAROS)}")
    if not _numero(k1) or k1 <= 0:
        raise ErroBusca("a busca esparsa precisa de k1 maior que 0")
    if not _numero(b) or not 0 <= b <= 1:
        raise ErroBusca("a busca esparsa precisa de b entre 0 e 1")
    divisao = None
    if com_divisao:
        try:
            divisao = ler_divisao({k: v for k, v in bloco.items() if k not in ("preparo", "k1", "b")})
        except ErroDivisao as erro:
            raise ErroBusca(str(erro)) from None
    return Busca("esparsa", preparo=preparo, k1=float(k1), b=float(b), divisao=divisao)


def ler_busca(bloco: str | Mapping | None) -> Busca:
    """O campo `busca` da configuração."""
    if bloco is None or bloco == "densa_exata":
        return Busca("densa")
    if isinstance(bloco, str):
        raise ErroBusca(f"busca desconhecida: {bloco}")
    tipo = bloco.get("tipo")
    if tipo not in TIPOS:
        raise ErroBusca(f"busca desconhecida: {tipo}")
    if bloco.get("banco") is not None and tipo != "densa":
        raise ErroBusca("o banco só guarda os vetores da busca densa")
    if tipo == "densa":
        if bloco.get("banco") is None:
            return Busca("densa")
        try:
            return Busca("densa", banco=ler_banco(bloco["banco"]))
        except ErroBanco as erro:
            raise ErroBusca(str(erro)) from None
    if tipo == "esparsa":
        return _esparsa(bloco, com_divisao=False)
    k_rrf = bloco.get("k_rrf", K_RRF)
    if not isinstance(k_rrf, int) or isinstance(k_rrf, bool) or k_rrf <= 0:
        raise ErroBusca("a busca hibrida precisa de k_rrf maior que 0")
    if not isinstance(bloco.get("esparsa"), Mapping):
        raise ErroBusca("a busca hibrida precisa do bloco esparsa")
    return Busca("hibrida", k_rrf=k_rrf, esparsa=_esparsa(bloco["esparsa"], com_divisao=True))
