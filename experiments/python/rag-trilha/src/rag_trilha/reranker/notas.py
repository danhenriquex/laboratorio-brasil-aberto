"""As notas guardadas do reranker (FR-005 do R4): pagas ou calculadas uma vez, e lidas por todas as rodadas.

O arquivo `notas/<configuração>.json` é gravado a cada pergunta. Uma chamada que falha, ou um `--ate`, deixa as notas
`incompletas`, e o próximo `reranquear` retoma de onde parou. A rodada só lê notas `completas`, da mesma versão do
corpus e do conjunto.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path

from jsonschema import Draft202012Validator

from rag_trilha.reranker import ConfigReranker, ErroReranker, Reranker
from rag_trilha.reranker.leitura import pares

DIR_NOTAS = Path("notas")
ESQUEMA_NOTAS = json.loads((Path(__file__).resolve().parents[1] / "esquemas" / "notas.schema.json").read_text(encoding="utf-8"))
_VALIDADOR = Draft202012Validator(ESQUEMA_NOTAS)
# o que precisa ser igual para retomar notas já começadas
_CHAVES_DO_RERANKER = ("modelo", "fornecedor", "leitura", "candidatos", "limite_tokens")
_FONTES = ("nenhum", "provedor", "estimado")


def caminho_das_notas(nome: str, dir_notas: Path = DIR_NOTAS) -> Path:
    return dir_notas / f"{nome}.json"


def ler_notas(caminho: Path) -> dict:
    nome = caminho.stem
    if not caminho.is_file():
        raise ErroReranker(f"as notas de {nome} não existem; rode reranquear {nome}")
    notas = json.loads(caminho.read_text(encoding="utf-8"))
    erros = sorted(_VALIDADOR.iter_errors(notas), key=lambda e: list(e.path))
    if erros:
        raise ErroReranker(f"{caminho}: as notas não seguem o esquema ({erros[0].message})")
    return notas


def _gravar(caminho: Path, notas: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".json.tmp")
    temporario.write_text(json.dumps(notas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(temporario, caminho)


def _mesma_versao(notas: dict, versao_corpus: str, versao_conjunto) -> bool:
    return notas["versao_corpus"] == versao_corpus and str(notas["versao_conjunto"]) == str(versao_conjunto)


def conferir_notas(notas: dict, *, nome: str, versao_corpus: str, versao_conjunto, ids: list[str]) -> None:
    """Recusa notas incompletas, de outra versão ou sem alguma das perguntas da rodada."""
    if notas["estado"] != "completa":
        raise ErroReranker(f"as notas de {nome} não estão completas; rode reranquear {nome}")
    if not _mesma_versao(notas, versao_corpus, versao_conjunto):
        raise ErroReranker(f"as notas de {nome} são de outra versão do corpus ou do conjunto; rode reranquear {nome} --refazer")
    tem = {p["pergunta"] for p in notas["perguntas"]}
    faltam = [i for i in ids if i not in tem]
    if faltam:
        raise ErroReranker(f"as notas de {nome} não têm a pergunta {', '.join(faltam)}; rode reranquear {nome} --refazer")


def _fonte(atual: str, nova: str) -> str:
    return max(atual, nova, key=_FONTES.index)


def reranquear(
    *,
    nome: str,
    config_reranker: ConfigReranker,
    reranker: Reranker,
    perguntas: list,
    candidatos_da_pergunta: Callable[[object], tuple[list[str], list[str]]],
    texto_do_artigo: Mapping[str, str],
    texto_do_dispositivo: Mapping[str, str],
    versao_corpus: str,
    versao_conjunto,
    dir_notas: Path = DIR_NOTAS,
    ate: int | None = None,
    refazer: bool = False,
    agora: datetime | None = None,
    cronometro: Callable[[], float] = time.perf_counter,
    progresso: Callable[[str], None] = print,
) -> dict:
    """Dá as notas das perguntas que faltam, gravando a cada uma; `ate` para depois da N-ésima pergunta."""
    caminho = caminho_das_notas(nome, dir_notas)
    configurado = config_reranker.como_dict()
    notas = None
    if caminho.is_file() and not refazer:
        notas = ler_notas(caminho)
        mesmo_reranker = all(notas["reranker"].get(k) == configurado.get(k) for k in _CHAVES_DO_RERANKER)
        if not (_mesma_versao(notas, versao_corpus, versao_conjunto) and mesmo_reranker):
            raise ErroReranker(
                f"as notas de {nome} são de outra versão do corpus, do conjunto ou do reranker; rode reranquear {nome} --refazer"
            )
        if notas["estado"] == "completa":
            progresso(f"as notas de {nome} já estão completas; use --refazer para refazer")
            return notas
        progresso(f"retomando {nome} da pergunta {len(notas['perguntas']) + 1} de {len(perguntas)}")
    if notas is None:
        notas = {
            "configuracao": nome,
            "reranker": {k: configurado[k] for k in _CHAVES_DO_RERANKER} | {"versao": reranker.versao},
            "versao_corpus": versao_corpus,
            "versao_conjunto": versao_conjunto,
            "estado": "incompleta",
            "data": (agora or datetime.now(UTC)).isoformat(),
            "perguntas": [],
            "custo": {"usd": 0.0, "fonte": "nenhum"},
        }
    feitas = {p["pergunta"] for p in notas["perguntas"]}
    for posicao, pergunta in enumerate(perguntas, start=1):
        if ate is not None and posicao > ate:
            break
        if pergunta.id in feitas:
            continue
        artigos, achados = candidatos_da_pergunta(pergunta)
        lista = pares(config_reranker.leitura, artigos, achados, texto_do_artigo, texto_do_dispositivo)
        inicio = cronometro()
        try:
            avaliacao = reranker.avaliar(pergunta.texto, [p.texto for p in lista])
        except ErroReranker as erro:
            _gravar(caminho, notas)  # o que já foi feito fica, incompleto e retomável
            raise ErroReranker(
                f"o rerank falhou na pergunta {pergunta.id} ({posicao} de {len(perguntas)}): {erro}; as notas ficam incompletas",
                erro.saida,
            ) from None
        except BaseException:
            _gravar(caminho, notas)
            raise
        latencia = (cronometro() - inicio) * 1000
        if len(avaliacao.notas) != len(lista):
            _gravar(caminho, notas)
            raise ErroReranker(f"o reranker devolveu {len(avaliacao.notas)} notas para {len(lista)} textos na pergunta {pergunta.id}")
        notas["perguntas"].append({
            "pergunta": pergunta.id,
            "candidatos": artigos,
            "pares": [
                {"id": p.id, "artigo": p.artigo, "nota": float(n), "cortado": bool(c)}
                for p, n, c in zip(lista, avaliacao.notas, avaliacao.cortados, strict=True)
            ],
            "latencia_ms": round(latencia, 3),
            "custo_usd": avaliacao.custo.usd,
        })
        notas["custo"] = {
            "usd": notas["custo"]["usd"] + avaliacao.custo.usd,
            "fonte": _fonte(notas["custo"]["fonte"], avaliacao.custo.fonte),
        }
        if reranker.versao is not None:
            notas["reranker"]["versao"] = reranker.versao
        extras = getattr(reranker, "extras", None)  # o modelo aberto registra as threads e a carga
        if extras is not None:
            notas["reranker"].update({k: v for k, v in extras().items() if v is not None})
        _gravar(caminho, notas)
        progresso(f"  {pergunta.id}: {len(lista)} pares em {latencia / 1000:.1f} s ({len(notas['perguntas'])} de {len(perguntas)})")
    if len(notas["perguntas"]) == len(perguntas):
        notas["estado"] = "completa"
        notas["data"] = (agora or datetime.now(UTC)).isoformat()
    _gravar(caminho, notas)
    return notas


__all__ = ["DIR_NOTAS", "caminho_das_notas", "conferir_notas", "ler_notas", "reranquear"]
