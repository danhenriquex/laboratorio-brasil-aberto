"""Registro: uma linha JSON por pedido no stdout e um evento por carga (research.md, R14). Adaptado do E6.

Não registra IP, cabeçalhos além do identificador de correlação, corpo de resposta nem parâmetros (Constituição IX).
A rota é o modelo (`/v1/empresas/{codigo_cvm}/indicadores`), sem os valores.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

LOGGER = logging.getLogger("indicadores_cvm.eventos")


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


def registrar_pedido(*, correlacao_id: str, metodo: str, rota: str, status: int, duracao_ms: float) -> None:
    nivel = logging.ERROR if status >= 500 else logging.INFO
    campos: dict[str, Any] = {
        "evento": "pedido",
        "correlacao_id": correlacao_id,
        "metodo": metodo,
        "rota": rota,
        "status": status,
        "duracao_ms": round(duracao_ms, 1),
    }
    LOGGER.log(nivel, "pedido", extra={"campos": campos})


def registrar_carga(
    *, carga_id: str, correlacao_id: str | None, anos: list[int], estado: str, transformacao: str,
    etapas: dict[str, float | None], violacoes: list[str], erro: str | None, erro_interno: str | None = None,
) -> None:
    """Um evento por carga terminada, com as etapas, a forma de transformação e as verificações com falha."""
    nivel = logging.WARNING if erro else logging.INFO
    campos: dict[str, Any] = {
        "evento": "carga",
        "carga_id": carga_id,
        "correlacao_id": correlacao_id,
        "anos": anos,
        "estado": estado,
        "transformacao": transformacao,
        "etapas": etapas,
        "violacoes": violacoes,
        "erro": erro,
    }
    if erro_interno:
        campos["erro_interno"] = erro_interno
    LOGGER.log(nivel, "carga", extra={"campos": campos})
