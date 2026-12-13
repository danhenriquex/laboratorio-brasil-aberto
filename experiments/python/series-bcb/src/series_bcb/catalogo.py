"""Catálogo fixo de séries do SGS (research.md, R3; data-model.md, Serie).

O nome e a unidade da 433 e da 13522 não foram conferidos na página oficial de metadados, que recusou o acesso
automatizado (403) em 2026-12-05. Por isso essas séries saem com `verificacao = "nao-verificado"` (Constituição III).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from series_bcb.erros import NaoEncontrado

VERIFICADO_EM = date(2026, 12, 5)
FONTE = "Banco Central do Brasil — SGS"
LICENCA = "ODbL"
URL_DOCUMENTACAO = "https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom"
_METADADOS = (
    "https://www3.bcb.gov.br/sgspub/consultarmetadados/consultarMetadadosSeries.do"
    "?method=consultarMetadadosSeriesInternet&hdOidSerieSelecionada={codigo}"
)


@dataclass(frozen=True)
class Serie:
    codigo: str
    nome: str
    unidade: str
    periodicidade: str  # diaria | mensal
    inicio: date
    url_documentacao: str
    verificacao: str  # confirmado | nao-verificado

    def resumida(self) -> dict[str, str]:
        return {"codigo": self.codigo, "nome": self.nome, "unidade": self.unidade, "periodicidade": self.periodicidade}

    def completa(self) -> dict[str, object]:
        return {**self.resumida(), "inicio": self.inicio, "url_documentacao": self.url_documentacao, "verificacao": self.verificacao}


SERIES: tuple[Serie, ...] = (
    Serie(
        codigo="432",
        nome="Taxa de juros: meta Selic definida pelo Copom",
        unidade="% a.a.",
        periodicidade="diaria",
        inicio=date(1999, 3, 5),
        url_documentacao=URL_DOCUMENTACAO,
        verificacao="confirmado",
    ),
    Serie(
        codigo="433",
        nome="IPCA: variação mensal",
        unidade="% no mês",
        periodicidade="mensal",
        inicio=date(1980, 1, 1),
        url_documentacao=_METADADOS.format(codigo="433"),
        verificacao="nao-verificado",
    ),
    Serie(
        codigo="13522",
        nome="IPCA acumulado em 12 meses",
        unidade="% em 12 meses",
        periodicidade="mensal",
        inicio=date(1980, 12, 1),
        url_documentacao=_METADADOS.format(codigo="13522"),
        verificacao="nao-verificado",
    ),
)

_POR_CODIGO = {s.codigo: s for s in SERIES}


def url_metadados(codigo: str) -> str:
    return _METADADOS.format(codigo=codigo)


def buscar(codigo: str) -> Serie:
    serie = _POR_CODIGO.get(codigo)
    if serie is None:
        raise NaoEncontrado(f"a série {codigo} não está no catálogo (oferecidas: {', '.join(_POR_CODIGO)})")
    return serie
