"""Relógio do sistema; os testes injetam um relógio falso, em tempo virtual, com a mesma interface. Do E3, via E6."""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

SAO_PAULO = ZoneInfo("America/Sao_Paulo")


class RelogioSistema:
    def agora(self) -> datetime:
        return datetime.now(UTC)

    def agora_sp(self) -> datetime:
        """O horário de Brasília decide se um ano ainda está possivelmente incompleto (research.md, R12)."""
        return datetime.now(SAO_PAULO)

    def hoje_sp(self) -> date:
        """"Hoje" é a data em America/Sao_Paulo: decide o ano corrente."""
        return self.agora_sp().date()

    def monotonic(self) -> float:
        return time.monotonic()

    async def dormir(self, segundos: float) -> None:
        await asyncio.sleep(max(segundos, 0))
