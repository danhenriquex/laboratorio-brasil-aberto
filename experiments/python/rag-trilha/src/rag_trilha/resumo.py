"""O resumo da trilha (T016 e T017 do R3): as rodadas de referência de cada passo num JSON só, para o site.

Lê só arquivos gravados: `referencias.yaml` (os passos, a hipótese de cada um e as rodadas que contam), o `rodada.json`
de cada rodada, o índice denso da divisão (para o custo) e o `orcamento.json`. Nenhum modelo, nenhum vetor, e nenhum
texto de pergunta: o `perguntas.jsonl` das rodadas não é lido. Sem data de geração, para o JSON só mudar quando as
rodadas ou as referências mudam.
"""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

import yaml

from rag_trilha.indice import DIR_INDICES
from rag_trilha.orcamento import ARQUIVO as ARQUIVO_ORCAMENTO
from rag_trilha.rodada import DIR_RODADAS
from rag_trilha.tabela import ler_indice_da_divisao

ESQUEMA_TRILHA = json.loads(resources.files("rag_trilha").joinpath("esquemas/trilha.schema.json").read_text(encoding="utf-8"))
REFERENCIAS = Path("referencias.yaml")
SAIDA = Path("../../../docs/dados/trilha-rag.json")
PAPEIS = ("ponto de partida", "escolhido", "comparada")
ORCAMENTOS = ("2000", "4000", "8000")
CASAS = 4


class ErroResumo(Exception):
    saida = 2


def _numero(valor: float | None) -> float | None:
    return None if valor is None else round(valor, CASAS)


def _dolares(valor: float | None) -> float | None:
    """O custo com as casas do orçamento (6), que as 4 das medidas arredondariam."""
    return None if valor is None else round(valor, 6)


def _medidas(metricas: dict) -> dict:
    orcamento = metricas.get("orcamento") or {}
    sancoes = metricas.get("sancoes")
    return {
        "perguntas": metricas.get("perguntas"),
        **{chave: _numero(metricas.get(chave)) for chave in ("recall_5", "recall_10", "recall_30", "mrr", "ndcg_10")},
        **{f"recall_{orc}": _numero(orcamento.get(orc)) for orc in ORCAMENTOS},
        "citacao_exata": _numero(metricas.get("citacao_exata")),
        "sancoes": {"essenciais": sancoes["essenciais"], "nos_30": sancoes["nos_30"]} if sancoes else None,
    }


def _configuracao(rodada: dict) -> dict:
    configuracao, indice = rodada.get("configuracao") or {}, rodada.get("indice") or {}
    trecho = configuracao.get("trecho") or {}
    if isinstance(trecho, str):  # o R0 e o R1 gravavam só o nome da divisão
        trecho = {"divisao": trecho}
    esparsa = (indice.get("esparsa") or {}).get("divisao")
    return {
        "nome": configuracao.get("nome", rodada.get("id")),
        "embedding": (configuracao.get("embedding") or {}).get("modelo"),
        "divisao": indice.get("divisao") or trecho.get("divisao") or "dispositivo",
        "entrega": indice.get("entrega") or trecho.get("entrega"),
        "busca": {"tipo": indice.get("busca", "densa"), "esparsa": esparsa, "k_rrf": indice.get("k_rrf")},
        "banco": _banco(indice.get("banco")),
        "reranker": _reranker(rodada.get("reranker")),
        "transformacao": _transformacao(rodada.get("transformacao")),
    }


def _transformacao(transformacao: dict | None) -> dict | None:
    """R5: a transformação da pergunta; nula nas rodadas sem ela."""
    if not transformacao:
        return None
    return {k: transformacao[k] for k in ("tecnica", "modelo", "prompt", "versoes")}


def _custo_da_transformacao(transformacao: dict | None) -> float | None:
    """R5: a transformação e o embedding do texto transformado, por mil perguntas; o reranker tem o campo dele."""
    if not transformacao:
        return None
    custo = transformacao["custo_mil_perguntas_usd"]
    return _dolares(custo["transformacao"] + custo["embedding"])


def _reranker(reranker: dict | None) -> dict | None:
    """R4: o reranker que reordenou os candidatos; nulo nas rodadas sem ele."""
    if not reranker:
        return None
    return {
        "modelo": reranker["modelo"],
        "fornecedor": reranker["fornecedor"],
        "arquitetura": reranker.get("arquitetura", "cross_encoder"),
        "leitura": reranker["leitura"],
        "candidatos": reranker["candidatos"],
        "pergunta": reranker.get("pergunta", "original"),  # o R4 lia a pergunta original
    }


def _banco(banco: dict | None) -> dict | None:
    """S1: o banco da rodada, com os parâmetros efetivos da carga; nulo na densa em NumPy e nas rodadas antigas."""
    if not banco:
        return None
    return {"nome": banco["nome"], "indice": banco["indice"], "precisao": banco["precisao"], "parametros": banco.get("parametros") or {}}


def _custo_do_indice(config: dict, dir_indices: Path) -> float | None:
    """A esparsa monta o índice na máquina, sem custo; a densa e a híbrida pagam o índice denso da divisão."""
    if config["busca"]["tipo"] == "esparsa":
        return 0
    custo = ler_indice_da_divisao(dir_indices, config["embedding"], config["divisao"]).get("custo")
    return None if custo is None else custo["usd"]


def _rodada(nome: str, passo: str, papel: str, dir_rodadas: Path, dir_indices: Path) -> dict:
    if papel not in PAPEIS:
        raise ErroResumo(f"papel desconhecido na rodada {nome} do {passo}: {papel} (use {', '.join(PAPEIS)})")
    caminho = Path(dir_rodadas) / nome / "rodada.json"
    if not caminho.is_file():
        raise ErroResumo(f"rodada {nome} do {passo} não encontrada (falta {caminho})")
    rodada = json.loads(caminho.read_text(encoding="utf-8"))
    metricas = rodada.get("metricas") or {}
    config = _configuracao(rodada)
    indice = rodada.get("indice") or {}
    return {
        "id": nome,
        "passo": passo,
        "papel": papel,
        "configuracao": config,
        "total": _medidas(metricas.get("total") or {}),
        "por_tipo": {tipo: _medidas(valores) for tipo, valores in (metricas.get("por_tipo") or {}).items()},
        "busca_p50_ms": _numero((rodada.get("latencia_busca_ms") or {}).get("p50")),
        "custo_indice_usd": _custo_do_indice(config, Path(dir_indices)),
        "vizinhos_em_comum": {n: _numero(v) for n, v in em_comum.items()} if (em_comum := indice.get("vizinhos_em_comum")) else None,
        "no_banco_p50_ms": _numero((rodada.get("latencia_no_banco_ms") or {}).get("p50")),
        "reranker_p50_ms": _numero((rodada.get("reranker") or {}).get("latencia_ms", {}).get("p50")),
        "reranker_mil_perguntas_usd": _dolares((rodada.get("reranker") or {}).get("custo_mil_perguntas_usd")),
        "transformacao_p50_ms": _numero(((rodada.get("transformacao") or {}).get("latencia_ms") or {}).get("p50")),
        "transformacao_mil_perguntas_usd": _custo_da_transformacao(rodada.get("transformacao")),
    }


def _gate(nome: str, passo: str, dir_rodadas: Path) -> dict:
    """R7: a separação e as recusas da rodada do gate; o intervalo das recusas é o do bootstrap estratificado."""
    caminho = Path(dir_rodadas) / nome / "gate.json"
    if not caminho.is_file():
        raise ErroResumo(f"rodada do gate {nome} do {passo} não encontrada (falta {caminho})")
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    sep, gate = dados["separacao"], dados["gate"]

    def recusas(chave: str) -> dict:
        r = gate[chave]
        return {"n": r["n"], "de": r["de"], "ic95": [_numero(x) for x in r["ic95_bootstrap"]]}

    return {
        "rodada": nome,
        "auc": _numero(sep["auc"]),
        "auc_ic95": [_numero(x) for x in sep["auc_ic95"]],
        "recusas_certas": recusas("recusas_certas"),
        "recusas_sem_motivo": recusas("recusas_sem_motivo"),
        "limiar_do_produto": _numero(gate["limiar_do_produto"]["valor"]),
    }


def montar_resumo(
    referencias: dict,
    *,
    dir_rodadas: Path = DIR_RODADAS,
    dir_indices: Path = DIR_INDICES,
    arquivo_orcamento: Path = ARQUIVO_ORCAMENTO,
) -> dict:
    passos, rodadas = [], []
    for passo in referencias.get("passos") or []:
        passos.append({chave: passo.get(chave) for chave in ("id", "titulo", "pergunta", "results", "escolha")}
                      | {"hipotese": list(passo.get("hipotese") or [])}
                      | ({"gate": _gate(passo["gate"], passo["id"], dir_rodadas)} if passo.get("gate") else {}))
        rodadas += [_rodada(r["rodada"], passo["id"], r["papel"], dir_rodadas, dir_indices) for r in passo.get("rodadas") or []]
    orcamento = json.loads(Path(arquivo_orcamento).read_text(encoding="utf-8"))
    return {
        "versao": 1,
        "orcamento": {"teto_usd": orcamento["teto_total_usd"], "gasto_usd": orcamento["gasto_usd"]},
        "passos": [{chave: p[chave] for chave in ("id", "titulo", "pergunta", "results", "hipotese", "escolha", "gate") if chave in p}
                   for p in passos],
        "rodadas": rodadas,
    }


def ler_referencias(caminho: Path = REFERENCIAS) -> dict:
    if not Path(caminho).is_file():
        raise ErroResumo(f"{caminho} não encontrado: é a lista das rodadas de referência de cada passo")
    return yaml.safe_load(Path(caminho).read_text(encoding="utf-8")) or {}


def gravar_resumo(resumo: dict, saida: Path) -> None:
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
