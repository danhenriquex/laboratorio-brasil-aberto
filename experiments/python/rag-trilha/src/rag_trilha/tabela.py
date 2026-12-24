"""A tabela lado a lado das rodadas (research R9 do R1): a busca de cada modelo com as medidas e o custo do índice.

Lê só os arquivos gravados: o `rodada.json` de cada rodada e o índice da divisão dela, `indices/<modelo>.json` por
dispositivo e `indices/<modelo>--<divisão>.json` nas outras (R2). Nenhum modelo, nenhum vetor.
"""

from __future__ import annotations

import json
from pathlib import Path

from rag_trilha.indice import DIR_INDICES, nome_da_pasta

ORCAMENTO_PRINCIPAL = "4000"

TIPOS = ("literal", "parafrase", "varias_normas", "caso_concreto", "varios_saltos")
VAZIO = "—"
COLUNAS = (
    ("modelo", "Modelo"),
    ("rodada", "Rodada"),
    ("divisao", "divisão"),
    ("recall_30", "recall@30"),
    ("literal", "literal"),
    ("parafrase", "paráfrase"),
    ("varias_normas", "várias normas"),
    ("caso_concreto", "caso concreto"),
    ("varios_saltos", "vários saltos"),
    ("ndcg_10", "nDCG@10"),
    ("sancoes", "sanções nos 30"),
    ("recall_4000", "recall com 4.000 caracteres"),
    ("entregue_30", "entregue nos 30 (caracteres)"),
    ("citacao_exata", "citação exata"),
    ("tamanho_medio", "tamanho médio do trecho"),
    ("dimensao", "dimensão"),
    ("vetores", "vetores"),
    ("tempo", "indexação"),
    ("pergunta_p50", "pergunta p50"),
    ("custo", "custo de indexar"),
    ("mil_perguntas", "por mil perguntas"),
)


class ErroTabela(Exception):
    saida = 2


def _decimal(valor: float | None, casas: int = 3) -> str:
    return VAZIO if valor is None else f"{valor:.{casas}f}".replace(".", ",")


def _dolares(valor: float) -> str:
    return "US$ " + f"{valor:.6f}".rstrip("0").rstrip(".").replace(".", ",")


def _milhar(valor: float | None) -> str:
    return VAZIO if valor is None else f"{valor:,.0f}".replace(",", ".")


def _porcento(valor: float | None) -> str:
    return VAZIO if valor is None else f"{valor * 100:.1f}%".replace(".", ",")


def _ler_indice(dir_indices: Path, modelo: str, divisao: str = "dispositivo") -> dict:
    """O índice da divisão; a entrega por artigo não muda o índice, que segue o por dispositivo."""
    sufixo = "" if divisao == "dispositivo" else f"--{divisao}"
    caminho = dir_indices / f"{nome_da_pasta(modelo)}{sufixo}.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else {}


def linha_da_rodada(pasta: Path, *, dir_indices: Path = DIR_INDICES) -> dict:
    caminho = Path(pasta) / "rodada.json"
    if not caminho.is_file():
        raise ErroTabela(f"rodada {pasta} não encontrada (falta {caminho})")
    rodada = json.loads(caminho.read_text(encoding="utf-8"))
    modelo = rodada["configuracao"]["embedding"]["modelo"]
    metricas = rodada.get("metricas") or {}
    total, por_tipo = metricas.get("total") or {}, metricas.get("por_tipo") or {}
    sancoes = total.get("sancoes")
    da_rodada = rodada.get("indice") or {}
    divisao = da_rodada.get("divisao", "dispositivo")
    indice = _ler_indice(dir_indices, modelo, divisao)
    tamanho = (indice.get("tamanho_trechos") or {}).get("media")
    custo = indice.get("custo")
    linha = {
        "modelo": modelo,
        "rodada": rodada.get("id", Path(pasta).name),
        "divisao": divisao + (f", entrega {da_rodada['entrega']}" if da_rodada.get("entrega") else ""),
        "recall_30": _decimal(total.get("recall_30")),
        **{tipo: _decimal((por_tipo.get(tipo) or {}).get("recall_30")) for tipo in TIPOS},
        "ndcg_10": _decimal(total.get("ndcg_10")),
        "sancoes": f"{sancoes['nos_30']}/{sancoes['essenciais']}" if sancoes else VAZIO,
        "recall_4000": _decimal((total.get("orcamento") or {}).get(ORCAMENTO_PRINCIPAL)),
        "entregue_30": _milhar(total.get("entregue_30_chars")),
        "citacao_exata": _porcento(total.get("citacao_exata")),
        "tamanho_medio": _milhar(tamanho),
        "dimensao": str(indice["dimensao"]) if "dimensao" in indice else VAZIO,
        "vetores": f"{_decimal(indice['bytes_trechos'] / 1e6, 1)} MB" if "bytes_trechos" in indice else VAZIO,
        "tempo": f"{indice['tempo_s']:.0f} s" if "tempo_s" in indice else VAZIO,
        "pergunta_p50": f"{indice['latencia_pergunta_ms']['p50']:.0f} ms" if "latencia_pergunta_ms" in indice else VAZIO,
        "custo": VAZIO if custo is None else ("nenhum" if custo["fonte"] == "nenhum" else _dolares(custo["usd"])),
        "mil_perguntas": VAZIO if indice.get("custo_mil_perguntas_usd") is None else _dolares(indice["custo_mil_perguntas_usd"]),
    }
    return linha


def montar_tabela(pastas: list[Path], *, dir_indices: Path = DIR_INDICES) -> str:
    linhas = [linha_da_rodada(p, dir_indices=dir_indices) for p in pastas]
    texto = ["| " + " | ".join(rotulo for _, rotulo in COLUNAS) + " |", "|" + "---|" * len(COLUNAS)]
    texto += ["| " + " | ".join(linha[chave] for chave, _ in COLUNAS) + " |" for linha in linhas]
    return "\n".join(texto) + "\n"
