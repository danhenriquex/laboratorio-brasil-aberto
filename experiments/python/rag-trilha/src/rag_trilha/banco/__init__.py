"""O banco de vetores do S1: a configuração do bloco `banco`, o protocolo e a fábrica (data-model "A configuração do banco").

A busca densa do R1 ao R3 roda em NumPy. Com o bloco `banco`, os mesmos vetores vão para um banco (pgvector, Qdrant ou
ChromaDB, em contêiner) e a busca pergunta a ele os vizinhos. Cada adaptador importa o seu cliente só ao conectar, e por
isso o resto do projeto, e os testes, não dependem dos clientes (research R8 do S1).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from typing import Protocol

import numpy as np
import yaml

from rag_trilha.busca import Achado

BANCOS = ("pgvector", "qdrant", "chroma")
INDICES = ("exato", "hnsw", "padrao")
PRECISOES_PGVECTOR = ("vector", "halfvec")
# Os parâmetros de busca que a configuração pode pedir; vazio = os padrões da versão instalada (T003 do S1).
PARAMETROS = {"pgvector": ("ef_search",), "qdrant": ("hnsw_ef",), "chroma": ("ef_search",)}
VIZINHOS = 100  # research R1 do S1: 100 dispositivos enchem os 30 artigos
ENDERECOS = {"pgvector": "127.0.0.1:5433", "qdrant": "127.0.0.1:6333", "chroma": "127.0.0.1:8000"}
COMPOSE = Path("bancos") / "compose.yaml"
DIR_CARGAS = Path("bancos") / "cargas"
ESQUEMA_CARGA = json.loads((Path(__file__).resolve().parents[1] / "esquemas" / "carga.schema.json").read_text(encoding="utf-8"))


class ErroBanco(Exception):
    def __init__(self, mensagem: str, saida: int = 2) -> None:
        super().__init__(mensagem)
        self.saida = saida


@dataclass(frozen=True)
class ConfigBanco:
    nome: str
    indice: str
    precisao: str
    parametros: dict = field(default_factory=dict)
    vizinhos: int = VIZINHOS


def _inteiro_positivo(valor) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def ler_banco(bloco: Mapping) -> ConfigBanco:
    """O bloco `banco` da busca densa, com as recusas do contrato (contracts/cli.md do S1)."""
    nome = bloco.get("nome")
    if nome not in BANCOS:
        raise ErroBanco(f"banco desconhecido: {nome}")
    indice = bloco.get("indice")
    if indice not in INDICES:
        raise ErroBanco(f"índice desconhecido: {indice}")
    precisao = bloco.get("precisao", "vector" if nome == "pgvector" else "float32")
    if nome == "pgvector":
        if precisao not in PRECISOES_PGVECTOR:
            raise ErroBanco("o pgvector guarda vector ou halfvec")
    elif precisao in PRECISOES_PGVECTOR:
        raise ErroBanco(f"a precisão {precisao} só existe no pgvector")
    elif precisao != "float32":
        raise ErroBanco(f"precisão desconhecida: {precisao}")
    if indice == "padrao" and nome != "qdrant":
        raise ErroBanco("o índice padrao só existe no qdrant")
    if indice == "exato" and nome == "chroma":
        raise ErroBanco("o chroma não tem busca exata")  # T003: nem a coleção nem a consulta oferecem
    if nome == "pgvector" and indice == "hnsw" and precisao != "halfvec":
        raise ErroBanco("o hnsw do pgvector só indexa 3072 dimensões em halfvec")  # T003: vector vai até 2000
    parametros = bloco.get("parametros") or {}
    if not isinstance(parametros, Mapping):
        raise ErroBanco("o banco precisa de parametros como mapa")
    for chave, valor in parametros.items():
        if chave not in PARAMETROS[nome]:
            raise ErroBanco(f"o banco {nome} não conhece o parâmetro {chave}")
        if not _inteiro_positivo(valor):
            raise ErroBanco(f"o parâmetro {chave} precisa ser inteiro maior que 0")
        if indice == "exato":
            raise ErroBanco(f"o parâmetro {chave} só vale num índice aproximado")
    vizinhos = bloco.get("vizinhos", VIZINHOS)
    if not _inteiro_positivo(vizinhos):
        raise ErroBanco("o banco precisa de vizinhos inteiro maior que 0")
    return ConfigBanco(nome, indice, precisao, dict(parametros), vizinhos)


def mensagem_desligado(nome: str) -> str:
    return f"banco {nome} não responde em {ENDERECOS[nome]}; suba com docker compose -f {COMPOSE} --profile {nome} up -d"


class Banco(Protocol):
    """O que a carga e a rodada pedem de um banco. A carga devolve o registro do contracts/carga.schema.json do S1,
    sem `configuracao`, `versao_corpus`, `memoria_repouso_mb` e `data`, que a linha de comando preenche."""

    nome: str

    def conectar(self) -> None:
        """Abre a conexão; banco desligado levanta `ErroBanco` com a `mensagem_desligado`."""

    def carga_atual(self) -> str | None:
        """O nome da configuração cuja carga está no banco, ou None."""

    def carregar(self, ids: list[str], matriz: np.ndarray, metadados: list[dict], *, configuracao: str, fonte: dict | None = None) -> dict:
        """Apaga o que houver, envia os vetores com os metadados (artigo, ordem, alteracoes) e monta o índice até ficar pronto.
        A `fonte` (a versão do corpus) vai para a tabela que o pgvector junta à busca; os outros a ignoram."""

    def vizinhos(self, vetor: np.ndarray, k: int) -> list[Achado]:
        """Os k vizinhos mais próximos por cosseno, do mais perto ao mais longe."""

    # --- US2: o filtro, o tempo dentro do banco e a junção (research R6 e R7) ---

    def variantes_do_filtro(self) -> list[str]:
        """Os modos de varredura do filtro que valem a pena medir; ["padrao"] quando o banco só tem um."""

    def consulta_filtrada(self, lei: str) -> str:
        """O texto da consulta filtrada, para o registro (como se escreve o filtro neste banco)."""

    def vizinhos_filtrados(self, vetor: np.ndarray, k: int, lei: str, variante: str = "padrao") -> list[Achado]:
        """Os k vizinhos só entre os dispositivos que a `lei` alterou."""

    def latencia_no_banco(self, vetor: np.ndarray, k: int) -> float | None:
        """O tempo da consulta medido pelo próprio banco, em ms; None quando o banco não informa."""

    def consulta_com_fonte(self) -> str | None:
        """O texto da consulta que junta os vizinhos à fonte; None quando o banco não junta."""

    def vizinhos_com_fonte(self, vetor: np.ndarray, k: int) -> list[dict] | None:
        """Os vizinhos com norma, versão e data da cópia numa consulta só; None quando o banco não junta."""

    def memoria_repouso_mb(self) -> float | None:
        """A memória do contêiner com o banco carregado e parado."""

    def fechar(self) -> None:
        """Fecha a conexão."""


def criar_banco(config: ConfigBanco) -> Banco:
    """O adaptador real; o módulo de cada banco é importado só aqui (e o cliente, só ao conectar)."""
    try:
        modulo = import_module(f"rag_trilha.banco.{config.nome}")
    except ModuleNotFoundError as erro:
        if erro.name == f"rag_trilha.banco.{config.nome}":
            raise ErroBanco(f"o banco {config.nome} ainda não tem adaptador") from None
        raise
    return modulo.criar(config)


def imagem_do_compose(servico: str, compose: Path = COMPOSE) -> str:
    """A imagem do serviço, com o digest, como está fixada no compose do S1."""
    servicos = (yaml.safe_load(compose.read_text(encoding="utf-8")) or {}).get("services") or {}
    if servico not in servicos:
        raise ErroBanco(f"o {compose} não tem o serviço {servico}")
    return servicos[servico]["image"]


def ler_carga(nome_configuracao: str, dir_cargas: Path = DIR_CARGAS) -> dict | None:
    caminho = dir_cargas / f"{nome_configuracao}.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else None
