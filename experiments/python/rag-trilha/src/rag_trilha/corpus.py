"""O corpus na versão do conjunto: a compilação do CTB lida pelo leitor do E10 (research R2).

A cópia vem, nesta ordem: da pasta de verificação do E10, da cópia guardada em `dados/corpus/`, ou do endereço
público do normas.leg.br por UUID. O SHA-256 da cópia é conferido contra o do conjunto.

Só os nós com texto viram trecho. O artigo não tem texto próprio (fica no caput, nos parágrafos e nas sanções), e o
vetado ou revogado não tem texto. O trecho é o texto como a compilação o escreve, com o rótulo de origem; o caput
é escrito com o rótulo do artigo ("Art. 305. Afastar-se...").
"""

from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import httpx
from normas_transito.leitura import ErroLeitura, ler_compilacao

VERSAO = "1bc08fd5-cf68-4863-a4f6-dfd07874aad1"
URL_PUBLICA = "https://normas.leg.br/api/public"
USER_AGENT = "laboratorio-brasil-aberto/0.1"
PRAZO_DOWNLOAD_S = 60.0


class ErroCorpus(Exception):
    def __init__(self, mensagem: str, saida: int = 2) -> None:
        super().__init__(mensagem)
        self.saida = saida


@dataclass(frozen=True)
class Dispositivo:
    id: str
    nivel: str
    rotulo: str
    texto: str
    estado: str
    alteracoes: tuple[str, ...]
    ordem: int


@dataclass(frozen=True)
class Corpus:
    versao: str
    sha256: str
    trechos: dict[str, Dispositivo]
    ids: frozenset[str]
    contagem_dispositivos: Counter
    contagem_trechos: Counter

    def existe(self, id_: str) -> bool:
        return id_ in self.ids

    def tem_texto(self, id_: str) -> bool:
        return id_ in self.trechos


def nome_da_copia(versao: str) -> str:
    return f"ctb-compilacao-{versao}.html"


def ler_corpus(html: bytes, versao: str) -> Corpus:
    try:
        compilacao = ler_compilacao(html)
    except ErroLeitura as erro:
        raise ErroCorpus(f"não consegui ler a compilação: {erro}") from erro
    trechos: dict[str, Dispositivo] = {}
    for ordem, no in enumerate(compilacao.indice.values()):
        if not no.texto:
            continue
        rotulo_fonte = no.pai.rotulo_fonte if no.nivel == "caput" and no.pai else no.rotulo_fonte
        texto = f"{rotulo_fonte} {no.texto}".strip() if rotulo_fonte else no.texto
        trechos[no.id] = Dispositivo(
            id=no.id,
            nivel=no.nivel,
            rotulo=no.rotulo,
            texto=texto,
            estado=no.estado,
            alteracoes=tuple(a.anotacao_original for a in no.alteracoes),
            ordem=ordem,
        )
    return Corpus(
        versao=versao,
        sha256=hashlib.sha256(html).hexdigest(),
        trechos=trechos,
        ids=frozenset(compilacao.indice),
        contagem_dispositivos=Counter(no.nivel for no in compilacao.indice.values()),
        contagem_trechos=Counter(d.nivel for d in trechos.values()),
    )


def conferir_sha256(conteudo: bytes, esperado: str) -> None:
    obtido = hashlib.sha256(conteudo).hexdigest()
    if obtido != esperado.lower():
        raise ErroCorpus(f"a cópia do corpus não é a versão do conjunto (SHA-256 {obtido}, esperado {esperado})")


def obter_copia(
    versao: str, *, dir_dados: Path, dir_e10: Path, cliente: httpx.Client | None = None
) -> tuple[bytes, Path]:
    """Devolve o conteúdo da cópia e de onde ele veio; baixa só se não houver cópia na máquina."""
    nome = nome_da_copia(versao)
    for candidato in (dir_e10 / "verificacao" / nome, dir_dados / "corpus" / nome):
        if candidato.is_file():
            return candidato.read_bytes(), candidato

    url = f"{URL_PUBLICA}/binario/{versao}/texto"
    try:
        if cliente is None:
            with httpx.Client(timeout=PRAZO_DOWNLOAD_S, headers={"User-Agent": USER_AGENT}) as proprio:
                resposta = proprio.get(url)
        else:
            resposta = cliente.get(url, headers={"User-Agent": USER_AGENT})
        resposta.raise_for_status()
    except httpx.HTTPError as erro:
        raise ErroCorpus(f"não consegui baixar a compilação {versao} do normas.leg.br: {erro}") from erro

    destino = dir_dados / "corpus" / nome
    destino.parent.mkdir(parents=True, exist_ok=True)
    provisorio = destino.with_suffix(".parcial")
    provisorio.write_bytes(resposta.content)
    provisorio.replace(destino)
    return resposta.content, destino


def carregar_corpus(
    versao: str, *, dir_dados: Path, dir_e10: Path, sha256_esperado: str | None = None
) -> Corpus:
    conteudo, _ = obter_copia(versao, dir_dados=dir_dados, dir_e10=dir_e10)
    if sha256_esperado is not None:
        conferir_sha256(conteudo, sha256_esperado)
    return ler_corpus(conteudo, versao)
