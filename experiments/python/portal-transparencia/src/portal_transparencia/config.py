"""Configuração por variáveis de ambiente `TRANSPARENCIA_*` (research.md, R15).

Números não finitos (`inf`, `NaN`) são recusados (ADR 0001). Os limites por minuto só aceitam até 400, o limite
publicado pela fonte [parcial], para evitar uma configuração que suspenderia a chave. A chave fica num tipo
mascarado (R10): nem o `repr` da configuração a mostra. Adaptado do E3 (R2).
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass

from portal_transparencia.chave import Chave

PREFIXO = "TRANSPARENCIA_"
URL_PADRAO = "https://api.portaldatransparencia.gov.br/api-de-dados"
LIMITE_PUBLICADO = 400


@dataclass(frozen=True)
class Configuracao:
    host: str = "127.0.0.1"
    porta: int = 8006
    url: str = URL_PADRAO
    chave: Chave | None = None
    prazo_s: float = 10.0
    validade_s: float = 86400.0
    limite_por_minuto: int = 120
    limite_madrugada_por_minuto: int = 120
    fracao_tarefas: float = 0.75
    consultas_paralelas: int = 4
    tentativas_interativo: int = 2
    tentativas_tarefa: int = 4
    tarefas_max: int = 20
    prazo_tarefa_s: float = 1800.0
    validade_tarefa_s: float = 3600.0
    periodo_max_meses: int = 120

    @classmethod
    def do_ambiente(cls, env: Mapping[str, str] | None = None) -> Configuracao:
        env = os.environ if env is None else env
        padrao = cls()

        def bruto(nome: str) -> str | None:
            valor = env.get(PREFIXO + nome)
            return None if valor is None or not valor.strip() else valor.strip()

        def texto(nome: str, valor_padrao: str) -> str:
            return bruto(nome) or valor_padrao

        def url(nome: str, valor_padrao: str) -> str:
            valor = texto(nome, valor_padrao).rstrip("/")
            if not valor.startswith(("http://", "https://")):
                raise ValueError(f"{PREFIXO}{nome} precisa começar com http:// ou https://, recebi {valor!r}")
            return valor

        def decimal(nome: str, valor_padrao: float, *, maximo: float | None = None) -> float:
            valor = bruto(nome)
            if valor is None:
                return valor_padrao
            try:
                numero = float(valor)
            except ValueError:
                raise ValueError(f"{PREFIXO}{nome} precisa ser um número, recebi {valor!r}") from None
            if not math.isfinite(numero) or numero <= 0 or (maximo is not None and numero > maximo):
                faixa = f"maior que zero e até {maximo}" if maximo is not None else "maior que zero"
                raise ValueError(f"{PREFIXO}{nome} precisa ser um número finito {faixa}, recebi {valor!r}")
            return numero

        def inteiro(nome: str, valor_padrao: int, minimo: int, maximo: int | None = None, motivo: str = "") -> int:
            valor = bruto(nome)
            if valor is None:
                return valor_padrao
            try:
                numero = int(valor)
            except ValueError:
                raise ValueError(f"{PREFIXO}{nome} precisa ser um número inteiro, recebi {valor!r}") from None
            if numero < minimo or (maximo is not None and numero > maximo):
                limite = f"entre {minimo} e {maximo}" if maximo is not None else f"maior ou igual a {minimo}"
                raise ValueError(f"{PREFIXO}{nome} precisa estar {limite}{motivo}, recebi {valor!r}")
            return numero

        motivo_limite = f" (a fonte publica {LIMITE_PUBLICADO} por minuto; passar disso pode suspender a chave)"
        chave = bruto("API_KEY")
        return cls(
            host=texto("HOST", padrao.host),
            porta=inteiro("PORTA", padrao.porta, 1, 65535),
            url=url("URL", padrao.url),
            chave=Chave(chave) if chave is not None else None,
            prazo_s=decimal("PRAZO_S", padrao.prazo_s),
            validade_s=decimal("VALIDADE_S", padrao.validade_s),
            limite_por_minuto=inteiro("LIMITE_POR_MINUTO", padrao.limite_por_minuto, 1, LIMITE_PUBLICADO, motivo_limite),
            limite_madrugada_por_minuto=inteiro(
                "LIMITE_MADRUGADA_POR_MINUTO", padrao.limite_madrugada_por_minuto, 1, LIMITE_PUBLICADO, motivo_limite
            ),
            fracao_tarefas=decimal("FRACAO_TAREFAS", padrao.fracao_tarefas, maximo=1.0),
            consultas_paralelas=inteiro("CONSULTAS_PARALELAS", padrao.consultas_paralelas, 1),
            tentativas_interativo=inteiro("TENTATIVAS_INTERATIVO", padrao.tentativas_interativo, 0, 10),
            tentativas_tarefa=inteiro("TENTATIVAS_TAREFA", padrao.tentativas_tarefa, 0, 10),
            tarefas_max=inteiro("TAREFAS_MAX", padrao.tarefas_max, 1),
            prazo_tarefa_s=decimal("PRAZO_TAREFA_S", padrao.prazo_tarefa_s),
            validade_tarefa_s=decimal("VALIDADE_TAREFA_S", padrao.validade_tarefa_s),
            periodo_max_meses=inteiro("PERIODO_MAX_MESES", padrao.periodo_max_meses, 1),
        )
