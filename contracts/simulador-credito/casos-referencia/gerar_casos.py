"""Gera os casos de referência do simulador de crédito (E5).

É uma implementação independente das regras do research (R3 a R6), em Python
com `decimal` e só a biblioteca padrão. Não compartilha código nem estrutura com
o serviço Java: serve para conferir o Java contra outra leitura das mesmas
regras (R15). Cada caso vira um JSON nesta pasta, com o pedido e o esperado.

Uso: uv run --no-project python gerar_casos.py
"""

from __future__ import annotations

import calendar
import json
from datetime import date
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, getcontext
from pathlib import Path

getcontext().prec = 34

PASTA = Path(__file__).resolve().parent
CENTAVO = Decimal("0.01")
UM = Decimal(1)
CEM = Decimal(100)


def dinheiro(x: Decimal) -> Decimal:
    """Arredonda para centavos, meio para cima (R3)."""
    return x.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def texto_dinheiro(x: Decimal) -> str:
    return f"{dinheiro(x):.2f}"


def texto_percentual(fracao: Decimal) -> str:
    """Fração (0.0199) para percentual com 6 casas, meio para o par (R3)."""
    return f"{(fracao * CEM).quantize(Decimal('0.000001'), rounding=ROUND_HALF_EVEN):.6f}"


def somar_meses(inicio: date, meses: int) -> date:
    """Data mais `meses` meses; usa o último dia do mês quando o dia não existe (R5)."""
    total = inicio.month - 1 + meses
    ano, mes = inicio.year + total // 12, total % 12 + 1
    ultimo = calendar.monthrange(ano, mes)[1]
    return date(ano, mes, min(inicio.day, ultimo))


def taxa_mensal(valor_percentual: str, periodo: str) -> Decimal:
    """Taxa mensal como fração, sem arredondar (R6: equivalência composta)."""
    t = Decimal(valor_percentual) / CEM
    if periodo == "mensal":
        return t
    return (UM + t) ** (UM / Decimal(12)) - UM


def referencia_trecho(sistema: str, saldo: Decimal, i: Decimal, n: int) -> Decimal:
    """Valor de referência do trecho: prestação (Price) ou amortização (SAC) (R4)."""
    if sistema == "sac" or i == 0:
        return dinheiro(saldo / n)
    return dinheiro(saldo * i / (UM - (UM + i) ** -n))


def cronograma(pedido: dict) -> dict:
    """Tabela sem custos, carência nem pagamentos extras (US1)."""
    sistema = pedido["sistema"]
    n = pedido["prazo_meses"]
    inicio = date.fromisoformat(pedido["data_contratacao"])
    i = taxa_mensal(pedido["taxa"]["valor"], pedido["taxa"]["periodo"])
    saldo = Decimal(pedido["valor"])
    financiado = saldo
    ref = referencia_trecho(sistema, saldo, i, n)

    parcelas = []
    for k in range(1, n + 1):
        juros = dinheiro(saldo * i)
        if k == n:
            amortizacao = saldo
        elif sistema == "price":
            amortizacao = ref - juros
        else:
            amortizacao = ref
        # A amortização nunca passa do saldo; se o alcança antes do prazo, a tabela termina ali.
        amortizacao = min(amortizacao, saldo)
        saldo -= amortizacao
        parcelas.append(
            {
                "numero": k,
                "vencimento": somar_meses(inicio, k).isoformat(),
                "carencia": False,
                "juros": texto_dinheiro(juros),
                "juros_pagos": texto_dinheiro(juros),
                "amortizacao": texto_dinheiro(amortizacao),
                "seguro": "0.00",
                "valor": texto_dinheiro(juros + amortizacao),
                "pagamento_extra": None,
                "saldo": texto_dinheiro(saldo),
            }
        )
        if saldo == 0:
            break

    def soma(campo: str) -> Decimal:
        return sum((Decimal(p[campo]) for p in parcelas), Decimal("0.00"))

    return {
        "taxa_mensal": texto_percentual(i),
        "taxa_anual": texto_percentual((UM + i) ** 12 - UM),
        "valor_financiado": texto_dinheiro(financiado),
        "valor_liberado": texto_dinheiro(financiado),
        "prazo_final_meses": len(parcelas),
        "parcelas": parcelas,
        "totais": {
            "valor_pago": texto_dinheiro(soma("valor")),
            "juros": texto_dinheiro(soma("juros_pagos")),
            "juros_incorporados": "0.00",
            "amortizacao": texto_dinheiro(soma("amortizacao")),
            "seguro": "0.00",
            "tarifas": "0.00",
            "iof": "0.00",
            "pagamentos_extras": "0.00",
        },
    }


def pedido(valor: str, prazo: int, taxa: str, periodo: str, sistema: str, data: str) -> dict:
    return {
        "valor": valor,
        "prazo_meses": prazo,
        "sistema": sistema,
        "data_contratacao": data,
        "taxa": {"forma": "informada", "valor": taxa, "periodo": periodo},
    }


# (nome, valor, prazo, taxa, período, data de contratação, origem)
CASOS_BASICOS = [
    ("100-600m-0am", "100.00", 600, "0", "mensal", "2026-09-15",
     "Valor mínimo no prazo máximo: a amortização arredondada alcança o saldo antes do prazo, e a tabela termina ali"),
    ("1290-4m-1_99am", "1290.00", 4, "1.99", "mensal", "2026-01-15",
     "Exemplo de 4 parcelas a 1,99% a.m. conferido na Calculadora do Cidadão (R10)"),
    ("100000-12m-taxa-zero", "100000.00", 12, "0", "mensal", "2026-03-10",
     "Taxa zero: os centavos que sobram vão para a última parcela"),
    ("5000-1m-2am", "5000.00", 1, "2", "mensal", "2026-02-01", "Prazo de 1 mês"),
    ("300000-600m-0_9am", "300000.00", 600, "0.9", "mensal", "2026-04-05", "Prazo máximo (600 meses)"),
    ("100-6m-1am", "100.00", 6, "1", "mensal", "2026-05-20", "Valor mínimo"),
    ("100000000-360m-0_75am", "100000000.00", 360, "0.75", "mensal", "2026-06-30", "Valor máximo"),
    ("50000-48m-12aa", "50000.00", 48, "12", "anual", "2026-07-07", "Taxa anual convertida por equivalência composta (R6)"),
    ("2000-10m-30am", "2000.00", 10, "30", "mensal", "2026-08-08", "Taxa no limite (30% a.m.)"),
    ("10000-13m-1_5am-31jan", "10000.00", 13, "1.5", "mensal", "2024-01-31",
     "Contratação em 31 de janeiro: vencimentos no último dia dos meses curtos (fevereiro de ano bissexto)"),
    ("123456_78-37m-2_345678am", "123456.78", 37, "2.345678", "mensal", "2025-10-31",
     "Valor e taxa com todas as casas permitidas"),
]


def gerar() -> list[Path]:
    escritos = []
    for sistema in ("price", "sac"):
        for nome, valor, prazo, taxa, periodo, data, origem in CASOS_BASICOS:
            p = pedido(valor, prazo, taxa, periodo, sistema, data)
            caso = {"caso": f"{sistema}-{nome}", "origem": origem, "pedido": p, "esperado": cronograma(p)}
            arquivo = PASTA / f"{sistema}-{nome}.json"
            arquivo.write_text(json.dumps(caso, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            escritos.append(arquivo)
    return escritos


if __name__ == "__main__":
    for arquivo in gerar():
        print(arquivo.name)
