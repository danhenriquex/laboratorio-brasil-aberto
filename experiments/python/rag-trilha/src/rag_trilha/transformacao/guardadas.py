"""As transformações guardadas do R5 (research R3): pagas uma vez e lidas por todas as rodadas.

O arquivo `transformacoes/<técnica>-<prompt>-<modelo>.json` é gravado a cada pergunta. Um `--ate`, ou uma chamada que
falha, deixa as transformações `incompletas`, e o próximo `transformar` retoma de onde parou. Com todas as perguntas
feitas, os textos são vetorizados com o embedding da configuração; os vetores vão para `dados/` (fora do Git), com o
`sha256` anotado no JSON, e só então as transformações ficam `completas`.

Se o modelo não devolve o formato pedido, a pergunta é transformada de novo uma vez; se falhar de novo, ela fica sem
texto (`caiu_na_original`), e a busca usa só a pergunta original.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from jsonschema import Draft202012Validator

from rag_trilha.indice import nome_da_pasta
from rag_trilha.modelos import ErroModelo, Preco
from rag_trilha.orcamento import NENHUM, Custo, TetoAtingido
from rag_trilha.transformacao import ConfigTransformacao, ErroTransformacao
from rag_trilha.transformacao.prompts import ErroFormato, ler_resposta, mensagens

DIR_TRANSFORMACOES = Path("transformacoes")
ESQUEMA_TRANSFORMACOES = json.loads(
    (Path(__file__).resolve().parents[1] / "esquemas" / "transformacoes.schema.json").read_text(encoding="utf-8")
)
_VALIDADOR = Draft202012Validator(ESQUEMA_TRANSFORMACOES)
_CHAVES = ("tecnica", "prompt", "modelo", "versoes", "inclui_hyde")


def caminho_das_transformacoes(nome: str, dir_transformacoes: Path = DIR_TRANSFORMACOES) -> Path:
    return dir_transformacoes / f"{nome}.json"


def ler_transformacoes(caminho: Path) -> dict:
    if not caminho.is_file():
        raise ErroTransformacao(f"as transformações {caminho.stem} não existem; rode transformar")
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    erros = sorted(_VALIDADOR.iter_errors(dados), key=lambda e: list(e.path))
    if erros:
        raise ErroTransformacao(f"{caminho}: as transformações não seguem o esquema ({erros[0].message})")
    return dados


def _gravar(caminho: Path, dados: dict) -> None:
    _VALIDADOR.validate(dados)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".json.tmp")
    temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(temporario, caminho)


def _chave(config: ConfigTransformacao) -> dict:
    return {"tecnica": config.tecnica, "prompt": config.prompt, "modelo": config.modelo, "versoes": config.versoes,
            "inclui_hyde": config.inclui_hyde}


def _novo(config: ConfigTransformacao, versao_corpus: str, versao_conjunto) -> dict:
    return {
        **_chave(config), "versao_modelo": None, "versao_corpus": versao_corpus, "versao_conjunto": versao_conjunto,
        "estado": "incompleta", "data": datetime.now(UTC).isoformat(), "perguntas": [],
        "custo": {"usd": 0.0, "fonte": "nenhum"}, "vetores": None,
    }


def _mesma_versao(dados: dict, versao_corpus: str, versao_conjunto) -> bool:
    return dados["versao_corpus"] == versao_corpus and str(dados["versao_conjunto"]) == str(versao_conjunto)


def existentes(config: ConfigTransformacao, caminho: Path, versao_corpus: str, versao_conjunto) -> dict | None:
    """As transformações já começadas desta chave e versão; recusa as de outra chave ou versão."""
    if not caminho.is_file():
        return None
    dados = ler_transformacoes(caminho)
    if any(dados[c] != v for c, v in _chave(config).items()) or not _mesma_versao(dados, versao_corpus, versao_conjunto):
        raise ErroTransformacao(f"as transformações {caminho.stem} são de outra configuração ou de outra versão do corpus "
                                "ou do conjunto; use --refazer para refazer")
    return dados


def _custo_total(dados: dict, custo: Custo) -> None:
    total = dados["custo"]
    anterior = Custo(usd=total["usd"], tokens_entrada=0, tokens_saida=0, fonte=total["fonte"])
    somado = anterior.mais(custo)
    dados["custo"] = {"usd": somado.usd, "fonte": somado.fonte}


def _uma_chamada(modelo, tecnica: str, config: ConfigTransformacao, texto: str, versoes: int, ao_gastar):
    """Uma técnica para uma pergunta: os textos (ou None depois de dois formatos ruins), o custo e o tempo."""
    custo, tempo_ms = NENHUM, 0.0
    for _tentativa in range(2):
        inicio = time.perf_counter()
        resposta = modelo.completar(mensagens(tecnica, config.prompt, texto), max_tokens=config.max_tokens)
        tempo_ms = (time.perf_counter() - inicio) * 1000
        custo = custo.mais(resposta.custo)
        if ao_gastar:
            ao_gastar(resposta.custo)
        try:
            return ler_resposta(tecnica, resposta.texto, versoes), custo, tempo_ms, getattr(resposta, "modelo", None)
        except ErroFormato:
            continue
    return None, custo, tempo_ms, getattr(resposta, "modelo", None)


def transformar_pergunta(config: ConfigTransformacao, modelo, pergunta, ao_gastar=None) -> tuple[dict, str | None, Custo]:
    """A entrada de uma pergunta no arquivo; nas múltiplas com o HyDE, duas chamadas, e os quatro textos juntos."""
    chamadas = _chamadas(config)
    textos, custo, tempo_ms, versao, caiu = [], NENHUM, 0.0, None, False
    for tecnica, versoes in chamadas:
        lidos, gasto, ms, devolvido = _uma_chamada(modelo, tecnica, config, pergunta.texto, versoes, ao_gastar)
        custo, tempo_ms, versao = custo.mais(gasto), tempo_ms + ms, devolvido or versao
        if lidos is None:
            caiu = True
            break
        textos.extend(lidos)
    entrada = {
        "pergunta": pergunta.id,
        "textos": [] if caiu else textos,
        "caiu_na_original": caiu,
        "tokens": {"entrada": custo.tokens_entrada, "saida": custo.tokens_saida},
        "custo_usd": custo.usd,
        "tempo_ms": round(tempo_ms, 3),
    }
    return entrada, versao, custo


def gerar(
    config: ConfigTransformacao,
    perguntas: list,
    modelo,
    *,
    caminho: Path,
    versao_corpus: str,
    versao_conjunto,
    ate: int | None = None,
    refazer: bool = False,
    ao_progredir: Callable[[int, int, str], None] | None = None,
    ao_gastar: Callable[[Custo], None] | None = None,
) -> dict:
    """Transforma as perguntas que faltam, gravando a cada uma; `ate` para depois da N-ésima pergunta."""
    dados = None if refazer else existentes(config, caminho, versao_corpus, versao_conjunto)
    if dados is None:
        dados = _novo(config, versao_corpus, versao_conjunto)
    feitas = {p["pergunta"] for p in dados["perguntas"]}
    for posicao, pergunta in enumerate(perguntas[:ate] if ate else perguntas, start=1):
        if pergunta.id in feitas:
            continue
        try:
            entrada, versao, custo = transformar_pergunta(config, modelo, pergunta, ao_gastar)
        except (ErroModelo, TetoAtingido) as erro:
            _gravar(caminho, dados)
            raise ErroTransformacao(f"a transformação falhou na pergunta {pergunta.id} ({posicao} de {len(perguntas)}): {erro}; "
                                    "as transformações ficam incompletas", saida=3) from None
        dados["perguntas"].append(entrada)
        dados["versao_modelo"] = versao or dados["versao_modelo"]
        _custo_total(dados, custo)
        dados["estado"] = "incompleta"
        dados["vetores"] = None
        dados["data"] = datetime.now(UTC).isoformat()
        _gravar(caminho, dados)
        if ao_progredir:
            ao_progredir(posicao, len(perguntas), pergunta.id)
    ordem = {p.id: i for i, p in enumerate(perguntas)}
    dados["perguntas"].sort(key=lambda p: ordem.get(p["pergunta"], len(ordem)))
    _gravar(caminho, dados)
    return dados


def _chamadas(config: ConfigTransformacao) -> list[tuple[str, int]]:
    return [(config.tecnica, config.versoes)] + ([("hyde", 1)] if config.inclui_hyde else [])


def estimar_transformacoes(config: ConfigTransformacao, perguntas: list, *, preco_embedding_por_milhao: float = 0.0
                           ) -> tuple[int, float, float]:
    """O pior caso das perguntas: cerca de 3 caracteres por token na entrada e o `max_tokens` inteiro na saída, e cada
    texto gerado vetorizado com até `max_tokens` tokens. Devolve os tokens do modelo e os dólares do modelo e do embedding."""
    preco = Preco(**config.preco) if config.preco else Preco(0.0, 0.0)
    entrada = saida = textos = 0
    for pergunta in perguntas:
        for tecnica, versoes in _chamadas(config):
            entrada += math.ceil(len(mensagens(tecnica, config.prompt, pergunta.texto)[0]["content"]) / 3)
            saida += config.max_tokens
            textos += versoes
    embedding = textos * config.max_tokens * preco_embedding_por_milhao / 1e6
    return entrada + saida, preco.custo(entrada, saida), embedding


def faltam(dados: dict, perguntas: list) -> list[str]:
    feitas = {p["pergunta"] for p in dados["perguntas"]}
    return [p.id for p in perguntas if p.id not in feitas]


def _arquivo_dos_vetores(dir_dados: Path, modelo_embedding: str, nome: str) -> Path:
    return dir_dados / "vetores" / nome_da_pasta(modelo_embedding) / "transformacoes" / f"{nome}.npz"


def vetorizar(dados: dict, *, caminho: Path, embedding, formato, modelo_embedding: str, dir_dados: Path) -> dict:
    """Vetoriza os textos de todas as perguntas e completa as transformações."""
    ids, textos = [], []
    for entrada in dados["perguntas"]:
        for i, texto in enumerate(entrada["textos"]):
            ids.append(f"{entrada['pergunta']}#{i}")
            textos.append(formato.na_pergunta(texto))
    matriz = embedding.vetorizar(textos) if textos else np.zeros((0, 1), dtype=np.float32)
    arquivo = _arquivo_dos_vetores(dir_dados, modelo_embedding, caminho.stem)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    provisorio = arquivo.with_suffix(".parcial.npz")
    np.savez(provisorio, ids=np.array(ids), matriz=np.asarray(matriz, dtype=np.float32))
    provisorio.replace(arquivo)
    gasto = getattr(embedding, "gasto", NENHUM)
    dados["vetores"] = {
        "modelo": modelo_embedding,
        "dimensao": int(matriz.shape[1]),
        "arquivo": str(arquivo.relative_to(dir_dados)),
        "sha256": hashlib.sha256(arquivo.read_bytes()).hexdigest(),
        "custo_usd": gasto.usd,
    }
    dados["estado"] = "completa"
    dados["data"] = datetime.now(UTC).isoformat()
    _gravar(caminho, dados)
    return dados


def conferir_transformacoes(dados: dict, *, nome: str, versao_corpus: str, versao_conjunto, ids: list[str]) -> None:
    """Recusa transformações incompletas, de outra versão ou sem alguma das perguntas com essenciais."""
    if dados["estado"] != "completa" or dados["vetores"] is None:
        raise ErroTransformacao(f"as transformações {nome} não estão completas; rode transformar")
    if not _mesma_versao(dados, versao_corpus, versao_conjunto):
        raise ErroTransformacao(f"as transformações {nome} são de outra versão do corpus ou do conjunto; rode transformar --refazer")
    feitas = {p["pergunta"] for p in dados["perguntas"]}
    faltando = [i for i in ids if i not in feitas]
    if faltando:
        raise ErroTransformacao(f"as transformações {nome} não têm {', '.join(faltando)}; rode transformar")


def vetores_por_pergunta(dados: dict, dir_dados: Path) -> dict[str, list[np.ndarray]]:
    """Os vetores de cada pergunta, na ordem dos textos; recusa o arquivo que não bate com o `sha256` guardado."""
    info = dados["vetores"]
    arquivo = dir_dados / info["arquivo"]
    if not arquivo.is_file() or hashlib.sha256(arquivo.read_bytes()).hexdigest() != info["sha256"]:
        raise ErroTransformacao(f"os vetores de {Path(info['arquivo']).stem} faltam ou não batem com o sha256 guardado; "
                                "rode transformar --vetorizar")
    with np.load(arquivo, allow_pickle=False) as npz:
        ids = [str(i) for i in npz["ids"]]
        matriz = np.asarray(npz["matriz"], dtype=np.float32)
    por_pergunta: dict[str, list[np.ndarray]] = {p["pergunta"]: [] for p in dados["perguntas"]}
    for id_, vetor in zip(ids, matriz, strict=True):
        por_pergunta[id_.rsplit("#", 1)[0]].append(vetor)
    return por_pergunta


def percentis_do_tempo(dados: dict) -> dict:
    tempos = [p["tempo_ms"] for p in dados["perguntas"]]
    if not tempos:
        return {"p50": 0.0, "p95": 0.0}
    return {"p50": round(float(np.percentile(tempos, 50)), 3), "p95": round(float(np.percentile(tempos, 95)), 3)}


__all__ = [
    "DIR_TRANSFORMACOES",
    "ESQUEMA_TRANSFORMACOES",
    "caminho_das_transformacoes",
    "conferir_transformacoes",
    "estimar_transformacoes",
    "existentes",
    "faltam",
    "gerar",
    "ler_transformacoes",
    "percentis_do_tempo",
    "transformar_pergunta",
    "vetores_por_pergunta",
    "vetorizar",
]
