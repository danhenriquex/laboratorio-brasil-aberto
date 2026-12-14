"""Entradas, dinheiro, procedência e a composição das respostas (data-model.md). Não importa FastAPI nem httpx."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from portal_transparencia.erros import EntradaInvalida, RespostaInesperada

FONTE = "Portal da Transparência do Governo Federal (CGU)"
URL_DOCUMENTACAO = "https://api.portaldatransparencia.gov.br/swagger-ui/index.html"
LICENCA = "Decreto nº 8.777/2016 (Política de Dados Abertos do Poder Executivo federal)"

MES_INICIAL = "2004-01"
DADOS = ("transferencias", "beneficios")
CAMPOS_DA_TAREFA = ("dados", "codigo_ibge", "inicio", "fim")

# re.ASCII: \d não aceita dígitos de outros alfabetos.
_IBGE = re.compile(r"\d{7}", re.ASCII)
_MES = re.compile(r"(\d{4})-(\d{2})", re.ASCII)
_VALOR_BR = re.compile(r"-?\d{1,3}(\.\d{3})*,\d{2}", re.ASCII)
# Códigos de UF do IBGE (data-model.md).
_UFS = {*range(11, 18), *range(21, 30), 31, 32, 33, 35, 41, 42, 43, 50, 51, 52, 53}
_CENTAVO = Decimal("0.01")


# --- procedência ---


@dataclass(frozen=True)
class Consulta:
    """Uma consulta à fonte usada numa resposta: uma página, um programa ou o catálogo de tipos (R12)."""

    url_fonte: str
    coletado_em: datetime
    desatualizado: bool = False


@dataclass(frozen=True)
class Procedencia:
    url_fonte: str
    coletado_em: datetime
    desatualizado: bool
    consultas: tuple[Consulta, ...]

    @classmethod
    def de(cls, consultas: Sequence[Consulta], url_base: str) -> Procedencia:
        """Uma consulta: a URL dela. Várias: a base da API, a coleta mais antiga e o OU de `desatualizado` (R12)."""
        if not consultas:
            raise ValueError("a procedência precisa de pelo menos uma consulta")
        consultas = tuple(consultas)
        return cls(
            url_fonte=consultas[0].url_fonte if len(consultas) == 1 else url_base,
            coletado_em=min(c.coletado_em for c in consultas),
            desatualizado=any(c.desatualizado for c in consultas),
            consultas=consultas,
        )


def formatar_momento(momento: datetime) -> str:
    momento = momento.astimezone(UTC)
    return momento.strftime("%Y-%m-%dT%H:%M:%S.") + f"{momento.microsecond // 1000:03d}Z"


def meta(procedencia: Procedencia) -> dict[str, Any]:
    p = procedencia
    return {
        "fonte": FONTE,
        "url_fonte": p.url_fonte,
        "url_documentacao": URL_DOCUMENTACAO,
        "licenca": LICENCA,
        "coletado_em": formatar_momento(p.coletado_em),
        "desatualizado": p.desatualizado,
        "consultas": [
            {"url_fonte": c.url_fonte, "coletado_em": formatar_momento(c.coletado_em), "desatualizado": c.desatualizado}
            for c in p.consultas
        ],
    }


# --- entradas ---


def _erro(campo: str, mensagem: str) -> EntradaInvalida:
    return EntradaInvalida(mensagem, erros=[{"campo": campo, "mensagem": mensagem}])


def validar_codigo_ibge(texto: Any) -> str:
    if not isinstance(texto, str) or not _IBGE.fullmatch(texto):
        if isinstance(texto, str) and re.fullmatch(r"\d{1,2}", texto, re.ASCII):
            raise _erro("codigo_ibge", f"o serviço trata municípios: use o código IBGE de 7 dígitos, recebi {texto!r}")
        raise _erro("codigo_ibge", f"código IBGE de município inválido: use 7 dígitos, recebi {texto!r}")
    if int(texto[:2]) not in _UFS:
        raise _erro("codigo_ibge", f"código IBGE de município inválido: {texto[:2]} não é um código de UF, recebi {texto!r}")
    return texto


def validar_mes(texto: Any, hoje: date) -> str:
    corrente = f"{hoje.year:04d}-{hoje.month:02d}"
    m = _MES.fullmatch(texto) if isinstance(texto, str) else None
    if m is None or not 1 <= int(m.group(2)) <= 12:
        raise _erro("mes", f"mês inválido: use AAAA-MM, recebi {texto!r}")
    if not MES_INICIAL <= texto <= corrente:
        raise _erro("mes", f"mês fora do intervalo: use de {MES_INICIAL} até {corrente}, recebi {texto!r}")
    return texto


def mes_fonte(mes: str) -> str:
    return mes.replace("-", "")


def validar_municipio_e_mes(codigo_ibge: Any, mes: Any, hoje: date) -> tuple[str, str]:
    """Valida os dois campos do caminho e junta os erros (FR-030)."""
    erros: list[dict[str, str]] = []
    resultado = []
    for funcao, valor in ((validar_codigo_ibge, (codigo_ibge,)), (validar_mes, (mes, hoje))):
        try:
            resultado.append(funcao(*valor))
        except EntradaInvalida as erro:
            erros += erro.erros or []
    if erros:
        raise EntradaInvalida("; ".join(e["mensagem"] for e in erros), erros=erros)
    return resultado[0], resultado[1]


def meses_do_periodo(inicio: str, fim: str) -> list[str]:
    ano, mes = int(inicio[:4]), int(inicio[5:])
    meses = []
    while f"{ano:04d}-{mes:02d}" <= fim:
        meses.append(f"{ano:04d}-{mes:02d}")
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return meses


@dataclass(frozen=True)
class PedidoTarefa:
    dados: str
    codigo_ibge: str
    inicio: str
    fim: str
    meses: tuple[str, ...]

    @property
    def chave(self) -> tuple[str, str, str, str]:
        return (self.dados, self.codigo_ibge, self.inicio, self.fim)


def validar_pedido_tarefa(corpo: Any, hoje: date, periodo_max: int) -> PedidoTarefa:
    """O corpo de `POST /v1/tarefas`: `{dados, codigo_ibge, inicio, fim}`, sem outros campos (data-model.md)."""
    if not isinstance(corpo, Mapping):
        raise _erro("corpo", "o corpo precisa ser um objeto JSON com dados, codigo_ibge, inicio e fim")
    erros: list[dict[str, str]] = []

    def anotar(campo: str, mensagem: str) -> None:
        erros.append({"campo": campo, "mensagem": mensagem})

    for campo in corpo:
        if campo not in CAMPOS_DA_TAREFA:
            anotar(str(campo), f"campo desconhecido: {campo!r}")
    for campo in CAMPOS_DA_TAREFA:
        if campo not in corpo:
            anotar(campo, f"campo obrigatório ausente: {campo}")

    dados = corpo.get("dados")
    if "dados" in corpo and dados not in DADOS:
        anotar("dados", f"dados precisa ser transferencias ou beneficios, recebi {dados!r}")

    validos: dict[str, str] = {}
    for campo, funcao, argumentos in (
        ("codigo_ibge", validar_codigo_ibge, ()),
        ("inicio", validar_mes, (hoje,)),
        ("fim", validar_mes, (hoje,)),
    ):
        if campo in corpo:
            try:
                validos[campo] = funcao(corpo[campo], *argumentos)
            except EntradaInvalida as erro:
                anotar(campo, erro.detalhe)

    meses: list[str] = []
    if "inicio" in validos and "fim" in validos:
        if validos["inicio"] > validos["fim"]:
            anotar("fim", f"o fim ({validos['fim']}) vem antes do início ({validos['inicio']})")
        else:
            meses = meses_do_periodo(validos["inicio"], validos["fim"])
            if len(meses) > periodo_max:
                anotar("fim", f"o período tem {len(meses)} meses; o máximo é {periodo_max} meses, contando o início e o fim")

    if erros:
        raise EntradaInvalida("; ".join(e["mensagem"] for e in erros), erros=erros)
    return PedidoTarefa(dados, validos["codigo_ibge"], validos["inicio"], validos["fim"], tuple(meses))


# --- dinheiro ---


def ler_valor_br(texto: Any) -> Decimal:
    """Valor das transferências: texto no formato brasileiro, `"1.547.928,64"` (research.md, R5)."""
    if not isinstance(texto, str) or not _VALOR_BR.fullmatch(texto):
        raise RespostaInesperada(f"valor fora do formato esperado: {str(texto)[:20]!r}")
    return Decimal(texto.replace(".", "").replace(",", "."))


def ler_valor_json(valor: Any) -> Decimal:
    """Valor dos benefícios: número JSON lido como `Decimal` (`parse_float=Decimal`), nunca `float`."""
    if isinstance(valor, bool) or not isinstance(valor, (Decimal, int)):
        raise RespostaInesperada(f"valor fora do formato esperado: {str(valor)[:20]!r}")
    numero = Decimal(valor)
    if not numero.is_finite():
        raise RespostaInesperada("valor não finito")
    return numero


def formatar_dinheiro(valor: Decimal) -> str:
    try:
        texto = str(valor.quantize(_CENTAVO, rounding=ROUND_HALF_UP))
    except InvalidOperation as erro:  # pragma: no cover - valores absurdos
        raise RespostaInesperada("valor fora da faixa") from erro
    return "0.00" if texto == "-0.00" else texto
