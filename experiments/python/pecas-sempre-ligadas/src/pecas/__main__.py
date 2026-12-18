"""Comandos de medição do E12.

    uv run pecas keycloak 768m     # US1: 3 partidas, repouso e carga leve com o limite dado
    uv run pecas base              # US2: base do E9 no Postgres, conferência, tamanho e latência
    uv run pecas custo             # US3: custo mensal das opções e meses de crédito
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

    # As contas de teste moram no banco do Keycloak: num ambiente limpo, precisam existir antes de medir a partida
    # até o primeiro login (achado da reprodução, T031). O realm é importado nesta primeira subida.
    partida.preparar(limite)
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


def custo() -> None:
    """US3: dimensiona as peças a partir das medidas e calcula o custo mensal das opções (T025)."""
    import json

    from pecas.custo import Item, Opcao, meses_cobertos
    from pecas.medidas import PASTA_MEDIDAS, gravar_json

    dados = json.loads((PASTA_MEDIDAS / "precos.json").read_text())
    preco = {(p["servico"], p["item"], p["regiao"]): p["valor_usd"] for p in dados["precos"]}
    sp = lambda servico, item: preco[(servico, item, "southamerica-east1")]  # noqa: E731
    kc = {l: json.loads((PASTA_MEDIDAS / f"keycloak-{l}.json").read_text()) for l in (1024, 768, 512)}
    tamanho = json.loads((PASTA_MEDIDAS / "tamanho.json").read_text())
    pico_kc = kc[768]["memoria_max_mb"]
    kc_gib = 0.75  # 768 MiB: o menor limite que passou (512 MiB morreu por memória)
    disco_gb, backup_gb = 10, 1  # 10 GB é o menor disco do Cloud SQL (não verificado); a base inteira ocupa ~30 MB
    # Nível gratuito do Cloud Run por instância, creditado a preço de us-central1 (página de preços): 240.000 vCPU-s e 450.000 GiB-s
    gratuito_run_instancia = 240_000 * 0.000018 + 450_000 * 0.000002
    folga_kc = f"pico medido {pico_kc:.0f} MB com 768 MiB; 512 MiB morreu por memória (OOMKilled) na carga leve"
    folga_pg = (f"base de {tamanho['soma_tabelas_mb']} MB e bancos de {sum(tamanho['bancos_mb'].values()):.0f} MB: "
                "o disco mínimo sobra; a memória é para conexões e cache")

    sql_disco = [Item("disco SSD", disco_gb, sp("cloud_sql", "disco SSD"), "mes"),
                 Item("backup usado", backup_gb, sp("cloud_sql", "backup usado"), "mes")]
    pg_g1 = Opcao("cloud_sql_db_g1_small", [Item("db-g1-small", 1, sp("cloud_sql", "db-g1-small (compartilhada, 1,7 GiB, sem SLA)"), "mes"), *sql_disco],
                  folga=folga_pg, perde="máquina compartilhada, fora do SLA do Cloud SQL",
                  configuracao={"maquina": "db-g1-small", "memoria_gib": 1.7, "disco_gb": disco_gb})
    pg_f1 = Opcao("cloud_sql_db_f1_micro", [Item("db-f1-micro", 1, sp("cloud_sql", "db-f1-micro (compartilhada, 0,6 GiB, sem SLA)"), "mes"), *sql_disco],
                  folga=folga_pg, perde="0,6 GiB para produto e Keycloak juntos; máquina compartilhada, fora do SLA",
                  configuracao={"maquina": "db-f1-micro", "memoria_gib": 0.6, "disco_gb": disco_gb})
    pg_ent = Opcao("cloud_sql_enterprise_1vcpu", [Item("vCPU", 1, sp("cloud_sql", "Enterprise, vCPU-hora"), "hora"),
                                                  Item("memória", 3.75, sp("cloud_sql", "Enterprise, memória"), "hora"), *sql_disco],
                   folga=folga_pg, perde="nada de capacidade; é a menor máquina dedicada, coberta pelo SLA (3,75 GiB por vCPU: não verificado)",
                   configuracao={"maquina": "1 vCPU, 3,75 GiB", "disco_gb": disco_gb})
    kc_inst = Opcao("keycloak_cloud_run_instancia_min1",
                    [Item("CPU", 1, sp("cloud_run", "cobrança por instância, CPU"), "segundo"),
                     Item("memória", kc_gib, sp("cloud_run", "cobrança por instância, memória"), "segundo")],
                    gratuito_mensal=gratuito_run_instancia, folga=folga_kc,
                    perde="nada: CPU sempre alocada; é a configuração recomendada para processos com trabalho em segundo plano",
                    configuracao={"cpu": 1, "memoria_mib": 768, "instancias_minimas": 1, "cobranca": "por instância"})
    kc_pedido = Opcao("keycloak_cloud_run_pedido_min1",
                      [Item("CPU ociosa (instância mínima)", 1, sp("cloud_run", "cobrança por pedido, CPU ociosa de instância mínima"), "segundo"),
                       Item("memória ociosa (instância mínima)", kc_gib, sp("cloud_run", "cobrança por pedido, memória ativa ou ociosa de instância mínima"), "segundo"),
                       Item("CPU ativa: 100 logins por dia de ~0,2 s (estimativa)", 100 * 30 * 0.2, sp("cloud_run", "cobrança por pedido, CPU ativa"), "mes")],
                      folga=folga_kc,
                      perde="a CPU fica limitada fora dos pedidos: as tarefas em segundo plano do Keycloak (expiração de sessões) andam devagar",
                      configuracao={"cpu": 1, "memoria_mib": 768, "instancias_minimas": 1, "cobranca": "por pedido"})
    kc_vm = Opcao("keycloak_vm_e2_small", [Item("e2-small", 1, sp("compute_engine", "e2-small (2 vCPU compartilhadas, 2 GiB)"), "mes"),
                                           Item("disco", 10, sp("compute_engine", "disco de inicialização balanceado"), "mes")],
                  folga="2 GiB para um pico de 551 MB", perde="operar a VM: atualizações do sistema, TLS, reinício e monitoramento por nossa conta",
                  configuracao={"maquina": "e2-small", "disco_gb": 10})
    tudo_vm = Opcao("tudo_numa_vm_e2_medium", [Item("e2-medium", 1, sp("compute_engine", "e2-medium (2 vCPU compartilhadas, 4 GiB)"), "mes"),
                                                Item("disco", 20, sp("compute_engine", "disco de inicialização balanceado"), "mes")],
                    folga="4 GiB para Keycloak (551 MB), Postgres e a API", perde="tudo do Keycloak na VM, mais backup do Postgres, um único ponto de falha e nenhuma das peças gerenciadas que o projeto quer exercitar",
                    configuracao={"maquina": "e2-medium", "disco_gb": 20})
    combinacoes = {
        "recomendada_gerenciada": [pg_g1, kc_inst],
        "gerenciada_economica": [pg_g1, kc_pedido],
        "minima": [pg_f1, kc_pedido],
        "com_sla_no_banco": [pg_ent, kc_inst],
        "keycloak_em_vm": [pg_g1, kc_vm],
        "tudo_numa_vm": [tudo_vm],
    }
    creditos = dados["creditos"]
    resultado = {"pecas": [o.resumo() for o in (pg_f1, pg_g1, pg_ent, kc_inst, kc_pedido, kc_vm, tudo_vm)], "combinacoes": {},
                 "fora_da_conta": "API e ingestão no Cloud Run por pedido, escalando a zero (dentro do nível gratuito na premissa de tráfego), e "
                                  "zips no armazenamento de objetos (centavos por mês); preços desses itens em São Paulo: não verificado",
                 "creditos": {"valor_usd": creditos["valor_usd"], "prazo_dias": creditos["prazo_dias"]},
                 "horas_por_mes": 730, "regiao": "southamerica-east1",
                 "calculado_em": datetime.now(UTC).isoformat(),
                 "metodo": "custo mensal = preço de lista × quantidade × (730 h ou 2.628.000 s por mês, ou mensal direto), "
                           "menos o nível gratuito quando se aplica; meses cobertos = menor entre o prazo dos créditos e "
                           "o valor dividido pelo custo mensal",
                 "entradas": ["precos.json", "keycloak-768.json", "keycloak-512.json", "keycloak-1024.json", "tamanho.json"]}
    for nome, opcoes in combinacoes.items():
        total = sum(o.mensal() for o in opcoes)
        resultado["combinacoes"][nome] = {
            "pecas": [o.nome for o in opcoes], "custo_mensal_usd": round(total, 2),
            "meses_cobertos": round(meses_cobertos(creditos["valor_usd"], creditos["prazo_dias"], total), 2),
            "credito_usado_no_prazo_usd": round(min(total * creditos["prazo_dias"] / 30, creditos["valor_usd"]), 2),
        }
    gravar_json(resultado, PASTA_MEDIDAS / "custo.json")
    for nome, c in resultado["combinacoes"].items():
        print(f"{nome:24s} US$ {c['custo_mensal_usd']:7.2f}/mês  meses {c['meses_cobertos']:.2f}  crédito usado {c['credito_usado_no_prazo_usd']}", file=sys.stderr)


def main() -> None:
    comandos = {"keycloak": keycloak, "base": base, "custo": custo}
    if len(sys.argv) < 2 or sys.argv[1] not in comandos:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    comandos[sys.argv[1]](*sys.argv[2:])


if __name__ == "__main__":
    main()
