"""O adaptador do pgvector (research R3 do S1; padrões conferidos na T003).

- **A tabela:** `trechos (id, artigo, ordem, alteracoes text[], embedding vector(3072))`, e `carga (configuracao, data)`
  com a configuração cuja carga está no banco.
- **A busca exata:** varre a tabela em `vector` ou em `halfvec` e desempata pela ordem do dispositivo, como o NumPy.
- **O HNSW:** fica sobre `(embedding::halfvec(3072)) halfvec_cosine_ops`, porque o HNSW em `vector` vai até 2.000
  dimensões. A consulta ordena só pela distância, com o mesmo cast, porque uma segunda chave no `ORDER BY` tira o
  índice do plano.
- **O índice forçado (T010):** com 1.910 linhas, o planejador prefere a varredura sequencial e ignora o HNSW. Por decisão
  de quem estuda, a sessão do `hnsw` desliga a varredura sequencial (`enable_seqscan = off`), e o adaptador confere pelo
  `EXPLAIN`, na carga e na primeira consulta, que o plano passa pelo índice; se não passar, recusa.

O SQL sai de funções puras, testadas sem banco. O `psycopg` só é importado ao conectar.
"""

from __future__ import annotations

import struct
import time

import numpy as np

from rag_trilha.banco import (
    ENDERECOS,
    ConfigBanco,
    ErroBanco,
    imagem_do_compose,
    mensagem_desligado,
)
from rag_trilha.banco.medidas import memoria_do_conteiner
from rag_trilha.busca import Achado

TABELA, TABELA_CARGA, INDICE = "trechos", "carga", "trechos_hnsw"
LOTE = 200
PRAZO_CONSULTA = "30s"
ESPERA_MEMORIA_S = 10


def _tipo(precisao: str, dimensao: int) -> str:
    return f"{precisao}({dimensao})"


def sql_criar_tabela(dimensao: int) -> str:
    return (
        f"CREATE TABLE {TABELA} (id text PRIMARY KEY, artigo text NOT NULL, ordem integer NOT NULL, "
        f"alteracoes text[] NOT NULL DEFAULT '{{}}', embedding {_tipo('vector', dimensao)} NOT NULL)"
    )


def sql_criar_indice(config: ConfigBanco, dimensao: int) -> str | None:
    """O índice da configuração; a busca exata não tem índice."""
    if config.indice != "hnsw":
        return None
    return f"CREATE INDEX {INDICE} ON {TABELA} USING hnsw ((embedding::{_tipo('halfvec', dimensao)}) halfvec_cosine_ops)"


def sql_consulta(config: ConfigBanco, dimensao: int) -> str:
    """Os k vizinhos por cosseno; o vetor da pergunta entra em `%(vetor)s` e o k em `%(k)s`."""
    tipo = _tipo(config.precisao, dimensao)
    coluna = "embedding" if config.precisao == "vector" else f"embedding::{tipo}"
    distancia = f"{coluna} <=> %(vetor)s::{tipo}"
    desempate = ", ordem" if config.indice == "exato" else ""  # no HNSW, a segunda chave tiraria o índice do plano
    return f"SELECT id, 1 - ({distancia}) AS score FROM {TABELA} ORDER BY {distancia}{desempate} LIMIT %(k)s"


def sql_ajustes(config: ConfigBanco) -> list[str]:
    """Os SET da sessão: o prazo de cada consulta; no hnsw, o índice forçado; e o `hnsw.ef_search` só quando pedido."""
    ajustes = [f"SET statement_timeout = '{PRAZO_CONSULTA}'"]
    if config.indice == "hnsw":
        ajustes.append("SET enable_seqscan = off")  # T010: sem isso, com 1.910 linhas, o plano nem usa o índice
    if "ef_search" in config.parametros:
        ajustes.append(f"SET hnsw.ef_search = {int(config.parametros['ef_search'])}")
    return ajustes


def sql_plano(config: ConfigBanco, dimensao: int) -> str:
    return "EXPLAIN (COSTS OFF) " + sql_consulta(config, dimensao)


def usa_o_indice(plano: list[str]) -> bool:
    """Se o plano da consulta passa pelo índice HNSW (e não por uma varredura sequencial)."""
    return any(f"Index Scan using {INDICE}" in linha for linha in plano)


def literal_vetor(vetor: np.ndarray) -> str:
    """O texto que o pgvector lê: o float32 vira o double mais curto que o representa, e volta igual."""
    return "[" + ",".join(repr(float(x)) for x in np.asarray(vetor, dtype=np.float32)) + "]"


def ler_metapagina(dados: bytes) -> dict:
    """A página 0 de um índice HNSW, depois do cabeçalho de 24 bytes: magia, versão, dimensões, m e ef_construction."""
    _magia, _versao, dimensoes, m, ef_construction = struct.unpack_from("<IIIHH", dados, 0)
    return {"dimensoes": dimensoes, "m": m, "ef_construction": ef_construction}


class Pgvector:
    def __init__(self, config: ConfigBanco) -> None:
        self.config = config
        self.nome = "pgvector"
        self.conexao = None
        self.dimensao: int | None = None
        self.plano_conferido = config.indice != "hnsw"

    def conectar(self) -> None:
        import psycopg

        host, porta = ENDERECOS["pgvector"].split(":")
        try:
            self.conexao = psycopg.connect(host=host, port=int(porta), user="trilha", dbname="trilha", connect_timeout=3, autocommit=True)
        except psycopg.OperationalError:
            raise ErroBanco(mensagem_desligado("pgvector")) from None
        self.cliente = f"psycopg {psycopg.__version__}"
        self._executar("CREATE EXTENSION IF NOT EXISTS vector")
        self._executar("LOAD 'vector'")  # os parâmetros hnsw.* só existem com a biblioteca carregada (T003)
        for ajuste in sql_ajustes(self.config):
            self._executar(ajuste)

    def _executar(self, sql: str, parametros=None):
        return self.conexao.execute(sql, parametros)

    def _um(self, sql: str, parametros=None):
        linha = self._executar(sql, parametros).fetchone()
        return None if linha is None else linha[0]

    def carga_atual(self) -> str | None:
        if self._um(f"SELECT to_regclass('{TABELA_CARGA}')") is None:
            return None
        return self._um(f"SELECT configuracao FROM {TABELA_CARGA} LIMIT 1")

    def carregar(self, ids, matriz, metadados, *, configuracao: str) -> dict:
        matriz = np.asarray(matriz, dtype=np.float32)
        self.dimensao = matriz.shape[1]
        self._executar(f"DROP TABLE IF EXISTS {TABELA_CARGA}, {TABELA}")
        self._executar(sql_criar_tabela(self.dimensao))
        inicio = time.perf_counter()
        with self.conexao.cursor() as cursor, cursor.copy(f"COPY {TABELA} (id, artigo, ordem, embedding) FROM STDIN") as copia:
            for i, m, vetor in zip(ids, metadados, matriz, strict=True):
                copia.write_row((i, m["artigo"], m["ordem"], literal_vetor(vetor)))
        tempo_carga = time.perf_counter() - inicio
        inicio = time.perf_counter()
        sql_indice = sql_criar_indice(self.config, self.dimensao)
        if sql_indice:
            self._executar(sql_indice)
        self._executar(f"ANALYZE {TABELA}")
        tempo_indice = time.perf_counter() - inicio
        self._executar(f"CREATE TABLE {TABELA_CARGA} (configuracao text NOT NULL, data timestamptz NOT NULL DEFAULT now())")
        self._executar(f"INSERT INTO {TABELA_CARGA} (configuracao) VALUES (%s)", (configuracao,))
        return {
            "banco": {
                "nome": "pgvector",
                "versao": self._um("SHOW server_version").split()[0],
                "extensao": self._um("SELECT extversion FROM pg_extension WHERE extname = 'vector'"),
                "imagem": imagem_do_compose("pgvector"),
                "cliente": self.cliente,
            },
            "indice": {
                "tipo": self.config.indice,
                "precisao": self.config.precisao,
                "distancia": "cosseno",
                "parametros": self._parametros_efetivos(matriz[0]),
            },
            "vetores": {"enviados": len(ids), "no_banco": self._um(f"SELECT count(*) FROM {TABELA}"), "no_grafo": None},
            "tempo_carga_s": round(tempo_carga, 3),
            "tempo_indice_s": round(tempo_indice, 3),
            "espaco_bytes": self._um(f"SELECT pg_total_relation_size('{TABELA}')"),
        }

    def _conferir_plano(self, vetor) -> str:
        plano = [linha[0] for linha in self._executar(sql_plano(self.config, self.dimensao), {"vetor": literal_vetor(vetor), "k": 100})]
        if not usa_o_indice(plano):
            raise ErroBanco(f"a consulta do pgvector não usa o índice {INDICE}: {plano[0].strip()}")
        self.plano_conferido = True
        return next(linha.strip() for linha in plano if INDICE in linha)

    def _parametros_efetivos(self, vetor) -> dict:
        if self.config.indice != "hnsw":
            return {}
        self._executar("CREATE EXTENSION IF NOT EXISTS pageinspect")
        meta = ler_metapagina(bytes(self._um(f"SELECT substring(get_raw_page('{INDICE}', 0) from 25 for 16)")))
        return {
            "m": meta["m"],
            "ef_construction": meta["ef_construction"],
            "ef_search": int(self._um("SHOW hnsw.ef_search")),
            "iterative_scan": self._um("SHOW hnsw.iterative_scan"),
            "forca_indice": self._um("SHOW enable_seqscan") == "off",
            "plano": self._conferir_plano(vetor),
        }

    def vizinhos(self, vetor, k: int) -> list[Achado]:
        if self.dimensao is None:
            self.dimensao = len(vetor)
        if not self.plano_conferido:
            self._conferir_plano(vetor)
        linhas = self._executar(sql_consulta(self.config, self.dimensao), {"vetor": literal_vetor(vetor), "k": k}).fetchall()
        return [Achado(i, float(score)) for i, score in linhas]

    def memoria_repouso_mb(self) -> float | None:
        time.sleep(ESPERA_MEMORIA_S)
        return memoria_do_conteiner("pgvector")

    def fechar(self) -> None:
        if self.conexao is not None:
            self.conexao.close()
            self.conexao = None


def criar(config: ConfigBanco) -> Pgvector:
    return Pgvector(config)
