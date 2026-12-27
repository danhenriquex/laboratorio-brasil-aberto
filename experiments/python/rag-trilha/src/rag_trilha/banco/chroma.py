"""O adaptador do ChromaDB (research R5 e R7 do S1; padrões conferidos na T003).

- **A coleção:** criada com `space: cosine`; o resto fica nos padrões da versão (`ef_search` 100, `ef_construction` 100,
  `max_neighbors` 16). O ChromaDB não tem busca exata: a referência dele é a densa em NumPy.
- **Os metadados:** guardam o artigo e a ordem. Os metadados do ChromaDB não guardam lista, então cada lei que alterou o
  dispositivo vira uma chave booleana (`altera_<lei>`), e o filtro é um `where` sobre ela.
- **O tempo dentro do banco e a junção:** o ChromaDB não informa o tempo da consulta nem junta a busca a outra tabela.
- **A coleção `carga`:** guarda, nos metadados, a configuração carregada.

A versão 1.x não expõe o estado do HNSW. A carga confere `count()` igual ao enviado e registra como confirmou. A
configuração e o `where` saem de funções puras, testadas sem banco. O `chromadb` só é importado ao conectar.
"""

from __future__ import annotations

import json
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np

from rag_trilha.banco import (
    ENDERECOS,
    ConfigBanco,
    ErroBanco,
    imagem_do_compose,
    mensagem_desligado,
)
from rag_trilha.banco.medidas import memoria_do_conteiner, tamanho_do_diretorio
from rag_trilha.busca import Achado

COLECAO, COLECAO_CARGA = "trechos", "carga"
LOTE = 200
ESPERA_GRAVACAO_S = 6
ESPERA_MEMORIA_S = 10
DIR_DADOS = Path("dados") / "bancos" / "chroma"
CONFIRMACAO = "count() igual ao enviado; o ChromaDB 1.x não expõe o estado do HNSW"


def configuracao_colecao(config: ConfigBanco) -> dict:
    """A configuração da coleção: cosseno, e o `ef_search` só quando a configuração pede."""
    hnsw = {"space": "cosine"}
    if "ef_search" in config.parametros:
        hnsw["ef_search"] = int(config.parametros["ef_search"])
    return {"hnsw": hnsw}


def chave_da_lei(lei: str) -> str:
    return f"altera_{lei}"


def metadado(metadados: dict) -> dict:
    """O metadado de um vetor: artigo, ordem e uma chave booleana por lei que alterou o dispositivo (research R7)."""
    dados = {"artigo": metadados["artigo"], "ordem": int(metadados["ordem"])}
    dados.update({chave_da_lei(lei): True for lei in metadados.get("alteracoes", [])})
    return dados


def where_alteracoes(lei: str) -> dict:
    return {chave_da_lei(lei): True}


def texto_da_consulta_filtrada(lei: str, k: int = 30) -> str:
    """A chamada do cliente, para o registro do filtro."""
    return f"collection.query(query_embeddings=[…], n_results={k}, where={json.dumps(where_alteracoes(lei))})"


def nota(distancia: float) -> float:
    """O cosseno, a partir da distância de cosseno do ChromaDB (1 − cos)."""
    return 1.0 - float(distancia)


class Chroma:
    def __init__(self, config: ConfigBanco) -> None:
        self.config = config
        self.nome = "chroma"
        self.cliente = None
        self.colecao = None

    def conectar(self) -> None:
        import chromadb
        import httpx
        from chromadb.config import Settings

        host, porta = ENDERECOS["chroma"].split(":")
        try:
            self.cliente = chromadb.HttpClient(host=host, port=int(porta), settings=Settings(anonymized_telemetry=False))
            self.versao = self.cliente.get_version()
        except (ValueError, httpx.TransportError):  # o construtor recusa com ValueError quando o servidor está parado
            self.cliente = None
            raise ErroBanco(mensagem_desligado("chroma")) from None

    def _colecoes(self) -> set[str]:
        return {getattr(c, "name", c) for c in self.cliente.list_collections()}

    def carga_atual(self) -> str | None:
        if COLECAO_CARGA not in self._colecoes():
            return None
        return (self.cliente.get_collection(COLECAO_CARGA).metadata or {}).get("configuracao")

    def carregar(self, ids, matriz, metadados, *, configuracao: str, fonte: dict | None = None) -> dict:
        matriz = np.asarray(matriz, dtype=np.float32)
        for nome in self._colecoes() & {COLECAO, COLECAO_CARGA}:
            self.cliente.delete_collection(nome)
        colecao = self.cliente.create_collection(COLECAO, configuration=configuracao_colecao(self.config), embedding_function=None)
        inicio = time.perf_counter()
        for i in range(0, len(ids), LOTE):
            fim = min(i + LOTE, len(ids))
            colecao.add(ids=list(ids[i:fim]), embeddings=matriz[i:fim], metadatas=[metadado(m) for m in metadados[i:fim]])
        tempo_carga = time.perf_counter() - inicio
        inicio = time.perf_counter()
        no_banco = colecao.count()
        if no_banco != len(ids):
            raise ErroBanco(f"o chroma tem {no_banco} vetores de {len(ids)} enviados")
        tempo_indice = time.perf_counter() - inicio
        self.cliente.create_collection(COLECAO_CARGA, metadata={"configuracao": configuracao}, embedding_function=None)
        time.sleep(ESPERA_GRAVACAO_S)
        efetiva = (colecao.configuration or {}).get("hnsw") or {}
        return {
            "banco": {"nome": "chroma", "versao": str(self.versao), "extensao": None, "imagem": imagem_do_compose("chroma"),
                      "cliente": f"chromadb-client {version('chromadb-client')}"},
            "indice": {
                "tipo": self.config.indice,
                "precisao": "float32",
                "distancia": "cosseno",
                "parametros": {**{k: v for k, v in efetiva.items() if k != "space"}, "confirmacao_indice": CONFIRMACAO},
            },
            "vetores": {"enviados": len(ids), "no_banco": no_banco, "no_grafo": None},
            "tempo_carga_s": round(tempo_carga, 3),
            "tempo_indice_s": round(tempo_indice, 3),
            "espaco_bytes": tamanho_do_diretorio(DIR_DADOS) if DIR_DADOS.is_dir() else 0,
        }

    def _consultar(self, vetor, k: int, where: dict | None = None) -> list[Achado]:
        if self.colecao is None:
            self.colecao = self.cliente.get_collection(COLECAO, embedding_function=None)
        resposta = self.colecao.query(query_embeddings=[np.asarray(vetor, dtype=np.float32)], n_results=k, where=where,
                                      include=["distances"])
        return [Achado(i, nota(d)) for i, d in zip(resposta["ids"][0], resposta["distances"][0], strict=True)]

    def vizinhos(self, vetor, k: int) -> list[Achado]:
        return self._consultar(vetor, k)

    # --- US2: só o filtro; o ChromaDB não informa o tempo nem junta ---

    def variantes_do_filtro(self) -> list[str]:
        return ["padrao"]

    def consulta_filtrada(self, lei: str) -> str:
        return texto_da_consulta_filtrada(lei)

    def vizinhos_filtrados(self, vetor, k: int, lei: str, variante: str = "padrao") -> list[Achado]:
        return self._consultar(vetor, k, where_alteracoes(lei))

    def latencia_no_banco(self, vetor, k: int) -> float | None:
        return None

    def consulta_com_fonte(self) -> str | None:
        return None

    def vizinhos_com_fonte(self, vetor, k: int) -> list[dict] | None:
        return None

    def memoria_repouso_mb(self) -> float | None:
        time.sleep(ESPERA_MEMORIA_S)
        return memoria_do_conteiner("chroma")

    def fechar(self) -> None:
        self.cliente = None
        self.colecao = None


def criar(config: ConfigBanco) -> Chroma:
    return Chroma(config)
