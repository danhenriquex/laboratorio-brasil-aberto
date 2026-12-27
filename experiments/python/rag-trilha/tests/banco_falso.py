"""Um banco vetorial falso, em NumPy, que implementa o protocolo `Banco` (plan do S1, "Testing").

O estado fica num dicionário de fora, compartilhado entre as chamadas da linha de comando, como o volume de um
contêiner. Ele pode estar desligado e pode "perder" de propósito os dispositivos de alguns artigos.
"""

from __future__ import annotations

import numpy as np

from rag_trilha.banco import ConfigBanco, ErroBanco, mensagem_desligado
from rag_trilha.busca import Indice, buscar
from rag_trilha.divisao import artigo_de

PARAMETROS_PADRAO = {"pgvector": {"ef_search": 40, "m": 16, "ef_construction": 64}, "qdrant": {"m": 16}, "chroma": {"ef_search": 100}}


class BancoFalso:
    def __init__(
        self, config: ConfigBanco, estado: dict, *, ligado: bool = True, perder: frozenset[str] = frozenset(),
        vazar: bool = False, variantes: list[str] | None = None, latencia_no_banco: float | None = None, junta: bool = False,
    ) -> None:
        self.config = config
        self.nome = config.nome
        self.estado = estado
        self.ligado = ligado
        self.perder = perder  # artigos cujos dispositivos o banco não devolve
        self.vazar = vazar  # o filtro devolve também quem não tem a lei
        self.variantes = variantes or ["padrao"]
        self.latencia = latencia_no_banco
        self.junta = junta
        self.consultas = 0

    def conectar(self) -> None:
        if not self.ligado:
            raise ErroBanco(mensagem_desligado(self.nome))

    def carga_atual(self) -> str | None:
        return (self.estado.get(self.nome) or {}).get("configuracao")

    def carregar(self, ids: list[str], matriz: np.ndarray, metadados: list[dict], *, configuracao: str, fonte: dict | None = None) -> dict:
        self.estado[self.nome] = {
            "configuracao": configuracao,
            "indice": Indice(list(ids), np.asarray(matriz, dtype=np.float32), [m["ordem"] for m in metadados]),
            "metadados": metadados,
        }
        self.estado["cargas"] = self.estado.get("cargas", 0) + 1
        return {
            "banco": {"nome": self.nome, "versao": "falso 1", "extensao": None, "imagem": "falso@sha256:0", "cliente": "nenhum"},
            "indice": {
                "tipo": self.config.indice,
                "precisao": self.config.precisao,
                "distancia": "cosseno",
                "parametros": {**PARAMETROS_PADRAO[self.nome], **self.config.parametros},
            },
            "vetores": {"enviados": len(ids), "no_banco": len(ids), "no_grafo": None},
            "tempo_carga_s": 0.0,
            "tempo_indice_s": 0.0,
            "espaco_bytes": int(np.asarray(matriz).nbytes),
        }

    def vizinhos(self, vetor: np.ndarray, k: int):
        self.consultas += 1
        self.estado["consultas"] = self.estado.get("consultas", 0) + 1
        indice = self.estado[self.nome]["indice"]
        achados = buscar(indice, vetor, k=len(indice.ids))
        return [a for a in achados if artigo_de(a.id) not in self.perder][:k]

    # --- US2: o filtro, a junção e o tempo dentro do banco ---

    def variantes_do_filtro(self) -> list[str]:
        return self.variantes

    def consulta_filtrada(self, lei: str) -> str:
        return f"falso: alteracoes contém {lei}"

    def vizinhos_filtrados(self, vetor: np.ndarray, k: int, lei: str, variante: str = "padrao"):
        carga = self.estado[self.nome]
        com_lei = {i for i, m in zip(carga["indice"].ids, carga["metadados"], strict=True) if lei in m["alteracoes"]}
        achados = buscar(carga["indice"], vetor, k=len(carga["indice"].ids))
        return [a for a in achados if self.vazar or a.id in com_lei][:k]

    def latencia_no_banco(self, vetor: np.ndarray, k: int) -> float | None:
        return self.latencia

    def consulta_com_fonte(self) -> str | None:
        return "falso: vizinhos JOIN fonte" if self.junta else None

    def vizinhos_com_fonte(self, vetor: np.ndarray, k: int) -> list[dict] | None:
        if not self.junta:
            return None
        return [{"id": a.id, "score": a.score, "norma": "CTB", "versao": "falsa", "copiada_em": "2026-12-26T00:00:00+00:00"}
                for a in self.vizinhos(vetor, k)]

    def memoria_repouso_mb(self) -> float | None:
        return None

    def fechar(self) -> None:
        self.estado["fechados"] = self.estado.get("fechados", 0) + 1


def fabrica(estado: dict, **opcoes):
    """A fábrica que a linha de comando recebe: um banco falso novo a cada chamada, sobre o mesmo estado."""

    def criar(config: ConfigBanco) -> BancoFalso:
        return BancoFalso(config, estado, **opcoes)

    return criar
