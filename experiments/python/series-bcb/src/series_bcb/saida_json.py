"""Saída JSON com números exatos (research.md, R6).

Cada `Decimal` sai como número JSON só depois de verificar que a ida e volta pelo `float` é exata
(`Decimal(repr(float(v))) == v`). Datas saem como `AAAA-MM-DD`, e instantes em UTC com milissegundos e `Z`.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from fastapi.responses import JSONResponse

from series_bcb.erros import RespostaInesperada


def formatar_momento(momento: datetime) -> str:
    momento = momento.astimezone(UTC)
    return momento.strftime("%Y-%m-%dT%H:%M:%S.") + f"{momento.microsecond // 1000:03d}Z"


def _numero(valor: Decimal) -> float:
    convertido = float(valor)
    if Decimal(repr(convertido)) != valor:
        raise RespostaInesperada("a fonte publicou um número que não pode ser representado exatamente")
    return convertido


def para_json(objeto: Any) -> Any:
    """Converte Decimal, date e datetime, recursivamente, nos tipos que o JSON representa."""
    if isinstance(objeto, Decimal):
        return _numero(objeto)
    if isinstance(objeto, datetime):  # antes de date: datetime é subclasse de date
        return formatar_momento(objeto)
    if isinstance(objeto, date):
        return objeto.isoformat()
    if isinstance(objeto, dict):
        return {k: para_json(v) for k, v in objeto.items()}
    if isinstance(objeto, list | tuple):
        return [para_json(v) for v in objeto]
    return objeto


class RespostaJSON(JSONResponse):
    def render(self, content: Any) -> bytes:
        return json.dumps(para_json(content), ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
