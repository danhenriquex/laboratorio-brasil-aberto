"""O serviço de séries do E2 simulado, no formato do contrato dele (contracts/series-bcb/openapi.yaml).

Os valores são os reais do SGS, baixados em 2026-12-15: a 4390 (Selic acumulada no mês, % a.m.) e a 13522 (IPCA
acumulado em 12 meses) de 2023 e 2024. As 12 observações de 2024 da 4390 são as da fixture do E2,
`contracts/series-bcb/fixtures-bcb/sgs-4390-2024.json`.
"""

from __future__ import annotations

import httpx

from tests.conftest import E2

SELIC_MES = {
    2023: [1.12, 0.92, 1.17, 0.92, 1.12, 1.07, 1.07, 1.14, 0.97, 1.00, 0.92, 0.89],
    2024: [0.97, 0.80, 0.83, 0.89, 0.83, 0.79, 0.91, 0.87, 0.84, 0.93, 0.79, 0.93],
}
IPCA_12_MESES = {
    2023: [5.77, 5.60, 4.65, 4.18, 3.94, 3.16, 3.99, 4.61, 5.19, 4.82, 4.68, 4.62],
    2024: [4.51, 4.50, 3.93, 3.69, 3.93, 4.23, 4.50, 4.24, 4.42, 4.76, 4.87, 4.83],
}
COLETADO_EM_E2 = {"4390": "2026-12-15T10:00:00.000Z", "13522": "2026-12-15T09:00:00.000Z"}
NOMES = {
    "4390": ("Taxa de juros: Selic acumulada no mês", "% a.m."),
    "13522": ("IPCA acumulado em 12 meses", "% em 12 meses"),
}


def url_observacoes(codigo: str) -> str:
    return f"{E2}/v1/series/{codigo}/observacoes"


def observacoes(codigo: str, anos, meses: int = 12) -> list[dict]:
    valores = SELIC_MES if codigo == "4390" else IPCA_12_MESES
    return [
        {"data": f"{ano}-{mes:02d}-01", "valor": valores[ano][mes - 1]}
        for ano in anos if ano in valores
        for mes in range(1, meses + 1)
    ]


def resposta_e2(codigo: str, inicio: str, fim: str, itens: list[dict], *, desatualizado: bool = False) -> httpx.Response:
    nome, unidade = NOMES[codigo]
    return httpx.Response(200, json={
        "dados": {
            "serie": {"codigo": codigo, "nome": nome, "unidade": unidade, "periodicidade": "mensal"},
            "inicio": inicio,
            "fim": fim,
            "observacoes": itens,
        },
        "meta": {
            "fonte": "Banco Central do Brasil — SGS",
            "url_fonte": f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados",
            "url_documentacao": "https://dadosabertos.bcb.gov.br/",
            "licenca": "ODbL",
            "coletado_em": COLETADO_EM_E2[codigo],
            "desatualizado": desatualizado,
            "consultas": [{"url_fonte": f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados",
                           "coletado_em": COLETADO_EM_E2[codigo], "desatualizado": desatualizado}],
        },
    })


def servir_e2(roteador, inicio: int, fim: int, *, anos=(2023, 2024), meses_selic: int = 12, sem_dezembro_ipca=False):
    """As duas séries do intervalo [inicio, fim], com as observações de `anos`."""
    rotas = {}
    for codigo in ("4390", "13522"):
        meses = meses_selic if codigo == "4390" else (11 if sem_dezembro_ipca else 12)
        itens = [o for o in observacoes(codigo, anos, meses) if inicio <= int(o["data"][:4]) <= fim]
        rotas[codigo] = roteador.get(
            url_observacoes(codigo), params={"inicio": f"{inicio}-01-01", "fim": f"{fim}-12-31"}
        ).mock(return_value=resposta_e2(codigo, f"{inicio}-01-01", f"{fim}-12-31", itens))
    return rotas
