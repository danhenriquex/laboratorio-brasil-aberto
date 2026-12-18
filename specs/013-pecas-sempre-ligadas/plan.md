# Implementation Plan: E12 — Custo das peças sempre ligadas do produto

**Branch**: `013-pecas-sempre-ligadas` | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/013-pecas-sempre-ligadas/spec.md`

## Summary

Medir localmente as duas peças que ficam ligadas o tempo todo no produto e transformar as medidas em custo. O Keycloak (ADR 0007) roda em modo de produção otimizado, num contêiner com limite de memória, e tem a partida, a memória em repouso e a memória sob uma carga leve compatível com a premissa de tráfego medidas em três limites (512, 768 e 1.024 MB). A base real da CVM de 2010 a 2025, gerada pelo serviço do E9, é copiada para um Postgres 18 com chaves e índices. Daí saem o tamanho e o p95 da consulta da pergunta 6. Com as medidas, cada peça é dimensionada e precificada nas páginas oficiais do GCP (São Paulo), e o total é comparado com os créditos de avaliação. Tudo local, sem deploy nem recurso de nuvem.

## Technical Context

**Language/Version**: Python 3.12 (scripts de medição, com `uv`)

**Primary Dependencies**: `httpx` (login, renovação de token, JWKS), `psycopg` 3 (consultas e tamanhos), `duckdb` com a extensão `postgres` (cópia da base do E9). Peças medidas: Keycloak 26.8.x em modo de produção otimizado (R1, R3) e Postgres 18 (R1), em contêineres locais (Docker Desktop 29, Compose v5)

**Storage**: Postgres 18 local, com dois bancos: `produto` (base da CVM e `series_anuais`) e `keycloak` (dados do provedor, ADR 0007). A base de origem é o DuckDB do E9

**Testing**: `pytest` só para funções puras, sem rede (Constituição IV). Medições reais são verificações manuais registradas com data

**Target Platform**: máquina local (Apple M1, 8 núcleos, 8 GB; Docker Desktop com 4 GB e 8 CPUs). A medida é indício do consumo na nuvem (spec, Edge Cases)

**Project Type**: experimento de medição: scripts de linha de comando e um Compose local, sem serviço nem contrato

**Performance Goals**: não há meta do experimento em si. Ele mede contra a meta do bloco 2: p95 da pergunta 6 abaixo de 300 ms

**Constraints**: timebox de 1 dia; nada implantado nem publicado (ADR 0004, Constituição X); segredos só no `.env` (Constituição IX); carga da CVM real uma vez só, com pedido condicional (Constituição V)

**Scale/Scope**: 16 anos da CVM (cerca de 180 MB de zips; base estimada perto de 1 milhão de linhas, a medir); carga de 1 login por segundo por 2 minutos (R5); 200 execuções da pergunta 6 sobre 20 empresas (R9)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Situação | Como |
|---|---|---|
| I. Fontes oficiais primeiro | ✅ | Preços e créditos só das páginas oficiais do GCP; versões em keycloak.org e postgresql.org; referência de memória no guia oficial de dimensionamento (R2, R10) |
| II. Rastreabilidade | ✅ | Toda medida sai com método, data, configuração e repetições (FR-009); os arquivos da CVM com `etag` e SHA-256; `series_anuais` com fonte e data de coleta |
| III. Verificar antes de afirmar | ✅ | Grau de verificação em cada preço, versão e limite; o guia de 26.0 marcado parcial (R2) |
| IV. Testes sem rede | ✅ | `pytest` só nas funções puras; carga real e medições como verificação manual (FR-012) |
| V. Resiliência por padrão | ✅ | Recarga da CVM com o pedido condicional do E9; carga leve sem rajadas acima da premissa |
| VI. Contrato como fronteira | n/a | Nenhuma API exposta; nenhum contrato novo |
| VII. Privacidade | ✅ | A base do E9 já exclui dados do responsável; a conta de teste do Keycloak é fictícia |
| VIII. Cautela jurídica e financeira | ✅ | Indicadores só como carga de medição; nenhum resultado é mostrado como análise |
| IX. Segredos fora do código | ✅ | Senhas do Postgres, do administrador do Keycloak e da conta de teste no `.env`; o realm versionado não tem usuários nem senhas (R6) |
| X. Simplicidade | ✅ com nota | Contêineres e uma imagem local do Keycloak (`kc.sh build`) só para medir; nada vai para registro de imagens nem é implantado. Sem ferramenta de carga nova (R11) |

**Pós-design:** sem violações. O Compose e a imagem local são o mínimo para medir as peças no modo em que rodariam, e a spec (Assumptions) já registra que isso é medição, não imagem de implantação.

## Project Structure

### Documentation (this feature)

```text
specs/013-pecas-sempre-ligadas/
├── plan.md              # Este arquivo
├── research.md          # Fase 0
├── data-model.md        # Fase 1
├── quickstart.md        # Fase 1
├── checklists/requirements.md
├── medidas/             # Saídas datadas das verificações manuais (JSON e CSV)
├── tasks.md             # /speckit-tasks
└── RESULTS.md           # Fechamento
```

Sem `contracts/`: o experimento não expõe interface.

### Source Code (repository root)

```text
experiments/python/pecas-sempre-ligadas/
├── pyproject.toml
├── README.md
├── .env.exemplo                 # nomes das variáveis, sem valores
├── compose.yaml                 # Postgres 18 e Keycloak, locais, com limite de memória por variável
├── keycloak/
│   ├── Dockerfile               # FROM keycloak 26.8.x + kc.sh build (local, não publicado)
│   └── realm-produto.json       # realm, clients e papéis; sem usuários nem senhas
├── sql/
│   ├── esquema.sql              # tabelas do E9 em Postgres, chaves e índices, series_anuais
│   └── pergunta6.sql            # as leituras de um pedido da pergunta 6
├── src/pecas/
│   ├── memoria.py               # leitura do cgroup (memory.current, memory.stat) e amostragem
│   ├── estatistica.py           # percentis, mediana
│   ├── keycloak.py              # conta de teste, login, renovação, JWKS, prontidão
│   ├── partida.py               # US1: partidas do zero e tempo até o primeiro token
│   ├── carga.py                 # US1: carga leve (R5) com amostragem de memória
│   ├── copiar_base.py           # US2: DuckDB do E9 → Postgres, conferência da amostra
│   ├── series.py                # US2: Selic e IPCA anuais do SGS (R8), em CSV
│   ├── latencia.py              # US2: p95 da pergunta 6 e EXPLAIN
│   ├── tamanho.py               # US2: tamanho de tabelas, índices e banco
│   └── custo.py                 # US3: dimensionamento, custo mensal e meses de crédito
└── tests/unit/                  # funções puras, sem rede
```

**Structure Decision**: um projeto Python em `experiments/python/pecas-sempre-ligadas/`, como os demais experimentos. A base de origem é gerada pelo serviço do E9 em `experiments/python/indicadores-cvm/`, sem mudar o código dele. As saídas medidas ficam em `specs/013-pecas-sempre-ligadas/medidas/`, datadas, e alimentam o `RESULTS.md`.

## Complexity Tracking

Sem violações a justificar.
