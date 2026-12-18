"""Medição do p95 das consultas e conferência da fonte fora do ar (T036, SC-006). Usa rede: não roda nos testes.

    uv run python scripts/medir_p95.py [--pedidos 1000] [--porta 8011]

Sobe o serviço local duas vezes, com a pasta de dados de sempre:

1. Com a fonte real: renova a cópia (`POST /v1/operacao/atualizar`) e faz os pedidos alternando dispositivos e o
   roteiro, todos servidos da cópia guardada. Mede o tempo de cada resposta no cliente.
2. Com `NORMAS_TRANSITO_URL_BASE` apontando para um endereço que não responde e validade zero: confere que as
   consultas respondem com a cópia em disco e `meta.desatualizado: true`, e que a renovação responde
   `falhou_mantida_anterior`.

O serviço é encerrado ao fim de cada etapa.
"""

from __future__ import annotations

import argparse
import os
import statistics
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
FORA_DO_AR = "http://127.0.0.1:9"  # porta de descarte: a conexão é recusada na hora
PEDIDOS = [
    "/v1/normas/ctb/dispositivo?artigo=176",
    "/v1/roteiros/acidente-de-transito",
    "/v1/normas/ctb/dispositivo?artigo=176&inciso=V",
    "/v1/normas/ctb/dispositivo?artigo=312-A",
    "/v1/roteiros/acidente-de-transito/orientacoes",
    "/v1/normas/ctb/dispositivo?artigo=244&paragrafo=1&alinea=a",
    "/v1/normas/ctb/dispositivo?artigo=302",
    "/v1/normas/ctb/dispositivo?artigo=999",  # 404 também conta: é resposta do serviço
]


@contextmanager
def servico(porta: int, **variaveis: str):
    env = {**os.environ, "NORMAS_TRANSITO_PORTA": str(porta), **variaveis}
    proc = subprocess.Popen(
        ["uv", "run", "normas-transito"], cwd=RAIZ, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    base = f"http://127.0.0.1:{porta}"
    try:
        for _ in range(100):
            try:
                httpx.get(base + "/docs", timeout=1)
                break
            except httpx.TransportError:
                time.sleep(0.2)
        else:
            raise SystemExit("o serviço não subiu em 20 s")
        with httpx.Client(base_url=base, timeout=60) as cliente:
            yield cliente
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def percentil(valores: list[float], p: float) -> float:
    ordenados = sorted(valores)
    indice = max(0, round(p / 100 * len(ordenados)) - 1)
    return ordenados[indice]


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--pedidos", type=int, default=1000)
    args.add_argument("--porta", type=int, default=8011)
    opcoes = args.parse_args()

    print("## Etapa 1: fonte real, cópia guardada")
    with servico(opcoes.porta) as cliente:
        inicio = time.perf_counter()
        resultado = cliente.post("/v1/operacao/atualizar").json()["resultado"]
        print(f"- renovação: {resultado} em {time.perf_counter() - inicio:.2f} s")
        tempos: list[float] = []
        codigos: dict[int, int] = {}
        for i in range(opcoes.pedidos):
            caminho = PEDIDOS[i % len(PEDIDOS)]
            t0 = time.perf_counter()
            resposta = cliente.get(caminho)
            tempos.append((time.perf_counter() - t0) * 1000)
            codigos[resposta.status_code] = codigos.get(resposta.status_code, 0) + 1
        p95 = percentil(tempos, 95)
        print(f"- pedidos: {len(tempos)}; códigos: {dict(sorted(codigos.items()))}")
        print(
            f"- mediana {statistics.median(tempos):.1f} ms; p95 {p95:.1f} ms; p99 {percentil(tempos, 99):.1f} ms; "
            f"máximo {max(tempos):.1f} ms"
        )
        print(f"- SC-006 (p95 < 500 ms): {'atendido' if p95 < 500 else 'NÃO atendido'}")

    print("\n## Etapa 2: fonte fora do ar, cópia em disco")
    with servico(opcoes.porta, NORMAS_TRANSITO_URL_BASE=FORA_DO_AR, NORMAS_TRANSITO_VALIDADE_H="0") as cliente:
        resposta = cliente.get(PEDIDOS[0])
        meta = resposta.json().get("meta", {})
        print(f"- consulta: HTTP {resposta.status_code}; meta.desatualizado = {meta.get('desatualizado')}")
        renovacao = cliente.post("/v1/operacao/atualizar")
        print(f"- renovação: HTTP {renovacao.status_code}; resultado = {renovacao.json().get('resultado')}")
        ok = resposta.status_code == 200 and meta.get("desatualizado") is True
        print(f"- FR-011 (serve a cópia marcada como desatualizada): {'confere' if ok else 'NÃO confere'}")
        if not ok:
            sys.exit(1)


if __name__ == "__main__":
    main()
