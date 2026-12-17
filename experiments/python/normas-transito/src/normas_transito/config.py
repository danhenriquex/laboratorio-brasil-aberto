"""Configuração por variáveis de ambiente `NORMAS_TRANSITO_*` (plan.md; research R6). Adaptado do E3.

Números não finitos (`inf`, `NaN`) são recusados explicitamente (ADR 0001).
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

PREFIXO = "NORMAS_TRANSITO_"
URL_PADRAO = "https://normas.leg.br/api/public"


@dataclass(frozen=True)
class Configuracao:
    host: str = "127.0.0.1"
    porta: int = 8010
    url_base: str = URL_PADRAO
    prazo_fonte_s: float = 15.0
    validade_h: float = 24.0
    dir_dados: Path = Path("dados")
    minimo_artigos: int = 341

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

        def decimal(nome: str, valor_padrao: float, *, zero_vale: bool = False) -> float:
            valor = bruto(nome)
            if valor is None:
                return valor_padrao
            try:
                numero = float(valor)
            except ValueError:
                raise ValueError(f"{PREFIXO}{nome} precisa ser um número, recebi {valor!r}") from None
            if not math.isfinite(numero) or numero < 0 or (numero == 0 and not zero_vale):
                limite = "maior ou igual a zero" if zero_vale else "maior que zero"
                raise ValueError(f"{PREFIXO}{nome} precisa ser um número finito {limite}, recebi {valor!r}")
            return numero

        def inteiro(nome: str, valor_padrao: int, minimo: int, maximo: int | None = None) -> int:
            valor = bruto(nome)
            if valor is None:
                return valor_padrao
            try:
                numero = int(valor)
            except ValueError:
                raise ValueError(f"{PREFIXO}{nome} precisa ser um número inteiro, recebi {valor!r}") from None
            if numero < minimo or (maximo is not None and numero > maximo):
                limite = f"entre {minimo} e {maximo}" if maximo is not None else f"maior ou igual a {minimo}"
                raise ValueError(f"{PREFIXO}{nome} precisa estar {limite}, recebi {valor!r}")
            return numero

        return cls(
            host=texto("HOST", padrao.host),
            porta=inteiro("PORTA", padrao.porta, 1, 65535),
            url_base=url("URL_BASE", padrao.url_base),
            prazo_fonte_s=decimal("PRAZO_FONTE_S", padrao.prazo_fonte_s),
            # validade zero força a renovação a cada pedido (quickstart, seção 5)
            validade_h=decimal("VALIDADE_H", padrao.validade_h, zero_vale=True),
            dir_dados=Path(texto("DIR_DADOS", str(padrao.dir_dados))),
            minimo_artigos=inteiro("MINIMO_ARTIGOS", padrao.minimo_artigos, 0),
        )
