"""O gate de abstenção do R7: decidir, pela maior nota do reranker, se a pergunta tem evidência para ser respondida.

Tudo aqui é puro, sem E/S: recebe dicionários já lidos e devolve números (research R6 do R7). As regras ficaram
fixadas no research antes de ler as notas:
- **nota:** a maior nota entre os candidatos de cada pergunta (R1);
- **separação:** a AUC de Mann–Whitney, com bootstrap estratificado (R2);
- **limiar:** o Youden nas outras perguntas, deixando a medida de fora (R3);
- **intervalos das recusas:** bootstrap estratificado e Wilson (R4).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

import numpy as np

NOTAS = ("maior",)
LIMIARES = ("youden-loo",)
_CAMPOS = ("notas", "nota", "limiar", "reamostragens", "semente")


class ErroGate(Exception):
    """Configuração ou notas que não servem para o gate."""


@dataclass(frozen=True)
class ConfigGate:
    notas: str
    nota: str
    limiar: str
    reamostragens: int
    semente: int

    @classmethod
    def da_configuracao(cls, dados: dict) -> ConfigGate:
        bloco = dados.get("gate")
        if not isinstance(bloco, dict):
            raise ErroGate(f"a configuração {dados.get('nome')} não tem o bloco gate")
        for campo in bloco:
            if campo not in _CAMPOS:
                raise ErroGate(f"campo desconhecido no bloco gate: {campo}")
        for campo in _CAMPOS:
            if campo not in bloco:
                raise ErroGate(f"falta {campo} no bloco gate")
        if bloco["nota"] not in NOTAS or bloco["limiar"] not in LIMIARES:
            raise ErroGate("o R7 mede só nota: maior e limiar: youden-loo")
        reamostragens = bloco["reamostragens"]
        if not isinstance(reamostragens, int) or isinstance(reamostragens, bool) or reamostragens < 1:
            raise ErroGate("reamostragens precisa ser um inteiro positivo")
        if not isinstance(bloco["semente"], int) or isinstance(bloco["semente"], bool):
            raise ErroGate("semente precisa ser um inteiro")
        return cls(notas=str(bloco["notas"]), nota=bloco["nota"], limiar=bloco["limiar"],
                   reamostragens=reamostragens, semente=bloco["semente"])


def conferir_notas(notas: dict, *, nome: str, versao_corpus: str, versao_conjunto, ids: list[str]) -> None:
    """Recusa notas incompletas, de outra versão ou sem alguma das perguntas: o gate não mede pela metade."""
    if notas.get("estado") != "completa":
        raise ErroGate(f"as notas {nome} não estão completas; o gate não mede com perguntas faltando")
    if notas.get("versao_corpus") != versao_corpus or str(notas.get("versao_conjunto")) != str(versao_conjunto):
        raise ErroGate(f"as notas {nome} são de outra versão do corpus ou do conjunto")
    com_pares = {p["pergunta"] for p in notas.get("perguntas") or [] if p.get("pares")}
    faltam = [i for i in ids if i not in com_pares]
    if faltam:
        raise ErroGate(f"faltam notas para: {', '.join(faltam)}")


# --- a separação (US1) ------------------------------------------------------------------------------------------


def maior_nota(pergunta: dict) -> dict:
    """A maior nota entre os pares da pergunta, com o artigo e o corte; no empate, o primeiro par."""
    melhor = max(pergunta["pares"], key=lambda par: par["nota"])  # max devolve o primeiro dos empatados
    return {"nota": float(melhor["nota"]), "artigo": melhor["artigo"], "cortado": bool(melhor["cortado"])}


def _auc_matriz(fora: np.ndarray, resposta: np.ndarray) -> np.ndarray:
    """AUC sobre o último par de eixos: fora (..., n_f) contra resposta (..., n_r)."""
    menor = fora[..., :, None] < resposta[..., None, :]
    igual = fora[..., :, None] == resposta[..., None, :]
    return (menor + 0.5 * igual).mean(axis=(-2, -1))


def auc(fora: Sequence[float], resposta: Sequence[float]) -> float:
    """Mann–Whitney: a fração dos pares (fora do escopo, que pede resposta) em que a fora tem nota menor; empate vale meio."""
    if not len(fora) or not len(resposta):
        raise ErroGate("a AUC precisa dos dois grupos")
    return float(_auc_matriz(np.asarray(fora, dtype=float), np.asarray(resposta, dtype=float)))


def indices_estratificados(n_a: int, n_b: int, *, reamostragens: int, semente: int) -> tuple[np.ndarray, np.ndarray]:
    """Reamostra cada grupo dentro dele, com reposição: toda reamostragem mantém n_a e n_b (research R2)."""
    rng = np.random.default_rng(semente)
    return rng.integers(0, n_a, size=(reamostragens, n_a)), rng.integers(0, n_b, size=(reamostragens, n_b))


def _percentis(valores: np.ndarray) -> list[float]:
    return [float(np.percentile(valores, 2.5)), float(np.percentile(valores, 97.5))]


def auc_ic95(fora: Sequence[float], resposta: Sequence[float], *, reamostragens: int, semente: int) -> list[float]:
    """O intervalo de 95% da AUC, pelos percentis 2,5 e 97,5 do bootstrap estratificado."""
    f, r = np.asarray(fora, dtype=float), np.asarray(resposta, dtype=float)
    if not f.size or not r.size:
        raise ErroGate("a AUC precisa dos dois grupos")
    i_f, i_r = indices_estratificados(f.size, r.size, reamostragens=reamostragens, semente=semente)
    return _percentis(_auc_matriz(f[i_f], r[i_r]))


def distribuicao(linhas: Sequence[dict], chave: str) -> dict:
    """O mínimo, a mediana e o máximo da nota em cada grupo da chave (comportamento ou tipo)."""
    grupos: dict[str, list[float]] = {}
    for linha in linhas:
        grupos.setdefault(linha[chave], []).append(float(linha["nota"]))
    return {
        grupo: {"n": len(notas), "minimo": min(notas), "mediana": float(median(notas)), "maximo": max(notas)}
        for grupo, notas in sorted(grupos.items())
    }
