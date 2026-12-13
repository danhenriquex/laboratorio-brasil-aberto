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


def tabela(pedido: dict, i: Decimal, financiado: Decimal, com_extras: bool = True) -> list[dict]:
    """Parcelas com valores Decimal: carência, amortização, seguro e pagamentos extras (R4, R5)."""
    sistema = pedido["sistema"]
    n = pedido["prazo_meses"]
    inicio = date.fromisoformat(pedido["data_contratacao"])
    carencia = pedido.get("carencia") or {"meses": 0, "juros": "pagos"}
    c = carencia["meses"]
    extras = {e["mes"]: e for e in pedido.get("pagamentos_extras", [])} if com_extras else {}
    seguro = pedido.get("seguro")

    def seguro_do_mes(saldo_antes: Decimal) -> Decimal:
        if not seguro:
            return Decimal("0.00")
        if seguro["tipo"] == "fixo":
            return Decimal(seguro["valor"])
        return dinheiro(saldo_antes * Decimal(seguro["valor"]) / CEM)

    linhas = []
    saldo = financiado
    for k in range(1, c + 1):
        juros = dinheiro(saldo * i)
        seg = seguro_do_mes(saldo)
        if carencia["juros"] == "incorporados":
            saldo += juros
            pagos = Decimal("0.00")
        else:
            pagos = juros
        linhas.append(dict(numero=k, vencimento=somar_meses(inicio, k), carencia=True, juros=juros, juros_pagos=pagos,
                           amortizacao=Decimal("0.00"), seguro=seg, valor=pagos + seg, pagamento_extra=None, saldo=saldo))

    ultima = c + n
    ref = referencia_trecho(sistema, saldo, i, n)
    k = c
    while saldo > 0 and k < ultima:
        k += 1
        juros = dinheiro(saldo * i)
        seg = seguro_do_mes(saldo)
        if k == ultima:
            amortizacao = saldo
        elif sistema == "price":
            amortizacao = ref - juros
        else:
            amortizacao = ref
        # A amortização nunca passa do saldo; se o alcança antes do prazo, a tabela termina ali.
        amortizacao = min(amortizacao, saldo)
        saldo -= amortizacao
        extra = None
        if saldo > 0 and k in extras:
            extra = min(Decimal(extras[k]["valor"]), saldo)
            saldo -= extra
            if saldo > 0 and extras[k]["efeito"] == "reduzir_parcela":
                ref = referencia_trecho(sistema, saldo, i, ultima - k)
        linhas.append(dict(numero=k, vencimento=somar_meses(inicio, k), carencia=False, juros=juros, juros_pagos=juros,
                           amortizacao=amortizacao, seguro=seg, valor=juros + amortizacao + seg, pagamento_extra=extra,
                           saldo=saldo))
    return linhas


# Alíquotas de IOF (Decreto 6.306/2007, art. 7º; research R8): (tomador, início, fim, diária %, adicional %, norma)
ALIQUOTAS = [
    ("pessoa_fisica", date(2022, 1, 1), None, "0.0082", "0.38",
     'Decreto nº 6.306/2007, art. 7º, I, "b", 2 (redação do Decreto nº 8.392/2015), § 1º (teto de 365 dias) e § 15 (adicional)'),
    ("pessoa_juridica", date(2022, 1, 1), date(2025, 5, 22), "0.0041", "0.38",
     'Decreto nº 6.306/2007, art. 7º, I, "b", 1 (redação anterior a 2025), § 1º e § 15'),
    ("pessoa_juridica", date(2025, 7, 16), None, "0.0082", "0.38",
     'Decreto nº 6.306/2007, art. 7º, I, "b", 1 (redação do Decreto nº 12.499/2025, validade restabelecida na ADC 96 do STF, mérito pendente), § 1º e § 15'),
]


NORMA_ISENCAO = ("Decreto nº 6.306/2007: isenção ou alíquota zero declarada no pedido e não verificada "
                 "(exemplos: art. 9º, I, habitação; art. 8º, XXVI, motocicleta de pessoa física)")


def aliquota(tomador: str, data: date):
    for t, ini, fim, diaria, adicional, norma in ALIQUOTAS:
        if t == tomador and ini <= data and (fim is None or data <= fim):
            return ini, fim, Decimal(diaria), Decimal(adicional), norma
    raise ValueError(f"sem alíquota para {tomador} em {data}")


def iof_sobre(pedido: dict, i: Decimal, financiado: Decimal) -> tuple[Decimal, Decimal]:
    """IOF diário (arredondado uma vez) e adicional, sobre o cronograma sem pagamentos extras (R8)."""
    inicio = date.fromisoformat(pedido["data_contratacao"])
    _, _, diaria, adicional, _ = aliquota(pedido.get("tomador", "pessoa_fisica"), inicio)
    linhas = tabela(pedido, i, financiado, com_extras=False)
    carencia = pedido.get("carencia")
    proporcao = UM
    if carencia and carencia["juros"] == "incorporados":
        saldo_fim_carencia = linhas[carencia["meses"] - 1]["saldo"]
        proporcao = financiado / saldo_fim_carencia
    soma = Decimal(0)
    for l in linhas:
        if l["carencia"]:
            continue
        dias = min((l["vencimento"] - inicio).days, 365)
        soma += l["amortizacao"] * proporcao * diaria / CEM * dias
    return dinheiro(soma), dinheiro(financiado * adicional / CEM)


def cet(liberado: Decimal, inicio: date, linhas: list[dict]) -> Decimal | None:
    """CET anual (fração) pela Res. CMN 4.881/2020, art. 4º, por bisseção com potências fracionárias (R9)."""
    fluxo: dict[int, Decimal] = {}
    for l in linhas:
        dias = (l["vencimento"] - inicio).days
        fluxo[dias] = fluxo.get(dias, Decimal(0)) + l["valor"] + (l["pagamento_extra"] or 0)

    def presente(x: Decimal) -> Decimal:
        return sum(v / (UM + x) ** (Decimal(d) / Decimal(365)) for d, v in fluxo.items())

    if presente(Decimal(0)) == liberado:
        return Decimal(0)
    baixo, alto = Decimal(0), UM
    while presente(alto) > liberado:
        baixo, alto = alto, alto * 2
    while alto - baixo > Decimal("1e-14"):
        meio = (baixo + alto) / 2
        if presente(meio) > liberado:
            baixo = meio
        else:
            alto = meio
    return (baixo + alto) / 2


def cronograma(pedido: dict) -> dict:
    """O resultado esperado de POST /v1/simulacoes para o pedido."""
    i = taxa_mensal(pedido["taxa"]["valor"], pedido["taxa"]["periodo"])
    desejado = Decimal(pedido["valor"])
    tarifas = pedido.get("tarifas", [])
    incorporadas = sum((Decimal(t["valor"]) for t in tarifas if t["forma_pagamento"] == "incorporada"), Decimal("0.00"))
    a_vista = sum((Decimal(t["valor"]) for t in tarifas if t["forma_pagamento"] == "a_vista"), Decimal("0.00"))
    pedido_iof = pedido.get("iof")
    inicio = date.fromisoformat(pedido["data_contratacao"])

    financiado = desejado + incorporadas
    iof_total = Decimal("0.00")
    iof = None
    if pedido_iof and pedido_iof.get("isento"):
        iof = {"isento": True, "isencao_declarada": True, "forma_pagamento": pedido_iof.get("forma_pagamento"),
               "aliquota_diaria": None, "aliquota_adicional": None, "diario": "0.00", "adicional": "0.00",
               "total": "0.00", "norma": NORMA_ISENCAO, "vigencia": None}
    elif pedido_iof:
        if pedido_iof["forma_pagamento"] == "incorporado":
            # ponto fixo em centavos: F = desejado + tarifas incorporadas + IOF(F)
            for _ in range(50):
                diario, adicional = iof_sobre(pedido, i, financiado)
                novo = desejado + incorporadas + diario + adicional
                if novo == financiado:
                    break
                financiado = novo
            else:
                raise RuntimeError("IOF incorporado não convergiu")
        diario, adicional = iof_sobre(pedido, i, financiado)
        iof_total = diario + adicional
        ini, fim, aliq_d, aliq_a, norma = aliquota(pedido.get("tomador", "pessoa_fisica"), inicio)
        iof = {"isento": False, "isencao_declarada": False, "forma_pagamento": pedido_iof["forma_pagamento"],
               "aliquota_diaria": texto_percentual(aliq_d / CEM), "aliquota_adicional": texto_percentual(aliq_a / CEM),
               "diario": texto_dinheiro(diario), "adicional": texto_dinheiro(adicional), "total": texto_dinheiro(iof_total),
               "norma": norma, "vigencia": {"inicio": ini.isoformat(), "fim": fim.isoformat() if fim else None}}
    iof_vista = iof_total if pedido_iof and not pedido_iof.get("isento") and pedido_iof["forma_pagamento"] == "a_vista" else Decimal("0.00")
    liberado = desejado - a_vista - iof_vista

    linhas = tabela(pedido, i, financiado)
    taxa_cet = cet(liberado, inicio, linhas)

    def soma(campo: str) -> Decimal:
        return sum((l[campo] or Decimal(0) for l in linhas), Decimal("0.00"))

    extras = soma("pagamento_extra")
    economia = None
    if pedido.get("pagamentos_extras"):
        sem = tabela(pedido, i, financiado, com_extras=False)
        economia = sum((l["juros_pagos"] for l in sem), Decimal("0.00")) - soma("juros_pagos")

    parcelas = [
        {
            "numero": l["numero"],
            "vencimento": l["vencimento"].isoformat(),
            "carencia": l["carencia"],
            "juros": texto_dinheiro(l["juros"]),
            "juros_pagos": texto_dinheiro(l["juros_pagos"]),
            "amortizacao": texto_dinheiro(l["amortizacao"]),
            "seguro": texto_dinheiro(l["seguro"]),
            "valor": texto_dinheiro(l["valor"]),
            "pagamento_extra": None if l["pagamento_extra"] is None else texto_dinheiro(l["pagamento_extra"]),
            "saldo": texto_dinheiro(l["saldo"]),
        }
        for l in linhas
    ]
    esperado = {
        "taxa_mensal": texto_percentual(i),
        "taxa_anual": texto_percentual((UM + i) ** 12 - UM),
        "valor_financiado": texto_dinheiro(financiado),
        "valor_liberado": texto_dinheiro(liberado),
        "prazo_final_meses": len(parcelas),
        "parcelas": parcelas,
        "totais": {
            "valor_pago": texto_dinheiro(soma("valor") + extras + a_vista + iof_vista),
            "juros": texto_dinheiro(soma("juros_pagos")),
            "juros_incorporados": texto_dinheiro(soma("juros") - soma("juros_pagos")),
            "amortizacao": texto_dinheiro(soma("amortizacao") + extras),
            "seguro": texto_dinheiro(soma("seguro")),
            "tarifas": texto_dinheiro(incorporadas + a_vista),
            "iof": texto_dinheiro(iof_total),
            "pagamentos_extras": texto_dinheiro(extras),
        },
        "cet": {
            "anual": f"{(taxa_cet * CEM).quantize(Decimal('0.01'), rounding=ROUND_HALF_EVEN):.2f}",
            "mensal_equivalente": texto_percentual((UM + taxa_cet) ** (UM / Decimal(12)) - UM),
        },
        "economia_juros": None if economia is None else texto_dinheiro(economia),
    }
    if iof is not None:
        esperado["iof"] = iof
    return esperado


def pedido(valor: str, prazo: int, taxa: str, periodo: str, sistema: str, data: str, **extras) -> dict:
    p = {
        "valor": valor,
        "prazo_meses": prazo,
        "sistema": sistema,
        "data_contratacao": data,
        "taxa": {"forma": "informada", "valor": taxa, "periodo": periodo},
    }
    p.update(extras)
    return p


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


TARIFA_CADASTRO = {"nome": "Tarifa de cadastro", "valor": "800.00", "forma_pagamento": "incorporada"}

# (nome do arquivo, pedido, origem): IOF, seguro, tarifas e CET (SC-003)
CASOS_CUSTOS = [
    ("price-custos-pf-iof-a-vista-24m",
     pedido("20000.00", 24, "1.5", "mensal", "price", "2026-03-10", iof={"forma_pagamento": "a_vista"}),
     "Pessoa física, IOF à vista; o prazo passa do teto de 365 dias por parcela"),
    ("sac-custos-pf-iof-incorporado-tarifa",
     pedido("60000.00", 48, "2.1", "mensal", "sac", "2026-12-13", iof={"forma_pagamento": "incorporado"},
            tarifas=[TARIFA_CADASTRO]),
     "Pessoa física, IOF incorporado (ponto fixo) e uma tarifa incorporada"),
    ("price-custos-pj-2024",
     pedido("150000.00", 36, "1.2", "mensal", "price", "2024-06-10", tomador="pessoa_juridica",
            iof={"forma_pagamento": "a_vista"}),
     "Pessoa jurídica em 2024: alíquota diária de 0,0041%"),
    ("sac-custos-pj-2026",
     pedido("150000.00", 36, "1.2", "mensal", "sac", "2026-02-10", tomador="pessoa_juridica",
            iof={"forma_pagamento": "incorporado"}),
     "Pessoa jurídica em 2026: alíquota diária de 0,0082% (Decreto 12.499/2025)"),
    ("price-custos-seguro-percentual-tarifa-a-vista",
     pedido("250000.00", 120, "0.85", "mensal", "price", "2025-08-20", iof={"forma_pagamento": "a_vista"},
            seguro={"tipo": "percentual_saldo", "valor": "0.03"},
            tarifas=[{"nome": "Avaliação do imóvel", "valor": "1500.00", "forma_pagamento": "a_vista"}]),
     "Seguro percentual do saldo, tarifa à vista e IOF à vista"),
    ("sac-custos-seguro-fixo-iof-isento",
     pedido("300000.00", 360, "0.75", "mensal", "sac", "2026-05-05", iof={"isento": True},
            seguro={"tipo": "fixo", "valor": "45.90"}),
     "Seguro fixo e IOF isento por declaração (habitação, art. 9º, I)"),
    ("price-custos-curto-todos",
     pedido("8000.00", 12, "3.5", "mensal", "price", "2026-11-30", iof={"forma_pagamento": "incorporado"},
            seguro={"tipo": "fixo", "valor": "12.50"},
            tarifas=[{"nome": "Tarifa de cadastro", "valor": "350.00", "forma_pagamento": "a_vista"},
                     {"nome": "Registro", "valor": "120.00", "forma_pagamento": "incorporada"}]),
     "Prazo curto com IOF incorporado, seguro fixo e tarifas à vista e incorporada; vencimentos em fins de mês"),
]


# (nome sem o sistema, argumentos de pedido(), extras, origem): carência nos dois sistemas (SC-005, R5)
CASOS_CARENCIA = [
    ("carencia-6m-pagos", ("30000.00", 36, "1.8", "mensal"), "2026-04-15",
     {"carencia": {"meses": 6, "juros": "pagos"}},
     "Carência de 6 meses com juros pagos: o saldo fica igual ao financiado até a 7ª parcela"),
    ("carencia-12m-incorporados", ("200000.00", 240, "0.9", "mensal"), "2026-01-20",
     {"carencia": {"meses": 12, "juros": "incorporados"}},
     "Carência de 12 meses com juros incorporados: o saldo cresce, e a amortização começa sobre ele"),
    ("carencia-3m-incorporados-iof-seguro", ("15000.00", 24, "2.5", "mensal"), "2026-06-30",
     {"carencia": {"meses": 3, "juros": "incorporados"}, "iof": {"forma_pagamento": "incorporado"},
      "seguro": {"tipo": "percentual_saldo", "valor": "0.05"}},
     "Juros incorporados com IOF incorporado (base pela parte de principal) e seguro percentual cobrado também na carência"),
    ("carencia-1m-pagos-iof-seguro-fixo", ("9000.00", 12, "12", "anual"), "2026-12-13",
     {"carencia": {"meses": 1, "juros": "pagos"}, "iof": {"forma_pagamento": "a_vista"},
      "seguro": {"tipo": "fixo", "valor": "9.90"}},
     "Carência de 1 mês com juros pagos, IOF à vista e seguro fixo; taxa anual"),
]


def extra(mes: int, valor: str, efeito: str) -> dict:
    return {"mes": mes, "valor": valor, "efeito": efeito}


# (nome sem o sistema, argumentos de pedido(), contratação, extras, origem): pagamentos extras (SC-005, R4)
CASOS_EXTRAS = [
    ("extra-unico-reduzir-prazo", ("50000.00", 60, "1.2", "mensal"), "2026-02-15",
     {"pagamentos_extras": [extra(12, "10000.00", "reduzir_prazo")]},
     "Um extra depois da 12ª parcela que reduz o prazo (mantém o valor de referência)"),
    ("extra-unico-reduzir-parcela", ("50000.00", 60, "1.2", "mensal"), "2026-02-15",
     {"pagamentos_extras": [extra(12, "10000.00", "reduzir_parcela")]},
     "O mesmo extra reduzindo a parcela: o valor de referência é recalculado sobre as 48 parcelas restantes"),
    ("extras-varios-dois-efeitos", ("120000.00", 120, "0.95", "mensal"), "2026-05-10",
     {"pagamentos_extras": [extra(6, "5000.00", "reduzir_parcela"), extra(24, "20000.00", "reduzir_prazo"),
                            extra(60, "15000.00", "reduzir_parcela")]},
     "Três extras com os dois efeitos na mesma simulação"),
    ("extra-quita", ("20000.00", 36, "2", "mensal"), "2026-08-01",
     {"pagamentos_extras": [extra(10, "50000.00", "reduzir_prazo")]},
     "Extra maior que o saldo: quita a dívida depois da 10ª parcela, e a tabela termina ali"),
    ("extras-carencia-iof-seguro", ("40000.00", 48, "1.6", "mensal"), "2026-03-31",
     {"carencia": {"meses": 3, "juros": "incorporados"}, "iof": {"forma_pagamento": "a_vista"},
      "seguro": {"tipo": "percentual_saldo", "valor": "0.04"},
      "pagamentos_extras": [extra(8, "6000.00", "reduzir_parcela"), extra(20, "4000.00", "reduzir_prazo")]},
     "Extras com carência, IOF à vista (sobre o cronograma sem extras) e seguro percentual do saldo"),
]


def escrever(nome: str, p: dict, origem: str) -> Path:
    caso = {"caso": nome, "origem": origem, "pedido": p, "esperado": cronograma(p)}
    arquivo = PASTA / f"{nome}.json"
    arquivo.write_text(json.dumps(caso, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return arquivo


def gerar() -> list[Path]:
    escritos = []
    for sistema in ("price", "sac"):
        for nome, valor, prazo, taxa, periodo, data, origem in CASOS_BASICOS:
            escritos.append(escrever(f"{sistema}-{nome}", pedido(valor, prazo, taxa, periodo, sistema, data), origem))
    for nome, p, origem in CASOS_CUSTOS:
        escritos.append(escrever(nome, p, origem))
    for sistema in ("price", "sac"):
        for nome, (valor, prazo, taxa, periodo), data, extras, origem in CASOS_CARENCIA + CASOS_EXTRAS:
            escritos.append(escrever(f"{sistema}-{nome}", pedido(valor, prazo, taxa, periodo, sistema, data, **extras), origem))
    return escritos


if __name__ == "__main__":
    for arquivo in gerar():
        print(arquivo.name)
