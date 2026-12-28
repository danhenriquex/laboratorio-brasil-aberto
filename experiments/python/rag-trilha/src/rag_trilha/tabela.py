"""A tabela lado a lado das rodadas (research R9 do R1): a busca de cada rodada com as medidas e o custo do índice.

Lê só os arquivos gravados: o `rodada.json` de cada rodada e o índice da divisão dela, `indices/<modelo>.json` por
dispositivo e `indices/<modelo>--<divisão>.json` nas outras (R2); a esparsa, `indices/esparso--<nome>.json` (R3).
Nenhum modelo, nenhum vetor. No S1, a rodada pelo banco mostra o banco, os vizinhos em comum com a exata e o tempo
dentro do banco, e o tamanho do índice passa a ser o espaço no banco, lido da carga (`bancos/cargas/<configuração>.json`).
No R4, a rodada com reranker mostra o modelo e os candidatos, a leitura, o tempo e o custo dele, lidos do bloco
`reranker` da rodada. No R5, a rodada com transformação mostra a técnica, a pergunta que o reranker leu, o tempo da
transformação e o custo dela (com o embedding do texto transformado) e o total por mil perguntas.
"""

from __future__ import annotations

import json
from pathlib import Path

from rag_trilha.banco import DIR_CARGAS
from rag_trilha.indice import DIR_INDICES, nome_da_pasta

ORCAMENTO_PRINCIPAL = "4000"

TIPOS = ("literal", "parafrase", "varias_normas", "caso_concreto", "varios_saltos")
VAZIO = "—"
COLUNAS = (
    ("modelo", "Modelo"),
    ("rodada", "Rodada"),
    ("divisao", "divisão"),
    ("busca", "busca"),
    ("banco", "banco"),
    ("reranker", "reranker"),
    ("leitura", "leitura"),
    ("recall_30", "recall@30"),
    ("literal", "literal"),
    ("parafrase", "paráfrase"),
    ("varias_normas", "várias normas"),
    ("caso_concreto", "caso concreto"),
    ("varios_saltos", "vários saltos"),
    ("mrr", "MRR"),
    ("ndcg_10", "nDCG@10"),
    ("sancoes", "sanções nos 30"),
    ("recall_2000", "recall com 2.000 caracteres"),
    ("recall_4000", "recall com 4.000 caracteres"),
    ("em_comum", "vizinhos em comum (30 / 100)"),
    ("entregue_30", "entregue nos 30 (caracteres)"),
    ("citacao_exata", "citação exata"),
    ("tamanho_medio", "tamanho médio do trecho"),
    ("dimensao", "dimensão"),
    ("vetores", "tamanho do índice"),
    ("tempo", "indexação"),
    ("pergunta_p50", "pergunta p50"),
    ("busca_p50", "busca p50"),
    ("no_banco_p50", "busca no banco p50"),
    ("custo", "custo de indexar"),
    ("mil_perguntas", "por mil perguntas"),
    ("reranker_p50", "reranker p50"),
    ("reranker_mil", "reranker por mil perguntas"),
    ("transformacao", "transformação"),
    ("pergunta_lida", "pergunta lida"),
    ("transformacao_p50", "transformação p50"),
    ("transformacao_mil", "transformação por mil perguntas"),
    ("total_mil", "total por mil perguntas"),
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


def _megabytes(valor: int | None) -> str:
    """Os vetores do índice denso ou o arquivo do índice esparso (FR-009 do R3)."""
    return VAZIO if valor is None else f"{_decimal(valor / 1e6, 1)} MB"


def _segundos(valor: float) -> str:
    return f"{valor:.0f} s" if valor >= 10 else f"{_decimal(valor, 1)} s"


def _busca(da_rodada: dict) -> str:
    """densa, esparsa no <unidade> ou híbrida: esparsa no <unidade>, k <k>; a rodada do R1 e do R2 é densa."""
    tipo = da_rodada.get("busca", "densa")
    unidade = (da_rodada.get("esparsa") or {}).get("divisao")
    if tipo == "esparsa":
        return f"esparsa no {unidade}"
    if tipo == "hibrida":
        return f"híbrida: esparsa no {unidade}, k {da_rodada.get('k_rrf')}"
    return "densa"


def _ler_indice_esparso(dir_indices: Path, nome: str) -> dict:
    caminho = dir_indices / f"esparso--{nome}.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else {}


def ler_indice_da_divisao(dir_indices: Path, modelo: str, divisao: str = "dispositivo") -> dict:
    """O índice da divisão; a entrega por artigo não muda o índice, que segue o por dispositivo."""
    sufixo = "" if divisao == "dispositivo" else f"--{divisao}"
    caminho = dir_indices / f"{nome_da_pasta(modelo)}{sufixo}.json"
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.is_file() else {}


def _banco(banco: dict | None) -> str:
    """O banco da rodada (S1); sem ele, a densa ordena em NumPy, na memória do processo."""
    return "memória" if not banco else f"{banco['nome']} {banco['indice']} {banco['precisao']}"


def _em_comum(em_comum: dict | None) -> str:
    return VAZIO if not em_comum else f"{_decimal(em_comum.get('30'))} / {_decimal(em_comum.get('100'))}"


def _reranker(reranker: dict | None) -> dict:
    """As colunas do R4; traço nas rodadas sem reranker."""
    if not reranker:
        return {"reranker": VAZIO, "leitura": VAZIO, "reranker_p50": VAZIO, "reranker_mil": VAZIO}
    nome = reranker["modelo"] + (f" ({reranker['arquitetura']})" if reranker.get("arquitetura") else "")
    p50_ms = reranker["latencia_ms"]["p50"]
    custo = reranker.get("custo_mil_perguntas_usd")
    return {
        "reranker": f"{nome}, {reranker['candidatos']} candidatos",
        "leitura": reranker["leitura"],
        "reranker_p50": f"{p50_ms:.0f} ms" if p50_ms < 1000 else f"{_decimal(p50_ms / 1000, 1)} s",
        "reranker_mil": VAZIO if custo is None else ("nenhum" if custo == 0 else _dolares(custo)),
    }


def _tempo(ms: float) -> str:
    return f"{ms:.0f} ms" if ms < 1000 else f"{_decimal(ms / 1000, 1)} s"


def _transformacao(transformacao: dict | None, reranker: dict | None) -> dict:
    """As colunas do R5; a pergunta lida é a do reranker (o R4 lia a original) e traço sem reranker."""
    lida = (reranker.get("pergunta") or "original") if reranker else VAZIO
    if not transformacao:
        return {"transformacao": VAZIO, "pergunta_lida": lida, "transformacao_p50": VAZIO, "transformacao_mil": VAZIO,
                "total_mil": VAZIO}
    versoes = f", {transformacao['versoes']} versões" if transformacao["tecnica"] == "multiplas" else ""
    custo = transformacao["custo_mil_perguntas_usd"]
    return {
        "transformacao": f"{transformacao['tecnica']}{versoes} ({transformacao['prompt']}, {transformacao['modelo'].split('/')[-1]})",
        "pergunta_lida": lida,
        "transformacao_p50": _tempo(transformacao["latencia_ms"]["p50"]),
        "transformacao_mil": _dolares(round(custo["transformacao"] + custo["embedding"], 6)),
        "total_mil": _dolares(custo["total"]),
    }


def _espaco_da_carga(dir_cargas: Path, nome: str) -> int | None:
    """O espaço no banco, da carga atual da configuração; a carga é refeita a cada indexar, e o espaço quase não muda."""
    caminho = Path(dir_cargas) / f"{nome}.json"
    return json.loads(caminho.read_text(encoding="utf-8")).get("espaco_bytes") if caminho.is_file() else None


def linha_da_rodada(pasta: Path, *, dir_indices: Path = DIR_INDICES, dir_cargas: Path = DIR_CARGAS) -> dict:
    caminho = Path(pasta) / "rodada.json"
    if not caminho.is_file():
        raise ErroTabela(f"rodada {pasta} não encontrada (falta {caminho})")
    rodada = json.loads(caminho.read_text(encoding="utf-8"))
    metricas = rodada.get("metricas") or {}
    total, por_tipo = metricas.get("total") or {}, metricas.get("por_tipo") or {}
    sancoes = total.get("sancoes")
    da_rodada = rodada.get("indice") or {}
    divisao = da_rodada.get("divisao", "dispositivo")
    esparsa_so = da_rodada.get("busca") == "esparsa"
    modelo = None if esparsa_so else rodada["configuracao"]["embedding"]["modelo"]
    # a esparsa não tem modelo nem vetor: só o tempo de montar o índice, na máquina, e o tamanho dele (R3)
    indice = (
        {k: v for k, v in _ler_indice_esparso(dir_indices, da_rodada["esparsa"]["nome"]).items() if k in ("tempo_s", "bytes_indice")}
        if esparsa_so
        else ler_indice_da_divisao(dir_indices, modelo, divisao)
    )
    busca_ms = (rodada.get("latencia_busca_ms") or {}).get("p50")
    orcamento = total.get("orcamento") or {}
    tamanho = (indice.get("tamanho_trechos") or {}).get("media")
    custo = indice.get("custo")
    banco = da_rodada.get("banco")
    no_banco_ms = (rodada.get("latencia_no_banco_ms") or {}).get("p50")
    espaco = _espaco_da_carga(dir_cargas, rodada["configuracao"]["nome"]) if banco else indice.get("bytes_trechos", indice.get("bytes_indice"))
    linha = {
        "modelo": modelo or VAZIO,
        "rodada": rodada.get("id", Path(pasta).name),
        "divisao": divisao + (f", entrega {da_rodada['entrega']}" if da_rodada.get("entrega") else ""),
        "busca": _busca(da_rodada),
        "banco": _banco(banco),
        "em_comum": _em_comum(da_rodada.get("vizinhos_em_comum")),
        "recall_30": _decimal(total.get("recall_30")),
        **{tipo: _decimal((por_tipo.get(tipo) or {}).get("recall_30")) for tipo in TIPOS},
        "mrr": _decimal(total.get("mrr")),
        "ndcg_10": _decimal(total.get("ndcg_10")),
        "sancoes": f"{sancoes['nos_30']}/{sancoes['essenciais']}" if sancoes else VAZIO,
        "recall_2000": _decimal(orcamento.get("2000")),
        "recall_4000": _decimal(orcamento.get(ORCAMENTO_PRINCIPAL)),
        "entregue_30": _milhar(total.get("entregue_30_chars")),
        "citacao_exata": _porcento(total.get("citacao_exata")),
        "tamanho_medio": _milhar(tamanho),
        "dimensao": str(indice["dimensao"]) if "dimensao" in indice else VAZIO,
        "vetores": _megabytes(espaco),
        "tempo": _segundos(indice["tempo_s"]) if "tempo_s" in indice else VAZIO,
        "pergunta_p50": f"{indice['latencia_pergunta_ms']['p50']:.0f} ms" if "latencia_pergunta_ms" in indice else VAZIO,
        "custo": VAZIO if custo is None else ("nenhum" if custo["fonte"] == "nenhum" else _dolares(custo["usd"])),
        "busca_p50": VAZIO if busca_ms is None else f"{_decimal(busca_ms, 1)} ms",
        "no_banco_p50": VAZIO if no_banco_ms is None else f"{_decimal(no_banco_ms, 1)} ms",
        "mil_perguntas": VAZIO if indice.get("custo_mil_perguntas_usd") is None else _dolares(indice["custo_mil_perguntas_usd"]),
        **_reranker(rodada.get("reranker")),
        **_transformacao(rodada.get("transformacao"), rodada.get("reranker")),
    }
    return linha


def montar_tabela(pastas: list[Path], *, dir_indices: Path = DIR_INDICES, dir_cargas: Path = DIR_CARGAS) -> str:
    linhas = [linha_da_rodada(p, dir_indices=dir_indices, dir_cargas=dir_cargas) for p in pastas]
    texto = ["| " + " | ".join(rotulo for _, rotulo in COLUNAS) + " |", "|" + "---|" * len(COLUNAS)]
    texto += ["| " + " | ".join(linha[chave] for chave, _ in COLUNAS) + " |" for linha in linhas]
    return "\n".join(texto) + "\n"
