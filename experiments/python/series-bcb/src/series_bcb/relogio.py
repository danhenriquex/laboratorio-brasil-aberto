"""Relógio do sistema; os testes injetam um relógio falso com a mesma interface."""

from __future__ import annotations

import time
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

SAO_PAULO = ZoneInfo("America/Sao_Paulo")


class RelogioSistema:
    def agora(self) -> datetime:
        return datetime.now(UTC)

    def hoje_sp(self) -> date:
        """"Hoje" é a data em America/Sao_Paulo, o fuso em que o BCB publica (research.md, R13)."""
        return datetime.now(SAO_PAULO).date()

    def monotonic(self) -> float:
        return time.monotonic()
