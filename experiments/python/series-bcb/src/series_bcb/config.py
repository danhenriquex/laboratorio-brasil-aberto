"""Configuração por variáveis de ambiente `SERIES_BCB_*` (research.md, R12).

Números não finitos (`inf`, `NaN`) são recusados explicitamente: a regra saiu do E4, do E7 e do E8 (ADR 0001).
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass

SGS_URL_PADRAO = "https://api.bcb.gov.br/dados/serie"
EXPECTATIVAS_URL_PADRAO = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata"


@dataclass(frozen=True)
class Configuracao:
    host: str = "127.0.0.1"
    porta: int = 8002
    sgs_url: str = SGS_URL_PADRAO
    expectativas_url: str = EXPECTATIVAS_URL_PADRAO
    prazo_fonte_s: float = 10.0
    validade_s: float = 3600.0
    periodo_max_anos: int = 30

    @classmethod
    def do_ambiente(cls, env: Mapping[str, str] | None = None) -> Configuracao:
        env = os.environ if env is None else env
        padrao = cls()

        def bruto(nome: str) -> str | None:
            valor = env.get(nome)
            return None if valor is None or not valor.strip() else valor.strip()

        def texto(nome: str, valor_padrao: str) -> str:
            return bruto(nome) or valor_padrao

        def url(nome: str, valor_padrao: str) -> str:
            valor = texto(nome, valor_padrao).rstrip("/")
            if not valor.startswith(("http://", "https://")):
                raise ValueError(f"{nome} precisa começar com http:// ou https://, recebi {valor!r}")
            return valor

        def decimal_positivo(nome: str, valor_padrao: float) -> float:
            valor = bruto(nome)
            if valor is None:
                return valor_padrao
            try:
                numero = float(valor)
            except ValueError:
                raise ValueError(f"{nome} precisa ser um número, recebi {valor!r}") from None
            if not math.isfinite(numero) or numero <= 0:
                raise ValueError(f"{nome} precisa ser um número finito maior que zero, recebi {valor!r}")
            return numero

        def inteiro(nome: str, valor_padrao: int, minimo: int, maximo: int | None = None) -> int:
            valor = bruto(nome)
            if valor is None:
                return valor_padrao
            try:
                numero = int(valor)
            except ValueError:
                raise ValueError(f"{nome} precisa ser um número inteiro, recebi {valor!r}") from None
            if numero < minimo or (maximo is not None and numero > maximo):
                limite = f"entre {minimo} e {maximo}" if maximo is not None else f"maior ou igual a {minimo}"
                raise ValueError(f"{nome} precisa estar {limite}, recebi {valor!r}")
            return numero

        return cls(
            host=texto("SERIES_BCB_HOST", padrao.host),
            porta=inteiro("SERIES_BCB_PORTA", padrao.porta, 1, 65535),
            sgs_url=url("SERIES_BCB_SGS_URL", padrao.sgs_url),
            expectativas_url=url("SERIES_BCB_EXPECTATIVAS_URL", padrao.expectativas_url),
            prazo_fonte_s=decimal_positivo("SERIES_BCB_PRAZO_FONTE_S", padrao.prazo_fonte_s),
            validade_s=decimal_positivo("SERIES_BCB_VALIDADE_S", padrao.validade_s),
            periodo_max_anos=inteiro("SERIES_BCB_PERIODO_MAX_ANOS", padrao.periodo_max_anos, 1),
        )
