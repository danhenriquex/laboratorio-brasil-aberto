"""Linha de comando `rag-trilha` (contrato em specs/014-rag-conjunto-avaliacao/contracts/cli.md)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from datetime import date

from rag_trilha.config import Configuracao
from rag_trilha.conjunto import (
    Conjunto,
    ErroConjunto,
    aprovar,
    conferir_contra_corpus,
    contagens,
    gerar_revisao,
    ler_conjunto,
)
from rag_trilha.corpus import VERSAO, Corpus, ErroCorpus, carregar_corpus, conferir_sha256, ler_corpus, obter_copia

ARQUIVO_CONJUNTO = Path("conjunto") / "perguntas.yaml"
ARQUIVO_REVISAO = Path("conjunto") / "revisao.md"


class ErroComando(Exception):
    def __init__(self, mensagem: str, saida: int = 2) -> None:
        super().__init__(mensagem)
        self.saida = saida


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


def _cabecalho_do_conjunto() -> dict | None:
    """O bloco `corpus` do conjunto, se o conjunto já existir."""
    if not ARQUIVO_CONJUNTO.is_file():
        return None
    dados = yaml.safe_load(ARQUIVO_CONJUNTO.read_text(encoding="utf-8")) or {}
    return dados.get("corpus")


def _corpus(config: Configuracao, _args) -> int:
    cabecalho = _cabecalho_do_conjunto()
    versao = (cabecalho or {}).get("versao") or VERSAO
    conteudo, origem = obter_copia(versao, dir_dados=config.dir_dados, dir_e10=config.dir_e10)
    if cabecalho and cabecalho.get("sha256") is not None:
        conferir_sha256(conteudo, str(cabecalho["sha256"]))
    corpus = ler_corpus(conteudo, versao)
    print(f"versão: {corpus.versao}")
    print(f"SHA-256: {corpus.sha256}")
    print(f"cópia: {origem}")
    print(f"{len(corpus.ids)} dispositivos, {len(corpus.trechos)} trechos (nós com texto)")
    for nivel in sorted(corpus.contagem_dispositivos):
        print(f"  {nivel}: {corpus.contagem_dispositivos[nivel]} dispositivos, {corpus.contagem_trechos[nivel]} trechos")
    if cabecalho is None:
        print("sem conjunto: o SHA-256 acima vai para o cabeçalho de conjunto/perguntas.yaml")
    return 0


def _conjunto_conferido(config: Configuracao) -> tuple[Conjunto, Corpus]:
    if not ARQUIVO_CONJUNTO.is_file():
        raise ErroComando(f"não encontrei {ARQUIVO_CONJUNTO}; rode os comandos em experiments/python/rag-trilha")
    conjunto = ler_conjunto(ARQUIVO_CONJUNTO)
    corpus = carregar_corpus(
        conjunto.corpus["versao"],
        dir_dados=config.dir_dados,
        dir_e10=config.dir_e10,
        sha256_esperado=conjunto.corpus["sha256"],
    )
    conferir_contra_corpus(conjunto, corpus)
    return conjunto, corpus


def _conferir(config: Configuracao, _args) -> int:
    conjunto, corpus = _conjunto_conferido(config)
    resumo = contagens(conjunto)
    print(f"conjunto versão {conjunto.versao}; corpus {corpus.versao} (SHA-256 conferido); todas as marcações existem")
    print(f"{resumo.total} perguntas, {resumo.aprovadas} aprovadas, faltam aprovar {len(resumo.faltam_aprovar)}")
    print("por tipo:")
    for tipo, n in resumo.por_tipo.items():
        print(f"  {tipo}: {n}")
    print(f"grupos de variação: {len(resumo.grupos)}")
    for grupo, ids in resumo.grupos.items():
        print(f"  {grupo}: {', '.join(ids)}")
    if resumo.sem_essenciais:
        print(f"fora das métricas de busca (sem essenciais): {', '.join(resumo.sem_essenciais)}")
    if resumo.faltam_aprovar:
        print(f"a aprovar: {', '.join(resumo.faltam_aprovar)}")
    return 0


def _revisar(config: Configuracao, _args) -> int:
    conjunto, corpus = _conjunto_conferido(config)
    ARQUIVO_REVISAO.write_text(gerar_revisao(conjunto, corpus), encoding="utf-8")
    print(f"revisão gravada em {ARQUIVO_REVISAO} ({len(conjunto.perguntas)} perguntas)")
    return 0


def _aprovar(config: Configuracao, args) -> int:
    _conjunto_conferido(config)
    aprovadas = aprovar(ARQUIVO_CONJUNTO, args.ids, por=args.por, hoje=date.today())
    conjunto = ler_conjunto(ARQUIVO_CONJUNTO)
    print(f"aprovadas por {args.por}: {', '.join(aprovadas)}; conjunto versão {conjunto.versao}")
    return 0


COMANDOS = {"corpus": _corpus, "conferir": _conferir, "revisar": _revisar, "aprovar": _aprovar}


def main(argv: list[str] | None = None) -> int:
    args = _montar_parser().parse_args(argv)
    comando = COMANDOS.get(args.comando)
    if comando is None:
        print(f"rag-trilha {args.comando}: ainda não implementado", file=sys.stderr)
        return 1
    try:
        return comando(Configuracao.carregar(), args)
    except (ErroCorpus, ErroConjunto, ErroComando) as erro:
        print(str(erro), file=sys.stderr)
        return erro.saida
    except ValueError as erro:
        print(str(erro), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
