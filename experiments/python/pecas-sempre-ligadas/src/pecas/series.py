"""Selic e IPCA do ano a partir do SGS do Banco Central (research R8).

As regras são as do `cliente_e2.py` do E9: a Selic do ano é `∏(1 + x/100) − 1` sobre as 12 observações da série
4390 (Selic acumulada no mês); o IPCA do ano é a observação de dezembro da 13522 (IPCA acumulado em 12 meses). Um
ano sem as 12 observações ou sem dezembro fica vazio. A busca real é uma verificação manual, gravada em CSV datado.
"""

from __future__ import annotations

import csv
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import httpx

SELIC, IPCA = "4390", "13522"
SGS_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
FONTE = "Banco Central do Brasil — SGS, séries 4390 (Selic acumulada no mês) e 13522 (IPCA acumulado em 12 meses)"
USER_AGENT = "laboratorio-brasil-aberto/0.1"
CEM = Decimal(100)


def ler_sgs(itens: list[dict]) -> dict[str, Decimal]:
    observacoes = {}
    for item in itens:
        dia, mes, ano = item["data"].split("/")
        observacoes[f"{ano}-{mes}-{dia}"] = Decimal(item["valor"])
    return observacoes


def anuais(selic: dict[str, Decimal], ipca: dict[str, Decimal], inicio: int, fim: int) -> dict[int, dict]:
    resultado = {}
    for ano in range(inicio, fim + 1):
        meses = [selic.get(f"{ano}-{mes:02d}-01") for mes in range(1, 13)]
        selic_ano = None
        if all(m is not None for m in meses):
            produto = Decimal(1)
            for taxa in meses:
                produto *= 1 + taxa / CEM
            selic_ano = (produto - 1) * CEM
        resultado[ano] = {"selic_ano": selic_ano, "ipca_ano": ipca.get(f"{ano}-12-01")}
    return resultado


def buscar(codigo: str, inicio: int, fim: int) -> dict[str, Decimal]:
    resposta = httpx.get(
        SGS_URL.format(codigo=codigo),
        params={"formato": "json", "dataInicial": f"01/01/{inicio}", "dataFinal": f"31/12/{fim}"},
        headers={"User-Agent": USER_AGENT}, timeout=30.0,
    )
    resposta.raise_for_status()
    return ler_sgs(resposta.json())


def gravar_csv(pasta: Path, inicio: int = 2010, fim: int = 2025) -> Path:
    coletado_em = datetime.now(UTC)
    linhas = anuais(buscar(SELIC, inicio, fim), buscar(IPCA, inicio, fim), inicio, fim)
    caminho = pasta / f"series-anuais-{coletado_em:%Y-%m-%d}.csv"
    pasta.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", newline="") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(["ano", "selic_ano", "ipca_ano", "fonte", "coletado_em"])
        for ano, valores in linhas.items():
            escritor.writerow([ano, valores["selic_ano"], valores["ipca_ano"], FONTE, coletado_em.isoformat()])
    return caminho
