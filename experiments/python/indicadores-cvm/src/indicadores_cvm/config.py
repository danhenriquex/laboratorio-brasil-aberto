"""Configuração por variáveis de ambiente `INDICADORES_*` (research.md, R14). Adaptado do E6.

Números não finitos (`inf`, `NaN`) são recusados (ADR 0001).
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

PREFIXO = "INDICADORES_"
URL_CVM_PADRAO = "https://dados.cvm.gov.br/dados/CIA_ABERTA"
TRANSFORMACOES = ("pandas", "dbt", "polars")
INTERVALO_MAX_ANOS = 20


@dataclass(frozen=True)
class Configuracao:
    transformacao: str = "pandas"
    dados: Path = Path("./dados")
    url_cvm: str = URL_CVM_PADRAO
    url_e2: str = "http://127.0.0.1:8002"
    prazo_download_s: float = 120.0
    prazo_e2_s: float = 5.0
    validade_e2_s: float = 86400.0
    intervalo_max_anos: int = INTERVALO_MAX_ANOS
    host: str = "127.0.0.1"
    porta: int = 8009

    @classmethod
    def do_ambiente(cls, env: Mapping[str, str] | None = None) -> Configuracao:
        env = os.environ if env is None else env
        padrao = cls()

        def bruto(nome: str) -> str | None:
            valor = env.get(PREFIXO + nome)
            return None if valor is None or not valor.strip() else valor.strip()

        def texto(nome: str, valor_padrao: str) -> str:
            return bruto(nome) or valor_padrao

        def escolha(nome: str, valor_padrao: str, opcoes: tuple[str, ...]) -> str:
            valor = texto(nome, valor_padrao)
            if valor not in opcoes:
                raise ValueError(f"{PREFIXO}{nome} precisa ser {', '.join(opcoes[:-1])} ou {opcoes[-1]}, recebi {valor!r}")
            return valor

        def url(nome: str, valor_padrao: str) -> str:
            valor = texto(nome, valor_padrao).rstrip("/")
            if not valor.startswith(("http://", "https://")):
                raise ValueError(f"{PREFIXO}{nome} precisa começar com http:// ou https://, recebi {valor!r}")
            return valor

        def decimal(nome: str, valor_padrao: float) -> float:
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

        def inteiro(nome: str, valor_padrao: int, minimo: int, maximo: int) -> int:
            valor = bruto(nome)
            if valor is None:
                return valor_padrao
            try:
                numero = int(valor)
            except ValueError:
                raise ValueError(f"{PREFIXO}{nome} precisa ser um número inteiro entre {minimo} e {maximo}, recebi {valor!r}") from None
            if not minimo <= numero <= maximo:
                raise ValueError(f"{PREFIXO}{nome} precisa estar entre {minimo} e {maximo}, recebi {valor!r}")
            return numero

        dados = bruto("DADOS")
        return cls(
            transformacao=escolha("TRANSFORMACAO", padrao.transformacao, TRANSFORMACOES),
            dados=Path(dados) if dados is not None else padrao.dados,
            url_cvm=url("URL_CVM", padrao.url_cvm),
            url_e2=url("URL_E2", padrao.url_e2),
            prazo_download_s=decimal("PRAZO_DOWNLOAD_S", padrao.prazo_download_s),
            prazo_e2_s=decimal("PRAZO_E2_S", padrao.prazo_e2_s),
            validade_e2_s=decimal("VALIDADE_E2_S", padrao.validade_e2_s),
            intervalo_max_anos=inteiro("INTERVALO_MAX_ANOS", padrao.intervalo_max_anos, 1, INTERVALO_MAX_ANOS),
            host=texto("HOST", padrao.host),
            porta=inteiro("PORTA", padrao.porta, 1, 65535),
        )
