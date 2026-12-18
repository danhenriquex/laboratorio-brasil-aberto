# E12 — Custo das peças sempre ligadas do produto

**Pergunta:** quanto custa por mês manter ligados o provedor de identidade (Keycloak, ADR 0007) e o banco relacional (Postgres) do produto, dimensionados pelo que consomem de fato, e isso cabe nos créditos de avaliação do GCP? A consulta da pergunta 6 cumpre o p95 de 300 ms?

**Timebox:** 1 dia. Spec, plano e tarefas em [`specs/013-pecas-sempre-ligadas/`](../../../specs/013-pecas-sempre-ligadas/).

Tudo roda na máquina local. Nada é implantado, nenhum recurso de nuvem é criado e a imagem do Keycloak não é publicada (ADR 0004).

## Preparação

```sh
cp .env.exemplo .env   # preencha as senhas
uv sync
uv run pytest          # só funções puras, sem rede
```

Os passos estão descritos no [quickstart](../../../specs/013-pecas-sempre-ligadas/quickstart.md). As medidas vão para [`specs/013-pecas-sempre-ligadas/medidas/`](../../../specs/013-pecas-sempre-ligadas/medidas/) e o resultado para o [RESULTS](../../../specs/013-pecas-sempre-ligadas/RESULTS.md).

## 1. Keycloak (US1)

```sh
docker compose build keycloak        # imagem otimizada (kc.sh build), só local
uv run pecas keycloak 1024m          # cerca de 8 min por limite
uv run pecas keycloak 768m
uv run pecas keycloak 512m           # termina com "falhou" (OOMKilled) nesta máquina
docker compose stop keycloak
```

Cada rodada sobe o Postgres e o Keycloak com o limite, cria as contas de teste, mede três partidas a frio, 5 min de repouso e 2 min de carga leve, e grava `keycloak-<limite>.json`.

## 2. Base no Postgres (US2)

Pré-requisito: uma carga real do E9 (`experiments/python/indicadores-cvm`, ponteiro `dados/base/atual`).

```sh
uv run python -c "from pecas.series import gravar_csv; from pecas.medidas import PASTA_MEDIDAS; print(gravar_csv(PASTA_MEDIDAS))"   # Selic e IPCA anuais do SGS, uma vez
docker compose up -d postgres
uv run pecas base
```

Copia a base para o Postgres, confere 1.080 campos contra o DuckDB do E9 e grava `conferencia.json`, `tamanho.json`, `latencia.json` e `explain-pergunta6.txt`. Para no primeiro campo diferente.

## 3. Custo (US3)

```sh
uv run pecas custo
```

Lê as medidas e `precos.json` (preços oficiais com fonte e data) e grava `custo.json` com o custo mensal de cada peça e combinação e os meses cobertos pelos créditos.

## Desligar

```sh
docker compose down -v               # remove contêineres e o volume do Postgres
```
