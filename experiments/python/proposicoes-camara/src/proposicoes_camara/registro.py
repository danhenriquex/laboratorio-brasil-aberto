"""Registro: uma linha JSON por pedido no stdout, mais o evento de "resposta que o serviço não deveria provocar"
(research.md, R15). Adaptado do E2.

Não registra IP, cabeçalhos além do identificador de correlação, corpo de resposta nem nomes de deputados
(Constituição VII; FR-022).
"""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

LOGGER = logging.getLogger("proposicoes_camara.pedidos")
# Correlação do pedido em curso; a consulta à fonte herda o contexto da tarefa que a criou.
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


def resumo_do_cache(caches: tuple[tuple[str, str], ...]) -> str | None:
    """Um valor por pedido: desatualizado se qualquer consulta foi; senão falta se qualquer uma foi; senão acerto."""
    resultados = {resultado for _, resultado in caches}
    for valor in ("desatualizado", "falta", "acerto"):
        if valor in resultados:
            return valor
    return None


def registrar_pedido(
    *,
    correlacao_id: str,
    metodo: str,
    rota: str,
    status: int,
    duracao_ms: float,
    caches: tuple[tuple[str, str], ...],
    consultas: int,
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
                "cache": resumo_do_cache(caches),
                "consultas": consultas,
            }
        },
    )


def registrar_evento(mensagem: str, campos: dict[str, Any]) -> None:
    LOGGER.warning(
        mensagem,
        extra={"campos": {"evento": mensagem, "correlacao_id": CORRELACAO.get(), **campos}},
    )
