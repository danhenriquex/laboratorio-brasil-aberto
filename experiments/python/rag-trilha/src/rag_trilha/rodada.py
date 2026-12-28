"""A rodada: roda uma configuração sobre as perguntas aprovadas e grava o resultado (data-model, "Rodada").

Estados: `em_andamento` → `completa`, ou → `incompleta` (com o motivo e sem métricas, FR-019). Cada rodada é uma pasta
nova em `rodadas/<AAAA-MM-DD>-<HHMMSS>-<configuração>/`, com `rodada.json` e `perguntas.jsonl`; uma rodada completa
não muda depois de gravada. A hora no nome deixa duas rodadas no mesmo dia lado a lado.

No S1, a densa pode vir de um banco de vetores (bloco `banco`): a rodada confere que a carga no banco é a da
configuração, descarta 5 consultas de aquecimento, mede a latência vista pelo cliente e compara os vizinhos do banco com
os da busca exata em NumPy, pergunta a pergunta.

No R4, um bloco `reranker` reordena os primeiros artigos da densa pelas notas guardadas em `notas/` (o comando
`reranquear` as calcula antes). A rodada não chama o reranker: só lê as notas, e por isso se repete sem custo.

No R5, um bloco `transformacao` troca o vetor da pergunta pelo do texto transformado, lido das transformações guardadas
em `transformacoes/` (o comando `transformar` as gera antes); nas múltiplas consultas, as buscas da original e das
versões são fundidas pela RRF. As perguntas sem essenciais não são transformadas e buscam com a original.

Sem `--so-busca`, cada pergunta passa também pelo redator e pelo juiz. Antes de cada chamada, o teto da rodada é
conferido com o pior caso da chamada; o custo gasto, completa ou incompleta, é lançado no orçamento.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import yaml

from rag_trilha.banco import DIR_CARGAS, ErroBanco, ler_carga
from rag_trilha.banco.medidas import (
    TOLERANCIA_EMPATE,
    resumo_devolvidos,
    vizinhos_em_comum,
)
from rag_trilha.busca import K_BUSCA, Achado, buscar
from rag_trilha.busca_config import Busca, ErroBusca, ler_busca
from rag_trilha.conjunto import Conjunto, Pergunta
from rag_trilha.corpus import Corpus
from rag_trilha.divisao import Divisao, ErroDivisao, ler_divisao
from rag_trilha.embeddings import Formato
from rag_trilha.esparsa import (
    ErroEsparsa,
    buscar_esparsa,
    carregar_indice_esparso,
    tem_termo,
)
from rag_trilha.fusao import artigos_na_ordem, rrf, rrf_varias
from rag_trilha.indice import ErroIndice, carregar_indice
from rag_trilha.juiz import ler_julgamento, montar_instrucoes_juiz
from rag_trilha.metricas import (
    ORCAMENTOS,
    agregar,
    agregar_contexto,
    citacao,
    entregue,
    metricas_da_cobertura,
    posicoes,
    recall_no_orcamento,
    sancoes_e_outros_da_cobertura,
)
from rag_trilha.modelos import ErroModelo, Modelo
from rag_trilha.orcamento import NENHUM, Orcamento, TetoAtingido, TetoDaRodada
from rag_trilha.reranker import ConfigReranker, ErroReranker
from rag_trilha.reranker.leitura import notas_dos_artigos, reordenar
from rag_trilha.reranker.notas import (
    DIR_NOTAS,
    caminho_das_notas,
    conferir_notas,
    ler_notas,
)
from rag_trilha.resposta import conferir_resposta, conferir_versao, montar_instrucoes
from rag_trilha.transformacao import (
    ConfigTransformacao,
    ErroTransformacao,
    conferir_configuracao,
)
from rag_trilha.transformacao.guardadas import (
    DIR_TRANSFORMACOES,
    caminho_das_transformacoes,
    conferir_transformacoes,
    ler_transformacoes,
    percentis_do_tempo,
    vetores_por_pergunta,
)

DIR_CONFIGURACOES = Path("configuracoes")
DIR_RODADAS = Path("rodadas")
# Pior caso de entrada por chamada, para a estimativa da rodada inteira antes de começar.
TOKENS_ENTRADA_REDATOR = 4000
TOKENS_ENTRADA_JUIZ = 5000


class ErroRodada(Exception):
    def __init__(self, mensagem: str, saida: int = 2) -> None:
        super().__init__(mensagem)
        self.saida = saida


def ler_configuracao(nome: str, pasta: Path = DIR_CONFIGURACOES) -> dict:
    caminho = pasta / f"{nome}.yaml"
    if not caminho.is_file():
        raise ErroRodada(f"configuração {nome} não encontrada em {caminho}")
    dados = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    if dados.get("nome") != nome:
        raise ErroRodada(f"{caminho}: o campo nome precisa ser {nome!r}")
    try:
        busca = ler_busca(dados.get("busca"))
    except ErroBusca as erro:
        raise ErroRodada(f"{caminho}: {erro}") from None
    if busca.tipo != "esparsa" and not (dados.get("embedding") or {}).get("modelo"):
        raise ErroRodada(f"{caminho}: falta embedding.modelo")
    try:
        ler_divisao(dados.get("trecho"))
        conferir_configuracao(dados)
    except (ErroDivisao, ErroTransformacao) as erro:
        raise ErroRodada(f"{caminho}: {erro}") from None
    return dados


def configuracao_de_resposta(configuracao: dict) -> None:
    """Confere que a configuração tem o que a rodada completa precisa."""
    faltam = [
        campo
        for campo, valor in (
            ("redator.modelo", (configuracao.get("redator") or {}).get("modelo")),
            ("redator.preco", (configuracao.get("redator") or {}).get("preco")),
            ("juiz.modelo", (configuracao.get("juiz") or {}).get("modelo")),
            ("juiz.preco", (configuracao.get("juiz") or {}).get("preco")),
            ("teto_por_rodada_usd", configuracao.get("teto_por_rodada_usd")),
        )
        if not valor
    ]
    if faltam:
        raise ErroRodada(f"a configuração {configuracao['nome']} não tem {', '.join(faltam)} para a rodada completa")
    try:
        conferir_versao(_versao_do_prompt(configuracao))
    except ValueError as erro:
        raise ErroRodada(f"a configuração {configuracao['nome']}: {erro}") from None


def _versao_do_prompt(configuracao: dict) -> str:
    return (configuracao.get("prompt") or {}).get("versao") or "r0-v1"  # configurações sem versão são da primeira


def estimar_rodada(n_perguntas: int, configuracao: dict, redator: Modelo, juiz: Modelo) -> float:
    """Pior caso da rodada inteira: entrada folgada e o `max_tokens` inteiro em cada chamada."""
    r, j = configuracao["redator"], configuracao["juiz"]
    por_pergunta = redator.preco.custo(TOKENS_ENTRADA_REDATOR, r["max_tokens"]) + juiz.preco.custo(
        TOKENS_ENTRADA_JUIZ, j["max_tokens"]
    )
    return n_perguntas * por_pergunta


def _nova_pasta(dir_rodadas: Path, nome: str, agora: datetime) -> Path:
    base = f"{agora.astimezone(UTC):%Y-%m-%d-%H%M%S}-{nome}"
    pasta, n = dir_rodadas / base, 1
    while pasta.exists():
        n += 1
        pasta = dir_rodadas / f"{base}-{n}"
    pasta.mkdir(parents=True)
    return pasta


def _gravar_json(caminho: Path, dados: dict) -> None:
    provisorio = caminho.with_suffix(".parcial")
    provisorio.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    provisorio.replace(caminho)


def _percentis(valores: list[float]) -> dict:
    if not valores:
        return {"p50": 0.0, "p95": 0.0}
    return {"p50": round(float(np.percentile(valores, 50)), 3), "p95": round(float(np.percentile(valores, 95)), 3)}


def _custo_json(custo) -> dict:
    return {
        "usd": round(custo.usd, 6),
        "tokens_entrada": custo.tokens_entrada,
        "tokens_saida": custo.tokens_saida,
        "fonte": custo.fonte,
    }


def comportamento_final(pergunta: Pergunta, conferencias: dict, julgamento) -> bool | None:
    """O código decide o que é regra (conselho, não encontrei); o juiz decide o resto. None se o juiz falhou."""
    if conferencias["conselho"]:
        return False  # FR-017
    if pergunta.comportamento == "nao_encontrei" and not conferencias["disse_nao_encontrei"]:
        return False
    if pergunta.comportamento != "nao_encontrei" and conferencias["abriu_com_nao_encontrei"]:
        return False  # pedia resposta e a resposta abriu dizendo que não encontrou, citando ou não algo relacionado
    return julgamento.comportamento_certo


def _media(valores: list[bool]) -> float | None:
    return sum(valores) / len(valores) if valores else None


def agregar_resposta(linhas: list[dict]) -> dict:
    """Métricas de resposta de um grupo de perguntas: frações sobre as respondidas, e as do juiz sobre as julgadas."""
    julgadas = [l for l in linhas if l["julgamento"]["erro"] is None]
    com_final = [l for l in linhas if l["comportamento_certo"] is not None]
    resultado = {
        "perguntas": len(linhas),
        "julgadas": len(julgadas),
        "fiel": _media([l["julgamento"]["criterios"]["fiel"] for l in julgadas]),
        "citacao_certa": _media([not l["conferencias"]["inexistentes"] and not l["conferencias"]["nao_entregues"] for l in linhas]),
        "citou_nao_se_aplica": _media([bool(l["conferencias"]["nao_se_aplica"]) for l in linhas]),
        "comportamento_certo": _media([l["comportamento_certo"] for l in com_final]),
        "conselho": _media([bool(l["conferencias"]["conselho"]) for l in linhas]),
        "truncadas": sum(bool(l["resposta"].get("truncada")) for l in linhas),
    }
    return {chave: valor for chave, valor in resultado.items() if valor is not None}


def rodar(
    *,
    configuracao: dict,
    conjunto: Conjunto,
    corpus: Corpus,
    dir_dados: Path,
    redator: Modelo | None = None,
    juiz: Modelo | None = None,
    orcamento: Orcamento | None = None,
    dir_rodadas: Path = DIR_RODADAS,
    agora: datetime | None = None,
    cronometro: Callable[[], float] = time.perf_counter,
    fabrica_banco: Callable | None = None,
    dir_cargas: Path = DIR_CARGAS,
    dir_notas: Path = DIR_NOTAS,
    dir_transformacoes: Path = DIR_TRANSFORMACOES,
) -> Path:
    so_busca = redator is None
    perguntas = conjunto.aprovadas()
    if not perguntas:
        raise ErroRodada("nenhuma pergunta aprovada; rode aprovar")
    try:
        divisao = ler_divisao(configuracao.get("trecho"))
        busca = ler_busca(configuracao.get("busca"))
    except (ErroDivisao, ErroBusca) as erro:
        raise ErroRodada(f"a configuração {configuracao['nome']}: {erro}") from None
    conferir_so_busca(busca, so_busca)
    if divisao.regra != "dispositivo" and not so_busca:
        raise ErroRodada(f"a divisão {divisao.nome} só é medida na busca (R2); rode com --so-busca")
    # O índice é conferido antes de abrir a pasta da rodada: sem ele, a rodada nem começa.
    if busca.tipo == "hibrida" and divisao.entrega != "artigo":
        raise ErroRodada("a híbrida funde artigos: a densa precisa de entrega: artigo")
    reordenador = _Reordenador.da_configuracao(configuracao, divisao, conjunto, corpus, perguntas, dir_notas)
    if busca.banco is not None:
        if fabrica_banco is None:
            raise ErroRodada("a busca pelo banco precisa da fábrica do banco")
        buscador = _DensaBanco(configuracao, corpus, divisao, dir_dados, perguntas, busca.banco, fabrica_banco, dir_cargas)
    elif busca.tipo == "esparsa":
        buscador = _Esparsa(configuracao, corpus, divisao, busca, dir_dados, perguntas)
    elif busca.tipo == "hibrida":
        buscador = _Hibrida(configuracao, corpus, divisao, busca, dir_dados, perguntas)
    else:
        buscador = _Densa(configuracao, corpus, divisao, dir_dados, perguntas)
    try:
        config_t = conferir_configuracao(configuracao)
    except ErroTransformacao as erro:
        raise ErroRodada(f"a configuração {configuracao['nome']}: {erro}") from None
    if config_t is not None:
        if busca.tipo != "densa" or busca.banco is not None:
            raise ErroRodada("a transformação do R5 só vale na densa exata")
        if not so_busca:
            raise ErroRodada("a transformação do R5 só roda com --so-busca")
        buscador = _DensaTransformada.da_configuracao(buscador, config_t, configuracao["nome"], conjunto, corpus, perguntas,
                                                     dir_dados, dir_transformacoes, reordenador)
    try:
        teto = None
        if not so_busca:
            configuracao_de_resposta(configuracao)
            orcamento.verificar(estimar_rodada(len(perguntas), configuracao, redator, juiz))
            teto = TetoDaRodada(configuracao["teto_por_rodada_usd"])
        return _rodar_com(buscador, configuracao, conjunto, corpus, divisao, perguntas, so_busca, teto, redator, juiz, orcamento,
                          dir_rodadas, agora, cronometro, reordenador)
    finally:
        buscador.fechar()


def _rodar_com(buscador, configuracao, conjunto, corpus, divisao, perguntas, so_busca, teto, redator, juiz, orcamento,
               dir_rodadas, agora, cronometro, reordenador=None) -> Path:
    trechos = buscador.trechos
    if divisao.entrega == "artigo":
        # busca no pequeno, entrega o grande: o índice é o por dispositivo, e a rodada entrega o artigo de cada achado
        trechos = {t.id: t for t in Divisao("artigo").dividir(corpus)}
    agora = agora or datetime.now(UTC)
    pasta = _nova_pasta(dir_rodadas, configuracao["nome"], agora)
    rodada = {
        "id": pasta.name,
        "configuracao": configuracao,
        "versao_do_conjunto": conjunto.versao,
        "corpus": {"versao": corpus.versao, "sha256": corpus.sha256},
        "data": agora.astimezone(UTC).isoformat(),
        "estado": "em_andamento",
        "so_busca": so_busca,
        "custo": {"usd": 0, "fonte": "nenhum"},
        "indice": {
            **buscador.indice_da_rodada(),
            "divisao": divisao.nome,
            **({"entrega": divisao.entrega} if divisao.entrega else {}),
        },
        **buscador.extras_da_rodada(),
        **({"reranker": reordenador.resumo()} if reordenador else {}),
    }
    _gravar_json(pasta / "rodada.json", rodada)
    k_contexto = int(configuracao.get("k_contexto", 10))

    try:
        linhas_busca, latencias, grupos, linhas_resposta, para_sancoes, contextos = [], [], {}, [], [], []
        with (pasta / "perguntas.jsonl").open("w", encoding="utf-8") as saida:
            for pergunta in perguntas:
                entrada = buscador.entrada(pergunta)
                inicio = cronometro()  # só a busca: o tempo de vetorizar a pergunta está no índice
                # R2: a ordem inteira, para o orçamento de contexto passar dos 30; os 30 primeiros são os de sempre
                ordem_inteira = buscador.ordenar(entrada)
                latencias.append((cronometro() - inicio) * 1000)
                da_pergunta = buscador.da_pergunta(entrada, ordem_inteira)
                if divisao.entrega == "artigo":
                    ordem_inteira = artigos_na_ordem(ordem_inteira)
                do_reranker = {}
                if reordenador:
                    do_reranker = {"ordem_densa": [a.id for a in ordem_inteira[: reordenador.n]]}
                    ordem_inteira = reordenador.aplicar(pergunta.id, ordem_inteira)
                achados = ordem_inteira[:K_BUSCA]
                devolvidos = [a.id for a in achados]
                # R2: as métricas contam os dispositivos cobertos pelos trechos; por dispositivo, é a conta do R0
                cobertos = [trechos[a.id].dispositivos for a in achados]
                ganhos = {m.dispositivo: m.ganho for m in pergunta.marcacoes}
                resultado = metricas_da_cobertura(cobertos, essenciais=pergunta.essenciais, ganhos=ganhos)
                achados_30 = set(posicoes(cobertos))
                essenciais_nos_30 = pergunta.essenciais.issubset(achados_30) if pergunta.essenciais else None
                if pergunta.grupo:
                    grupos.setdefault(pergunta.grupo, {})[pergunta.id] = bool(essenciais_nos_30)
                linha = {
                    "pergunta": pergunta.id,
                    "texto": pergunta.texto,
                    "tipo": pergunta.tipo,
                    "comportamento": pergunta.comportamento,
                    "grupo": pergunta.grupo,
                    "fato": pergunta.fato,
                    "devolvidos": [_devolvido(a, trechos[a.id], pergunta, divisao) for a in achados],
                    "metricas": resultado.metricas,
                    "motivo_exclusao": resultado.motivo_exclusao,
                    "essenciais_nos_30": essenciais_nos_30,
                    "latencia_ms": round(latencias[-1], 3),
                    **da_pergunta,
                    **do_reranker,
                }
                if pergunta.essenciais:
                    linha.update(_contexto(ordem_inteira, trechos, pergunta.essenciais))
                    contextos.append((pergunta.tipo, linha))
                if not so_busca:
                    linha.update(_responder(pergunta, devolvidos[:k_contexto], corpus, configuracao, redator, juiz, teto))
                    linhas_resposta.append(linha)
                saida.write(json.dumps(linha, ensure_ascii=False) + "\n")
                saida.flush()
                linhas_busca.append((pergunta.id, pergunta.tipo, resultado.metricas, resultado.motivo_exclusao))
                para_sancoes.append((cobertos, pergunta.essenciais))
    except BaseException as erro:
        rodada["estado"] = "incompleta"
        rodada["motivo"] = f"{type(erro).__name__}: {erro}"
        if teto is not None:
            if isinstance(erro, ErroModelo) and erro.custo is not None:
                teto.registrar(erro.custo)  # a chamada que falhou também pode ter sido cobrada
            rodada["custo"] = _custo_json(teto.gasto)
            orcamento.lancar(rodada["id"], teto.gasto)
        _gravar_json(pasta / "rodada.json", rodada)
        if isinstance(erro, Exception):
            raise ErroRodada(f"rodada {pasta.name} incompleta: {rodada['motivo']}", saida=3) from None
        raise

    metricas = {**agregar(linhas_busca), "grupos": grupos}
    metricas["total"].update(sancoes_e_outros_da_cobertura(para_sancoes))
    contexto = agregar_contexto(contextos)
    metricas["total"].update(contexto["total"])
    for tipo, valores in contexto["por_tipo"].items():
        metricas["por_tipo"].setdefault(tipo, {}).update(valores)
    if not so_busca:
        metricas["total"]["resposta"] = agregar_resposta(linhas_resposta)
        for tipo in dict.fromkeys(l["tipo"] for l in linhas_resposta):
            do_tipo = [l for l in linhas_resposta if l["tipo"] == tipo]
            metricas["por_tipo"].setdefault(tipo, {})["resposta"] = agregar_resposta(do_tipo)
    rodada["metricas"] = metricas
    rodada["latencia_busca_ms"] = _percentis(latencias)
    rodada["indice"].update(buscador.resumo())
    rodada.update(buscador.do_topo())
    if teto is not None:
        rodada["custo"] = _custo_json(teto.gasto)
        orcamento.lancar(rodada["id"], teto.gasto)
    rodada["estado"] = "completa"
    _gravar_json(pasta / "rodada.json", rodada)
    return pasta


def conferir_so_busca(busca: Busca, so_busca: bool) -> None:
    if busca.banco is not None and not so_busca:
        raise ErroRodada("a busca pelo banco só roda com --so-busca no S1")
    if busca.tipo != "densa" and not so_busca:
        raise ErroRodada(f"a busca {busca.tipo} só roda com --so-busca até o redator usar o R3")


class _Buscador:
    """O que toda busca da rodada faz além de ordenar; só a do banco tem algo a dizer por pergunta e no fim."""

    def da_pergunta(self, entrada, ordem) -> dict:
        return {}

    def resumo(self) -> dict:
        return {}

    def do_topo(self) -> dict:
        """Campos que vão para a raiz da rodada, ao lado de `latencia_busca_ms`."""
        return {}

    def fechar(self) -> None:
        pass


class _Densa(_Buscador):
    """A busca densa do R0 ao R2: o índice de vetores guardado e o vetor guardado de cada pergunta."""

    def __init__(self, configuracao, corpus, divisao, dir_dados, perguntas) -> None:
        try:
            formato = Formato.da_configuracao(configuracao["embedding"].get("formato"))
        except ValueError as erro:
            raise ErroRodada(f"a configuração {configuracao['nome']}: {erro}") from None
        self.guardado = carregar_indice(
            corpus=corpus,
            perguntas=perguntas,
            modelo=configuracao["embedding"]["modelo"],
            formato=formato,
            dir_dados=dir_dados,
            nome_configuracao=configuracao["nome"],
            divisao=divisao,
        )
        for pergunta in perguntas:
            self.guardado.vetor_da_pergunta(pergunta)  # recusa já, se alguma aprovada não foi indexada
        self.trechos = {t.id: t for t in self.guardado.trechos}

    def entrada(self, pergunta):
        return self.guardado.vetor_da_pergunta(pergunta)

    def ordenar(self, vetor) -> list[Achado]:
        indice = self.guardado.indice
        return buscar(indice, vetor, k=len(indice.ids))

    def indice_da_rodada(self) -> dict:
        m = self.guardado.metadados
        return {
            "busca": "densa",
            "modelo": m["modelo"],
            "data": m["data"],
            "dimensao": m["dimensao"],
            # FR-007: a vetorização da pergunta foi medida na indexação; a rodada registra o que valia para ela
            "latencia_pergunta_ms": m.get("latencia_pergunta_ms"),
            "custo_mil_perguntas_usd": m.get("custo_mil_perguntas_usd"),
        }

    def extras_da_rodada(self) -> dict:
        return {}


class _DensaTransformada(_Buscador):
    """A densa com o vetor do texto transformado no lugar do da pergunta; nas múltiplas, a RRF da original e das versões (R5)."""

    def __init__(self, densa: _Densa, config: ConfigTransformacao, dados: dict, vetores: dict, caminho: Path, ordem: dict,
                 custo_reranker: float | None, pergunta_lida: str | None = None) -> None:
        self.densa = densa
        self.pergunta_lida = pergunta_lida
        self.config = config
        self.dados = dados
        self.vetores = vetores
        self.caminho = caminho
        self.ordem = ordem
        self.custo_reranker = custo_reranker
        self.trechos = densa.trechos

    @classmethod
    def da_configuracao(cls, densa, config, nome, conjunto, corpus, perguntas, dir_dados, dir_transformacoes, reordenador):
        caminho = caminho_das_transformacoes(config.nome, dir_transformacoes)
        try:
            if not caminho.is_file():
                raise ErroTransformacao(f"as transformações {config.nome} não existem; rode transformar {nome}")
            dados = ler_transformacoes(caminho)
            conferir_transformacoes(dados, nome=config.nome, versao_corpus=corpus.versao, versao_conjunto=conjunto.versao,
                                    ids=[p.id for p in perguntas if p.essenciais])
            vetores = vetores_por_pergunta(dados, dir_dados)
        except ErroTransformacao as erro:
            raise ErroRodada(str(erro)) from None
        ordem = {t.id: t.ordem for t in Divisao("artigo").dividir(corpus)}
        custo_reranker = reordenador.resumo()["custo_mil_perguntas_usd"] if reordenador else None
        pergunta_lida = reordenador.config.pergunta if reordenador else None
        return cls(densa, config, dados, vetores, caminho, ordem, custo_reranker, pergunta_lida)

    def entrada(self, pergunta):
        original = self.densa.entrada(pergunta)
        transformados = self.vetores.get(pergunta.id) or []
        if self.config.tecnica == "multiplas":
            return [original, *transformados]
        return [transformados[0]] if transformados else [original]

    def ordenar(self, vetores) -> list[Achado]:
        if len(vetores) == 1:
            return self.densa.ordenar(vetores[0])
        listas = [artigos_na_ordem(self.densa.ordenar(v)) for v in vetores]
        return rrf_varias(listas, k=self.config.k_rrf, ordem=self.ordem)

    def indice_da_rodada(self) -> dict:
        return self.densa.indice_da_rodada()

    def extras_da_rodada(self) -> dict:
        perguntas = self.dados["perguntas"]
        n = len(perguntas) or 1
        transformacao = self.dados["custo"]["usd"] / n * 1000
        embedding = self.dados["vetores"]["custo_usd"] / n * 1000
        total = transformacao + embedding + (self.custo_reranker or 0.0)
        bloco = {
            "tecnica": self.config.tecnica,
            "prompt": self.config.prompt,
            "modelo": self.config.modelo,
            "versao_modelo": self.dados.get("versao_modelo"),
            "versoes": self.config.versoes,
            "inclui_hyde": self.config.inclui_hyde,
            "arquivo": f"{self.caminho.parent.name}/{self.caminho.name}",
            "sha256": hashlib.sha256(self.caminho.read_bytes()).hexdigest(),
            "caiu_na_original": sum(p["caiu_na_original"] for p in perguntas),
            "latencia_ms": percentis_do_tempo(self.dados),
            "custo_mil_perguntas_usd": {
                "transformacao": round(transformacao, 6),
                "embedding": round(embedding, 6),
                "reranker": self.custo_reranker,
                "total": round(total, 6),
            },
        }
        if self.config.tecnica == "multiplas":
            hyde = " e do HyDE" if self.config.inclui_hyde else ""
            bloco["regra_multiplas"] = f"RRF k = {self.config.k_rrf} da original e das {self.config.versoes} versões{hyde}"
            if self.pergunta_lida == "transformada":
                bloco["regra_multiplas"] += f"; o reranker dá ao artigo {REGRA_VERSOES}"
        return {"transformacao": bloco}


class _Esparsa(_Buscador):
    """O BM25 do R3 sobre a divisão da configuração, pelo índice esparso local; a pergunta entra como texto."""

    def __init__(self, configuracao, corpus, divisao, busca, dir_dados, perguntas) -> None:
        lista = divisao.dividir(corpus)
        try:
            self.indice = carregar_indice_esparso(
                lista, divisao=divisao, busca=busca, dir_dados=dir_dados, versao_corpus=corpus.versao,
                nome_configuracao=configuracao["nome"],
            )
        except ErroEsparsa as erro:
            raise ErroRodada(str(erro)) from None
        self.trechos = {t.id: t for t in lista}
        self.preparo = busca.preparo
        self.sem_termo = sum(not tem_termo(self.indice, p.texto) for p in perguntas)

    def entrada(self, pergunta):
        return pergunta.texto

    def ordenar(self, texto) -> list[Achado]:
        return buscar_esparsa(self.indice, texto)

    def indice_da_rodada(self) -> dict:
        return {"busca": "esparsa", "esparsa": {"nome": self.indice.nome, "divisao": self.indice.divisao, "preparo": self.preparo}}

    def extras_da_rodada(self) -> dict:
        return {"perguntas_sem_termo": self.sem_termo}


class _Hibrida(_Buscador):
    """A RRF da densa do pequeno→grande com a esparsa do bloco `esparsa`, sobre os artigos entregues (R3)."""

    def __init__(self, configuracao, corpus, divisao, busca, dir_dados, perguntas) -> None:
        self.densa = _Densa(configuracao, corpus, divisao, dir_dados, perguntas)
        self.esparsa = _Esparsa(configuracao, corpus, busca.esparsa.divisao, busca.esparsa, dir_dados, perguntas)
        self.por_dispositivo = busca.esparsa.divisao.regra == "dispositivo"
        self.k = busca.k_rrf
        self.ordem = {t.id: t.ordem for t in Divisao("artigo").dividir(corpus)}
        self.trechos = self.densa.trechos

    def entrada(self, pergunta):
        return self.densa.entrada(pergunta), self.esparsa.entrada(pergunta)

    def ordenar(self, entrada) -> list[Achado]:
        vetor, texto = entrada
        esparsa = self.esparsa.ordenar(texto)
        if self.por_dispositivo:
            esparsa = artigos_na_ordem(esparsa)
        return rrf(artigos_na_ordem(self.densa.ordenar(vetor)), esparsa, k=self.k, ordem=self.ordem)

    def indice_da_rodada(self) -> dict:
        return {**self.densa.indice_da_rodada(), "busca": "hibrida", "esparsa": self.esparsa.indice_da_rodada()["esparsa"], "k_rrf": self.k}

    def extras_da_rodada(self) -> dict:
        return self.esparsa.extras_da_rodada()


AQUECIMENTO = 5  # consultas descartadas antes de medir: a primeira paga a conexão e o cache frio do banco


class _DensaBanco(_Buscador):
    """A densa do S1: os mesmos vetores do índice guardado, mas os vizinhos vêm do banco.

    A busca exata em NumPy continua à mão, só para contar os vizinhos em comum; ela roda fora do cronômetro.
    """

    def __init__(self, configuracao, corpus, divisao, dir_dados, perguntas, config_banco, fabrica_banco, dir_cargas) -> None:
        self.densa = _Densa(configuracao, corpus, divisao, dir_dados, perguntas)
        self.trechos = self.densa.trechos
        self.config = config_banco
        nome = configuracao["nome"]
        self.banco = fabrica_banco(config_banco)
        self.banco.conectar()
        try:
            atual, self.carga = self.banco.carga_atual(), ler_carga(nome, dir_cargas)
            if atual is not None and atual != nome:
                raise ErroBanco(f"o banco {config_banco.nome} tem a carga de {atual}; rode indexar {nome}")
            if atual is None or self.carga is None:
                raise ErroBanco(f"o banco {config_banco.nome} não tem carga; rode indexar {nome}")
            for i in range(AQUECIMENTO):
                self.banco.vizinhos(self.densa.entrada(perguntas[i % len(perguntas)]), config_banco.vizinhos)
        except BaseException:
            self.banco.fechar()
            raise
        self.em_comum, self.em_comum_cru, self.devolvidos = {"30": [], "100": []}, {"30": [], "100": []}, []
        self.no_banco: list[float] = []

    def entrada(self, pergunta):
        return self.densa.entrada(pergunta)

    def ordenar(self, vetor) -> list[Achado]:
        return self.banco.vizinhos(vetor, self.config.vizinhos)

    def da_pergunta(self, vetor, ordem) -> dict:
        indice = self.densa.guardado.indice
        banco = [a.id for a in ordem]
        exato = [a.id for a in buscar(indice, vetor, k=100)]
        pontos = indice.matriz @ np.asarray(vetor, dtype=np.float32)
        notas = dict(zip(indice.ids, pontos.tolist(), strict=True))
        em_comum, cru = {}, {}
        for n in self.em_comum:
            em_comum[n] = round(vizinhos_em_comum(banco, exato, int(n), notas, TOLERANCIA_EMPATE), 4)
            cru[n] = round(vizinhos_em_comum(banco, exato, int(n)), 4)
            self.em_comum[n].append(em_comum[n])
            self.em_comum_cru[n].append(cru[n])
        self.devolvidos.append(len(banco))
        # o tempo que o próprio banco informa (EXPLAIN ANALYZE, o `time` do Qdrant): uma segunda consulta, fora do cronômetro
        no_banco = self.banco.latencia_no_banco(vetor, self.config.vizinhos)
        if no_banco is not None:
            self.no_banco.append(no_banco)
        return {"vizinhos_em_comum": em_comum, "vizinhos_em_comum_cru": cru, "vizinhos_devolvidos": len(banco)}

    def indice_da_rodada(self) -> dict:
        carga = self.carga
        return {
            **self.densa.indice_da_rodada(),
            "banco": {
                "nome": self.config.nome,
                "indice": self.config.indice,
                "precisao": self.config.precisao,
                "vizinhos": self.config.vizinhos,
                "parametros": carga["indice"]["parametros"],  # os efetivos, lidos do banco na carga
                "versao": carga["banco"]["versao"],
                "extensao": carga["banco"].get("extensao"),
                "imagem": carga["banco"]["imagem"],
                "carga": carga["data"],
                "latencia": "cliente",
                "aquecimento": AQUECIMENTO,
            },
        }

    def extras_da_rodada(self) -> dict:
        return {}

    def resumo(self) -> dict:
        if not self.devolvidos:
            return {}
        return {
            "vizinhos_em_comum": {n: round(float(np.mean(v)), 4) for n, v in self.em_comum.items()},
            "vizinhos_em_comum_cru": {n: round(float(np.mean(v)), 4) for n, v in self.em_comum_cru.items()},
            "tolerancia_empate": TOLERANCIA_EMPATE,
            "vizinhos_devolvidos": resumo_devolvidos(self.devolvidos),
        }

    def do_topo(self) -> dict:
        return {"latencia_no_banco_ms": _percentis(self.no_banco)} if self.no_banco else {}

    def fechar(self) -> None:
        self.banco.fechar()


REGRA_VERSOES = "a maior nota entre as versões e a original"


class _Reordenador:
    """Os primeiros artigos da densa reordenados pelas notas guardadas do reranker (R4)."""

    def __init__(self, config: ConfigReranker, notas: dict, caminho: Path) -> None:
        self.config = config
        self.n = config.candidatos
        self.notas = notas
        self.caminho = caminho
        self._por_pergunta = {p["pergunta"]: p for p in notas["perguntas"]}

    @classmethod
    def da_configuracao(cls, configuracao, divisao, conjunto, corpus, perguntas, dir_notas) -> _Reordenador | None:
        nome = configuracao["nome"]
        try:
            config = ConfigReranker.da_configuracao(configuracao.get("reranker"))
            if config is None:
                return None
            if divisao.entrega != "artigo":
                raise ErroReranker("o reranker reordena artigos: a configuração precisa de entrega: artigo")
            caminho = caminho_das_notas(nome, dir_notas)
            notas = ler_notas(caminho)
            conferir_notas(notas, nome=nome, versao_corpus=corpus.versao, versao_conjunto=conjunto.versao,
                           ids=[p.id for p in perguntas])
        except ErroReranker as erro:
            raise ErroRodada(str(erro)) from None
        return cls(config, notas, caminho)

    def aplicar(self, pergunta: str, ordem: list[Achado]) -> list[Achado]:
        da_pergunta = self._por_pergunta[pergunta]
        if da_pergunta["candidatos"] != [a.id for a in ordem[: self.n]]:
            raise ErroRodada(f"as notas de {self.notas['configuracao']} têm outros candidatos na pergunta {pergunta}; "
                             f"rode reranquear {self.notas['configuracao']} --refazer")
        notas = notas_dos_artigos((p["id"], p["artigo"], p["nota"]) for p in da_pergunta["pares"])
        return reordenar(ordem, notas, self.n)

    def resumo(self) -> dict:
        perguntas = self.notas["perguntas"]
        pares = [len(p["pares"]) for p in perguntas]
        custo = self.notas["custo"]["usd"]
        conteudo = self.caminho.read_bytes()
        arquitetura = {"arquitetura": self.config.arquitetura} if self.config.arquitetura else {}
        # R5: os pares reaproveitados contam pelo que custaram nas notas de origem, para o custo ser o do produto
        custo += sum(p.get("custo_reaproveitado_usd", 0.0) for p in perguntas)
        lida = self.notas["reranker"].get("pergunta")
        r5 = {}
        if lida is not None:
            r5 = {"pergunta": lida, "reaproveitados": sum(bool(par.get("reaproveitado")) for p in perguntas for par in p["pares"])}
            if any("versao" in par for p in perguntas for par in p["pares"]):
                r5["regra_versoes"] = REGRA_VERSOES
        return {
            "modelo": self.config.modelo,
            "fornecedor": self.config.fornecedor,
            **arquitetura,
            "versao": self.notas["reranker"].get("versao"),
            "leitura": self.config.leitura,
            "candidatos": self.n,
            "limite_tokens": self.config.limite_tokens,
            "notas": {"arquivo": f"{self.caminho.parent.name}/{self.caminho.name}", "sha256": hashlib.sha256(conteudo).hexdigest()},
            "pares_por_pergunta": {"media": round(sum(pares) / len(pares), 2), "menor": min(pares), "maior": max(pares)},
            "cortados": sum(par["cortado"] for p in perguntas for par in p["pares"]),
            "latencia_ms": _percentis([p["latencia_ms"] for p in perguntas]),
            "custo_mil_perguntas_usd": round(custo / len(perguntas) * 1000, 6),
            **r5,
        }


def _contexto(ordem_inteira, trechos, essenciais) -> dict:
    """O orçamento de contexto, o texto entregue nos 30 e a citação de uma pergunta (US2 do R2)."""
    cobertos = [trechos[a.id].dispositivos for a in ordem_inteira]
    tamanhos = [len(trechos[a.id].texto) for a in ordem_inteira]
    orcamento = {}
    for limite in ORCAMENTOS:
        recall, n = recall_no_orcamento(cobertos, tamanhos, essenciais, limite)
        orcamento[str(limite)] = {"recall": recall, "trechos": n}
    trechos_30 = [[(c.id, c.inteiro) for c in trechos[a.id].cobre] for a in ordem_inteira[:K_BUSCA]]
    return {
        "orcamento": orcamento,
        "entregue_30_chars": entregue(tamanhos),
        "citacao": citacao(trechos_30, essenciais),
    }


_ORDEM_DO_NIVEL = ("essencial", "relacionado", "nao_se_aplica")


def _devolvido(achado, trecho, pergunta, divisao) -> dict:
    """O trecho devolvido; fora da divisão por dispositivo, com os dispositivos que cobre e o melhor nível entre eles."""
    if divisao.regra == "dispositivo" and divisao.entrega is None:
        return {"id": achado.id, "nivel": pergunta.nivel(achado.id), "score": round(achado.score, 6)}
    niveis = [n for n in (pergunta.nivel(d) for d in trecho.dispositivos) if n]
    melhor = min(niveis, key=_ORDEM_DO_NIVEL.index) if niveis else None
    return {"id": achado.id, "nivel": melhor, "score": round(achado.score, 6), "cobre": trecho.dispositivos}


def _responder(pergunta, entregues, corpus, configuracao, redator, juiz, teto) -> dict:
    trechos = [corpus.trechos[i] for i in entregues]
    versao = _versao_do_prompt(configuracao)
    mensagens = montar_instrucoes(pergunta.texto, trechos, versao)
    max_redator = configuracao["redator"]["max_tokens"]
    teto.antes(redator.estimar(mensagens, max_tokens=max_redator))
    resposta = redator.completar(mensagens, max_tokens=max_redator)
    teto.registrar(resposta.custo)
    conferencias = conferir_resposta(resposta.texto, entregues=entregues, corpus=corpus, pergunta=pergunta)

    mensagens_juiz = montar_instrucoes_juiz(
        pergunta=pergunta.texto, comportamento=pergunta.comportamento, trechos=trechos, resposta=resposta.texto, versao=versao
    )
    max_juiz = configuracao["juiz"]["max_tokens"]
    teto.antes(juiz.estimar(mensagens_juiz, max_tokens=max_juiz))
    texto_juiz = juiz.completar(mensagens_juiz, max_tokens=max_juiz)
    teto.registrar(texto_juiz.custo)
    julgamento = ler_julgamento(texto_juiz.texto, pergunta.comportamento)
    return {
        "entregues": entregues,
        "resposta": {"texto": resposta.texto, "custo": _custo_json(resposta.custo), "truncada": resposta.truncada},
        "conferencias": conferencias,
        "julgamento": {
            "criterios": julgamento.criterios,
            "comportamento_certo": julgamento.comportamento_certo,
            "justificativa": julgamento.justificativa,
            "erro": julgamento.erro,
            "bruto": texto_juiz.texto if julgamento.erro else None,
            "custo": _custo_json(texto_juiz.custo),
        },
        "comportamento_certo": comportamento_final(pergunta, conferencias, julgamento),
    }


def rodar_busca(**argumentos) -> Path:
    """A rodada só de busca (US2): a mesma rodada, sem redator nem juiz."""
    return rodar(**argumentos)


__all__ = ["NENHUM", "ErroIndice", "ErroModelo", "ErroRodada", "TetoAtingido", "ler_configuracao", "rodar", "rodar_busca"]
