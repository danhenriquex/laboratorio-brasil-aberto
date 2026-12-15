"""Forma `dbt`: roda o projeto `transformacao_dbt/` em subprocesso (research.md R2, R4).

- A transformação roda `dbt build` sem os testes: a semente das contas, os modelos e as tabelas finais.
- A verificação roda `dbt test` e lê o `run_results.json` (estado e falhas de cada teste) e o `manifest.json`
  (a severidade), e grava a tabela `verificacoes` como a forma pandas.

O subprocesso, e não o `dbtRunner`, porque a conexão do dbt-duckdb fica aberta no mesmo processo e impede o serviço de
abrir a base só leitura (R4). Os arquivos do dbt (target e logs) ficam numa pasta ao lado da base, apagada no fim.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb

from indicadores_cvm.transformacao import DEMONSTRACOES, Verificacao
from indicadores_cvm.fonte_cvm import INDICE

PROJETO = Path(__file__).resolve().parents[3] / "transformacao_dbt"
SEVERIDADES = {"error": "erro", "warn": "aviso"}
LINHAS_DO_LOG = 30


class ErroDbt(RuntimeError):
    """O dbt não terminou a tarefa; a mensagem traz o fim do log."""


def _executavel() -> str:
    """O `dbt` do mesmo ambiente do serviço."""
    vizinho = Path(sys.executable).with_name("dbt")
    return str(vizinho) if vizinho.exists() else (shutil.which("dbt") or "dbt")


def pasta_de_trabalho(destino: Path) -> Path:
    return destino.with_name(destino.name + ".dbt")


def _rodar(acao: str, variaveis: dict, destino: Path, projeto: Path, extras: tuple[str, ...] = ()):
    trabalho = pasta_de_trabalho(destino)
    argumentos = [
        _executavel(), acao,
        "--project-dir", str(projeto),
        "--profiles-dir", str(projeto),
        "--target-path", str(trabalho / "target"),
        "--log-path", str(trabalho / "logs"),
        "--vars", json.dumps(variaveis, ensure_ascii=False),
        *extras,
    ]
    ambiente = {**os.environ, "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
    return subprocess.run(argumentos, capture_output=True, text=True, env=ambiente, cwd=projeto, check=False)


def _fim_do_log(resultado) -> str:
    linhas = (resultado.stdout + resultado.stderr).strip().splitlines()
    return "\n".join(linhas[-LINHAS_DO_LOG:])


def _apagar_base(destino: Path) -> None:
    destino.unlink(missing_ok=True)
    destino.with_name(destino.name + ".wal").unlink(missing_ok=True)


def variaveis_da_transformacao(brutos: dict[int, Path], cadastro: Path, destino: Path) -> dict:
    """Os caminhos dos CSVs extraídos de cada ano, só os que existem, como a forma pandas os lê."""
    indices, demonstracoes = [], []
    for ano in sorted(brutos):
        pasta = brutos[ano]
        indices.append({"ano": ano, "caminho": str(pasta / INDICE.format(ano=ano))})
        for modelo in DEMONSTRACOES:
            caminho = pasta / modelo.format(ano=ano)
            if caminho.exists():
                # dfp_cia_aberta_{grupo}_{tipo}_{ano}.csv
                _, _, _, grupo, tipo, _ = caminho.stem.split("_")
                demonstracoes.append({"ano": ano, "grupo": grupo, "tipo": tipo, "caminho": str(caminho)})
    return {"destino": str(destino), "cadastro": str(cadastro), "indices": indices, "demonstracoes": demonstracoes}


def transformar(brutos: dict[int, Path], cadastro: Path, destino: Path, projeto: Path = PROJETO) -> None:
    """Escreve as tabelas finais em `destino`. Se o dbt falhar, não deixa base nem pasta de trabalho."""
    try:
        resultado = _rodar(
            "build", variaveis_da_transformacao(brutos, cadastro, destino), destino, projeto,
            ("--exclude-resource-type", "test"),
        )
        if resultado.returncode != 0:
            raise ErroDbt(f"dbt build falhou (código {resultado.returncode}):\n{_fim_do_log(resultado)}")
        with duckdb.connect(str(destino)) as conexao:
            # como na forma pandas: a tabela existe vazia até a etapa de verificação
            conexao.execute(
                "create table if not exists verificacoes (teste varchar primary key, severidade varchar, falhas integer)"
            )
    except BaseException:
        _apagar_base(destino)
        raise
    finally:
        shutil.rmtree(pasta_de_trabalho(destino), ignore_errors=True)


def ler_verificacoes(alvo: Path) -> list[Verificacao]:
    """Os testes do `run_results.json`, com a severidade do `manifest.json`. Um teste que não rodou é um erro."""
    resultados = json.loads((alvo / "run_results.json").read_text(encoding="utf-8"))["results"]
    nos = json.loads((alvo / "manifest.json").read_text(encoding="utf-8"))["nodes"]
    verificacoes = []
    for resultado in resultados:
        identificador = resultado["unique_id"]
        if not identificador.startswith("test."):
            continue
        no = nos[identificador]
        if resultado["status"] not in ("pass", "fail", "warn"):
            raise ErroDbt(f"o teste {no['name']} não rodou ({resultado['status']}): {resultado.get('message')}")
        severidade = SEVERIDADES[str(no["config"].get("severity", "error")).lower()]
        verificacoes.append(Verificacao(no["name"], severidade, int(resultado.get("failures") or 0)))
    return sorted(verificacoes, key=lambda v: v.teste)


def verificar(destino: Path, projeto: Path = PROJETO) -> list[Verificacao]:
    """Roda os testes do projeto na base `destino` e grava o resultado na tabela `verificacoes`."""
    from indicadores_cvm.transformacao.verificacoes import gravar

    try:
        resultado = _rodar("test", {"destino": str(destino)}, destino, projeto)
        alvo = pasta_de_trabalho(destino) / "target"
        if not (alvo / "run_results.json").exists():
            raise ErroDbt(f"dbt test falhou (código {resultado.returncode}):\n{_fim_do_log(resultado)}")
        verificacoes = ler_verificacoes(alvo)
    finally:
        shutil.rmtree(pasta_de_trabalho(destino), ignore_errors=True)
    gravar(destino, verificacoes)
    return verificacoes
