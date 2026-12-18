"""Memória em repouso e sob a carga leve da premissa (US1 cenários 2 e 3; research R5).

Carga: 1 login por segundo durante 120 s (conta `usuario`), uma renovação por login e o JWKS a cada 10 s. É uma
hipótese generosa: a leitura pública não passa pelo Keycloak, porque o backend valida o JWT com as chaves em cache.
A memória é amostrada a cada 1 s durante a carga, e o máximo é o que conta para o dimensionamento.
"""

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass

import httpx

from pecas.keycloak import Keycloak
from pecas.memoria import Amostrador, ler_contenedor
from pecas.partida import CONTENEDOR

REPOUSO_S = 300
DURACAO_S = 120
JWKS_A_CADA_S = 10


@dataclass
class ResultadoCarga:
    memoria_repouso_mb: float
    memoria_max_mb: float
    amostras_mb: list[float]
    logins: int
    logins_falhos: int
    renovacoes_falhas: int


def repousar_e_ler(repouso_s: int = REPOUSO_S) -> float:
    time.sleep(repouso_s)
    return ler_contenedor(CONTENEDOR)


def carga_leve(duracao_s: int = DURACAO_S) -> tuple[int, int, int, Amostrador, float | None]:
    """Devolve logins, falhas, renovações falhas, o amostrador e, se o contêiner morreu, o segundo em que morreu."""
    amostrador = Amostrador(ler=lambda: ler_contenedor(CONTENEDOR))
    kc = Keycloak(tempo_limite=5.0)
    logins = falhos = renovacoes_falhas = 0
    morreu_em = None
    try:
        inicio = time.monotonic()
        for segundo in range(duracao_s):
            logins += 1
            try:
                tokens = kc.login("usuario")
                try:
                    kc.renovar(tokens)
                except httpx.HTTPError:
                    renovacoes_falhas += 1
            except httpx.HTTPError:
                falhos += 1
            if segundo % JWKS_A_CADA_S == 0:
                try:
                    kc.jwks()
                except httpx.HTTPError:
                    pass
            try:
                amostrador.amostrar()
            except subprocess.CalledProcessError:
                morreu_em = time.monotonic() - inicio  # o contêiner não responde mais: a rodada para aqui
                break
            proximo = inicio + segundo + 1
            time.sleep(max(proximo - time.monotonic(), 0))
    finally:
        kc.fechar()
    return logins, falhos, renovacoes_falhas, amostrador, morreu_em
