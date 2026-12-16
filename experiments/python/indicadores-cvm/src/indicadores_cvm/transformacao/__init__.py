"""As três formas de transformar os arquivos da CVM nas tabelas finais (E9 research.md R2; E11 research.md R2).

`pandas`, `dbt` e `polars` recebem os mesmos arquivos e escrevem exatamente as mesmas tabelas, com os mesmos tipos.
Depois de qualquer uma, `construir` acrescenta a tabela `arquivos` (procedência, igual nas três formas).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from indicadores_cvm.fonte_cvm import MEMBROS, Arquivo

DEMONSTRACOES = tuple(m for m in MEMBROS if "_con_" in m or "_ind_" in m)


@dataclass(frozen=True)
class Verificacao:
    teste: str
    severidade: str  # erro ou aviso
    falhas: int


def transformar(forma: str, brutos: dict[int, Path], cadastro: Path, destino: Path) -> list[Verificacao]:
    if forma == "pandas":
        from indicadores_cvm.transformacao import pandas_

        return pandas_.transformar(brutos, cadastro, destino)
    if forma == "dbt":
        from indicadores_cvm.transformacao import dbt_

        dbt_.transformar(brutos, cadastro, destino)
        return []
    if forma == "polars":
        from indicadores_cvm.transformacao import polars_

        return polars_.transformar(brutos, cadastro, destino)
    raise ValueError(f"forma de transformação desconhecida: {forma!r}")


def _linhas_lidas(pasta: Path, ano: int) -> int:
    total = 0
    for modelo in DEMONSTRACOES:
        caminho = pasta / modelo.format(ano=ano)
        if caminho.exists():
            with caminho.open("rb") as arquivo:
                total += max(sum(1 for _ in arquivo) - 1, 0)
    return total


def gravar_arquivos(destino: Path, brutos: dict[int, Path], arquivos: dict[int, Arquivo]) -> None:
    """Uma linha por ano carregado: de onde veio, quando, e quantas empresas, documentos e linhas."""
    with duckdb.connect(str(destino)) as conexao:
        conexao.execute("""
            create or replace table arquivos (
                ano integer primary key, url varchar, sha256 varchar, etag varchar,
                data_arquivo timestamp, coletado_em timestamp,
                empresas integer, documentos integer, linhas_lidas integer
            )
        """)
        for ano in sorted(arquivos):
            arquivo = arquivos[ano]
            empresas, documentos = conexao.execute(
                "select count(distinct codigo_cvm), count(*) from documentos where ano = ?", [ano]
            ).fetchone()
            conexao.execute(
                "insert into arquivos values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    ano,
                    arquivo.url,
                    arquivo.sha256,
                    arquivo.etag,
                    _sem_fuso(arquivo.data_arquivo),
                    _sem_fuso(arquivo.coletado_em),
                    empresas,
                    documentos,
                    _linhas_lidas(brutos[ano], ano),
                ],
            )


def _sem_fuso(instante: datetime | None) -> datetime | None:
    """TIMESTAMP guarda o instante em UTC, sem fuso."""
    return None if instante is None else instante.astimezone(UTC).replace(tzinfo=None)


def construir(
    forma: str, brutos: dict[int, Path], cadastro: Path, arquivos: dict[int, Arquivo], destino: Path
) -> list[Verificacao]:
    destino.parent.mkdir(parents=True, exist_ok=True)
    verificacoes = transformar(forma, brutos, cadastro, destino)
    gravar_arquivos(destino, brutos, arquivos)
    return verificacoes


def gravar_construcao(destino: Path, forma: str, carregada_em: datetime) -> None:
    """Qual forma produziu a base e quando ela foi trocada (para o `GET /v1/base`)."""
    with duckdb.connect(str(destino)) as conexao:
        conexao.execute("create or replace table construcao (transformacao varchar, carregada_em timestamp)")
        conexao.execute("insert into construcao values (?, ?)", [forma, _sem_fuso(carregada_em)])
