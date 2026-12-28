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
from itertools import pairwise
from statistics import median

import numpy as np

NOTAS = ("maior",)
LIMIARES = ("youden-loo",)
_CAMPOS = ("notas", "nota", "limiar", "reamostragens", "semente")


class ErroGate(Exception):
    """Configuração ou notas que não servem para o gate."""

    saida = 2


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


# --- o limiar e as recusas (US2) --------------------------------------------------------------------------------

NAO_ENCONTREI = "nao_encontrei"
_Z95 = 1.959963984540054
_EMPATE = 1e-12


def candidatos_a_limiar(notas: Sequence[float]) -> list[float]:
    """Os pontos médios entre notas vizinhas distintas, mais um abaixo da menor (não recusa nada) e um acima da maior
    (recusa tudo), a uma unidade de distância (research R3)."""
    distintas = sorted({float(n) for n in notas})
    medios = [(a + b) / 2 for a, b in pairwise(distintas)]
    return [distintas[0] - 1.0, *medios, distintas[-1] + 1.0]


def youden(notas: Sequence[float], recusar: Sequence[bool]) -> float:
    """O limiar de maior J = (recusadas que deviam ser) / (que deviam ser) − (recusadas que não deviam) / (que não
    deviam), recusando quem fica abaixo dele; no empate, o mais baixo, que recusa menos."""
    n = np.asarray(notas, dtype=float)
    r = np.asarray(recusar, dtype=bool)
    if not r.any() or r.all():
        raise ErroGate("o limiar precisa dos dois grupos")
    melhor, melhor_j = None, -np.inf
    for limiar in candidatos_a_limiar(n):
        recusadas = n < limiar
        j = recusadas[r].mean() - recusadas[~r].mean()
        if j > melhor_j + _EMPATE:
            melhor, melhor_j = limiar, j
    return float(melhor)


def limiares_loo(notas: Sequence[float], recusar: Sequence[bool]) -> list[float]:
    """O limiar de cada pergunta, escolhido pelo Youden nas outras (validação cruzada deixando uma de fora)."""
    notas, recusar = list(notas), list(recusar)
    return [youden(notas[:i] + notas[i + 1:], recusar[:i] + recusar[i + 1:]) for i in range(len(notas))]


def wilson(n: int, de: int) -> list[float]:
    """O intervalo de 95% de Wilson para n de `de`: não vira um ponto em 0/n nem em n/n (research R4)."""
    if de <= 0:
        raise ErroGate("o intervalo precisa de pelo menos uma pergunta")
    p = n / de
    z2 = _Z95**2
    denominador = 1 + z2 / de
    centro = (p + z2 / (2 * de)) / denominador
    meia = _Z95 * np.sqrt(p * (1 - p) / de + z2 / (4 * de**2)) / denominador
    return [max(0.0, float(centro - meia)), min(1.0, float(centro + meia))]


def recusas_ic95(
    fora: Sequence[bool], resposta: Sequence[bool], *, reamostragens: int, semente: int
) -> tuple[list[float], list[float]]:
    """Os intervalos de 95% das duas taxas de recusa, pelo bootstrap estratificado das decisões."""
    f, r = np.asarray(fora, dtype=float), np.asarray(resposta, dtype=float)
    i_f, i_r = indices_estratificados(f.size, r.size, reamostragens=reamostragens, semente=semente)
    return _percentis(f[i_f].mean(axis=1)), _percentis(r[i_r].mean(axis=1))


def _contagens(linhas: Sequence[dict], chave: str) -> dict:
    grupos: dict[str, dict] = {}
    for linha in linhas:
        grupo = grupos.setdefault(linha[chave], {"n": 0, "de": 0})
        grupo["de"] += 1
        grupo["n"] += int(linha["recusada"])
    return dict(sorted(grupos.items()))


def _recusas(linhas: Sequence[dict], ic_bootstrap: list[float]) -> dict:
    recusadas = [linha["pergunta"] for linha in linhas if linha["recusada"]]
    return {
        "n": len(recusadas),
        "de": len(linhas),
        "taxa": len(recusadas) / len(linhas),
        "ic95_bootstrap": ic_bootstrap,
        "ic95_wilson": wilson(len(recusadas), len(linhas)),
        "perguntas": recusadas,
    }


def medir(linhas: Sequence[dict], *, reamostragens: int, semente: int) -> dict:
    """A separação e o gate a partir da maior nota de cada pergunta.

    `linhas`: uma por pergunta, com `pergunta`, `tipo`, `comportamento`, `nota`, `artigo` e `cortado`. Devolve as
    linhas com o `limiar` da LOO e a decisão, a separação, as recusas de cada lado e o limiar do produto à parte.
    """
    notas = [float(linha["nota"]) for linha in linhas]
    recusar = [linha["comportamento"] == NAO_ENCONTREI for linha in linhas]
    if min(sum(recusar), len(recusar) - sum(recusar)) < 2:
        raise ErroGate("o gate precisa de pelo menos duas perguntas de cada lado, para a LOO ter os dois grupos")
    limiares = limiares_loo(notas, recusar)
    perguntas = [
        dict(linha) | {"nota": nota, "limiar": limiar, "recusada": nota < limiar}
        for linha, nota, limiar in zip(linhas, notas, limiares, strict=True)
    ]
    fora = [p for p in perguntas if p["comportamento"] == NAO_ENCONTREI]
    resposta = [p for p in perguntas if p["comportamento"] != NAO_ENCONTREI]
    notas_fora, notas_resposta = [p["nota"] for p in fora], [p["nota"] for p in resposta]
    ic_fora, ic_resposta = recusas_ic95(
        [p["recusada"] for p in fora], [p["recusada"] for p in resposta], reamostragens=reamostragens, semente=semente
    )
    sem_motivo = _recusas(resposta, ic_resposta) | {
        "por_comportamento": _contagens(resposta, "comportamento"),
        "por_tipo": _contagens(resposta, "tipo"),
    }
    return {
        "perguntas": perguntas,
        "separacao": {
            "auc": auc(notas_fora, notas_resposta),
            "auc_ic95": auc_ic95(notas_fora, notas_resposta, reamostragens=reamostragens, semente=semente),
            "por_comportamento": distribuicao(perguntas, "comportamento"),
            "por_tipo": distribuicao(perguntas, "tipo"),
        },
        "gate": {
            "sem_gate": {"recusas_certas": 0, "recusas_sem_motivo": 0},
            "recusas_certas": _recusas(fora, ic_fora),
            "recusas_sem_motivo": sem_motivo,
            "limiares": {"minimo": min(limiares), "mediana": float(median(limiares)), "maximo": max(limiares)},
            "limiar_do_produto": {
                "valor": youden(notas, recusar),
                "nota": "escolhido com todas as perguntas; só o valor que iria para o produto, não entra nas métricas",
            },
        },
        "maior_nota_cortada": sum(1 for p in perguntas if p["cortado"]),
    }
