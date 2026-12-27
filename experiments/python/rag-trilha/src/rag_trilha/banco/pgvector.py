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
- **O filtro (US2, research R7):** `WHERE alteracoes @> ARRAY[lei]`, no HNSW com e sem a varredura iterativa
  (`hnsw.iterative_scan` em `strict_order`, o padrão da 1.0, e em `off`).
- **A junção (FR-011):** cada trecho aponta a linha da tabela `fonte` (norma, versão do corpus e data da cópia), e uma
  consulta só devolve os vizinhos com a fonte: os vizinhos numa subconsulta, para o índice continuar no plano.
- **O tempo dentro do banco:** o `Execution Time` do `EXPLAIN (ANALYZE)` da mesma consulta.

O SQL sai de funções puras, testadas sem banco. O `psycopg` só é importado ao conectar.
"""

from __future__ import annotations

import re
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

TABELA, TABELA_CARGA, TABELA_FONTE, INDICE = "trechos", "carga", "fonte", "trechos_hnsw"
FILTRO = "WHERE alteracoes @> ARRAY[%(lei)s]::text[]"
NORMA = "Código de Trânsito Brasileiro (Lei nº 9.503/1997)"
_EXECUCAO = re.compile(r"Execution Time: ([\d.]+) ms")
LOTE = 200
PRAZO_CONSULTA = "30s"
ESPERA_MEMORIA_S = 10


def _tipo(precisao: str, dimensao: int) -> str:
    return f"{precisao}({dimensao})"


def sql_criar_tabela(dimensao: int) -> str:
    return (
        f"CREATE TABLE {TABELA} (id text PRIMARY KEY, artigo text NOT NULL, ordem integer NOT NULL, "
        f"alteracoes text[] NOT NULL DEFAULT '{{}}', fonte_id integer NOT NULL DEFAULT 1, "
        f"embedding {_tipo('vector', dimensao)} NOT NULL)"
    )


def sql_criar_fonte() -> str:
    return (
        f"CREATE TABLE {TABELA_FONTE} (id integer PRIMARY KEY, norma text NOT NULL, versao text NOT NULL, "
        "copiada_em timestamptz NOT NULL)"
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


def sql_consulta_filtrada(config: ConfigBanco, dimensao: int) -> str:
    """A mesma consulta, só entre os trechos que a lei em `%(lei)s` alterou."""
    return sql_consulta(config, dimensao).replace(" ORDER BY ", f" {FILTRO} ORDER BY ", 1)


def variantes_do_filtro(config: ConfigBanco) -> list[str]:
    """No HNSW, o filtro roda com a varredura iterativa (o padrão) e sem ela; na exata, não há o que variar."""
    return ["strict_order", "off"] if config.indice == "hnsw" else ["padrao"]


def sql_variante(variante: str) -> str | None:
    return None if variante == "padrao" else f"SET hnsw.iterative_scan = {variante}"


def sql_consulta_com_fonte(config: ConfigBanco, dimensao: int) -> str:
    vizinhos = sql_consulta(config, dimensao).replace("SELECT id,", "SELECT id, fonte_id,", 1)
    return (
        f"SELECT v.id, v.score, f.norma, f.versao, f.copiada_em FROM ({vizinhos}) v "
        f"JOIN {TABELA_FONTE} f ON f.id = v.fonte_id ORDER BY v.score DESC"
    )


def tempo_do_explain(plano: list[str]) -> float | None:
    """O `Execution Time` do `EXPLAIN (ANALYZE)`, em ms."""
    for linha in plano:
        achado = _EXECUCAO.search(linha)
        if achado:
            return float(achado.group(1))
    return None


def literal_lista(valores) -> str:
    """O array do Postgres no texto do COPY; as leis são só letras minúsculas, números e hífen."""
    return "{" + ",".join(valores) + "}"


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
        self.planos_conferidos: set[str] = set()  # as consultas do filtro e da junção cujo plano já passou pelo índice
        self.variante = "padrao"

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

    def carregar(self, ids, matriz, metadados, *, configuracao: str, fonte: dict | None = None) -> dict:
        # o prazo de 30 s é das consultas; a carga do sintético (T017) passa dele no COPY e no CREATE INDEX
        self._executar("SET statement_timeout = 0")
        avisos: list[str] = []

        def guardar(aviso) -> None:
            if not aviso.message_primary.endswith("skipping"):  # o DROP IF EXISTS de uma tabela que não havia
                avisos.append(aviso.message_primary)

        self.conexao.add_notice_handler(guardar)
        try:
            return self._carregar(ids, matriz, metadados, configuracao=configuracao, fonte=fonte, avisos=avisos)
        finally:
            self.conexao.remove_notice_handler(guardar)
            self._executar(f"SET statement_timeout = '{PRAZO_CONSULTA}'")

    def _carregar(self, ids, matriz, metadados, *, configuracao: str, fonte: dict | None, avisos: list[str]) -> dict:
        matriz = np.asarray(matriz, dtype=np.float32)
        self.dimensao = matriz.shape[1]
        self._executar(f"DROP TABLE IF EXISTS {TABELA_CARGA}, {TABELA}, {TABELA_FONTE}")
        self._executar(sql_criar_fonte())
        self._executar(
            f"INSERT INTO {TABELA_FONTE} (id, norma, versao, copiada_em) VALUES (1, %s, %s, now())",
            (NORMA, (fonte or {}).get("versao", "desconhecida")),
        )
        self._executar(sql_criar_tabela(self.dimensao))
        inicio = time.perf_counter()
        colunas = "id, artigo, ordem, alteracoes, embedding"
        with self.conexao.cursor() as cursor, cursor.copy(f"COPY {TABELA} ({colunas}) FROM STDIN") as copia:
            for i, m, vetor in zip(ids, metadados, matriz, strict=True):
                copia.write_row((i, m["artigo"], m["ordem"], literal_lista(m.get("alteracoes", ())), literal_vetor(vetor)))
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
                "parametros": {**self._parametros_efetivos(matriz[0]), **({"avisos": list(avisos)} if avisos else {})},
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

    # --- US2: o filtro, o tempo dentro do banco e a junção ---

    def _conferir_plano_de(self, chave: str, sql: str, parametros: dict) -> None:
        """No hnsw, a consulta do filtro e a da junção também têm de passar pelo índice; confere uma vez por consulta."""
        if self.config.indice != "hnsw" or chave in self.planos_conferidos:
            return
        plano = [linha[0] for linha in self._executar("EXPLAIN (COSTS OFF) " + sql, parametros)]
        if not usa_o_indice(plano):
            raise ErroBanco(f"a consulta {chave} do pgvector não usa o índice {INDICE}: {plano[0].strip()}")
        self.planos_conferidos.add(chave)

    def variantes_do_filtro(self) -> list[str]:
        return variantes_do_filtro(self.config)

    def consulta_filtrada(self, lei: str) -> str:
        return sql_consulta_filtrada(self.config, self.dimensao or 3072).replace("%(lei)s", f"'{lei}'")

    def vizinhos_filtrados(self, vetor, k: int, lei: str, variante: str = "padrao") -> list[Achado]:
        if self.dimensao is None:
            self.dimensao = len(vetor)
        if variante != self.variante:  # o SET fica fora da consulta medida: só muda quando a variante muda
            ajuste = sql_variante(variante) or "RESET hnsw.iterative_scan"
            self._executar(ajuste)
            self.variante = variante
        sql = sql_consulta_filtrada(self.config, self.dimensao)
        parametros = {"vetor": literal_vetor(vetor), "k": k, "lei": lei}
        self._conferir_plano_de(f"filtro {variante}", sql, parametros)
        return [Achado(i, float(score)) for i, score in self._executar(sql, parametros).fetchall()]

    def latencia_no_banco(self, vetor, k: int) -> float | None:
        if self.dimensao is None:
            self.dimensao = len(vetor)
        sql = "EXPLAIN (ANALYZE) " + sql_consulta(self.config, self.dimensao)
        plano = [linha[0] for linha in self._executar(sql, {"vetor": literal_vetor(vetor), "k": k})]
        return tempo_do_explain(plano)

    def consulta_com_fonte(self) -> str | None:
        return sql_consulta_com_fonte(self.config, self.dimensao or 3072)

    def vizinhos_com_fonte(self, vetor, k: int) -> list[dict] | None:
        if self.dimensao is None:
            self.dimensao = len(vetor)
        sql = sql_consulta_com_fonte(self.config, self.dimensao)
        parametros = {"vetor": literal_vetor(vetor), "k": k}
        self._conferir_plano_de("junção", sql, parametros)
        return [
            {"id": i, "score": float(score), "norma": norma, "versao": versao, "copiada_em": copiada_em.isoformat()}
            for i, score, norma, versao, copiada_em in self._executar(sql, parametros).fetchall()
        ]

    def memoria_repouso_mb(self) -> float | None:
        time.sleep(ESPERA_MEMORIA_S)
        return memoria_do_conteiner("pgvector")

    def fechar(self) -> None:
        if self.conexao is not None:
            self.conexao.close()
            self.conexao = None


def criar(config: ConfigBanco) -> Pgvector:
    return Pgvector(config)
