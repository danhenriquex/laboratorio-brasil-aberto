"""O adaptador do Qdrant (research R4 do S1; padrões conferidos na T003).

Três índices:
- **exato:** a coleção com os padrões e a busca com `exact: true`;
- **padrao:** a coleção e a busca com os padrões. Na T003, com 1.910 vetores em 4 segmentos, nenhum segmento passa do
  `indexing_threshold` de 10.000 KB, e o banco busca de forma exata sem dizer;
- **hnsw:** o grafo forçado, com `indexing_threshold = 1` (com 0 a indexação fica desligada) e `full_scan_threshold = 10`
  (o mínimo aceito); `m`, `ef_construct` e `hnsw_ef` ficam nos padrões.

O filtro (US2) é um `must` sobre o payload `alteracoes`, com o índice de payload `keyword` criado antes dos pontos, para
o grafo ganhar as ligações do filtro. O tempo dentro do banco é o `time` da resposta REST da mesma consulta. O Qdrant não
junta a busca a outra tabela.

A coleção `carga` guarda a configuração carregada. Os parâmetros saem de funções puras, testadas sem banco. O
`qdrant_client` só é importado ao conectar.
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
LOTE = 100
PRAZO_S = 30
PRAZO_INDICE_S = 300
ESPERA_GRAVACAO_S = 6  # o flush_interval_sec padrão é 5: espera o disco refletir a carga antes de medir o espaço
ESPERA_MEMORIA_S = 10
INDICE_PAYLOAD = {"field_name": "alteracoes", "field_schema": "keyword"}
DIR_DADOS = Path("dados") / "bancos" / "qdrant" / "collections" / COLECAO  # só a coleção dos vetores, sem a de controle


def parametros_colecao(config: ConfigBanco, dimensao: int) -> dict:
    """Os argumentos da criação da coleção: o vetor em cosseno e, só no hnsw, o grafo forçado."""
    parametros = {"vectors": {"size": dimensao, "distance": "Cosine"}}
    if config.indice == "hnsw":
        parametros["optimizers_config"] = {"indexing_threshold": 1}
        parametros["hnsw_config"] = {"full_scan_threshold": 10}
    return parametros


def parametros_busca(config: ConfigBanco) -> dict:
    """Os parâmetros da consulta: `exact` na exata; `hnsw_ef` só quando a configuração pede."""
    if config.indice == "exato":
        return {"exact": True}
    return {"hnsw_ef": int(config.parametros["hnsw_ef"])} if "hnsw_ef" in config.parametros else {}


def filtro_alteracoes(lei: str) -> dict:
    """O filtro `must` sobre o payload: só os dispositivos que a lei alterou."""
    return {"must": [{"key": "alteracoes", "match": {"any": [lei]}}]}


def corpo_da_consulta(vetor, k: int, config: ConfigBanco, lei: str | None = None) -> dict:
    """O corpo do POST /collections/trechos/points/query, o mesmo que o cliente envia."""
    corpo = {"query": list(vetor), "limit": k, "params": parametros_busca(config), "with_payload": ["id"]}
    if lei is not None:
        corpo["filter"] = filtro_alteracoes(lei)
    return corpo


def tempo_da_resposta(resposta: dict) -> float | None:
    """O `time` da resposta REST, que vem em segundos, em ms."""
    tempo = resposta.get("time")
    return None if tempo is None else round(tempo * 1000, 4)


def payload(identificador: str, metadados: dict) -> dict:
    return {"id": identificador, "artigo": metadados["artigo"], "ordem": metadados["ordem"],
            "alteracoes": list(metadados.get("alteracoes", []))}


def pronto(info: dict, enviados: int, config: ConfigBanco) -> bool:
    """A coleção terminou de otimizar; no hnsw, só quando todos os vetores entraram no grafo."""
    if info["status"] != "green" or info["optimizer_status"] != "ok" or info["points_count"] != enviados:
        return False
    return config.indice != "hnsw" or (info["indexed_vectors_count"] or 0) >= enviados


class Qdrant:
    def __init__(self, config: ConfigBanco) -> None:
        self.config = config
        self.nome = "qdrant"
        self.cliente = None
        self.http = None

    def conectar(self) -> None:
        import httpx
        from qdrant_client import QdrantClient, models
        from qdrant_client.http.exceptions import ResponseHandlingException

        self.models = models
        host, porta = ENDERECOS["qdrant"].split(":")
        self.cliente = QdrantClient(host=host, port=int(porta), timeout=PRAZO_S, check_compatibility=False)
        try:
            self.versao = self.cliente.info().version
        except (ResponseHandlingException, httpx.TransportError):  # o cliente embrulha a recusa de conexão
            self.cliente = None
            raise ErroBanco(mensagem_desligado("qdrant")) from None
        self.busca = models.SearchParams(**parametros_busca(self.config))
        self.http = httpx.Client(base_url=f"http://{host}:{porta}", timeout=PRAZO_S)

    def carga_atual(self) -> str | None:
        if not self.cliente.collection_exists(COLECAO_CARGA):
            return None
        pontos, _ = self.cliente.scroll(COLECAO_CARGA, limit=1, with_payload=True)
        return pontos[0].payload["configuracao"] if pontos else None

    def _info(self) -> dict:
        info = self.cliente.get_collection(COLECAO)
        return {
            "status": str(getattr(info.status, "value", info.status)),
            "optimizer_status": "ok" if str(getattr(info.optimizer_status, "value", info.optimizer_status)) == "ok" else "outro",
            "points_count": info.points_count,
            "indexed_vectors_count": info.indexed_vectors_count,
            "segments_count": info.segments_count,
            "config": info.config,
        }

    def carregar(self, ids, matriz, metadados, *, configuracao: str, fonte: dict | None = None) -> dict:
        m = self.models
        matriz = np.asarray(matriz, dtype=np.float32)
        for colecao in (COLECAO, COLECAO_CARGA):
            if self.cliente.collection_exists(colecao):
                self.cliente.delete_collection(colecao)
        p = parametros_colecao(self.config, matriz.shape[1])
        self.cliente.create_collection(
            COLECAO,
            vectors_config=m.VectorParams(size=p["vectors"]["size"], distance=m.Distance.COSINE),
            optimizers_config=m.OptimizersConfigDiff(**p["optimizers_config"]) if "optimizers_config" in p else None,
            hnsw_config=m.HnswConfigDiff(**p["hnsw_config"]) if "hnsw_config" in p else None,
        )
        self.cliente.create_payload_index(COLECAO, field_name=INDICE_PAYLOAD["field_name"],
                                          field_schema=m.PayloadSchemaType.KEYWORD, wait=True)
        inicio = time.perf_counter()
        for i in range(0, len(ids), LOTE):
            pontos = [
                m.PointStruct(id=j, vector=matriz[j].tolist(), payload=payload(ids[j], metadados[j]))
                for j in range(i, min(i + LOTE, len(ids)))
            ]
            self.cliente.upsert(COLECAO, points=pontos, wait=True)
        tempo_carga = time.perf_counter() - inicio
        inicio = time.perf_counter()
        while not pronto(info := self._info(), len(ids), self.config):
            if time.perf_counter() - inicio > PRAZO_INDICE_S:
                raise ErroBanco(f"o qdrant não terminou o índice em {PRAZO_INDICE_S} s: {info['status']}, "
                                f"{info['indexed_vectors_count']} de {len(ids)} no grafo")
            time.sleep(0.5)
        tempo_indice = time.perf_counter() - inicio
        self.cliente.create_collection(COLECAO_CARGA, vectors_config=m.VectorParams(size=1, distance=m.Distance.DOT))
        self.cliente.upsert(COLECAO_CARGA, points=[m.PointStruct(id=0, vector=[1.0], payload={"configuracao": configuracao})], wait=True)
        time.sleep(ESPERA_GRAVACAO_S)
        cfg = info["config"]
        return {
            "banco": {"nome": "qdrant", "versao": self.versao, "extensao": None, "imagem": imagem_do_compose("qdrant"),
                      "cliente": f"qdrant-client {version('qdrant-client')}"},
            "indice": {
                "tipo": self.config.indice,
                "precisao": "float32",
                "distancia": "cosseno",
                "parametros": {
                    "m": cfg.hnsw_config.m,
                    "ef_construct": cfg.hnsw_config.ef_construct,
                    "full_scan_threshold": cfg.hnsw_config.full_scan_threshold,
                    "indexing_threshold": cfg.optimizer_config.indexing_threshold,
                    "default_segment_number": cfg.optimizer_config.default_segment_number,
                    "segmentos": info["segments_count"],
                    "busca": parametros_busca(self.config),
                },
            },
            "vetores": {"enviados": len(ids), "no_banco": info["points_count"], "no_grafo": info["indexed_vectors_count"]},
            "tempo_carga_s": round(tempo_carga, 3),
            "tempo_indice_s": round(tempo_indice, 3),
            "espaco_bytes": tamanho_do_diretorio(DIR_DADOS) if DIR_DADOS.is_dir() else 0,
        }

    def vizinhos(self, vetor, k: int) -> list[Achado]:
        resposta = self.cliente.query_points(
            COLECAO, query=np.asarray(vetor, dtype=np.float32).tolist(), limit=k, search_params=self.busca, with_payload=["id"]
        )
        return [Achado(p.payload["id"], float(p.score)) for p in resposta.points]

    # --- US2: o filtro e o tempo dentro do banco; sem junção ---

    def variantes_do_filtro(self) -> list[str]:
        return ["padrao"]

    def consulta_filtrada(self, lei: str) -> str:
        corpo = corpo_da_consulta(["…"], 30, self.config, lei)
        return f"POST /collections/{COLECAO}/points/query " + json.dumps(corpo, ensure_ascii=False)

    def vizinhos_filtrados(self, vetor, k: int, lei: str, variante: str = "padrao") -> list[Achado]:
        resposta = self.cliente.query_points(
            COLECAO, query=np.asarray(vetor, dtype=np.float32).tolist(), limit=k, search_params=self.busca,
            query_filter=self.models.Filter.model_validate(filtro_alteracoes(lei)), with_payload=["id"],
        )
        return [Achado(p.payload["id"], float(p.score)) for p in resposta.points]

    def latencia_no_banco(self, vetor, k: int) -> float | None:
        corpo = corpo_da_consulta(np.asarray(vetor, dtype=np.float32).tolist(), k, self.config)
        resposta = self.http.post(f"/collections/{COLECAO}/points/query", json=corpo)
        resposta.raise_for_status()
        return tempo_da_resposta(resposta.json())

    def consulta_com_fonte(self) -> str | None:
        return None

    def vizinhos_com_fonte(self, vetor, k: int) -> list[dict] | None:
        return None

    def memoria_repouso_mb(self) -> float | None:
        time.sleep(ESPERA_MEMORIA_S)
        return memoria_do_conteiner("qdrant")

    def fechar(self) -> None:
        if self.cliente is not None:
            self.cliente.close()
            self.cliente = None
        if self.http is not None:
            self.http.close()
            self.http = None


def criar(config: ConfigBanco) -> Qdrant:
    return Qdrant(config)
