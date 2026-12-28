"""Linha de comando `rag-trilha` (contrato em specs/014-rag-conjunto-avaliacao/contracts/cli.md)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from datetime import UTC, date, datetime
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from rag_trilha.banco import (
    DIR_CARGAS,
    ESQUEMA_CARGA,
    ConfigBanco,
    ErroBanco,
    criar_banco,
    ler_carga,
)
from rag_trilha.banco.filtro import (
    K_FILTRO,
    contar_leis,
    escolher_filtros,
    leis_por_trecho,
    medir_filtro,
    medir_juncao,
)
from rag_trilha.banco.medidas import TOLERANCIA_EMPATE
from rag_trilha.banco.sintetico import (
    CONSULTAS,
    DIMENSAO,
    SEMENTE,
    gerar,
    medir_latencias,
    perguntas_sinteticas,
    rotulo_da_carga,
)
from rag_trilha.busca_config import Busca, ErroBusca, ler_busca
from rag_trilha.comparacao import ErroComparacao, comparar, formatar, ler_linhas
from rag_trilha.concordancia import (
    ErroConcordancia,
    calcular_concordancia,
    gerar_amostra,
    ler_amostra,
    sortear,
)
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
from rag_trilha.corpus import (
    VERSAO,
    Corpus,
    ErroCorpus,
    carregar_corpus,
    conferir_sha256,
    ler_corpus,
    obter_copia,
)
from rag_trilha.divisao import Divisao, ErroDivisao, artigo_de, ler_divisao
from rag_trilha.embeddings import Formato, criar_embedding
from rag_trilha.esparsa import (
    ErroEsparsa,
    carregar_indice_esparso,
    gravar_indice_esparso,
    montar_indice,
    nome_do_indice,
)
from rag_trilha.gate import ConfigGate, ErroGate, conferir_notas, maior_nota, medir
from rag_trilha.indice import (
    DIR_INDICES,
    ErroIndice,
    carregar_indice,
    indexar,
    indice_valido,
)
from rag_trilha.modelos import ErroChaveAusente, ErroModelo, criar_modelo
from rag_trilha.openrouter import (
    ErroConfiguracaoComercial,
    conferir_configuracao_comercial,
    criar_embedding_openrouter,
)
from rag_trilha.orcamento import ErroOrcamento, Orcamento, reais
from rag_trilha.pagina import ENTRADA as PAGINA_ENTRADA
from rag_trilha.pagina import SAIDA as PAGINA_SAIDA
from rag_trilha.pagina import gravar_pagina
from rag_trilha.posicao import formatar_posicoes, posicoes
from rag_trilha.reranker import ConfigReranker, ErroReranker
from rag_trilha.reranker.fabrica import criar_reranker
from rag_trilha.reranker.leitura import candidatos
from rag_trilha.reranker.leitura import pares as pares_da_leitura
from rag_trilha.reranker.notas import (
    DIR_NOTAS,
    Leitura,
    caminho_das_notas,
    carregar_reaproveitadas,
    ler_notas,
    reranquear,
)
from rag_trilha.reranker.openrouter import estimar
from rag_trilha.resumo import (
    REFERENCIAS,
    SAIDA,
    ErroResumo,
    gravar_resumo,
    ler_referencias,
    montar_resumo,
)
from rag_trilha.rodada import (
    AQUECIMENTO,
    DIR_CONFIGURACOES,
    DIR_RODADAS,
    ErroRodada,
    _Densa,
    _DensaTransformada,
    _nova_pasta,
    conferir_so_busca,
    configuracao_de_resposta,
    ler_configuracao,
    rodar,
)
from rag_trilha.tabela import ErroTabela, montar_tabela
from rag_trilha.transformacao import ErroTransformacao, conferir_configuracao
from rag_trilha.transformacao.guardadas import (
    DIR_TRANSFORMACOES,
    caminho_das_transformacoes,
    estimar_transformacoes,
    existentes,
    faltam,
    percentis_do_tempo,
    vetorizar,
)
from rag_trilha.transformacao.guardadas import gerar as gerar_transformacoes
from rag_trilha.transformacao.vigiado import ModeloVigiado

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
    indexar = sub.add_parser("indexar", help="vetoriza o corpus e as perguntas e grava o índice do modelo")
    indexar.add_argument("configuracao")
    indexar.add_argument("--refazer", action="store_true", help="refaz um índice completo")
    rodar = sub.add_parser("rodar", help="roda a configuração sobre as perguntas aprovadas")
    rodar.add_argument("configuracao")
    rodar.add_argument("--so-busca", action="store_true")
    filtro = sub.add_parser("filtro", help="S1: a busca pelo banco com filtro pelas leis que alteraram o dispositivo")
    filtro.add_argument("configuracao")
    filtro.add_argument("--lei", help="uma lei só (ex.: lei-14071); sem ela, roda o filtro amplo e o seletivo")
    juncao = sub.add_parser("juncao", help="S1: a busca junta à fonte numa consulta só, ou o que seria preciso fora do banco")
    juncao.add_argument("configuracao")
    sintetico = sub.add_parser("sintetico", help="S1: carga e latência de um corpus de vetores aleatórios, só para tempo e espaço")
    sintetico.add_argument("configuracao")
    sintetico.add_argument("--n", type=int, required=True, help="quantos vetores (ex.: 20000)")
    sintetico.add_argument("--dimensao", type=int, default=DIMENSAO)
    sintetico.add_argument("--semente", type=int, default=SEMENTE)
    sintetico.add_argument("--consultas", type=int, default=CONSULTAS)
    tabela = sub.add_parser("tabela", help="tabela lado a lado das rodadas, com as medidas e o custo de cada índice")
    tabela.add_argument("rodadas", nargs="+")
    tabela.add_argument("--saida", help="grava o markdown neste arquivo em vez de mostrar")
    resumo = sub.add_parser("resumo", help="grava o JSON da trilha para o site, com as rodadas de referência de cada passo")
    resumo.add_argument("--referencias", default=str(REFERENCIAS), help=f"a lista das rodadas de referência (padrão: {REFERENCIAS})")
    resumo.add_argument("--saida", default=str(SAIDA), help=f"onde gravar o JSON (padrão: {SAIDA}, o docs/dados da raiz)")
    transformar = sub.add_parser("transformar", help="R5: transforma as perguntas uma vez e guarda os textos e os vetores")
    transformar.add_argument("configuracao")
    transformar.add_argument("--ate", type=int, help="para depois da N-ésima pergunta (o resto fica para a retomada)")
    transformar.add_argument("--refazer", action="store_true", help="refaz transformações já feitas ou de outra versão")
    transformar.add_argument("--vetorizar", action="store_true", help="refaz só os vetores, a partir dos textos guardados")
    transformar.add_argument("--estimar", action="store_true", help="só mostra a estimativa, sem chamar o modelo")
    pagina = sub.add_parser("pagina", help="gera a página HTML da trilha a partir do JSON do resumo")
    pagina.add_argument("--entrada", default=str(PAGINA_ENTRADA), help=f"o JSON do resumo (padrão: {PAGINA_ENTRADA})")
    pagina.add_argument("--saida", default=str(PAGINA_SAIDA), help=f"onde gravar o HTML (padrão: {PAGINA_SAIDA}, o docs/painel da raiz)")
    rerank = sub.add_parser("reranquear", help="R4: dá e guarda as notas do reranker para os candidatos de cada pergunta")
    rerank.add_argument("configuracao")
    rerank.add_argument("--ate", type=int, help="para depois da N-ésima pergunta (o resto fica para a retomada)")
    rerank.add_argument("--refazer", action="store_true", help="refaz notas já completas ou de outra versão")
    rerank.add_argument("--estimar", action="store_true", help="só mostra quantos pares e quanto custaria, sem chamar o modelo")
    gate = sub.add_parser("gate", help="R7: o gate de abstenção pela maior nota do reranker, sobre as notas guardadas")
    gate.add_argument("configuracao")
    posicao = sub.add_parser("posicao", help="R4: em que posição ficou cada essencial, antes e depois do reranker")
    posicao.add_argument("rodadas", nargs="+")
    posicao.add_argument("--perguntas", required=True, help="ids separados por vírgula, como par-07,cc-10,vs-03")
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


def _mb(valor) -> str:
    return "—" if valor is None else f"{valor / 1e6:,.0f} MB".replace(",", ".")


def _indexar_esparsa(config: Configuracao, configuracao: dict, divisao: Divisao, busca: Busca, corpus: Corpus, refazer: bool) -> int:
    """O índice esparso do R3: local, sem modelo e sem custo; nada vai para o orçamento."""
    trechos = divisao.dividir(corpus)
    nome = nome_do_indice(divisao, busca)
    if not refazer:
        try:
            carregar_indice_esparso(trechos, divisao=divisao, busca=busca, dir_dados=config.dir_dados,
                                    versao_corpus=corpus.versao, nome_configuracao=configuracao["nome"])
        except ErroEsparsa:
            pass
        else:
            print(f"índice esparso {nome} já montado para o corpus {corpus.versao}; use --refazer para refazer")
            return 0
    inicio = time.perf_counter()
    indice = montar_indice(trechos, divisao=divisao, busca=busca)
    dados = gravar_indice_esparso(indice, dir_dados=config.dir_dados, dir_indices=DIR_INDICES, versao_corpus=corpus.versao,
                                  tempo_s=time.perf_counter() - inicio)
    print(
        f"índice esparso {nome}: {dados['trechos']} trechos, {dados['palavras_distintas']} palavras distintas, "
        f"{dados['tamanho_medio_palavras']:.1f} palavras por trecho em média; {dados['bytes_indice'] / 1024:.0f} KB em {dados['tempo_s']:.2f} s"
    )
    print(f"preparo: {dados['preparo']['radical']}; palavras vazias: {dados['preparo']['palavras_vazias']}")
    return 0


def _virgula(valor: float, casas: int = 3) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def _indexar_banco(config: Configuracao, configuracao: dict, banco_cfg: ConfigBanco, refazer: bool, fabrica_banco) -> int:
    """S1: envia os vetores do índice denso guardado para o banco e grava o registro da carga em bancos/cargas/."""
    conjunto, corpus = _conjunto_conferido(config)
    nome, modelo = configuracao["nome"], configuracao["embedding"]["modelo"]
    divisao = ler_divisao(configuracao.get("trecho"))
    formato = Formato.da_configuracao(configuracao["embedding"].get("formato"))
    argumentos = {"corpus": corpus, "perguntas": conjunto.perguntas, "modelo": modelo, "formato": formato,
                  "dir_dados": config.dir_dados, "divisao": divisao}
    if indice_valido(**argumentos) is None:
        raise ErroComando(f"o banco usa o índice denso de {modelo} por {divisao.nome}; indexe-o antes")
    guardado = carregar_indice(nome_configuracao=nome, **argumentos)
    banco = fabrica_banco(banco_cfg)
    banco.conectar()
    try:
        if not refazer and banco.carga_atual() == nome and ler_carga(nome) is not None:
            print(f"banco {banco_cfg.nome} já carregado com o índice {banco_cfg.indice}; use --refazer para refazer")
            return 0
        indice = guardado.indice
        leis = leis_por_trecho(guardado.trechos, corpus)
        metadados = [{"artigo": artigo_de(i), "ordem": o, "alteracoes": leis[i]} for i, o in zip(indice.ids, indice.ordens, strict=True)]
        carga = banco.carregar(list(indice.ids), indice.matriz, metadados, configuracao=nome, fonte={"versao": corpus.versao})
        registro = {
            "configuracao": nome,
            **carga,
            "versao_corpus": corpus.versao,
            "metadados": list(metadados[0]) if metadados else ["artigo", "ordem", "alteracoes"],
            "memoria_repouso_mb": banco.memoria_repouso_mb(),
            "data": datetime.now(UTC).isoformat(),
        }
    finally:
        banco.fechar()
    Draft202012Validator(ESQUEMA_CARGA, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(registro)
    DIR_CARGAS.mkdir(parents=True, exist_ok=True)
    (DIR_CARGAS / f"{nome}.json").write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    b, i = registro["banco"], registro["indice"]
    parametros = ", ".join(f"{k} {v}" for k, v in i["parametros"].items()) or "sem parâmetros de índice"
    memoria = registro["memoria_repouso_mb"]
    print(
        f"banco {b['nome']} {b['versao']}: {registro['vetores']['no_banco']} vetores, índice {i['tipo']} {i['precisao']} "
        f"({parametros}) em {registro['tempo_indice_s']:.1f} s; espaço {_virgula(registro['espaco_bytes'] / 1e6, 1)} MB; "
        f"memória em repouso {'—' if memoria is None else _virgula(memoria, 0) + ' MB'}"
    )
    if registro["vetores"].get("no_grafo") is not None:
        print(f"vetores no grafo: {registro['vetores']['no_grafo']}")
    return 0


DIR_FILTROS = Path("bancos") / "filtros"


def _banco_da_configuracao(config: Configuracao, nome_configuracao: str, fabrica_banco, *, pede_alteracoes: bool):
    """Para o filtro e a junção: o índice guardado, os vetores das aprovadas e o banco conectado com a carga desta configuração."""
    configuracao = ler_configuracao(nome_configuracao)
    busca = ler_busca(configuracao.get("busca"))
    nome = configuracao["nome"]
    if busca.banco is None:
        raise ErroComando(f"a configuração {nome} não usa banco; o filtro e a junção são do S1")
    carga = ler_carga(nome)
    if carga is None:
        raise ErroBanco(f"o banco {busca.banco.nome} não tem carga; rode indexar {nome}")
    if pede_alteracoes and "alteracoes" not in carga.get("metadados", []):
        raise ErroBanco(f"a carga de {nome} não tem as alteracoes; rode indexar {nome} --refazer")
    conjunto, corpus = _conjunto_conferido(config)
    aprovadas = conjunto.aprovadas()
    if not aprovadas:
        raise ErroRodada("nenhuma pergunta aprovada; rode aprovar")
    guardado = carregar_indice(
        corpus=corpus, perguntas=aprovadas, modelo=configuracao["embedding"]["modelo"], dir_dados=config.dir_dados,
        formato=Formato.da_configuracao(configuracao["embedding"].get("formato")), nome_configuracao=nome,
        divisao=ler_divisao(configuracao.get("trecho")),
    )
    vetores = {p.id: guardado.vetor_da_pergunta(p) for p in aprovadas}
    banco = fabrica_banco(busca.banco)
    banco.conectar()
    try:
        atual = banco.carga_atual()
        if atual != nome:
            raise ErroBanco(f"o banco {busca.banco.nome} tem a carga de {atual}; rode indexar {nome}" if atual
                            else f"o banco {busca.banco.nome} não tem carga; rode indexar {nome}")
    except BaseException:
        banco.fechar()
        raise
    return configuracao, busca.banco, carga, corpus, guardado, vetores, banco


def _gravar_filtro(nome_arquivo: str, registro: dict) -> None:
    DIR_FILTROS.mkdir(parents=True, exist_ok=True)
    (DIR_FILTROS / nome_arquivo).write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _banco_do_registro(banco_cfg: ConfigBanco, carga: dict) -> dict:
    return {"nome": banco_cfg.nome, "indice": banco_cfg.indice, "precisao": banco_cfg.precisao,
            "parametros": carga["indice"]["parametros"], "versao": carga["banco"]["versao"], "imagem": carga["banco"]["imagem"],
            "carga": carga["data"]}


def _filtro(config: Configuracao, args) -> int:
    configuracao, banco_cfg, carga, corpus, guardado, vetores, banco = _banco_da_configuracao(
        config, args.configuracao, args.fabrica_banco, pede_alteracoes=True)
    try:
        leis = leis_por_trecho(guardado.trechos, corpus)
        contagem = contar_leis(leis)
        if args.lei is not None:
            if args.lei not in contagem:
                raise ErroComando(f"nenhum dispositivo do corpus foi alterado por {args.lei}")
            filtros = [{"lei": args.lei, "dispositivos": contagem[args.lei], "tipo": "escolhida"}]
        else:
            escolhidos = escolher_filtros(contagem, len(leis))
            filtros = [{**escolhidos[tipo], "tipo": tipo} for tipo in ("amplo", "seletivo")]
        for filtro in filtros:
            lei = filtro["lei"]
            permitidos = {i for i, l in leis.items() if lei in l}
            variantes = medir_filtro(banco, guardado.indice, vetores, permitidos, lei, tolerancia=TOLERANCIA_EMPATE,
                                     aquecimento=AQUECIMENTO, cronometro=time.perf_counter)
            registro = {
                "configuracao": configuracao["nome"],
                "banco": _banco_do_registro(banco_cfg, carga),
                "filtro": filtro,
                "consulta": banco.consulta_filtrada(lei),
                "k": K_FILTRO,
                "tolerancia_empate": TOLERANCIA_EMPATE,
                "versao_corpus": corpus.versao,
                "data": datetime.now(UTC).isoformat(),
                "variantes": variantes,
            }
            _gravar_filtro(f"{configuracao['nome']}--{lei}.json", registro)
            for variante in variantes:
                r = variante["resumo"]
                esperados = sum(p["esperados"] for p in variante["por_pergunta"]) / len(variante["por_pergunta"])
                rotulo = "" if variante["nome"] == "padrao" else f" {variante['nome']}"
                print(
                    f"filtro {lei} ({filtro['dispositivos']} dispositivos, {filtro['tipo']}){rotulo}: "
                    f"vieram em média {_virgula(r['vieram_media'], 1)} de {_virgula(esperados, 0) if esperados.is_integer() else _virgula(esperados, 1)}, "
                    f"todos com o atributo: {'sim' if r['todos_com_atributo'] else 'não'}; "
                    f"vizinhos em comum: {_virgula(r['vizinhos_em_comum_media'])}; "
                    f"latência p50 {_virgula(variante['latencia_ms']['p50'], 1)} ms"
                )
    finally:
        banco.fechar()
    return 0


def _juncao(config: Configuracao, args) -> int:
    configuracao, banco_cfg, carga, _corpus, _guardado, vetores, banco = _banco_da_configuracao(
        config, args.configuracao, args.fabrica_banco, pede_alteracoes=False)
    try:
        medida = medir_juncao(banco, vetores, aquecimento=AQUECIMENTO, cronometro=time.perf_counter)
    finally:
        banco.fechar()
    registro = {"configuracao": configuracao["nome"], "banco": _banco_do_registro(banco_cfg, carga),
                "data": datetime.now(UTC).isoformat(), **medida}
    _gravar_filtro(f"{configuracao['nome']}--juncao.json", registro)
    latencia = medida["latencia_ms"]
    if medida["juncao"]:
        iguais = sum(p["iguais_aos_vizinhos"] for p in medida["por_pergunta"])
        conjunto = sum(p["mesmo_conjunto"] for p in medida["por_pergunta"])
        print(
            f"junção numa consulta: sim; os mesmos vizinhos da busca sozinha em {conjunto} de {len(medida['por_pergunta'])}, "
            f"na mesma ordem em {iguais}; "
            f"latência p50 {_virgula(latencia['com_fonte']['p50'], 1)} ms com a fonte, {_virgula(latencia['sem_fonte']['p50'], 1)} ms sem"
        )
    else:
        print(f"junção numa consulta: não; {medida['fora_do_banco']}")
    return 0


DIR_SINTETICOS = Path("bancos") / "sinteticos"


def _sintetico(_config: Configuracao, args) -> int:
    """R10: o mesmo banco e o mesmo índice da configuração, com vetores aleatórios no lugar do CTB; sem recall."""
    configuracao = ler_configuracao(args.configuracao)
    nome, banco_cfg = configuracao["nome"], ler_busca(configuracao.get("busca")).banco
    if banco_cfg is None:
        raise ErroComando(f"a configuração {nome} não usa banco; o sintético é do S1")
    ids, matriz = gerar(args.n, args.dimensao, args.semente)
    perguntas = perguntas_sinteticas(args.consultas, args.dimensao, args.semente)
    metadados = [{"artigo": "sintetico", "ordem": i, "alteracoes": []} for i in range(args.n)]
    banco = args.fabrica_banco(banco_cfg)
    banco.conectar()
    try:
        carga = banco.carregar(ids, matriz, metadados, configuracao=rotulo_da_carga(nome, args.n))
        carga["memoria_repouso_mb"] = banco.memoria_repouso_mb()
        latencias = medir_latencias(banco, ids, matriz, perguntas, vizinhos=banco_cfg.vizinhos, aquecimento=AQUECIMENTO,
                                    cronometro=time.perf_counter)
    finally:
        banco.fechar()
    registro = {
        "configuracao": nome,
        "n": args.n,
        "dimensao": args.dimensao,
        "semente": args.semente,
        "consultas": args.consultas,
        "vizinhos": banco_cfg.vizinhos,
        "carga": carga,
        **latencias,
        "data": datetime.now(UTC).isoformat(),
    }
    DIR_SINTETICOS.mkdir(parents=True, exist_ok=True)
    (DIR_SINTETICOS / f"{nome}--{args.n}.json").write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    memoria = carga["memoria_repouso_mb"]
    cliente, no_banco, numpy = latencias["latencia_cliente_ms"], latencias["latencia_no_banco_ms"], latencias["latencia_numpy_ms"]
    print(
        f"sintético de {args.n} vetores em {args.dimensao} dimensões no {banco_cfg.nome} ({banco_cfg.indice}): "
        f"carga {_virgula(carga['tempo_carga_s'], 1)} s, índice {_virgula(carga['tempo_indice_s'], 1)} s; "
        f"espaço {_virgula(carga['espaco_bytes'] / 1e6, 1)} MB; memória em repouso {'—' if memoria is None else _virgula(memoria, 0) + ' MB'}"
    )
    print(
        f"latência no cliente: p50 {_virgula(cliente['p50'], 1)} ms, p95 {_virgula(cliente['p95'], 1)} ms; "
        + ("dentro do banco: não informa; " if no_banco is None else f"dentro do banco: p50 {_virgula(no_banco['p50'], 1)} ms; ")
        + f"busca exata em NumPy: p50 {_virgula(numpy['p50'], 1)} ms; "
        f"vizinhos devolvidos: menor {latencias['vizinhos_devolvidos']['menor']}"
    )
    return 0


def _indexar(config: Configuracao, args) -> int:
    configuracao = ler_configuracao(args.configuracao)
    busca = ler_busca(configuracao.get("busca"))
    if busca.banco is not None:
        return _indexar_banco(config, configuracao, busca.banco, args.refazer, args.fabrica_banco)
    if busca.tipo == "esparsa":
        _, corpus = _conjunto_conferido(config)
        return _indexar_esparsa(config, configuracao, ler_divisao(configuracao.get("trecho")), busca, corpus, args.refazer)
    if busca.tipo == "hibrida":
        # a híbrida só monta o índice esparso do bloco `esparsa`; o denso tem de existir, e não é refeito aqui
        conjunto, corpus = _conjunto_conferido(config)
        modelo = configuracao["embedding"]["modelo"]
        densa = ler_divisao(configuracao.get("trecho"))
        if indice_valido(corpus=corpus, perguntas=conjunto.perguntas, modelo=modelo, dir_dados=config.dir_dados, divisao=densa,
                         formato=Formato.da_configuracao(configuracao["embedding"].get("formato"))) is None:
            raise ErroComando(f"a híbrida usa o índice denso de {modelo} por {densa.nome}; indexe-o antes")
        return _indexar_esparsa(config, configuracao, busca.esparsa.divisao, busca.esparsa, corpus, args.refazer)
    formato = Formato.da_configuracao(configuracao["embedding"].get("formato"))
    conjunto, corpus = _conjunto_conferido(config)
    modelo = configuracao["embedding"]["modelo"]
    divisao = ler_divisao(configuracao.get("trecho"))
    rotulo = modelo if divisao.regra == "dispositivo" else f"{modelo} ({divisao.nome})"
    argumentos = {
        "corpus": corpus, "perguntas": conjunto.perguntas, "formato": formato, "dir_dados": config.dir_dados, "divisao": divisao,
    }
    comercial = configuracao["embedding"].get("fornecedor", "local") == "openrouter"
    if comercial:
        conferir_configuracao_comercial(configuracao)
    if not args.refazer and indice_valido(modelo=modelo, **argumentos) is not None:
        print(f"{rotulo} já indexado para o corpus {corpus.versao} com este formato; use --refazer para refazer")
        return 0
    orcamento = None
    if comercial:
        orcamento = Orcamento.carregar()
        embedding = criar_embedding_openrouter(configuracao, config, orcamento)
    else:
        embedding = args.fabrica_embedding(modelo, config.dir_dados)
    agora = datetime.now(UTC)
    try:
        dados = indexar(embedding=embedding, agora=agora, refazer=args.refazer, **argumentos)
    except (ErroIndice, ErroDivisao):
        raise  # recusa antes de vetorizar (saída 2), como a semântica sem o índice por dispositivo
    except Exception as erro:  # o índice ficou incompleto, com o motivo gravado
        raise ErroComando(f"índice de {rotulo} incompleto: {type(erro).__name__}: {erro}", saida=3) from None
    finally:
        if orcamento is not None and embedding.gasto.fonte != "nenhum":
            # completa ou não; fora da divisão por dispositivo, o lançamento leva o nome da divisão (R2)
            meio = "" if divisao.regra == "dispositivo" else f"{divisao.nome}:"
            orcamento.lancar(f"indexacao:{modelo}:{meio}{agora.isoformat()}", embedding.gasto)
    latencia = dados["latencia_pergunta_ms"]
    print(
        f"{dados['trechos']} trechos indexados com {rotulo} ({dados['textos_distintos']} textos distintos) "
        f"em {dados['tempo_s']:.1f} s; dimensão {dados['dimensao']}"
    )
    print(f"vetores dos trechos {_mb(dados['bytes_trechos'])}; modelo {_mb(dados['bytes_modelo'])}; pico de memória {_mb(dados['pico_memoria_bytes'])}")
    if dados["limite_tokens"] is not None:
        print(f"trechos cortados no limite de {dados['limite_tokens']} tokens: {dados['trechos_cortados']}")
    tamanho = dados["tamanho_trechos"]
    print(f"tamanho dos trechos: média {tamanho['media']:.0f}, mediana {tamanho['mediana']:.0f}, máximo {tamanho['maximo']} caracteres")
    print(f"latência da pergunta: p50 {latencia['p50']:.1f} ms, p95 {latencia['p95']:.1f} ms")
    if dados.get("perguntas_reaproveitadas"):
        print(f"perguntas copiadas de {dados['perguntas_reaproveitadas']}, sem vetorizar de novo")
    custo = dados["custo"]
    if custo["fonte"] != "nenhum":
        print(f"custo {reais(custo['usd'])} ({custo['fonte']}); por mil perguntas {reais(dados['custo_mil_perguntas_usd'] or 0)}")
    return 0


def _rodar(config: Configuracao, args) -> int:
    configuracao = ler_configuracao(args.configuracao)
    conferir_so_busca(ler_busca(configuracao.get("busca")), args.so_busca)
    redator = juiz = orcamento = None
    if not args.so_busca:
        configuracao_de_resposta(configuracao)
        redator = args.fabrica_modelo(configuracao["redator"], config)
        juiz = args.fabrica_modelo(configuracao["juiz"], config)
        orcamento = Orcamento.carregar()
    conjunto, corpus = _conjunto_conferido(config)
    if not conjunto.aprovadas():
        raise ErroRodada("nenhuma pergunta aprovada; rode aprovar")
    inicio = time.perf_counter()
    pasta = rodar(
        configuracao=configuracao,
        conjunto=conjunto,
        corpus=corpus,
        dir_dados=config.dir_dados,
        redator=redator,
        juiz=juiz,
        orcamento=orcamento,
        fabrica_banco=args.fabrica_banco,
    )
    rodada = json.loads((pasta / "rodada.json").read_text(encoding="utf-8"))
    total = rodada["metricas"]["total"]
    print(f"rodada {rodada['id']} {rodada['estado']} em {time.perf_counter() - inicio:.1f} s")
    print(
        f"busca ({total['perguntas']} perguntas): recall@5 {total['recall_5']:.3f}  recall@10 {total['recall_10']:.3f}  "
        f"recall@30 {total['recall_30']:.3f}  MRR {total['mrr']:.3f}  nDCG@10 {total['ndcg_10']:.3f}"
    )
    if "orcamento" in total:  # o contexto igualado (R2), que é a medida principal do R2 e do R3
        print("contexto igualado: " + "  ".join(f"recall com {int(o):,} caracteres {v:.3f}".replace(",", ".") for o, v in total["orcamento"].items()))
    for tipo, m in rodada["metricas"]["por_tipo"].items():
        if "recall_10" in m:
            print(f"  {tipo} ({m['perguntas']}): recall@10 {m['recall_10']:.3f}  recall@30 {m['recall_30']:.3f}  nDCG@10 {m['ndcg_10']:.3f}")
    if "resposta" in total:
        r = total["resposta"]
        print(
            f"resposta ({r['perguntas']} perguntas, {r['julgadas']} julgadas): "
            + "  ".join(f"{k} {r[k]:.3f}" for k in ("fiel", "citacao_certa", "citou_nao_se_aplica", "comportamento_certo", "conselho") if k in r)
        )
    if "vizinhos_em_comum" in rodada["indice"]:  # S1: a densa pelo banco, contra a exata em NumPy
        em_comum, devolvidos = rodada["indice"]["vizinhos_em_comum"], rodada["indice"]["vizinhos_devolvidos"]
        cru = rodada["indice"].get("vizinhos_em_comum_cru") or {}
        print(
            "vizinhos em comum com a exata: " + "  ".join(f"{n} {_virgula(v)}" for n, v in em_comum.items())
            + (" (sem a tolerância de empate: " + "  ".join(f"{n} {_virgula(v)}" for n, v in cru.items()) + ")" if cru else "")
        )
        print(f"vizinhos devolvidos: menor {devolvidos['menor']}, mediana {devolvidos['mediana']}")
    if "reranker" in rodada:  # R4
        r = rodada["reranker"]
        print(
            f"reranker {r['modelo']} ({r['leitura']}): {r['pares_por_pergunta']['media']:.1f} pares por pergunta, "
            f"cortados {r['cortados']}; latência p50 {r['latencia_ms']['p50']:.0f} ms, p95 {r['latencia_ms']['p95']:.0f} ms"
        )
    if "transformacao" in rodada:  # R5
        t = rodada["transformacao"]
        print(
            f"transformação {t['tecnica']} ({t['prompt']}, {t['modelo'].split('/')[-1]}): {t['caiu_na_original']} na original; "
            f"latência p50 {t['latencia_ms']['p50']:.0f} ms; {reais(t['custo_mil_perguntas_usd']['total'])} por mil perguntas"
        )
    latencia = rodada["latencia_busca_ms"]
    if "latencia_no_banco_ms" in rodada:
        no_banco = rodada["latencia_no_banco_ms"]
        print(f"latência dentro do banco: p50 {no_banco['p50']:.1f} ms, p95 {no_banco['p95']:.1f} ms")
    for nome, rotulo in (("sancoes", "sanções nos 30"), ("outros", "demais essenciais nos 30")):
        if nome in total:
            conta = total[nome]
            recall = "—" if conta["recall_30"] is None else f"{conta['recall_30']:.3f}"
            print(f"{rotulo}: {conta['nos_30']}/{conta['essenciais']} ({recall})")
    print(f"latência da busca: p50 {latencia['p50']:.1f} ms, p95 {latencia['p95']:.1f} ms")
    custo = rodada["custo"]
    print(f"custo: US$ {custo['usd']:.4f} ({custo['fonte']})")
    return 0


def _usd4(valor: float) -> str:
    """Estimativa com 4 casas, para não arredondar para o teto (US$ 0,0496 não vira US$ 0,05)."""
    return f"US$ {valor:.4f}".replace(".", ",")


def _transformar(config: Configuracao, args) -> int:
    """R5: transforma as perguntas com essenciais uma vez, com retomada, e vetoriza os textos (research R3 e R6).

    Antes de qualquer chamada, a estimativa do pior caso é comparada com o teto da configuração e com o que resta no
    orçamento; se passa, nada é chamado. O gasto, completo ou não, vai para o `orcamento.json`.
    """
    configuracao = ler_configuracao(args.configuracao)
    transformacao = conferir_configuracao(configuracao)
    if transformacao is None:
        raise ErroComando(f"a configuração {configuracao['nome']} não tem o bloco transformacao")
    conjunto, corpus = _conjunto_conferido(config)
    perguntas = [p for p in conjunto.aprovadas() if p.essenciais]
    nome = transformacao.nome
    caminho = caminho_das_transformacoes(nome)
    versoes = {"versao_corpus": corpus.versao, "versao_conjunto": conjunto.versao}
    dados = None if args.refazer else existentes(transformacao, caminho, **versoes)
    if dados is not None and dados["estado"] == "completa" and not (args.vetorizar or args.estimar):
        print(f"as transformações {nome} já estão completas; use --refazer para refazer")
        return 0
    if args.vetorizar and (dados is None or faltam(dados, perguntas)):
        raise ErroComando(f"as transformações {nome} ainda não têm todas as perguntas; rode transformar {configuracao['nome']}")

    bloco_embedding = configuracao["embedding"]
    comercial = bloco_embedding.get("fornecedor", "local") == "openrouter"
    preco_embedding = float(bloco_embedding["preco"]["entrada_por_milhao"]) if comercial else 0.0
    pendentes = [] if args.vetorizar else [p for p in perguntas if dados is None or p.id in faltam(dados, perguntas)]
    if args.ate:
        pendentes = [p for p in pendentes if p.id in {q.id for q in perguntas[: args.ate]}]
    tokens, usd_modelo, usd_embedding = estimar_transformacoes(transformacao, pendentes, preco_embedding_por_milhao=preco_embedding)
    if args.vetorizar:
        caracteres = sum(len(t) for p in dados["perguntas"] for t in p["textos"])
        usd_embedding = math.ceil(caracteres / 3) * preco_embedding / 1e6
    estimativa = usd_modelo + usd_embedding
    orcamento = Orcamento.carregar()
    restam = orcamento.teto_total_usd - orcamento.gasto_usd
    teto = transformacao.teto_usd
    alvo = len(perguntas) if args.vetorizar else len(pendentes)
    print(
        f"{alvo} perguntas, técnica {transformacao.tecnica}, ≈ {tokens:_} tokens; ".replace("_", ".")
        + f"estimativa {_usd4(estimativa)} (transformação {_usd4(usd_modelo)}, embedding {_usd4(usd_embedding)}; "
        + f"teto da configuração {reais(teto) if teto is not None else 'sem teto'}; restam {reais(restam)} no orçamento)"
    )
    if args.estimar:
        return 0
    if (teto is not None and estimativa > teto + 1e-12) or estimativa > restam + 1e-12:
        raise ErroComando(
            f"a estimativa ({reais(estimativa)}) passa do teto da configuração ({reais(teto or 0)}) ou do que resta no "
            f"orçamento ({reais(restam)}); nada foi chamado"
        )

    agora = datetime.now(UTC).isoformat(timespec="seconds")
    if not args.vetorizar:
        feitas = len(perguntas) - len(faltam(dados, perguntas)) if dados else 0
        if feitas:
            print(f"retomando {nome} da pergunta {feitas + 1} de {len(perguntas)}")
        limite = min(teto if teto is not None else restam, restam) - usd_embedding
        modelo = ModeloVigiado(args.fabrica_modelo(transformacao.definicao(), config), limite_usd=limite)

        def progredir(posicao: int, total: int, id_: str) -> None:
            print(f"  {posicao}/{total} {id_}", flush=True)

        try:
            dados = gerar_transformacoes(transformacao, perguntas, modelo, caminho=caminho, refazer=args.refazer, ate=args.ate,
                                         ao_progredir=progredir, **versoes)
        except ErroTransformacao as erro:
            raise ErroComando(f"{erro} e o gasto até aqui foi lançado", saida=erro.saida) from None
        finally:
            if modelo.gasto.fonte != "nenhum":
                orcamento.lancar(f"transformar:{nome}:{agora}", modelo.gasto)
        if faltam(dados, perguntas):
            print(f"transformações {nome}: {len(dados['perguntas'])} de {len(perguntas)} perguntas; o resto fica para a retomada")
            return 0
    modelo_embedding = bloco_embedding["modelo"]
    formato = Formato.da_configuracao(bloco_embedding.get("formato"))
    if comercial:
        embedding = criar_embedding_openrouter(configuracao, config, orcamento)
    else:
        embedding = args.fabrica_embedding(modelo_embedding, config.dir_dados)
    try:
        dados = vetorizar(dados, caminho=caminho, embedding=embedding, formato=formato, modelo_embedding=modelo_embedding,
                          dir_dados=config.dir_dados)
    finally:
        gasto = getattr(embedding, "gasto", None)
        if gasto is not None and gasto.fonte != "nenhum":
            orcamento.lancar(f"transformar:{nome}:vetores:{agora}", gasto)
    tempo = percentis_do_tempo(dados)
    caiu = sum(p["caiu_na_original"] for p in dados["perguntas"])
    print(
        f"transformações {nome}: {len(dados['perguntas'])} perguntas, {caiu} na original; latência p50 {tempo['p50']:.0f} ms, "
        f"p95 {tempo['p95']:.0f} ms; custo {reais(dados['custo']['usd'])} ({dados['custo']['fonte']}); vetores gravados"
    )
    return 0


def _reranquear(config: Configuracao, args) -> int:
    configuracao = ler_configuracao(args.configuracao)
    nome = configuracao["nome"]
    config_reranker = ConfigReranker.da_configuracao(configuracao.get("reranker"))
    if config_reranker is None:
        raise ErroReranker(f"a configuração {nome} não tem o bloco reranker")
    divisao = ler_divisao(configuracao.get("trecho"))
    if divisao.entrega != "artigo":
        raise ErroReranker("o reranker reordena artigos: a configuração precisa de entrega: artigo")
    busca = ler_busca(configuracao.get("busca"))
    if busca.tipo != "densa" or busca.banco is not None:
        raise ErroReranker("o reranker do R4 reordena a densa exata em memória (research R1)")
    conjunto, corpus = _conjunto_conferido(config)
    perguntas = conjunto.aprovadas()
    if not perguntas:
        raise ErroRodada("nenhuma pergunta aprovada; rode aprovar")
    densa = _Densa(configuracao, corpus, divisao, config.dir_dados, perguntas)
    texto_do_artigo = {t.id: t.texto for t in Divisao("artigo").dividir(corpus)}
    texto_do_dispositivo = {i: t.texto for i, t in densa.trechos.items()}
    # R5: os candidatos vêm da busca transformada, e o reranker lê a original ou o texto transformado
    config_t = conferir_configuracao(configuracao)
    buscador, transformados, nome_t = densa, {}, None
    if config_t is not None:
        buscador = _DensaTransformada.da_configuracao(densa, config_t, nome, conjunto, corpus, perguntas, config.dir_dados,
                                                     DIR_TRANSFORMACOES, None)
        nome_t = config_t.nome
        transformados = {p["pergunta"]: p["textos"] for p in buscador.dados["perguntas"] if not p["caiu_na_original"]}

    def candidatos_da_pergunta(pergunta):
        return candidatos(buscador.ordenar(buscador.entrada(pergunta)), config_reranker.candidatos)

    def leituras_da_pergunta(pergunta) -> list[Leitura]:
        textos = transformados.get(pergunta.id) if config_reranker.pergunta == "transformada" else None
        if not textos:
            return [Leitura(pergunta.texto)]
        if config_t.tecnica == "multiplas":
            return [Leitura(pergunta.texto, versao=0)] + [Leitura(t, versao=i, original=False) for i, t in enumerate(textos, 1)]
        return [Leitura(textos[0], original=False)]

    reaproveitadas = None
    if config_reranker.reaproveitar:
        reaproveitadas = carregar_reaproveitadas(config_reranker.reaproveitar, config_reranker=config_reranker,
                                                 versao_corpus=corpus.versao, versao_conjunto=conjunto.versao)

    # o que falta: as perguntas sem nota (até a N-ésima, com --ate) e o que as notas já custaram
    feitas, ja_gasto = set(), 0.0
    caminho = caminho_das_notas(nome)
    if caminho.is_file() and not args.refazer:
        guardadas = ler_notas(caminho)
        feitas = {p["pergunta"] for p in guardadas["perguntas"]}
        ja_gasto = guardadas["custo"]["usd"]
    faltam = [p for p in perguntas[: args.ate] if p.id not in feitas]
    n_pares = n_reaproveitados = tokens = 0
    estimativa = 0.0
    for pergunta in faltam:
        artigos, achados = candidatos_da_pergunta(pergunta)
        guardada = reaproveitadas["perguntas"].get(pergunta.id) if reaproveitadas else None
        for leitura in leituras_da_pergunta(pergunta):
            lista = pares_da_leitura(config_reranker.leitura, artigos, achados, texto_do_artigo, texto_do_dispositivo)
            novos = [p for p in lista if not (leitura.original and guardada and p.id in guardada.notas)]
            n_pares += len(lista)
            n_reaproveitados += len(lista) - len(novos)
            if novos and config_reranker.fornecedor == "openrouter":
                t, usd = estimar(leitura.texto, [p.texto for p in novos], config_reranker.preco_por_milhao)
                tokens, estimativa = tokens + t, estimativa + usd
    orcamento = Orcamento.carregar()
    restam = orcamento.teto_total_usd - orcamento.gasto_usd
    texto_pares = f"{n_pares} pares"
    if reaproveitadas:
        texto_pares += f", {n_reaproveitados} reaproveitados de {config_reranker.reaproveitar}, {n_pares - n_reaproveitados} novos"
    if config_reranker.fornecedor == "openrouter":
        print(
            f"{len(faltam)} perguntas, {texto_pares}, ≈ {tokens:_} tokens; ".replace("_", ".")
            + f"estimativa {_usd4(estimativa)} (teto da configuração {reais(config_reranker.teto_usd)}; restam {reais(restam)} no orçamento)"
        )
        if not args.estimar and (ja_gasto + estimativa > config_reranker.teto_usd + 1e-12 or estimativa > restam + 1e-12):
            raise ErroReranker(
                f"a estimativa ({reais(estimativa)}) passa do teto da configuração ({reais(config_reranker.teto_usd - ja_gasto)} "
                f"livres) ou do que resta no orçamento ({reais(restam)}); nada foi chamado"
            )
    else:
        print(f"{len(faltam)} perguntas, {texto_pares}; na máquina, sem custo")
    if args.estimar:
        return 0
    if config_reranker.fornecedor == "openrouter":
        reranker = args.fabrica_reranker(config_reranker, config, orcamento=orcamento, ja_gasto=ja_gasto)
    else:
        reranker = args.fabrica_reranker(config_reranker, config)
    try:
        notas = reranquear(
            nome=nome,
            config_reranker=config_reranker,
            reranker=reranker,
            perguntas=perguntas,
            candidatos_da_pergunta=candidatos_da_pergunta,
            texto_do_artigo=texto_do_artigo,
            texto_do_dispositivo=texto_do_dispositivo,
            versao_corpus=corpus.versao,
            versao_conjunto=conjunto.versao,
            ate=args.ate,
            refazer=args.refazer,
            leituras_da_pergunta=leituras_da_pergunta,
            reaproveitadas=reaproveitadas,
            pergunta_lida=config_reranker.pergunta if (config_t is not None or reaproveitadas) else None,
            transformacao=nome_t,
        )
    except (ErroReranker, ErroOrcamento) as erro:
        if _lancar_gasto(orcamento, nome, reranker):
            erro.args = (f"{erro}; o gasto até aqui foi lançado",)
        raise
    _lancar_gasto(orcamento, nome, reranker)
    feitas = notas["perguntas"]
    if feitas:
        pares = sum(len(p["pares"]) for p in feitas)
        reaproveitados = sum(bool(par.get("reaproveitado")) for p in feitas for par in p["pares"])
        if reaproveitados:
            pares = f"{pares} pares ({reaproveitados} reaproveitados de {config_reranker.reaproveitar})"
        else:
            pares = f"{pares} pares"
        cortados = sum(par["cortado"] for p in feitas for par in p["pares"])
        latencias = sorted(p["latencia_ms"] for p in feitas)
        p50 = latencias[len(latencias) // 2]
        p95 = latencias[min(len(latencias) - 1, int(0.95 * len(latencias)))]
        custo = notas["custo"]
        print(
            f"notas de {nome} ({notas['estado']}): {len(feitas)} de {len(perguntas)} perguntas, {pares}, cortados {cortados}; "
            f"latência p50 {p50:.0f} ms, p95 {p95:.0f} ms; custo US$ {custo['usd']:.4f} ({custo['fonte']})"
        )
    return 0


def _lancar_gasto(orcamento: Orcamento, nome: str, reranker) -> bool:
    """Lança no orçamento o que o comercial gastou nesta execução; o aberto não tem `gasto`."""
    gasto = getattr(reranker, "gasto", None)
    if gasto is None or gasto.fonte == "nenhum":
        return False
    orcamento.lancar(f"reranquear:{nome}:{datetime.now(UTC).isoformat(timespec='seconds')}", gasto)
    return True


ESQUEMA_GATE = json.loads((Path(__file__).resolve().parent / "esquemas" / "gate.schema.json").read_text(encoding="utf-8"))
NOMES_DOS_COMPORTAMENTOS = {"responder": "responder", "citar_e_delimitar": "citar e delimitar", "nao_encontrei": "não encontrei"}


def _intervalo(ic: list[float]) -> str:
    return f"[{_virgula(ic[0])}, {_virgula(ic[1])}]"


def _gate_md(nome: str, gate: dict) -> str:
    sep, g = gate["separacao"], gate["gate"]
    certas, sem_motivo = g["recusas_certas"], g["recusas_sem_motivo"]
    linhas = [
        f"# Gate de abstenção: {nome}",
        "",
        (f"A maior nota de `{gate['notas']['reranker']}` entre os candidatos de cada pergunta, lida de "
         f"`notas/{gate['notas']['nome']}.json` (sha256 `{gate['notas']['sha256'][:12]}…`). O limiar de cada pergunta "
         "vem das outras (Youden, deixando uma de fora); a pergunta é recusada quando a nota fica abaixo dele."),
        "",
        "## Separação",
        "",
        (f"AUC {_virgula(sep['auc'])} {_intervalo(sep['auc_ic95'])} (bootstrap estratificado, {gate['reamostragens']} "
         f"reamostragens, semente {gate['semente']})."),
        "",
        "| Grupo | n | mínimo | mediana | máximo |",
        "|---|---|---|---|---|",
    ]
    for chave, nomes in (("por_comportamento", NOMES_DOS_COMPORTAMENTOS), ("por_tipo", {})):
        for grupo, d in sep[chave].items():
            linhas.append(f"| {nomes.get(grupo, grupo)} | {d['n']} | {_virgula(d['minimo'])} | {_virgula(d['mediana'])} | {_virgula(d['maximo'])} |")
    linhas += [
        "",
        "## Recusas",
        "",
        "| | recusadas | taxa | IC 95% bootstrap | IC 95% Wilson |",
        "|---|---|---|---|---|",
        f"| sem gate | 0 de {certas['de']} e 0 de {sem_motivo['de']} | | | |",
        (f"| certas (fora do escopo) | {certas['n']} de {certas['de']} | {_virgula(certas['taxa'])} | "
         f"{_intervalo(certas['ic95_bootstrap'])} | {_intervalo(certas['ic95_wilson'])} |"),
        (f"| sem motivo (pedem resposta) | {sem_motivo['n']} de {sem_motivo['de']} | {_virgula(sem_motivo['taxa'])} | "
         f"{_intervalo(sem_motivo['ic95_bootstrap'])} | {_intervalo(sem_motivo['ic95_wilson'])} |"),
        "",
        "Sem motivo, por comportamento: " + "; ".join(
            f"{NOMES_DOS_COMPORTAMENTOS.get(c, c)} {d['n']} de {d['de']}" for c, d in sem_motivo["por_comportamento"].items()) + ".",
        "",
        "Sem motivo, por tipo: " + "; ".join(f"{t} {d['n']} de {d['de']}" for t, d in sem_motivo["por_tipo"].items()) + ".",
        "",
        (f"Limiares da LOO: de {_virgula(g['limiares']['minimo'])} a {_virgula(g['limiares']['maximo'])}, mediana "
         f"{_virgula(g['limiares']['mediana'])}."),
        "",
        f"Limiar do produto: {_virgula(g['limiar_do_produto']['valor'])} (só registro: {g['limiar_do_produto']['nota']}).",
        "",
        "## Pergunta a pergunta",
        "",
        "Da menor nota para a maior.",
        "",
        "| Pergunta | Tipo | Comportamento | Maior nota | Artigo | Limiar | Decisão |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in sorted(gate["perguntas"], key=lambda p: (p["nota"], p["pergunta"])):
        fora = p["comportamento"] == "nao_encontrei"
        if p["recusada"]:
            decisao = "recusada, certo" if fora else "recusada sem motivo"
        else:
            decisao = "passou, devia recusar" if fora else "passou"
        artigo = p["artigo"] + (" (cortado)" if p["cortado"] else "")
        linhas.append(f"| {p['pergunta']} | {p['tipo']} | {NOMES_DOS_COMPORTAMENTOS.get(p['comportamento'], p['comportamento'])} | "
                      f"{_virgula(p['nota'])} | {artigo} | {_virgula(p['limiar'])} | {decisao} |")
    return "\n".join(linhas) + "\n"


def _gate(_config: Configuracao, args) -> int:
    """R7: a separação e o gate a partir das notas guardadas, sem chamar nenhum modelo nem usar a chave."""
    nome = args.configuracao
    caminho = DIR_CONFIGURACOES / f"{nome}.yaml"
    if not caminho.is_file():
        raise ErroComando(f"configuração {nome} não encontrada em {caminho}")
    dados = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    config = ConfigGate.da_configuracao(dados)
    arquivo_notas = DIR_NOTAS / f"{config.notas}.json"
    if not arquivo_notas.is_file():
        raise ErroGate(f"as notas {config.notas} não estão em notas/")
    if not ARQUIVO_CONJUNTO.is_file():
        raise ErroComando(f"não encontrei {ARQUIVO_CONJUNTO}; rode os comandos em experiments/python/rag-trilha")
    bruto = arquivo_notas.read_bytes()
    notas = json.loads(bruto)
    conjunto = ler_conjunto(ARQUIVO_CONJUNTO)
    aprovadas = conjunto.aprovadas()
    conferir_notas(notas, nome=config.notas, versao_corpus=conjunto.corpus["versao"], versao_conjunto=conjunto.versao,
                   ids=[p.id for p in aprovadas])
    por_id = {p["pergunta"]: p for p in notas["perguntas"]}
    linhas = [{"pergunta": p.id, "tipo": p.tipo, "comportamento": p.comportamento, **maior_nota(por_id[p.id])} for p in aprovadas]
    resultado = medir(linhas, reamostragens=config.reamostragens, semente=config.semente)
    agora = datetime.now(UTC)
    gate = {
        "passo": "R7",
        "configuracao": dados,
        "notas": {
            "nome": config.notas,
            "sha256": hashlib.sha256(bruto).hexdigest(),
            "reranker": (notas.get("reranker") or {}).get("modelo", ""),
            "versao_corpus": notas["versao_corpus"],
            "versao_conjunto": notas["versao_conjunto"],
        },
        **resultado,
        "reamostragens": config.reamostragens,
        "semente": config.semente,
        "criada_em": agora.isoformat(timespec="seconds"),
    }
    Draft202012Validator(ESQUEMA_GATE).validate(gate)
    pasta = _nova_pasta(DIR_RODADAS, nome, agora)
    (pasta / "gate.json").write_text(json.dumps(gate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (pasta / "gate.md").write_text(_gate_md(nome, gate), encoding="utf-8")
    sep, g = gate["separacao"], gate["gate"]
    certas, sem_motivo = g["recusas_certas"], g["recusas_sem_motivo"]
    print(f"gate {nome} sobre {config.notas}: {len(linhas)} perguntas ({certas['de']} fora do escopo, "
          f"{sem_motivo['de']} que pedem resposta)")
    print(f"AUC {_virgula(sep['auc'])} {_intervalo(sep['auc_ic95'])}")
    print(f"recusas certas {certas['n']} de {certas['de']} {_intervalo(certas['ic95_bootstrap'])}; "
          f"sem motivo {sem_motivo['n']} de {sem_motivo['de']} {_intervalo(sem_motivo['ic95_bootstrap'])}")
    print(f"limiares de {_virgula(g['limiares']['minimo'])} a {_virgula(g['limiares']['maximo'])}; "
          f"limiar do produto {_virgula(g['limiar_do_produto']['valor'])} (só registro)")
    print(f"rodada gravada em {DIR_RODADAS.as_posix()}/{pasta.name}")
    return 0


def _posicao(_config: Configuracao, args) -> int:
    ids = [i.strip() for i in args.perguntas.split(",") if i.strip()]
    linhas_por_rodada = {}
    for nome in args.rodadas:
        pasta = _pasta_da_rodada(nome)
        if not (pasta / "perguntas.jsonl").is_file():
            raise ErroComando(f"rodada {nome} não encontrada")
        linhas_por_rodada[pasta.name] = ler_linhas(pasta)
    for pergunta in ids:
        for rodada, linhas in linhas_por_rodada.items():
            if pergunta not in linhas:
                raise ErroComando(f"a pergunta {pergunta} não está na rodada {rodada}")
            for texto in formatar_posicoes(pergunta, rodada, posicoes(linhas[pergunta])):
                print(texto)
    return 0


def _pasta_da_rodada(nome: str) -> Path:
    caminho = Path(nome)
    return caminho if caminho.is_dir() else Path("rodadas") / nome


def _comparar(_config: Configuracao, args) -> int:
    print(formatar(comparar(_pasta_da_rodada(args.rodada_a), _pasta_da_rodada(args.rodada_b))))
    return 0


def _tabela(_config: Configuracao, args) -> int:
    texto = montar_tabela([_pasta_da_rodada(r) for r in args.rodadas])
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf-8")
        print(f"tabela de {len(args.rodadas)} rodadas gravada em {args.saida}")
    else:
        print(texto, end="")
    return 0


def _resumo(_config: Configuracao, args) -> int:
    resumo = montar_resumo(ler_referencias(Path(args.referencias)))
    gravar_resumo(resumo, Path(args.saida))
    print(f"resumo da trilha com {len(resumo['rodadas'])} rodadas de {len(resumo['passos'])} passos gravado em {args.saida}")
    return 0


def _pagina(_config: Configuracao, args) -> int:
    entrada = Path(args.entrada)
    if not entrada.is_file():
        raise ErroComando(f"{entrada} não existe; gere antes com rag-trilha resumo")
    resumo = gravar_pagina(entrada, Path(args.saida))
    print(f"página da trilha com {len(resumo['rodadas'])} rodadas de {len(resumo['passos'])} passos gravada em {args.saida}")
    return 0


def _rodada_julgada(nome: str) -> tuple[Path, dict[str, dict]]:
    """A pasta e as linhas de uma rodada completa com respostas julgadas; recusa as de só busca e as incompletas."""
    pasta = _pasta_da_rodada(nome)
    arquivo = pasta / "rodada.json"
    if not arquivo.is_file():
        raise ErroComando(f"rodada {nome} não encontrada")
    rodada = json.loads(arquivo.read_text(encoding="utf-8"))
    if rodada.get("so_busca"):
        raise ErroComando(f"a rodada {pasta.name} é só de busca: não tem respostas para julgar")
    if rodada.get("estado") != "completa":
        raise ErroComando(f"a rodada {pasta.name} não está completa ({rodada.get('estado')})")
    return pasta, ler_linhas(pasta)


def _amostra(config: Configuracao, args) -> int:
    pasta, linhas = _rodada_julgada(args.rodada)
    destino = pasta / "amostra.md"
    if destino.exists():
        raise ErroComando(f"{destino} já existe; o julgamento de quem estuda não é sobrescrito")
    conjunto, corpus = _conjunto_conferido(config)
    for linha in linhas.values():
        if "texto" not in linha:  # rodadas gravadas antes de o texto ir para o jsonl
            linha["texto"] = conjunto.pergunta(linha["pergunta"]).texto
    amostra = sortear(list(linhas.values()), n=args.n, semente=args.semente)
    destino.write_text(gerar_amostra(amostra, corpus=corpus, rodada=pasta.name, semente=args.semente), encoding="utf-8")
    print(f"{len(amostra)} respostas em {destino}; julgue cada critério com sim ou não e rode concordancia")
    return 0


def _concordancia(_config: Configuracao, args) -> int:
    pasta, linhas = _rodada_julgada(args.rodada)
    arquivo = pasta / "amostra.md"
    if not arquivo.is_file():
        raise ErroComando(f"{arquivo} não existe; rode amostra antes")
    texto = arquivo.read_text(encoding="utf-8")
    semente = re.search(r"semente (\d+)", texto)
    resultado = calcular_concordancia(ler_amostra(texto), linhas, semente=int(semente.group(1)) if semente else None)
    (pasta / "concordancia.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for criterio, valores in resultado["por_criterio"].items():
        k = "indefinido" if valores["kappa"] is None else f"{valores['kappa']:.2f}"
        print(f"{criterio:<26} n={valores['n']:>2}  acordo {valores['acordo']:.0%}  kappa {k}")
    geral = resultado["geral"]
    veredito = "o juiz vale" if geral["juiz_vale"] else "o juiz não vale; revise as instruções do juiz"
    print(f"acordo geral (fiel e comportamento_certo): {geral['acordo']:.0%}, limiar {geral['limiar']:.0%}: {veredito}")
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
    "filtro": _filtro,
    "juncao": _juncao,
    "sintetico": _sintetico,
    "reranquear": _reranquear,
    "transformar": _transformar,
    "gate": _gate,
    "posicao": _posicao,
    "comparar": _comparar,
    "tabela": _tabela,
    "resumo": _resumo,
    "pagina": _pagina,
    "amostra": _amostra,
    "concordancia": _concordancia,
    "orcamento": _orcamento,
}


def main(argv: list[str] | None = None, *, fabrica_embedding=None, fabrica_modelo=None, fabrica_banco=None, fabrica_reranker=None) -> int:
    """As fábricas trocam o embedding, os modelos e o banco nos testes; o padrão são os reais."""
    args = _montar_parser().parse_args(argv)
    args.fabrica_embedding = fabrica_embedding or criar_embedding
    args.fabrica_modelo = fabrica_modelo or criar_modelo
    args.fabrica_banco = fabrica_banco or criar_banco
    args.fabrica_reranker = fabrica_reranker or criar_reranker
    comando = COMANDOS.get(args.comando)
    if comando is None:
        print(f"rag-trilha {args.comando}: ainda não implementado", file=sys.stderr)
        return 1
    try:
        return comando(Configuracao.carregar(), args)
    except (ErroCorpus, ErroConjunto, ErroComando, ErroConfiguracaoComercial, ErroTabela, ErroResumo, ErroDivisao, ErroIndice, ErroEsparsa, ErroBusca, ErroBanco, ErroRodada, ErroComparacao, ErroOrcamento, ErroModelo, ErroChaveAusente, ErroConcordancia, ErroReranker, ErroTransformacao, ErroGate) as erro:
        print(str(erro), file=sys.stderr)
        return erro.saida
    except ValueError as erro:
        print(str(erro), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
