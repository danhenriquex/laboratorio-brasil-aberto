"""Montagem das respostas do contrato, a partir das linhas da base (FR-011, R9, R12; ADR 0001).

Dinheiro sai como texto com 2 casas; indicadores, como texto com 2 casas, arredondados meio para cima só aqui, a
partir de `Decimal(repr(x))`. Nenhum texto daqui traz juízo de valor (FR-017).
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

from indicadores_cvm import catalogo

CENTAVOS = Decimal("0.01")
CEM = Decimal(100)
FONTE = "Comissão de Valores Mobiliários (CVM) — Portal de Dados Abertos"
URL_FONTE = "https://dados.cvm.gov.br/dados/CIA_ABERTA/"
URL_DOCUMENTACAO = "https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp"
LICENCA = "Open Database License (ODbL)"
_UNIDADES = {i.id: i.unidade for i in catalogo.INDICADORES}


def _duas_casas(numero: Decimal) -> str:
    texto = f"{numero.quantize(CENTAVOS, rounding=ROUND_HALF_UP):f}"
    return "0.00" if texto == "-0.00" else texto


def dinheiro(valor: Decimal) -> str:
    return _duas_casas(valor)


def indicador(razao: float, unidade: str) -> str:
    """Razão guardada sem arredondar → texto com 2 casas, em % ou como razão."""
    numero = Decimal(repr(razao))
    return _duas_casas(numero * CEM if unidade == "%" else numero)


def instante(momento: datetime) -> str:
    momento = momento.astimezone(UTC)
    return momento.strftime("%Y-%m-%dT%H:%M:%S.") + f"{momento.microsecond // 1000:03d}Z"


def possivelmente_incompleto(ano: int, hoje: date) -> bool:
    """O ano Y fica marcado até 1º de junho de Y + 1, na data de Brasília (R12)."""
    return hoje < date(ano + 1, 6, 1)


def premissas() -> list[dict]:
    return [p.como_documento() for p in catalogo.PREMISSAS_GERAIS]


def _documento(linha: dict) -> dict | None:
    if linha["demonstracao"] is None or linha["formato"] is None or linha["escala_original"] is None:
        return None
    return {
        "versao": linha["versao"],
        "data_entrega": linha["data_entrega"].isoformat(),
        "data_fim_exercicio": linha["data_fim_exercicio"].isoformat(),
        "demonstracao": linha["demonstracao"],
        "formato": linha["formato"],
        "escala_original": linha["escala_original"],
        "link": linha["link_documento"],
    }


def resultado_ano(
    ano: int,
    *,
    carregado: bool,
    documento: dict | None,
    resultado: dict | None,
    motivos: dict[str, str],
    premissas: dict[str, list[str]],
    hoje: date,
) -> dict:
    item = {
        "ano": ano,
        "situacao": "nao_carregado",
        "possivelmente_incompleto": possivelmente_incompleto(ano, hoje),
        "motivo": None,
        "documento": None,
        "valores": {},
        "indicadores": {},
        "comparacao": None,
        "motivo_comparacao": "nao-pedida",
    }
    if not carregado:
        return item
    if documento is None:
        item["situacao"] = "nao_entregue"
        return item
    item["documento"] = _documento(documento)
    if documento["situacao"] != "entregue" or resultado is None:
        item["situacao"] = "fora_do_padrao"
        item["motivo"] = documento["motivo"]
        return item
    item["situacao"] = "entregue"
    for definicao in catalogo.VALORES:
        valor = resultado[definicao.id]
        item["valores"][definicao.id] = {
            "valor": None if valor is None else dinheiro(valor),
            "motivo": None if valor is not None else motivos.get(definicao.id),
            "premissas": list(premissas.get(definicao.id, [])),
        }
    for definicao in catalogo.INDICADORES:
        valor = resultado[definicao.id]
        item["indicadores"][definicao.id] = {
            "valor": None if valor is None else indicador(valor, definicao.unidade),
            "unidade": definicao.unidade,
            "motivo": None if valor is not None else motivos.get(definicao.id),
        }
    return item


def meta(arquivos: list[dict]) -> dict:
    """Procedência: cada arquivo usado e a coleta mais antiga entre eles."""
    usados = sorted(arquivos, key=lambda a: a["ano"])
    return {
        "fonte": FONTE,
        "url_fonte": URL_FONTE,
        "url_documentacao": URL_DOCUMENTACAO,
        "licenca": LICENCA,
        "coletado_em": instante(min(a["coletado_em"] for a in usados)),
        "desatualizado": False,
        "arquivos": [
            {
                "ano": a["ano"],
                "url": a["url"],
                "data_arquivo": instante(a["data_arquivo"] or a["coletado_em"]),
                "coletado_em": instante(a["coletado_em"]),
            }
            for a in usados
        ],
    }


def comparacao(ano_e2, crescimento_receita: float | None, crescimento_lucro: float | None, meta_e2: dict) -> dict:
    """Selic e IPCA do ano, lado a lado, e o crescimento real: `(1 + nominal) / (1 + ipca_ano) − 1` (R10)."""
    inflacao = 1.0 + float(ano_e2.ipca_ano) / 100.0

    def real(nominal: float | None) -> str | None:
        return None if nominal is None else indicador((1.0 + nominal) / inflacao - 1.0, "%")

    return {
        "selic_ano": _duas_casas(ano_e2.selic_ano),
        "ipca_ano": _duas_casas(ano_e2.ipca_ano),
        "crescimento_real_receita": real(crescimento_receita),
        "crescimento_real_lucro": real(crescimento_lucro),
        "meta": meta_e2,
    }
