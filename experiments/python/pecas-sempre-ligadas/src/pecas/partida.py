"""Partida a frio do Keycloak (US1 cenário 1; research R3).

Cada partida remove o contêiner e sobe de novo com o limite de memória da rodada. O banco continua de pé e com o
realm já importado, como num reinício em produção. Mede-se o tempo do comando de subida até `/health/ready` e até o
primeiro token emitido. Mais de 180 s ou o contêiner morto por memória marcam a partida como falha.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import dataclass

import httpx

from pecas.keycloak import RAIZ, Keycloak, pronto

TEMPO_MAXIMO_S = 180.0
CONTENEDOR = "e12-pecas-keycloak-1"


def compose(*argumentos: str, limite: str) -> None:
    ambiente = {**os.environ, "KEYCLOAK_LIMITE_MEMORIA": limite}
    subprocess.run(["docker", "compose", *argumentos], cwd=RAIZ, env=ambiente, check=True, capture_output=True)


def estado_contenedor() -> dict:
    saida = subprocess.run(
        ["docker", "inspect", CONTENEDOR, "--format", "{{json .State}}"], capture_output=True, text=True
    ).stdout
    return json.loads(saida) if saida.strip() else {}


@dataclass
class Partida:
    ate_pronto_s: float | None
    ate_token_s: float | None
    falhou: str | None


def preparar(limite: str) -> None:
    """Sobe o Keycloak uma vez, espera ficar pronto e cria as contas de teste (idempotente)."""
    compose("up", "-d", "--no-build", "keycloak", limite=limite)
    inicio = time.monotonic()
    while not pronto(tempo_limite=1.0):
        if time.monotonic() - inicio > TEMPO_MAXIMO_S:
            raise RuntimeError(f"Keycloak não ficou pronto em {TEMPO_MAXIMO_S:.0f} s na preparação")
        time.sleep(0.5)
    kc = Keycloak()
    try:
        kc.preparar_contas()
    finally:
        kc.fechar()


def uma_partida(limite: str) -> Partida:
    compose("rm", "-sf", "keycloak", limite=limite)
    inicio = time.monotonic()
    compose("up", "-d", "--no-build", "keycloak", limite=limite)
    ate_pronto = None
    kc = Keycloak(tempo_limite=5.0)
    try:
        while (decorrido := time.monotonic() - inicio) < TEMPO_MAXIMO_S:
            estado = estado_contenedor()
            if estado.get("OOMKilled") or estado.get("Status") in ("exited", "dead"):
                motivo = "memória (OOMKilled)" if estado.get("OOMKilled") else f"processo encerrado ({estado.get('ExitCode')})"
                return Partida(ate_pronto, None, motivo)
            if ate_pronto is None and pronto(tempo_limite=1.0):
                ate_pronto = decorrido
            if ate_pronto is not None:
                try:
                    kc.login("usuario")
                    return Partida(ate_pronto, time.monotonic() - inicio, None)
                except httpx.HTTPError:
                    pass
            time.sleep(0.25)
        return Partida(ate_pronto, None, f"não emitiu token em {TEMPO_MAXIMO_S:.0f} s")
    finally:
        kc.fechar()
