"""Gera as fixtures sintéticas da 432 (meta Selic, diária) para as décadas 2000 e 2020.

A sondagem de 2026-12-05 gravou só a década 2010–2019. Para testar a montagem de 25 anos (SC-003) sem rede,
as décadas vizinhas são geradas aqui: uma observação por dia corrido, sem repetição, no formato do SGS
(`dd/MM/aaaa` e valor como texto). Os valores são sintéticos e não representam a meta Selic real.

Uso: python gerar_sinteticos.py (na pasta das fixtures). O resultado é determinístico.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

PASTA = Path(__file__).resolve().parent


def diaria(inicio: date, fim: date, valor: str) -> list[dict[str, str]]:
    itens, dia = [], inicio
    while dia <= fim:
        itens.append({"data": dia.strftime("%d/%m/%Y"), "valor": valor})
        dia += timedelta(days=1)
    return itens


def gravar(nome: str, itens: list[dict[str, str]]) -> None:
    (PASTA / nome).write_text(json.dumps(itens, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    gravar("sgs-432-2000-a-2009.json", diaria(date(2000, 1, 1), date(2009, 12, 31), "19.00"))
    gravar("sgs-432-2020-a-hoje.json", diaria(date(2020, 1, 1), date(2026, 12, 5), "15.00"))
