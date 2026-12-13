# Implementation Plan: E2 — Séries do Banco Central (SGS) e expectativas de mercado (Focus)

**Branch**: `006-series-bcb` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/006-series-bcb/spec.md`

## Summary

Serviço HTTP somente leitura sobre duas fontes do Banco Central:

- **séries temporais (SGS):** meta Selic, IPCA mensal e IPCA acumulado em 12 meses;
- **expectativas de mercado (pesquisa Focus):** publicadas no serviço de dados no formato OData.

O serviço responde "qual é a Selic atual e a inflação em 12 meses?" num único pedido e entrega séries por período, escondendo os limites da fonte (janela de 10 anos, filtros obrigatórios, valores como texto e datas em dd/mm/aaaa). As expectativas vêm ao lado dos valores realizados, sem interpretação. Toda resposta leva procedência, e o serviço é resiliente à queda de cada fonte.

Abordagem:

- **Mesma pilha do E1:** Python, FastAPI e httpx assíncrono, com contrato OpenAPI 3.1 escrito à mão em `contracts/series-bcb/`, `problem+json`, cópia guardada com validade e consulta única por chave.
- **Blocos de calendário alinhados:** para períodos longos, o serviço consulta e guarda **blocos alinhados** de cada série, que se reaproveitam entre pedidos, e recorta o período pedido sobre eles (R5).
- **Indicadores atuais:** saem de `ultimos/1` de cada série, consultadas em paralelo (R7).
- **Expectativas:** uma consulta OData estreita, com filtro, seleção de campos, ordenação e limite (R8).
- **Uma implementação só:** não há suíte de caixa-preta separada. A conformidade com o contrato é verificada nos próprios testes, validando cada resposta contra o `openapi.yaml` (R11).

Detalhes em [research.md](research.md).

## Technical Context

**Language/Version**: Python ≥ 3.11 (`requires-python = ">=3.11"`; uv local com 3.12), conforme o roteiro e a decisão de manter Python como linguagem principal

**Primary Dependencies**:

- runtime: `fastapi` (traz `pydantic` e `starlette`), `uvicorn`, `httpx` (cliente assíncrono) e `prometheus-client`, as mesmas do E1;
- biblioteca padrão: `decimal` (valores exatos), `zoneinfo` (data de hoje em `America/Sao_Paulo`), `asyncio` (prazo total, consultas em paralelo e consulta única por chave) e `logging` (registro em JSON).

**Storage**: nenhum banco. A cópia guardada fica na memória do processo, e as respostas gravadas das fontes ficam versionadas em `contracts/series-bcb/fixtures-bcb/`

**Testing**:

- `pytest`, `respx` e o `TestClient` do FastAPI;
- `jsonschema` e `pyyaml` para validar cada resposta dos testes de integração contra o `openapi.yaml`;
- `openapi-spec-validator` para validar o próprio contrato;
- rede externa bloqueada no `conftest.py`, como no E1.

**Target Platform**: máquina local (macOS). Escuta em `127.0.0.1`

**Project Type**: web service (API HTTP somente leitura)

**Performance Goals**: com o dado guardado, p95 < 500 ms por pedido (SC-005; o esperado é de poucos ms). A primeira consulta custa o tempo do BCB, que foi de cerca de 200 ms na sondagem do E0

**Constraints**:

- prazo de 10 s por pedido, contando todas as consultas à fonte que ele dispara (FR-014, SC-006; R4);
- janela máxima de 10 anos por consulta ao SGS nas séries diárias e filtros de data obrigatórios (406 se violados); o serviço consulta blocos de uma década e nunca provoca a recusa (R4, R5);
- período máximo por pedido de 30 anos, configurável (FR-005; R4);
- validade da cópia de 1 h (FR-015);
- nenhuma nova tentativa automática e nenhuma credencial;
- testes sem rede externa (FR-022).

**Scale/Scope**: 3 séries no catálogo e 2 indicadores de expectativa. A maior resposta é a meta Selic diária em 30 anos, com cerca de 11 mil observações e algumas centenas de KB de JSON. A memória da cópia guardada fica abaixo de alguns MB

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | Só fontes do Banco Central: o SGS e o serviço OData de expectativas. Os códigos das séries e os campos da pesquisa Focus vêm da documentação oficial, com as URLs em `research.md` (R3 e R8). A fonte de expectativas ganha a sua ficha em `discovery/fichas/` antes de qualquer código (R8) | ✅ |
| II. Rastreabilidade | Toda resposta com dados tem `{dados, meta}`, com fonte, URL consultada, documentação, `coletado_em` da consulta original e `desatualizado`. Cada série leva o seu `codigo` oficial; cada expectativa leva indicador, ano de referência e data da pesquisa. Um período montado a partir de vários blocos informa a coleta **mais antiga** entre eles (R5) | ✅ |
| III. Verificar antes de afirmar | Os comportamentos do SGS (limite de 10 anos, recusa sem filtro, período vazio) e da fonte de expectativas foram observados em chamadas reais datadas (R3, R4, R8 e R10). O que não foi confirmado fica marcado como não verificado nas fichas | ✅ |
| IV. Testes sem rede | `respx` nos testes, fixtures gravadas uma vez e datadas, rede externa bloqueada no `conftest.py` | ✅ |
| V. Resiliência | Prazo por pedido, erros de domínio, cópia com validade e cópia vencida em caso de falha, consulta única por chave, nenhuma nova tentativa. A falha de uma fonte não afeta a outra, e a falha de uma série não esconde as demais na mensagem (FR-013) | ✅ |
| VI. Contrato como fronteira | OpenAPI 3.1 em `contracts/series-bcb/openapi.yaml`, erros em `application/problem+json`, conformidade verificada nos testes (R11). Nenhum código é importado do E1: as peças comuns são copiadas e adaptadas (R2) | ✅ |
| VII. Privacidade | Indicadores agregados; nenhum dado pessoal. O registro não guarda IP | ✅ |
| VIII. Cautela jurídica e financeira | O serviço apresenta valores e expectativas com fonte e data, e não calcula diferença, tendência nem "surpresa" (FR-024). O contrato traz um aviso de que os dados não são recomendação de investimento | ✅ |
| IX. Segredos fora do código | Nenhuma credencial; configuração por variáveis `SERIES_BCB_*` | ✅ |
| X. Simplicidade | Um processo, cache em memória, sem banco e sem Docker. É um serviço separado do de localidades porque o ciclo de dados é outro (validade de 1 h contra 24 h, outra fonte) | ✅ (ver Complexity Tracking) |

**Padrões de serviço (Additional Constraints)**:

- `/health` e `/metrics` ✅;
- `/v1/...` ✅;
- paginação: não se aplica, pois nenhuma lista passa de algumas dezenas de milhares de itens pequenos (spec, premissa "Sem paginação") ✅;
- `X-Correlation-Id` ✅.

**Reavaliação pós-design (Fase 1)**: o contrato e o modelo de dados não introduziram violação. O `meta` é obrigatório em todo schema com dados, as expectativas ficam numa rota e num schema separados dos valores realizados (FR-024), e o valor é `number` no contrato, com a garantia de exatidão descrita em R6. **Gate: PASS.**

## Project Structure

### Documentation (this feature)

```text
specs/006-series-bcb/
├── spec.md
├── plan.md              # este arquivo
├── research.md          # decisões R1–R14
├── data-model.md        # entidades, validação, blocos e estados da cópia guardada
├── quickstart.md        # validação ponta a ponta
├── contracts/
│   └── README.md        # aponta para o contrato em contracts/series-bcb/
├── checklists/
│   └── requirements.md
├── tasks.md             # /speckit-tasks
└── RESULTS.md           # fechamento do experimento
```

### Source Code (repository root)

```text
discovery/fichas/
└── bcb-expectativas.md                 # ficha nova da fonte de expectativas (Focus, OData)

contracts/series-bcb/
├── openapi.yaml                        # contrato v1 (OpenAPI 3.1)
├── README.md                           # rotas, configuração (SERIES_BCB_*), licença, aviso da Constituição VIII
└── fixtures-bcb/                       # respostas reais gravadas (SGS e expectativas), com data, + casos sintéticos

experiments/python/series-bcb/          # E2
├── pyproject.toml                      # projeto uv; script "series-bcb"
├── README.md
├── src/series_bcb/
│   ├── __init__.py                     # __version__
│   ├── __main__.py                     # python -m series_bcb (uvicorn com a configuração)
│   ├── config.py                       # Configuracao a partir de SERIES_BCB_*
│   ├── catalogo.py                     # as 3 séries: código, nome, unidade, periodicidade, documentação
│   ├── dominio.py                      # Serie, Observacao, Periodo, Expectativa, Procedencia; validar período, recortar, emendar
│   ├── blocos.py                       # blocos de calendário alinhados e o recorte de um período sobre eles
│   ├── erros.py                        # erros de domínio (EntradaInvalida, NaoEncontrado, Fonte*), com a série que falhou
│   ├── fonte_sgs.py                    # cliente SGS: datas dd/MM/aaaa, valor texto → Decimal, classificação de falhas
│   ├── fonte_expectativas.py           # cliente OData: consulta estreita, envelope `value`, classificação de falhas
│   ├── cache.py                        # cópia com validade, consulta única por chave, cópia vencida em falha (adaptado do E1)
│   ├── servico.py                      # casos de uso; não importa FastAPI
│   ├── api.py                          # FastAPI: rotas v1, problem+json, correlação, /health, /metrics, JSON com números exatos
│   ├── metricas.py                     # contadores e histograma Prometheus, rótulo `fonte`
│   └── registro.py                     # log JSON por pedido
└── tests/
    ├── conftest.py                     # bloqueio de rede externa, relógio falso, fixtures do BCB
    ├── contrato.py                     # valida respostas contra o openapi.yaml
    ├── unit/                           # dominio, blocos, fonte_sgs, fonte_expectativas, cache, config
    └── integration/                    # API completa com TestClient + respx, uma pasta de testes por história
```

**Structure Decision**:

- **Serviço:** fica em `experiments/python/series-bcb/`, conforme a estrutura do repositório. Só passa para `services/` se "se graduar" (Constituição X).
- **Contrato e fixtures:** ficam em `contracts/series-bcb/`, no mesmo padrão do E1. As fixtures moram junto do contrato porque descrevem a fronteira com a fonte, e não a implementação.
- **Código comum com o E1** (cache, problem+json, correlação, registro e métricas): é copiado e adaptado, não compartilhado. Uma biblioteca comum só se justifica a partir do terceiro serviço Python (R2).

## Complexity Tracking

| Item | Por que é necessário | Alternativa mais simples rejeitada porque |
|---|---|---|
| Blocos de calendário alinhados, guardados por série e por bloco (R5) | FR-005 pede períodos além da janela da fonte, sem lacunas nem repetições, e FR-015 pede reaproveitar o que já foi buscado. Com blocos fixos, dois pedidos de períodos diferentes que se sobrepõem usam a mesma cópia, e a emenda é sempre no mesmo ponto | Guardar por período exato quase nunca reaproveita (o padrão "últimos 12 meses" muda todo dia). Dividir o período pedido em janelas ad hoc deixa emendas variáveis, mais difíceis de testar |
| Saída JSON própria para números exatos (R6) | FR-006 pede o valor como número, exatamente como publicado. O JSON padrão do FastAPI converte `Decimal` em texto ou em `float` sem garantia | Devolver texto contraria FR-006. Uma dependência a mais (`simplejson`) resolveria, mas a verificação de ida e volta resolve sem ela |
| Duas fontes num serviço | A história 5 põe o esperado ao lado do realizado, para a mesma pergunta-guia. Separar em dois serviços duplicaria toda a operação por uma rota | Um segundo serviço só para expectativas não tem ciclo de dados nem restrição diferentes o bastante (Constituição X) |
