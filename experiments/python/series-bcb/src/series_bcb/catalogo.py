"""Catálogo fixo de séries do SGS (research.md, R3; data-model.md, Serie).

O nome e a unidade da 433 e da 13522 não foram conferidos na página oficial de metadados, que recusou o acesso
automatizado (403) em 2026-12-05. Por isso essas séries saem com `verificacao = "nao-verificado"` (Constituição III).

As taxas médias de juros das operações de crédito (20749, 20772, 20773, 20742, 20746 e 20723) entraram para o E5, o
simulador de crédito (specs/008-simulador-credito, R11; ADR 0003, regra 4). Nome, início, periodicidade, unidade
("Percentual ao ano") e licença (ODbL) foram conferidos na API de busca do portal de dados abertos do BCB
(dadosabertos.bcb.gov.br/api/3/action/package_search) em 2026-12-13.

A Selic acumulada no mês (4390) entrou para o E9, os indicadores de empresas abertas (specs/010-indicadores-cvm, R10):
a Selic de um ano é a composição dos 12 meses. Nome, unidade ("% a.m.") e licença (ODbL) foram conferidos na mesma
API de busca em 2026-12-15; o início (01/08/1986) é a primeira observação devolvida pelo SGS.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from series_bcb.erros import NaoEncontrado

VERIFICADO_EM = date(2026, 12, 5)
FONTE = "Banco Central do Brasil — SGS"
LICENCA = "ODbL"
URL_DOCUMENTACAO = "https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom"
_PORTAL = "https://dadosabertos.bcb.gov.br/dataset/"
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


def _taxa_media(codigo: str, nome: str, inicio: date, pagina: str) -> Serie:
    """Taxa média de juros mensal, publicada em % a.a. (conferida em 2026-12-13)."""
    return Serie(
        codigo=codigo,
        nome=f"Taxa média de juros das operações de crédito com recursos {nome}",
        unidade="% a.a.",
        periodicidade="mensal",
        inicio=inicio,
        url_documentacao=_PORTAL + pagina,
        verificacao="confirmado",
    )


SERIES += (
    _taxa_media(
        "20749",
        "livres - Pessoas físicas - Aquisição de veículos",
        date(2000, 6, 1),
        "20749-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-livres---pessoas-fisicas---aquisica",
    ),
    _taxa_media(
        "20772",
        "direcionados - Pessoas físicas - Financiamento imobiliário com taxas de mercado",
        date(2011, 3, 1),
        "20772-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-direcionados---pessoas-fisicas---fi",
    ),
    _taxa_media(
        "20773",
        "direcionados - Pessoas físicas - Financiamento imobiliário com taxas reguladas",
        date(2011, 3, 1),
        "20773-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-direcionados---pessoas-fisicas---fi",
    ),
    _taxa_media(
        "20742",
        "livres - Pessoas físicas - Crédito pessoal não consignado",
        date(2011, 3, 1),
        "20742-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-livres---pessoas-fisicas---credito-",
    ),
    _taxa_media(
        "20746",
        "livres - Pessoas físicas - Crédito pessoal consignado para aposentados e pensionistas do INSS",
        date(2011, 3, 1),
        "20746-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-livres---pessoas-fisicas---credito-",
    ),
    _taxa_media(
        "20723",
        "livres - Pessoas jurídicas - Capital de giro com prazo superior a 365 dias",
        date(2011, 3, 1),
        "20723-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-livres---pessoas-juridicas---capita",
    ),
)

SERIES += (
    Serie(
        codigo="4390",
        nome="Taxa de juros: Selic acumulada no mês",
        unidade="% a.m.",
        periodicidade="mensal",
        inicio=date(1986, 8, 1),
        url_documentacao=_PORTAL + "4390-taxa-de-juros---selic-acumulada-no-mes",
        verificacao="confirmado",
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
