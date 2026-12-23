"""A rodada: roda uma configuração sobre as perguntas aprovadas e grava o resultado (data-model, "Rodada").

Estados: `em_andamento` → `completa`, ou → `incompleta` (com o motivo e sem métricas, FR-019). Cada rodada é uma pasta
nova em `rodadas/<AAAA-MM-DD>-<HHMMSS>-<configuração>/`, com `rodada.json` e `perguntas.jsonl`; uma rodada completa
não muda depois de gravada. A hora no nome deixa duas rodadas no mesmo dia lado a lado.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import yaml

from rag_trilha.busca import K_BUSCA, buscar
from rag_trilha.conjunto import Conjunto
from rag_trilha.corpus import Corpus
from rag_trilha.embeddings import Embedding, vetores_do_corpus
from rag_trilha.metricas import agregar, metricas_da_pergunta

DIR_CONFIGURACOES = Path("configuracoes")
DIR_RODADAS = Path("rodadas")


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
    if not (dados.get("embedding") or {}).get("modelo"):
        raise ErroRodada(f"{caminho}: falta embedding.modelo")
    if dados.get("busca", "densa_exata") != "densa_exata" or dados.get("trecho", "dispositivo") != "dispositivo":
        raise ErroRodada(f"{caminho}: o R0 só tem busca densa_exata com trecho por dispositivo")
    return dados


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


def rodar_busca(
    *,
    configuracao: dict,
    conjunto: Conjunto,
    corpus: Corpus,
    embedding: Embedding,
    dir_dados: Path,
    dir_rodadas: Path = DIR_RODADAS,
    agora: datetime | None = None,
    cronometro: Callable[[], float] = time.perf_counter,
) -> Path:
    perguntas = conjunto.aprovadas()
    if not perguntas:
        raise ErroRodada("nenhuma pergunta aprovada; rode aprovar")
    agora = agora or datetime.now(UTC)
    pasta = _nova_pasta(dir_rodadas, configuracao["nome"], agora)
    rodada = {
        "id": pasta.name,
        "configuracao": configuracao,
        "versao_do_conjunto": conjunto.versao,
        "corpus": {"versao": corpus.versao, "sha256": corpus.sha256},
        "data": agora.astimezone(UTC).isoformat(),
        "estado": "em_andamento",
        "so_busca": True,
        "custo": {"usd": 0, "fonte": "nenhum"},
    }
    _gravar_json(pasta / "rodada.json", rodada)

    try:
        indice = vetores_do_corpus(corpus, embedding, dir_dados)
        linhas, latencias, grupos = [], [], {}
        with (pasta / "perguntas.jsonl").open("w", encoding="utf-8") as saida:
            for pergunta in perguntas:
                inicio = cronometro()
                achados = buscar(indice, embedding.vetorizar([pergunta.texto])[0], k=K_BUSCA)
                latencias.append((cronometro() - inicio) * 1000)
                devolvidos = [a.id for a in achados]
                ganhos = {m.dispositivo: m.ganho for m in pergunta.marcacoes}
                resultado = metricas_da_pergunta(devolvidos, essenciais=pergunta.essenciais, ganhos=ganhos)
                essenciais_nos_30 = pergunta.essenciais.issubset(devolvidos) if pergunta.essenciais else None
                if pergunta.grupo:
                    grupos.setdefault(pergunta.grupo, {})[pergunta.id] = bool(essenciais_nos_30)
                linha = {
                    "pergunta": pergunta.id,
                    "tipo": pergunta.tipo,
                    "comportamento": pergunta.comportamento,
                    "grupo": pergunta.grupo,
                    "fato": pergunta.fato,
                    "devolvidos": [
                        {"id": a.id, "nivel": pergunta.nivel(a.id), "score": round(a.score, 6)} for a in achados
                    ],
                    "metricas": resultado.metricas,
                    "motivo_exclusao": resultado.motivo_exclusao,
                    "essenciais_nos_30": essenciais_nos_30,
                    "latencia_ms": round(latencias[-1], 3),
                }
                saida.write(json.dumps(linha, ensure_ascii=False) + "\n")
                linhas.append((pergunta.id, pergunta.tipo, resultado.metricas, resultado.motivo_exclusao))
    except BaseException as erro:
        rodada["estado"] = "incompleta"
        rodada["motivo"] = f"{type(erro).__name__}: {erro}"
        _gravar_json(pasta / "rodada.json", rodada)
        if isinstance(erro, Exception):
            raise ErroRodada(f"rodada {pasta.name} incompleta: {rodada['motivo']}", saida=3) from erro
        raise

    rodada["metricas"] = {**agregar(linhas), "grupos": grupos}
    rodada["latencia_busca_ms"] = _percentis(latencias)
    rodada["estado"] = "completa"
    _gravar_json(pasta / "rodada.json", rodada)
    return pasta
