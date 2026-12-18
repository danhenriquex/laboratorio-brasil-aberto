"""Comandos de medição do E12.

    uv run pecas keycloak 768m     # US1: 3 partidas, repouso e carga leve com o limite dado
    uv run pecas base              # US2: base do E9 no Postgres, conferência, tamanho e latência
"""

from __future__ import annotations

import platform
import subprocess
import sys
from datetime import UTC, datetime

from pecas.estatistica import mediana


def _maquina() -> dict:
    docker = subprocess.run(
        ["docker", "info", "--format", "{{.NCPU}} CPUs, {{.MemTotal}} bytes"], capture_output=True, text=True
    ).stdout.strip()
    return {"sistema": platform.platform(), "processador": platform.machine(), "docker": docker}


def keycloak(limite: str) -> None:
    from pecas import carga, partida
    from pecas.keycloak import Keycloak, carregar_env, papeis_do_token
    from pecas.medidas import PASTA_MEDIDAS, Medida, gravar_json

    carregar_env()
    limite_mb = int(limite.rstrip("m"))
    agora = lambda: datetime.now(UTC)  # noqa: E731
    configuracao = {"versao": "26.8.3", "modo": "start --optimized", "limite": limite, "maquina": _maquina()}
    partida.compose("up", "-d", "--no-build", "postgres", limite=limite)
    rodada: dict = {"limite_memoria_mb": limite_mb, "configuracao": configuracao, "iniciada_em": agora().isoformat()}

    partidas = [partida.uma_partida(limite) for _ in range(3)]
    rodada["partidas"] = [vars(p) for p in partidas]
    falha = next((p.falhou for p in partidas if p.falhou), None)
    if falha:
        rodada.update(estado="falhou", motivo=falha)
    else:
        kc = Keycloak()
        kc.preparar_contas()
        rodada["papeis_conta_admin"] = sorted(papeis_do_token(kc.login("admin").acesso))
        kc.fechar()
        print(f"[{limite}] partidas ok; repouso de {carga.REPOUSO_S} s", file=sys.stderr, flush=True)
        repouso = carga.repousar_e_ler()
        print(f"[{limite}] repouso {repouso:.0f} MB; carga de {carga.DURACAO_S} s", file=sys.stderr, flush=True)
        logins, falhos, renov_falhas, amostrador, morreu_em = carga.carga_leve()
        estado = partida.estado_contenedor()
        if estado.get("OOMKilled") or morreu_em is not None:
            rodada["motivo"] = (f"memória (OOMKilled) durante a carga, depois de {morreu_em or carga.DURACAO_S:.0f} s"
                                if estado.get("OOMKilled") else f"contêiner parou durante a carga ({estado.get('ExitCode')})")
        rodada.update(
            estado="falhou" if (estado.get("OOMKilled") or morreu_em is not None) else "concluida",
            memoria_repouso_mb=round(repouso, 1),
            memoria_max_mb=round(amostrador.maximo or repouso, 1),
            amostras_mb=[round(a, 1) for a in amostrador.amostras],
            logins=logins, logins_falhos=falhos, renovacoes_falhas=renov_falhas,
            oom_killed=bool(estado.get("OOMKilled")),
        )
        tempos = [p.ate_token_s for p in partidas]
        base = dict(peca="keycloak", limite_memoria_mb=limite_mb, configuracao=configuracao, medido_em=agora())
        rodada["medidas"] = [
            vars(Medida(grandeza="partida_s", valor=round(mediana(tempos), 2), estatistica="mediana", repeticoes=3,
                        metodo="do `docker compose up` até o primeiro token, contêiner recriado, banco de pé", **base)),
            vars(Medida(grandeza="memoria_repouso_mb", valor=rodada["memoria_repouso_mb"], estatistica="unica",
                        repeticoes=1, metodo=f"cgroup v2 sem inactive_file, depois de {carga.REPOUSO_S} s sem uso", **base)),
            vars(Medida(grandeza="memoria_max_mb", valor=rodada["memoria_max_mb"], estatistica="max",
                        repeticoes=len(amostrador.amostras), metodo="máximo das amostras de 1 s durante a carga leve (R5)", **base)),
            vars(Medida(grandeza="logins_falhos", valor=falhos, estatistica="unica", repeticoes=logins,
                        metodo="1 login por segundo por 120 s, renovação por login, JWKS a cada 10 s", **base)),
        ]
    rodada["concluida_em"] = agora().isoformat()
    caminho = gravar_json(rodada, PASTA_MEDIDAS / f"keycloak-{limite_mb}.json")
    print(f"[{limite}] {rodada['estado']}: {caminho}", file=sys.stderr)


def base() -> None:
    """US2: copia a base atual do E9 para o Postgres, confere a amostra, mede o tamanho e a latência da pergunta 6."""
    from pecas import copiar_base, latencia, tamanho
    from pecas.keycloak import carregar_env
    from pecas.medidas import PASTA_MEDIDAS, gravar_json

    carregar_env()
    origem = copiar_base.base_e9()
    csv_series = sorted(PASTA_MEDIDAS.glob("series-anuais-*.csv"))[-1]
    agora = lambda: datetime.now(UTC).isoformat()  # noqa: E731
    print(f"copiando {origem.name}", file=sys.stderr, flush=True)
    linhas = copiar_base.copiar(origem, csv_series)
    conferencia = copiar_base.conferir(origem)
    gravar_json({"base_e9": origem.name, "linhas_copiadas": linhas, **conferencia, "medido_em": agora()},
                PASTA_MEDIDAS / "conferencia.json")
    print(f"conferência idêntica: {conferencia['identica']}", file=sys.stderr, flush=True)
    if not conferencia["identica"]:
        sys.exit("conferência com diferenças: medição interrompida (T020)")
    gravar_json({**tamanho.medir(), "medido_em": agora(), "maquina": _maquina()}, PASTA_MEDIDAS / "tamanho.json")
    resultado = latencia.medir()
    planos = resultado.pop("planos")
    resultado["cache_frio_ms"] = latencia.cache_frio(resultado["empresas"][0])
    gravar_json({**resultado, "medido_em": agora(), "maquina": _maquina()}, PASTA_MEDIDAS / "latencia.json")
    (PASTA_MEDIDAS / "explain-pergunta6.txt").write_text("\n\n".join(planos) + "\n")
    print(f"p95 {resultado['p95_ms']} ms; cache frio {resultado['cache_frio_ms']} ms", file=sys.stderr)


def main() -> None:
    comandos = {"keycloak": keycloak, "base": base}
    if len(sys.argv) < 2 or sys.argv[1] not in comandos:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    comandos[sys.argv[1]](*sys.argv[2:])


if __name__ == "__main__":
    main()
