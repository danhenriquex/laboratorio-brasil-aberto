"""Casos de uso do serviço. Não importa FastAPI (portas e adaptadores).

- Um mês de transferências é guardado inteiro, já composto, com uma consulta por página (research.md, R11). O
  catálogo de tipos tem cópia própria, de 7 dias.
- O pedido interativo corre dentro de um prazo (`prazo_s`, R11), que vale para a fila, as páginas e as novas
  tentativas. Quando o prazo estoura, uma cópia vencida é servida como desatualizada; sem cópia, é "fonte lenta".
- Um mês de benefícios são 11 consultas em paralelo, uma por programa, cada uma com a sua cópia guardada. A falha de
  um programa falha o mês inteiro, sem resposta parcial (FR-036).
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
    montar_mes_beneficios,
    montar_mes_transferencias,
    so_agregados,
    validar_municipio_e_mes,
)
from portal_transparencia.erros import ErroDominio, FonteLenta
from portal_transparencia.fonte_transparencia import ClienteTransparencia
from portal_transparencia.programas import CATALOGO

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


def chave_beneficio(programa: str, ibge: str, mes: str) -> str:
    return f"beneficio:{programa}:{ibge}:{mes_fonte(mes)}"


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
            try:
                return montar_mes_transferencias(ibge, mes, itens, tipos.dados), consultas
            except ErroDominio as erro:  # um item fora do formato: o erro diz de que mês (FR-031)
                raise erro.da_parte(f"transferências de {ibge} em {mes}") from None

        entrada = await self._cache.obter(chave_transferencias(ibge, mes), buscar)
        return self._resultado_transferencias(entrada)

    def _resultado_transferencias(self, entrada: Entrada) -> Resultado:
        return Resultado(
            entrada.dados,
            Procedencia.de(entrada.consultas, self._cliente.base),
            caches=(("transferencias", entrada.resultado),),
        )

    # --- benefícios (US5) ---

    async def mes_beneficios(self, ibge: str, mes: str) -> Resultado:
        ibge, mes = validar_municipio_e_mes(ibge, mes, self._relogio.hoje_sp())

        def guardadas() -> Resultado | None:
            entradas = [self._cache.copia(chave_beneficio(p.id, ibge, mes)) for p in CATALOGO]
            return None if any(e is None for e in entradas) else self._resultado_beneficios(ibge, mes, entradas)

        return await self._no_prazo(lambda limite: self.beneficios_validados(ibge, mes, INTERATIVA, limite), guardadas)

    async def beneficios_validados(self, ibge: str, mes: str, classe: str, limite: float | None) -> Resultado:
        """Os 11 programas de um mês, em paralelo, da cópia guardada ou da fonte. Um falhando, o mês falha."""

        def buscar(programa):
            async def _buscar():
                linhas, consultas = await self._cliente.beneficio(
                    programa.rota_fonte, ibge, mes_fonte(mes), classe=classe, limite=limite
                )
                return so_agregados(linhas), consultas

            return _buscar

        try:
            async with asyncio.TaskGroup() as grupo:
                tarefas = [
                    grupo.create_task(self._cache.obter(chave_beneficio(p.id, ibge, mes), buscar(p))) for p in CATALOGO
                ]
        except BaseExceptionGroup as erros:
            raise _primeiro(erros) from None
        return self._resultado_beneficios(ibge, mes, [t.result() for t in tarefas])

    def _resultado_beneficios(self, ibge: str, mes: str, entradas: list[Entrada]) -> Resultado:
        try:
            dados = montar_mes_beneficios(ibge, mes, {p.id: e.dados for p, e in zip(CATALOGO, entradas)})
        except ErroDominio as erro:
            raise erro.da_parte(f"benefícios de {ibge} em {mes}") from None
        for programa, entrada in zip(dados["programas"], entradas):
            programa["meta"] = meta(Procedencia.de(entrada.consultas, self._cliente.base))
        consultas = tuple(c for e in entradas for c in e.consultas)
        return Resultado(
            dados,
            Procedencia.de(consultas, self._cliente.base),
            caches=tuple(("beneficio", e.resultado) for e in entradas),
        )

    # --- série de um período (US2) ---

    async def mes_da_tarefa(self, dados: str, ibge: str, mes: str, limite: float | None) -> dict[str, Any]:
        """Um mês de uma tarefa, na classe `tarefa`, com o seu `meta` (FR-007: o mesmo mês da rota de um mês)."""
        if dados == "transferencias":
            return (await self.transferencias_validadas(ibge, mes, TAREFA, limite)).com_meta()
        if dados == "beneficios":
            return (await self.beneficios_validados(ibge, mes, TAREFA, limite)).com_meta()
        raise ValueError(f"dados desconhecidos: {dados}")

    def mes_guardado(self, dados: str, ibge: str, mes: str) -> bool:
        """Se o mês tem cópia válida (a tarefa conta como obtido e não consulta a fonte, FR-010)."""
        if dados == "transferencias":
            return self._cache.valida(chave_transferencias(ibge, mes))
        if dados == "beneficios":
            return all(self._cache.valida(chave_beneficio(p.id, ibge, mes)) for p in CATALOGO)
        return False


def _primeiro(erros: BaseExceptionGroup) -> BaseException:
    """A primeira falha de um grupo, achatando grupos aninhados."""
    erro = erros.exceptions[0]
    return _primeiro(erro) if isinstance(erro, BaseExceptionGroup) else erro
