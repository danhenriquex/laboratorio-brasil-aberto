"""Mede as três formas de transformar com os mesmos arquivos (E9 research.md R16; E11 R8).

    uv run python scripts/medir_transformacoes.py --anos 2023-2024 --repeticoes 3 --dados dados/medicoes

- Baixa da CVM os anos e o cadastro que ainda não estão em `<dados>/arquivos` (rede de verdade: é um script, não um
  teste) e extrai os CSVs uma vez, fora da medição.
- Constrói a base com cada forma, `--repeticoes` vezes. Cada construção roda num processo próprio, para que a memória
  máxima (`resource.getrusage`) seja só dela: `RUSAGE_SELF` desse processo para o pandas e o polars (que usa
  threads, não subprocessos) e `RUSAGE_CHILDREN` (os subprocessos do dbt) para o dbt.
- Compara a base de cada forma com a da pandas, bit a bit, como o teste de paridade.
- Conta as linhas das regras de cada forma, sem comentários, docstrings nem linhas vazias.
- Grava tudo num JSON (por padrão `<dados>/medicoes-<data>.json`).
"""

from __future__ import annotations

import argparse
import ast
import asyncio
import io
import json
import os
import platform
import re
import resource
import statistics
import subprocess
import sys
import time
import tokenize
from dataclasses import asdict
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FORMAS = ("pandas", "dbt", "polars")
ETAPAS = ("transformacao_s", "verificacao_s", "total_s", "memoria_max_mb")


# --- linhas de código das regras ---


def linhas_python(texto: str) -> int:
    """Linhas com código Python: sem comentários, docstrings nem linhas vazias."""
    docstrings: set[int] = set()
    for no in ast.walk(ast.parse(texto)):
        if isinstance(no, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and no.body:
            primeiro = no.body[0]
            if isinstance(primeiro, ast.Expr) and isinstance(primeiro.value, ast.Constant) and isinstance(primeiro.value.value, str):
                docstrings.update(range(primeiro.lineno, primeiro.end_lineno + 1))
    ignorados = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
                 tokenize.ENCODING, tokenize.ENDMARKER}
    com_codigo: set[int] = set()
    for token in tokenize.generate_tokens(io.StringIO(texto).readline):
        if token.type in ignorados:
            continue
        com_codigo.update(range(token.start[0], token.end[0] + 1))
    return len(com_codigo - docstrings)


def linhas_sql(texto: str) -> int:
    """Linhas de SQL e Jinja: sem comentários `--` nem `{# #}`, nem linhas vazias."""
    texto = re.sub(r"\{#.*?#\}", "", texto, flags=re.DOTALL)
    return sum(1 for linha in texto.splitlines() if linha.strip() and not linha.strip().startswith("--"))


def linhas_yaml(texto: str) -> int:
    return sum(1 for linha in texto.splitlines() if linha.strip() and not linha.strip().startswith("#"))


def linhas_de_codigo(raiz: Path = RAIZ) -> dict:
    """As regras de cada forma. Ficam de fora o catálogo (`catalogo.py` e a semente `termos.csv`, os mesmos dados em
    todas) e o código comum (leitura da base, `arquivos`, a chamada do subprocesso em `dbt_.py`). `tabelas.py` (a DDL)
    e `verificacoes.py` contam nas duas formas em Python que os usam; no dbt, os equivalentes são SQL e YAML."""
    projeto = raiz / "transformacao_dbt"
    sql = sum(linhas_sql(p.read_text(encoding="utf-8")) for p in sorted(projeto.rglob("*.sql"))
              if "target" not in p.parts)
    yaml = sum(linhas_yaml(p.read_text(encoding="utf-8")) for p in sorted(projeto.rglob("*.yml"))
               if "target" not in p.parts)
    pacote = raiz / "src" / "indicadores_cvm" / "transformacao"
    def python(*nomes: str) -> dict:
        contagem = {nome: linhas_python((pacote / nome).read_text(encoding="utf-8")) for nome in nomes}
        return {**contagem, "total": sum(contagem.values())}

    return {
        "dbt": {"sql": sql, "yaml": yaml, "total": sql + yaml},
        "pandas": python("pandas_.py", "tabelas.py", "verificacoes.py"),
        "polars": python("polars_.py", "tabelas.py", "verificacoes.py"),
    }


# --- uma construção, num processo próprio ---


def _megabytes(maxrss: int) -> float:
    """`ru_maxrss` vem em bytes no macOS e em KiB no Linux."""
    return round(maxrss / (1024 * 1024) if sys.platform == "darwin" else maxrss / 1024, 1)


def uma_construcao(pedido: dict) -> dict:
    from indicadores_cvm.fonte_cvm import Arquivo
    from indicadores_cvm.transformacao import construir
    from indicadores_cvm.transformacao.verificacoes import verificar

    brutos = {int(ano): Path(p) for ano, p in pedido["brutos"].items()}
    arquivos = {
        int(ano): Arquivo(**{**a, "caminho": Path(a["caminho"]),
                             "data_arquivo": a["data_arquivo"] and datetime.fromisoformat(a["data_arquivo"]),
                             "coletado_em": datetime.fromisoformat(a["coletado_em"])})
        for ano, a in pedido["arquivos"].items()
    }
    destino = Path(pedido["destino"])
    destino.unlink(missing_ok=True)
    inicio = time.perf_counter()
    construir(pedido["forma"], brutos, Path(pedido["cadastro"]), arquivos, destino)
    meio = time.perf_counter()
    verificacoes = verificar(destino, pedido["forma"])
    fim = time.perf_counter()
    proprio = _megabytes(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    filhos = _megabytes(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return {
        "transformacao_s": round(meio - inicio, 3),
        "verificacao_s": round(fim - meio, 3),
        "total_s": round(fim - inicio, 3),
        "memoria_max_mb": filhos if pedido["forma"] == "dbt" else proprio,
        "memoria_processo_mb": proprio,
        "memoria_subprocessos_mb": filhos,
        "verificacoes_com_falha": {v.teste: v.falhas for v in verificacoes if v.falhas},
    }


def _em_processo_proprio(pedido: dict) -> dict:
    resultado = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--uma-construcao"],
        input=json.dumps(pedido), capture_output=True, text=True, check=False,
    )
    if resultado.returncode != 0:
        raise RuntimeError(f"a construção com {pedido['forma']} falhou:\n{resultado.stderr[-3000:]}")
    return json.loads(resultado.stdout.strip().splitlines()[-1])


# --- a medição ---


def _serializar(arquivo) -> dict:
    dados = asdict(arquivo)
    dados["caminho"] = str(arquivo.caminho)
    dados["data_arquivo"] = arquivo.data_arquivo.isoformat() if arquivo.data_arquivo else None
    dados["coletado_em"] = arquivo.coletado_em.isoformat()
    return dados


def _resumo_dos_dados(base: Path) -> dict:
    import duckdb

    with duckdb.connect(str(base), read_only=True) as conexao:
        linhas = conexao.execute("select ano, empresas, documentos, linhas_lidas from arquivos order by ano").fetchall()
        entregues = conexao.execute("select count(*) from documentos where situacao = 'entregue'").fetchone()[0]
    return {
        "por_ano": [{"ano": a, "empresas": e, "documentos": d, "linhas_lidas": n} for a, e, d, n in linhas],
        "documentos_entregues": entregues,
    }


def medir(brutos: dict[int, Path], cadastro: Path, arquivos: dict, pasta: Path, repeticoes: int,
          formas: tuple[str, ...] = FORMAS) -> dict:
    pasta.mkdir(parents=True, exist_ok=True)
    resultado: dict = {"formas": {}}
    bases = {}
    for forma in formas:
        rodadas = []
        for _ in range(repeticoes):
            destino = pasta / f"medicao-{forma}.duckdb"
            rodadas.append(_em_processo_proprio({
                "forma": forma,
                "brutos": {str(a): str(p) for a, p in brutos.items()},
                "cadastro": str(cadastro),
                "arquivos": {str(a): _serializar(x) for a, x in arquivos.items()},
                "destino": str(destino),
            }))
            bases[forma] = destino
        resultado["formas"][forma] = {
            "repeticoes": rodadas,
            "mediana": {e: statistics.median(r[e] for r in rodadas) for e in ETAPAS},
        }
    if "pandas" in bases and len(bases) > 1:
        resultado["paridade"] = comparar_com_pandas(bases)
    resultado["dados"] = _resumo_dos_dados(next(iter(bases.values())))
    resultado["linhas_de_codigo"] = linhas_de_codigo()
    return resultado


def comparar_com_pandas(bases: dict[str, Path]) -> dict:
    """Cada forma comparada com a base pandas; `identicas` só se nenhuma tiver diferença."""
    from indicadores_cvm.transformacao.comparar import diferencas

    paridade: dict = {}
    for forma, base in bases.items():
        if forma == "pandas":
            continue
        achadas = diferencas(bases["pandas"], base)
        paridade[forma] = {"identicas": not achadas, "diferencas": achadas[:50], "total_de_diferencas": len(achadas)}
    return {"identicas": all(p["identicas"] for p in paridade.values()), **paridade}


def _versoes() -> dict:
    import polars as pl

    return {
        "python": platform.python_version(),
        "plataforma": platform.platform(),
        "cpus": os.cpu_count(),
        **{pacote: metadata.version(pacote) for pacote in ("duckdb", "pandas", "dbt-core", "dbt-duckdb", "polars")},
        "polars_threads": pl.thread_pool_size(),
    }


# --- download e extração (fora da medição) ---


def _intervalo(texto: str) -> list[int]:
    inicio, _, fim = texto.partition("-")
    return list(range(int(inicio), int(fim or inicio) + 1))


async def _preparar(dados: Path, anos: list[int]):
    """Baixa o que falta e extrai. Um ano já baixado é reaproveitado (com o SHA-256 recalculado)."""
    import hashlib

    from indicadores_cvm.config import Configuracao
    from indicadores_cvm.fonte_cvm import Arquivo, FonteCVM
    from indicadores_cvm.relogio import RelogioSistema

    fonte = FonteCVM(Configuracao(dados=dados), RelogioSistema())

    def existente(ano, caminho, url):
        resumo = hashlib.sha256(caminho.read_bytes()).hexdigest()
        coletado = datetime.fromtimestamp(caminho.stat().st_mtime, UTC)
        return Arquivo(ano, url, caminho, resumo, None, coletado, coletado)

    arquivos = {}
    for ano in anos:
        caminho = fonte.pasta_arquivos / f"dfp_cia_aberta_{ano}.zip"
        if caminho.exists():
            arquivos[ano] = existente(ano, caminho, fonte.url_do_ano(ano))
        else:
            print(f"baixando {ano}…", file=sys.stderr)
            arquivos[ano] = await fonte.baixar_ano(ano)
    caminho_cadastro = fonte.pasta_arquivos / "cad_cia_aberta.csv"
    cadastro = caminho_cadastro if caminho_cadastro.exists() else (await fonte.baixar_cadastro()).caminho
    brutos = {ano: fonte.extrair(a.caminho, ano, a.sha256) for ano, a in arquivos.items()}
    return brutos, cadastro, arquivos


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--anos", default="2023-2024", help="um ano (2024) ou um intervalo (2010-2025)")
    parser.add_argument("--repeticoes", type=int, default=3)
    parser.add_argument("--dados", type=Path, default=RAIZ / "dados" / "medicoes")
    parser.add_argument("--saida", type=Path, help="o JSON de resultado (padrão: <dados>/medicoes-<data>.json)")
    parser.add_argument("--uma-construcao", action="store_true", help=argparse.SUPPRESS)
    opcoes = parser.parse_args(argumentos)

    if opcoes.uma_construcao:
        print(json.dumps(uma_construcao(json.loads(sys.stdin.read()))))
        return 0

    anos = _intervalo(opcoes.anos)
    brutos, cadastro, arquivos = asyncio.run(_preparar(opcoes.dados, anos))
    resultado = {
        "gerado_em": datetime.now(UTC).isoformat(timespec="seconds"),
        "anos": anos,
        "repeticoes": opcoes.repeticoes,
        "ambiente": _versoes(),
        **medir(brutos, cadastro, arquivos, opcoes.dados / "bases", opcoes.repeticoes),
    }
    saida = opcoes.saida or opcoes.dados / f"medicoes-{datetime.now(UTC):%Y%m%d-%H%M%S}.json"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    for forma, medida in resultado["formas"].items():
        print(f"{forma}: {medida['mediana']}")
    print(f"paridade: {resultado.get('paridade', {}).get('identicas')}; resultado em {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
