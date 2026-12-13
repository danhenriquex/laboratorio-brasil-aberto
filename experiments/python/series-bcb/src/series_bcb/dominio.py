"""Entidades e regras do domínio (data-model.md). Não importa FastAPI nem httpx."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from series_bcb.erros import EntradaInvalida, RespostaInesperada

# re.ASCII: \d não aceita dígitos de outros alfabetos.
_CODIGO = re.compile(r"\d{1,5}", re.ASCII)
_VALOR_SGS = re.compile(r"-?\d+(\.\d+)?", re.ASCII)
_DATA_SGS = re.compile(r"\d{2}/\d{2}/\d{4}", re.ASCII)
_DATA_ISO = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)


@dataclass(frozen=True)
class Observacao:
    data: date
    valor: Decimal


@dataclass(frozen=True)
class Consulta:
    """Uma consulta à fonte usada numa resposta (research.md, R9)."""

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
        """Uma consulta: a URL dela. Várias: a base da fonte, a coleta mais antiga e o OU de `desatualizado` (R9)."""
        if not consultas:
            raise ValueError("a procedência precisa de pelo menos uma consulta")
        consultas = tuple(consultas)
        return cls(
            url_fonte=consultas[0].url_fonte if len(consultas) == 1 else url_base,
            coletado_em=min(c.coletado_em for c in consultas),
            desatualizado=any(c.desatualizado for c in consultas),
            consultas=consultas,
        )


def ler_data_sgs(texto: Any) -> date:
    """`dd/MM/aaaa` do SGS → data, sem trocar dia e mês."""
    if not isinstance(texto, str) or not _DATA_SGS.fullmatch(texto):
        raise RespostaInesperada("uma data veio fora do formato dd/mm/aaaa")
    dia, mes, ano = (int(p) for p in texto.split("/"))
    try:
        return date(ano, mes, dia)
    except ValueError:
        raise RespostaInesperada("uma data veio com dia ou mês inexistente") from None


def numero_exato(valor: Decimal) -> float:
    """O `float` que o JSON vai levar, só se a ida e volta for exata (research.md, R6)."""
    convertido = float(valor)
    if Decimal(repr(convertido)) != valor:
        raise RespostaInesperada("a fonte publicou um número que não pode ser representado exatamente")
    return convertido


def ler_valor_sgs(texto: Any) -> Decimal:
    """Valor do SGS (texto) → Decimal exato (research.md, R6). A ida e volta é checada já na leitura, para que um
    valor inexato nunca entre na cópia guardada e o erro cite a série."""
    if not isinstance(texto, str) or not _VALOR_SGS.fullmatch(texto):
        raise RespostaInesperada("um valor veio fora do formato numérico esperado")
    valor = Decimal(texto)
    numero_exato(valor)
    return valor


def validar_codigo(codigo: str) -> str:
    if not _CODIGO.fullmatch(codigo):
        raise EntradaInvalida(f"código de série inválido: use de 1 a 5 dígitos (ex.: 432), recebi {codigo!r}")
    return codigo


def _data_iso(nome: str, texto: str) -> date:
    if not _DATA_ISO.fullmatch(texto):
        raise EntradaInvalida(f"{nome} precisa ser uma data AAAA-MM-DD, recebi {texto!r}")
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise EntradaInvalida(f"{nome} não é uma data válida: {texto!r}") from None


def _anos_antes(dia: date, anos: int) -> date:
    """O mesmo dia `anos` anos antes; 29/02 vira 28/02 quando o ano não é bissexto."""
    try:
        return dia.replace(year=dia.year - anos)
    except ValueError:
        return dia.replace(year=dia.year - anos, day=28)


def validar_periodo(inicio: str | None, fim: str | None, hoje: date, max_anos: int) -> tuple[date, date]:
    """Período pedido → (início, fim), com os padrões do R13. Valida antes de qualquer consulta (FR-012)."""
    inicio_d = _data_iso("inicio", inicio) if inicio else None
    fim_d = _data_iso("fim", fim) if fim else None
    if fim_d is None:
        fim_d = hoje
    if inicio_d is None:
        inicio_d = date(fim_d.year - 1, fim_d.month, 1)
    if inicio_d > fim_d:
        raise EntradaInvalida(f"inicio ({inicio_d.isoformat()}) é posterior a fim ({fim_d.isoformat()})")
    if inicio_d < _anos_antes(fim_d, max_anos):
        unidade = "ano" if max_anos == 1 else "anos"
        raise EntradaInvalida(f"o período pedido passa do limite de {max_anos} {unidade} por pedido")
    return inicio_d, fim_d
