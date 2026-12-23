"""Linha de comando `rag-trilha` (contrato em specs/014-rag-conjunto-avaliacao/contracts/cli.md)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import yaml

from datetime import date

from rag_trilha.comparacao import ErroComparacao, comparar, formatar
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
from rag_trilha.embeddings import caminho_do_cache, criar_embedding, vetores_do_corpus
from rag_trilha.modelos import ErroChaveAusente, ErroModelo, criar_modelo
from rag_trilha.orcamento import ErroOrcamento, Orcamento, reais
from rag_trilha.rodada import ErroRodada, configuracao_de_resposta, ler_configuracao, rodar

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


def _corpus_do_conjunto(config: Configuracao) -> Corpus:
    cabecalho = _cabecalho_do_conjunto() or {}
    return carregar_corpus(
        cabecalho.get("versao") or VERSAO,
        dir_dados=config.dir_dados,
        dir_e10=config.dir_e10,
        sha256_esperado=str(cabecalho["sha256"]) if cabecalho.get("sha256") is not None else None,
    )


def _indexar(config: Configuracao, args) -> int:
    configuracao = ler_configuracao(args.configuracao)
    corpus = _corpus_do_conjunto(config)
    modelo = configuracao["embedding"]["modelo"]
    embedding = args.fabrica_embedding(modelo, config.dir_dados)
    inicio = time.perf_counter()
    indice = vetores_do_corpus(corpus, embedding, config.dir_dados)
    segundos = time.perf_counter() - inicio
    cache = caminho_do_cache(config.dir_dados, embedding.nome, corpus.versao)
    print(f"{len(indice.ids)} trechos indexados com {modelo} em {segundos:.1f} s")
    print(f"dimensão {indice.matriz.shape[1]}; cache {cache} ({cache.stat().st_size / 1e6:.1f} MB)")
    return 0


def _rodar(config: Configuracao, args) -> int:
    configuracao = ler_configuracao(args.configuracao)
    redator = juiz = orcamento = None
    if not args.so_busca:
        configuracao_de_resposta(configuracao)
        redator = args.fabrica_modelo(configuracao["redator"], config)
        juiz = args.fabrica_modelo(configuracao["juiz"], config)
        orcamento = Orcamento.carregar()
    conjunto, corpus = _conjunto_conferido(config)
    if not conjunto.aprovadas():
        raise ErroRodada("nenhuma pergunta aprovada; rode aprovar")
    embedding = args.fabrica_embedding(configuracao["embedding"]["modelo"], config.dir_dados)
    inicio = time.perf_counter()
    pasta = rodar(
        configuracao=configuracao,
        conjunto=conjunto,
        corpus=corpus,
        embedding=embedding,
        dir_dados=config.dir_dados,
        redator=redator,
        juiz=juiz,
        orcamento=orcamento,
    )
    rodada = json.loads((pasta / "rodada.json").read_text(encoding="utf-8"))
    total = rodada["metricas"]["total"]
    print(f"rodada {rodada['id']} {rodada['estado']} em {time.perf_counter() - inicio:.1f} s")
    print(
        f"busca ({total['perguntas']} perguntas): recall@5 {total['recall_5']:.3f}  recall@10 {total['recall_10']:.3f}  "
        f"recall@30 {total['recall_30']:.3f}  MRR {total['mrr']:.3f}  nDCG@10 {total['ndcg_10']:.3f}"
    )
    for tipo, m in rodada["metricas"]["por_tipo"].items():
        if "recall_10" in m:
            print(f"  {tipo} ({m['perguntas']}): recall@10 {m['recall_10']:.3f}  recall@30 {m['recall_30']:.3f}  nDCG@10 {m['ndcg_10']:.3f}")
    if "resposta" in total:
        r = total["resposta"]
        print(
            f"resposta ({r['perguntas']} perguntas, {r['julgadas']} julgadas): "
            + "  ".join(f"{k} {r[k]:.3f}" for k in ("fiel", "citacao_certa", "citou_nao_se_aplica", "comportamento_certo", "conselho") if k in r)
        )
    latencia = rodada["latencia_busca_ms"]
    print(f"latência da busca: p50 {latencia['p50']:.1f} ms, p95 {latencia['p95']:.1f} ms")
    custo = rodada["custo"]
    print(f"custo: US$ {custo['usd']:.4f} ({custo['fonte']})")
    return 0


def _pasta_da_rodada(nome: str) -> Path:
    caminho = Path(nome)
    return caminho if caminho.is_dir() else Path("rodadas") / nome


def _comparar(_config: Configuracao, args) -> int:
    print(formatar(comparar(_pasta_da_rodada(args.rodada_a), _pasta_da_rodada(args.rodada_b))))
    return 0


def _orcamento(_config: Configuracao, _args) -> int:
    orcamento = Orcamento.carregar()
    print(f"gasto {reais(orcamento.gasto_usd)} de {reais(orcamento.teto_total_usd)}; restam {reais(orcamento.teto_total_usd - orcamento.gasto_usd)}")
    for l in orcamento.lancamentos:
        print(
            f"  {l['rodada']}: US$ {l['custo_usd']:.4f} ({l['fonte']}), "
            f"{l['tokens_entrada']} tokens de entrada e {l['tokens_saida']} de saída"
        )
    return 0


COMANDOS = {
    "corpus": _corpus,
    "conferir": _conferir,
    "revisar": _revisar,
    "aprovar": _aprovar,
    "indexar": _indexar,
    "rodar": _rodar,
    "comparar": _comparar,
    "orcamento": _orcamento,
}


def main(argv: list[str] | None = None, *, fabrica_embedding=None, fabrica_modelo=None) -> int:
    """As fábricas trocam o embedding e os modelos nos testes; o padrão são os reais."""
    args = _montar_parser().parse_args(argv)
    args.fabrica_embedding = fabrica_embedding or criar_embedding
    args.fabrica_modelo = fabrica_modelo or criar_modelo
    comando = COMANDOS.get(args.comando)
    if comando is None:
        print(f"rag-trilha {args.comando}: ainda não implementado", file=sys.stderr)
        return 1
    try:
        return comando(Configuracao.carregar(), args)
    except (ErroCorpus, ErroConjunto, ErroComando, ErroRodada, ErroComparacao, ErroOrcamento, ErroModelo, ErroChaveAusente) as erro:
        print(str(erro), file=sys.stderr)
        return erro.saida
    except ValueError as erro:
        print(str(erro), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
