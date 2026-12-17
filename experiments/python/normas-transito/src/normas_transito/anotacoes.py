"""Gramática das anotações da compilação (research R4, R5; data-model "Alteracao").

Uma anotação como `(Inciso acrescido pela Lei nº 14.071, de 13/10/2020, revogado pela Medida Provisória nº 1.153, …)`
pode trazer várias alterações: cada `pel[ao] <norma> nº <número>, de <data>` abre uma. "Convertida na Lei" não é
alteração. A vigência é guardada como a fonte escreve: nenhum prazo é somado.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

TIPOS = ("redacao_dada", "incluido", "revogado", "vetado", "renumerado", "outro")

_DATA = r"\d{1,2}º?/\d{1,2}/\d{4}"
_TIPOS_NORMA = r"Lei Complementar|Lei|Medida Provisória|Decreto-Lei|Decreto|Emenda Constitucional"
_NORMA = re.compile(
    rf"(?:\bpel[ao]|(?<=VETADO )na)\s+(?P<tipo>{_TIPOS_NORMA})\s+nº\s*(?P<numero>[\d.]+),\s*de\s+(?P<data>{_DATA})"
)
_PUBLICADA = re.compile(rf"publicad[ao] no DOU de ({_DATA})")
_VIGENCIA = re.compile(rf"(em vigor\b.*|com prazo de vigência encerrado em {_DATA})")
_FIM_DA_VIGENCIA = re.compile(
    r",\s*(?=(?:conforme|convertid|revogad|acrescid|transformad|renumerad|com (?:nova )?redação|e )\b)"
)
_EM_VIGOR_EM = re.compile(rf"^em vigor em ({_DATA})")

# a ordem importa: "transformado em § 1º com redação dada" é renumeração
_PALAVRAS = (
    ("renumerado", re.compile(r"\b(renumerad|transformad)", re.I)),
    ("revogado", re.compile(r"\brevogad", re.I)),
    ("incluido", re.compile(r"\bacrescid", re.I)),
    ("redacao_dada", re.compile(r"\bredação dada", re.I)),
    ("vetado", re.compile(r"\bvetad", re.I)),
)


@dataclass(frozen=True)
class Norma:
    tipo: str
    numero: str
    data: date
    publicada_em: date | None = None
    urn: str | None = None
    url: str | None = None


@dataclass(frozen=True)
class Alteracao:
    tipo: str
    norma: Norma | None
    publicada_em: date | None
    vigencia_texto: str | None
    data_vigencia: date | None
    anotacao_original: str

    def futura(self, coleta: date) -> bool:
        return self.data_vigencia is not None and self.data_vigencia > coleta


def data_br(texto: str) -> date:
    dia, mes, ano = texto.replace("º", "").split("/")
    return date(int(ano), int(mes), int(dia))


def _tipo(trecho: str) -> str:
    for tipo, padrao in _PALAVRAS:
        if padrao.search(trecho):
            return tipo
    return "outro"


def _vigencia(trecho: str) -> tuple[str | None, date | None]:
    achado = _VIGENCIA.search(trecho)
    if not achado:
        return None, None
    texto = _FIM_DA_VIGENCIA.split(achado.group(1), maxsplit=1)[0].strip().rstrip(",;")
    explicita = _EM_VIGOR_EM.match(texto)
    return texto, data_br(explicita.group(1)) if explicita else None


def _publicada(trecho: str) -> date | None:
    achado = _PUBLICADA.search(trecho)
    return data_br(achado.group(1)) if achado else None


def _url(numero: str, links, total: int) -> str | None:
    for texto, href in links:
        if f"nº {numero}" in texto or f"nº{numero}" in texto:
            return href
    if len(links) == 1 and total == 1:
        return links[0][1]
    return None


def ler_anotacao(conteudo: str, links=()) -> list[Alteracao]:
    """Lê o conteúdo de uma anotação, sem os parênteses. `links` são pares (texto do link, endereço)."""
    original = " ".join(conteudo.split())
    achados = list(_NORMA.finditer(original))
    if not achados:
        publicada = _publicada(original)
        vigencia_texto, data_vigencia = _vigencia(original)
        return [Alteracao(_tipo(original), None, publicada, vigencia_texto, data_vigencia, original)]

    alteracoes = []
    for i, achado in enumerate(achados):
        inicio_acao = achados[i - 1].end() if i else 0
        fim_cauda = achados[i + 1].start() if i + 1 < len(achados) else len(original)
        acao = original[inicio_acao : achado.start()]
        cauda = original[achado.end() : fim_cauda]
        publicada = _publicada(cauda)
        vigencia_texto, data_vigencia = _vigencia(cauda)
        norma = Norma(
            tipo=achado.group("tipo"),
            numero=achado.group("numero").rstrip("."),
            data=data_br(achado.group("data")),
            publicada_em=publicada,
            url=_url(achado.group("numero").rstrip("."), links, len(achados)),
        )
        alteracoes.append(Alteracao(_tipo(acao), norma, publicada, vigencia_texto, data_vigencia, original))
    return alteracoes
