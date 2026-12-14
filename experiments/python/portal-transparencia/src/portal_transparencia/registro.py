"""Registro: uma linha JSON por pedido no stdout e um evento por tarefa concluída ou falha (research.md, R16).
Adaptado do E3.

Não registra IP, cabeçalhos além do identificador de correlação, corpo de resposta, parâmetros da consulta à fonte
nem a chave (Constituição IX; FR-020). A rota é o modelo (`/v1/municipios/{codigo_ibge}/...`), sem os valores.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

LOGGER = logging.getLogger("portal_transparencia.pedidos")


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
    """Um valor por pedido: desatualizado se qualquer cópia foi; senão falta se qualquer uma foi; senão acerto."""
    resultados = {resultado for _, resultado in caches}
    for valor in ("desatualizado", "falta", "acerto"):
        if valor in resultados:
            return valor
    return None


def registrar_pedido(
    *, correlacao_id: str, metodo: str, rota: str, status: int, duracao_ms: float, caches: tuple[tuple[str, str], ...]
) -> None:
    nivel = logging.ERROR if status >= 500 else logging.INFO
    campos: dict[str, Any] = {
        "evento": "pedido",
        "correlacao_id": correlacao_id,
        "metodo": metodo,
        "rota": rota,
        "status": status,
        "duracao_ms": round(duracao_ms, 1),
        "cache": resumo_do_cache(caches),
    }
    LOGGER.log(nivel, "pedido", extra={"campos": campos})


def registrar_tarefa(
    *, tarefa_id: str, correlacao_id: str, dados: str, estado: str, meses: int, duracao_s: float, consultas: int,
    espera_s: float, erro: str | None,
) -> None:
    nivel = logging.WARNING if erro else logging.INFO
    campos: dict[str, Any] = {
        "evento": "tarefa",
        "tarefa_id": tarefa_id,
        "correlacao_id": correlacao_id,
        "dados": dados,
        "estado": estado,
        "meses": meses,
        "duracao_s": round(duracao_s, 3),
        "consultas": consultas,
        "espera_s": round(espera_s, 3),
        "erro": erro,
    }
    LOGGER.log(nivel, "tarefa", extra={"campos": campos})
