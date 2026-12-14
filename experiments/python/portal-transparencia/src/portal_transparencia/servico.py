"""Casos de uso do serviço. Não importa FastAPI (portas e adaptadores).

- Um mês de transferências é guardado inteiro, já composto, com uma consulta por página (research.md, R11). O
  catálogo de tipos tem cópia própria, de 7 dias.
- O pedido interativo corre dentro de um prazo (`prazo_s`, R11), que vale para a fila, as páginas e as novas
  tentativas. Quando o prazo estoura, uma cópia vencida é servida como desatualizada; sem cópia, é "fonte lenta".
- As tarefas pedem os mesmos meses, na classe `tarefa`, sem o prazo interativo: o prazo delas é o da tarefa (R9).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from portal_transparencia.cache import CacheComValidade, Entrada
from portal_transparencia.config import Configuracao
from portal_transparencia.dominio import (
    Procedencia,
    mes_fonte,
    meta,
    montar_mes_transferencias,
    validar_municipio_e_mes,
)
from portal_transparencia.erros import FonteLenta
from portal_transparencia.fonte_transparencia import ClienteTransparencia

VALIDADE_TIPOS_S = 7 * 86400
INTERATIVA, TAREFA = "interativa", "tarefa"


@dataclass(frozen=True)
class Resultado:
    dados: dict[str, Any]
    procedencia: Procedencia
    caches: tuple[tuple[str, str], ...] = field(default=())  # (recurso, acerto | falta | desatualizado)

    def meta(self) -> dict[str, Any]:
        return meta(self.procedencia)

    def corpo(self) -> dict[str, Any]:
        return {"dados": self.dados, "meta": self.meta()}

    def com_meta(self) -> dict[str, Any]:
        """Os dados com o `meta` dentro, como cada mês de uma série (data-model.md, Serie)."""
        return {**self.dados, "meta": self.meta()}


def chave_transferencias(ibge: str, mes: str) -> str:
    return f"transferencias:{ibge}:{mes_fonte(mes)}"


class Servico:
    def __init__(self, cliente: ClienteTransparencia, cache: CacheComValidade, relogio, config: Configuracao) -> None:
        self._cliente = cliente
        self._cache = cache
        self._relogio = relogio
        self._config = config

    # --- prazo do pedido interativo ---

    async def _no_prazo(self, obter: Callable[[float], Awaitable[Resultado]], chaves_vencidas: Callable[[], Resultado | None]) -> Resultado:
        limite = self._relogio.monotonic() + self._config.prazo_s
        try:
            async with asyncio.timeout(self._config.prazo_s):
                return await obter(limite)
        except TimeoutError:
            if (vencida := chaves_vencidas()) is not None:
                return vencida
            raise FonteLenta(f"a fonte não respondeu dentro do prazo de {self._config.prazo_s:g} s", motivo="tempo") from None

    # --- transferências (US1) ---

    async def mes_transferencias(self, ibge: str, mes: str) -> Resultado:
        ibge, mes = validar_municipio_e_mes(ibge, mes, self._relogio.hoje_sp())
        chave = chave_transferencias(ibge, mes)

        def vencida() -> Resultado | None:
            entrada = self._cache.vencida(chave)
            return None if entrada is None else self._resultado_transferencias(entrada)

        return await self._no_prazo(lambda limite: self.transferencias_validadas(ibge, mes, INTERATIVA, limite), vencida)

    async def transferencias_validadas(self, ibge: str, mes: str, classe: str, limite: float | None) -> Resultado:
        """Um mês já validado: da cópia guardada ou da fonte, na classe e no limite dados."""

        async def buscar():
            tipos = await self._cache.obter(
                "tipos", lambda: self._cliente.tipos(classe=classe, limite=limite), validade_s=VALIDADE_TIPOS_S
            )
            itens, consultas = await self._cliente.transferencias(ibge, mes_fonte(mes), classe=classe, limite=limite)
            return montar_mes_transferencias(ibge, mes, itens, tipos.dados), consultas

        entrada = await self._cache.obter(chave_transferencias(ibge, mes), buscar)
        return self._resultado_transferencias(entrada)

    def _resultado_transferencias(self, entrada: Entrada) -> Resultado:
        return Resultado(
            entrada.dados,
            Procedencia.de(entrada.consultas, self._cliente.base),
            caches=(("transferencias", entrada.resultado),),
        )

    # --- série de um período (US2) ---

    async def mes_da_tarefa(self, dados: str, ibge: str, mes: str, limite: float | None) -> dict[str, Any]:
        """Um mês de uma tarefa, na classe `tarefa`, com o seu `meta` (FR-007: o mesmo mês da rota de um mês)."""
        if dados == "transferencias":
            return (await self.transferencias_validadas(ibge, mes, TAREFA, limite)).com_meta()
        raise ValueError(f"dados desconhecidos: {dados}")

    def mes_guardado(self, dados: str, ibge: str, mes: str) -> bool:
        """Se o mês tem cópia válida (a tarefa conta como obtido e não consulta a fonte, FR-010)."""
        if dados == "transferencias":
            return self._cache.valida(chave_transferencias(ibge, mes))
        return False
