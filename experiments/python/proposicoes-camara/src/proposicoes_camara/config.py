"""Configuração por variáveis de ambiente `PROPOSICOES_CAMARA_*` (research.md, R14).

Números não finitos (`inf`, `NaN`) são recusados explicitamente: a regra saiu do E4, do E7 e do E8 (ADR 0001).
Adaptado do E2 (research.md, R2).
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass

PREFIXO = "PROPOSICOES_CAMARA_"
URL_PADRAO = "https://dadosabertos.camara.leg.br/api/v2"


@dataclass(frozen=True)
class Configuracao:
    host: str = "127.0.0.1"
    porta: int = 8003
    url: str = URL_PADRAO
    prazo_fonte_s: float = 15.0
    # A busca por autor é a consulta mais lenta da Câmara (10,4 s e 14,6 s medidos): prazo próprio (research.md, R14).
    prazo_busca_autor_s: float = 30.0
    validade_s: float = 3600.0
    validade_longa_s: float = 86400.0
    consultas_paralelas: int = 4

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

        def decimal_positivo(nome: str, valor_padrao: float) -> float:
            valor = bruto(nome)
            if valor is None:
                return valor_padrao
            try:
                numero = float(valor)
            except ValueError:
                raise ValueError(f"{PREFIXO}{nome} precisa ser um número, recebi {valor!r}") from None
            if not math.isfinite(numero) or numero <= 0:
                raise ValueError(f"{PREFIXO}{nome} precisa ser um número finito maior que zero, recebi {valor!r}")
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
            url=url("URL", padrao.url),
            prazo_fonte_s=decimal_positivo("PRAZO_FONTE_S", padrao.prazo_fonte_s),
            prazo_busca_autor_s=decimal_positivo("PRAZO_BUSCA_AUTOR_S", padrao.prazo_busca_autor_s),
            validade_s=decimal_positivo("VALIDADE_S", padrao.validade_s),
            validade_longa_s=decimal_positivo("VALIDADE_LONGA_S", padrao.validade_longa_s),
            consultas_paralelas=inteiro("CONSULTAS_PARALELAS", padrao.consultas_paralelas, 1),
        )
