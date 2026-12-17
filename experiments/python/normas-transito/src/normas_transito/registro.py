"""Registro: uma linha JSON por pedido no stdout, mais eventos da cópia guardada. Adaptado do E3.

Não registra IP, cabeçalhos além do identificador de correlação, corpo de resposta nem os parâmetros do pedido:
a rota sai como modelo (`/v1/normas/{norma}/dispositivo`), e os pedidos só têm rótulos de dispositivo e temas
(research R8; Constituição VII; FR-013).
"""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

LOGGER = logging.getLogger("normas_transito.pedidos")
CORRELACAO: ContextVar[str | None] = ContextVar("correlacao_id", default=None)


class FormatoJSON(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        momento = datetime.fromtimestamp(record.created, UTC)
        campos = {
            "momento": momento.strftime("%Y-%m-%dT%H:%M:%S.") + f"{momento.microsecond // 1000:03d}Z",
            "nivel": record.levelname.lower(),
            **getattr(record, "campos", {}),
        }
        return json.dumps(campos, ensure_ascii=False)


class _SaidaPadrao(logging.StreamHandler):
    """Escreve no sys.stdout do momento da escrita (útil quando o stdout é trocado)."""

    def emit(self, record: logging.LogRecord) -> None:
        self.stream = sys.stdout
        super().emit(record)


def configurar() -> None:
    if not any(isinstance(h, _SaidaPadrao) for h in LOGGER.handlers):
        saida = _SaidaPadrao()
        saida.setFormatter(FormatoJSON())
        LOGGER.addHandler(saida)
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False


def registrar_pedido(
    *, correlacao_id: str, metodo: str, rota: str, status: int, duracao_ms: float, copia: str | None
) -> None:
    nivel = logging.ERROR if status >= 500 else logging.INFO
    LOGGER.log(
        nivel,
        "pedido",
        extra={
            "campos": {
                "correlacao_id": correlacao_id,
                "metodo": metodo,
                "rota": rota,
                "status": status,
                "duracao_ms": round(duracao_ms, 1),
                "copia": copia,
            }
        },
    )


def registrar_evento(mensagem: str, campos: dict[str, Any]) -> None:
    LOGGER.warning(mensagem, extra={"campos": {"evento": mensagem, "correlacao_id": CORRELACAO.get(), **campos}})
