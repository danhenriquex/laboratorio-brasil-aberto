"""Linha de comando `rag-trilha` (contrato em specs/014-rag-conjunto-avaliacao/contracts/cli.md)."""

from __future__ import annotations

import argparse
import sys


def _montar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rag-trilha", description="Conjunto de avaliação e medição da trilha de RAG.")
    sub = parser.add_subparsers(dest="comando", required=True)

    sub.add_parser("corpus", help="obtém e confere a cópia da versão do corpus")
    sub.add_parser("conferir", help="valida o conjunto contra o schema e o corpus")
    sub.add_parser("revisar", help="gera conjunto/revisao.md para quem estuda")
    aprovar = sub.add_parser("aprovar", help="marca perguntas como conferidas")
    aprovar.add_argument("ids", nargs="+")
    aprovar.add_argument("--por", required=True)
    indexar = sub.add_parser("indexar", help="calcula os vetores do corpus para a configuração")
    indexar.add_argument("configuracao")
    rodar = sub.add_parser("rodar", help="roda a configuração sobre as perguntas aprovadas")
    rodar.add_argument("configuracao")
    rodar.add_argument("--so-busca", action="store_true")
    comparar = sub.add_parser("comparar", help="compara duas rodadas pergunta a pergunta")
    comparar.add_argument("rodada_a")
    comparar.add_argument("rodada_b")
    amostra = sub.add_parser("amostra", help="gera amostra.md para o julgamento de quem estuda")
    amostra.add_argument("rodada")
    amostra.add_argument("--n", type=int, default=20)
    amostra.add_argument("--semente", type=int, default=14)
    concordancia = sub.add_parser("concordancia", help="acordo entre quem estuda e o juiz")
    concordancia.add_argument("rodada")
    sub.add_parser("orcamento", help="mostra o gasto acumulado e o teto")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _montar_parser().parse_args(argv)
    print(f"rag-trilha {args.comando}: ainda não implementado", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
