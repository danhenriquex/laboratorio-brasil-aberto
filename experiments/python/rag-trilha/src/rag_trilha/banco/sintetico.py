"""O corpus sintético do S1 (research R10; FR-005): vetores aleatórios para medir tempo e espaço num tamanho maior.

Normal padrão, normalizados para a norma 1, na dimensão do índice, com semente fixa. As perguntas saem de outra
sequência da mesma semente, e por isso não repetem os vetores do corpus. O recall não é medido: com vetores aleatórios,
ele não diz nada sobre o CTB. O que se mede é a carga, o índice, o espaço, a memória e a latência, ao lado da busca
exata em NumPy no mesmo tamanho, para ver a partir de quando o índice aproximado passa a valer.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from rag_trilha.banco.medidas import resumo_devolvidos
from rag_trilha.busca import Indice, buscar

SEMENTE = 18
DIMENSAO = 3072
CONSULTAS = 50
LOTE_GERACAO = 5000  # gera em blocos, para não dobrar a memória com o float64 do gerador


def _normalizados(gerador: np.random.Generator, n: int, dimensao: int) -> np.ndarray:
    matriz = np.empty((n, dimensao), dtype=np.float32)
    for inicio in range(0, n, LOTE_GERACAO):
        fim = min(inicio + LOTE_GERACAO, n)
        bloco = gerador.standard_normal((fim - inicio, dimensao), dtype=np.float32)
        bloco /= np.linalg.norm(bloco, axis=1, keepdims=True)
        matriz[inicio:fim] = bloco
    return matriz


def gerar(n: int, dimensao: int = DIMENSAO, semente: int = SEMENTE) -> tuple[list[str], np.ndarray]:
    gerador = np.random.default_rng([semente, 0])
    return [f"sint-{i:06d}" for i in range(n)], _normalizados(gerador, n, dimensao)


def perguntas_sinteticas(n: int, dimensao: int = DIMENSAO, semente: int = SEMENTE) -> np.ndarray:
    return _normalizados(np.random.default_rng([semente, 1]), n, dimensao)


def rotulo_da_carga(configuracao: str, n: int) -> str:
    """O nome que fica no banco: a rodada do conjunto recusa a carga sintética, porque não é a da configuração."""
    return f"{configuracao}--sintetico-{n}"


def _percentis(valores) -> dict:
    return {"p50": round(float(np.percentile(valores, 50)), 3), "p95": round(float(np.percentile(valores, 95)), 3)}


def medir_latencias(banco, ids: list[str], matriz: np.ndarray, perguntas: np.ndarray, *, vizinhos: int, aquecimento: int,
                    cronometro: Callable[[], float]) -> dict:
    """A latência no cliente, a que o banco informa e a da busca exata em NumPy, sobre as mesmas perguntas."""
    for i in range(aquecimento):
        banco.vizinhos(perguntas[i % len(perguntas)], vizinhos)
    cliente, no_banco, numpy, devolvidos = [], [], [], []
    for vetor in perguntas:
        inicio = cronometro()
        achados = banco.vizinhos(vetor, vizinhos)
        cliente.append((cronometro() - inicio) * 1000)
        devolvidos.append(len(achados))
        tempo = banco.latencia_no_banco(vetor, vizinhos)
        if tempo is not None:
            no_banco.append(tempo)
    indice = Indice(ids, matriz, list(range(len(ids))))
    for vetor in perguntas:  # como a densa do R3: ordena tudo, que é o 1,5 ms da régua com 1.910 vetores
        inicio = cronometro()
        buscar(indice, vetor, k=len(ids))
        numpy.append((cronometro() - inicio) * 1000)
    return {
        "latencia_cliente_ms": _percentis(cliente),
        "latencia_no_banco_ms": _percentis(no_banco) if no_banco else None,
        "latencia_numpy_ms": _percentis(numpy),
        "vizinhos_devolvidos": resumo_devolvidos(devolvidos),
    }
