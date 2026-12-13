"""Blocos de calendário alinhados por década (research.md, R5; data-model.md, Blocos).

Cada série é consultada e guardada em blocos de AAA0-01-01 a AAA9-12-31, com o fim cortado no dia de hoje. Um
bloco tem no máximo 9 anos e 364 dias, abaixo da janela de 10 anos que o SGS aceita nas séries diárias. Blocos
não se sobrepõem, então a junção não tem repetição nem lacuna por construção.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from series_bcb.dominio import Observacao
from series_bcb.erros import RespostaInesperada


@dataclass(frozen=True)
class Bloco:
    ano_inicial: int
    inicio: date
    fim: date

    def chave(self, codigo: str) -> str:
        return f"sgs:{codigo}:{self.ano_inicial}"


def _decada(dia: date) -> int:
    return dia.year - dia.year % 10


def blocos(inicio: date, fim: date, hoje: date) -> list[Bloco]:
    """Os blocos que cruzam [inicio, min(fim, hoje)]. Um período inteiro no futuro não usa bloco nenhum."""
    ultimo_dia = min(fim, hoje)
    if inicio > ultimo_dia:
        return []
    return [
        Bloco(ano, date(ano, 1, 1), min(date(ano + 9, 12, 31), hoje))
        for ano in range(_decada(inicio), _decada(ultimo_dia) + 1, 10)
    ]


def recortar(observacoes: Iterable[Observacao], inicio: date, fim: date) -> list[Observacao]:
    return [o for o in observacoes if inicio <= o.data <= fim]


def juntar(partes: Sequence[Sequence[Observacao]]) -> list[Observacao]:
    """Junta as observações dos blocos em ordem cronológica. Uma data repetida é resposta inesperada da fonte."""
    todas = sorted((o for parte in partes for o in parte), key=lambda o: o.data)
    for anterior, atual in zip(todas, todas[1:]):
        if anterior.data == atual.data:
            raise RespostaInesperada(f"a fonte devolveu a data {atual.data.isoformat()} mais de uma vez")
    return todas
