# Implementation Plan: E6 — Portal da Transparência: recursos federais por município

**Branch**: `009-portal-transparencia` | **Date**: 2026-12-13 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/009-portal-transparencia/spec.md`

## Summary

Serviço HTTP somente leitura sobre a API de dados do Portal da Transparência. Ele responde "quanto este município recebeu em transferências e como evoluiu?" de duas formas:

1. um mês por pedido, com total, totais por tipo e itens;
2. um período como tarefa assíncrona, que o consumidor acompanha até a série ficar pronta.

Ao lado das transferências, o serviço devolve os benefícios sociais agregados por município (11 programas). É o primeiro serviço do laboratório que usa uma chave pessoal, respeita um limite de consultas por minuto e tenta de novo uma consulta que falhou.

Abordagem:

- **Mesma pilha do E1 ao E3:** Python, FastAPI e httpx assíncrono, com contrato OpenAPI 3.1 escrito à mão em `contracts/portal-transparencia/`, `problem+json`, cópia guardada com validade e consulta única por chave. O código comum é copiado do E3 (R1, R2).
- **Limitador de janela deslizante com duas classes:** todas as consultas à fonte passam por um limitador de 60 s (padrão de 120 por minuto, abaixo dos 400 da fonte). Os pedidos de um mês têm prioridade, e as tarefas usam até 75% da janela (R7).
- **Backoff exponencial com jitter:** em 429, 5xx, falha de conexão e demora, o serviço tenta de novo e respeita o `Retry-After`, sempre dentro do prazo. Não tenta de novo em 400 e 401 (R8).
- **Tarefas em memória:** uma fila e um executor no processo, com deduplicação, limite de tarefas, prazo e validade do resultado. Um mês da série é o mesmo objeto que a rota de um mês devolve (R9).
- **A chave como segredo:** lida só do ambiente, guardada num tipo cuja representação é `***`, enviada só no cabeçalho `chave-api-dados`. Um teste com chave canário procura vazamentos em respostas, registro e métricas (R10).
- **Sondagem real antes do plano:** 63 chamadas em 2026-12-13, guardadas em [sondagem-2026-12-13/](sondagem-2026-12-13/). Elas confirmaram que o FPM está na rota, que a página tem 15 itens fixos, que os valores das transferências vêm como texto no formato brasileiro e que a lista vazia é ambígua. A spec foi ajustada (US1 cenário 5 e caso de borda das transferências constitucionais).

Detalhes em [research.md](research.md).

## Technical Context

**Language/Version**: Python ≥ 3.11 (`requires-python = ">=3.11"`), como o E1 ao E3

**Primary Dependencies**:

- runtime: `fastapi`, `uvicorn`, `httpx` (cliente assíncrono) e `prometheus-client`, as mesmas do E3;
- biblioteca padrão:
  - `asyncio`: fila, executor de tarefas, prazo, semáforo e consulta única por chave;
  - `decimal`: dinheiro exato;
  - `uuid`: identificadores de tarefa;
  - `random`: jitter;
  - `zoneinfo`: horário de `America/Sao_Paulo` para o mês corrente e o limite da madrugada;
  - `logging`: registro em JSON.

**Storage**: nenhum banco. Cópias, fila e tarefas ficam na memória do processo. As respostas gravadas da fonte ficam versionadas em `contracts/portal-transparencia/fixtures-transparencia/`, sem a chave

**Testing**:

- `pytest`, `respx` e o `TestClient` do FastAPI;
- `jsonschema` e `pyyaml` para validar respostas contra o `openapi.yaml`, e `openapi-spec-validator` para o contrato;
- rede externa bloqueada no `conftest.py`;
- relógio e sono falsos, injetados no limitador, no backoff e nas tarefas, para testar janelas de 60 s e esperas sem esperar de verdade;
- chave canário em todos os testes.

**Target Platform**: máquina local (macOS). O serviço escuta em `127.0.0.1:8006`

**Project Type**: web service (API HTTP somente leitura, com tarefas assíncronas)

**Performance Goals**:

- com o dado guardado, p95 < 500 ms por pedido de um mês (SC-006);
- sem cópia, um mês de 11 páginas leva cerca de 2,4 s (latência de 128 a 385 ms por página);
- uma tarefa de 60 meses de João Pessoa custa cerca de 660 consultas, ou seja, cerca de 7,5 min a 90 por minuto;
- com a fila ocupada, um pedido de um mês ainda responde em menos de 10 s (SC-003b).

**Constraints**:

- no máximo `LIMITE_POR_MINUTO` consultas à fonte em qualquer janela de 60 s, com as tarefas limitadas a 75% dela (FR-013, FR-009d; R7);
- prazo de 10 s por pedido de um mês, incluindo fila, páginas e novas tentativas (FR-032; R11);
- no máximo 4 consultas simultâneas (R7);
- a chave nunca aparece fora do cabeçalho enviado à fonte (FR-020; R10);
- nenhum dado pessoal, e favorecido pessoa física omitido (FR-027, FR-028);
- testes sem rede e sem chave real (FR-040).

**Scale/Scope**:

- 2 rotas de dados por mês, 2 rotas de tarefa e o catálogo de programas;
- o maior mês observado tem 164 itens em 11 páginas;
- uma série de 120 meses tem até cerca de 20 mil itens, alguns MB em memória;
- no máximo 20 tarefas ativas.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | Só a API oficial do Portal da Transparência (CGU). Rotas, filtros, paginação e formatos foram confirmados em 63 chamadas reais datadas (R3) | ✅ |
| II. Rastreabilidade | Toda resposta com dados tem `{dados, meta}`: fonte, URL sem a chave, documentação, licença, `coletado_em` original, `desatualizado` e `consultas`. Cada mês de uma série e cada programa de benefícios têm o seu `meta` (R12) | ✅ |
| III. Verificar antes de afirmar | A cobertura do total (FPM presente), a página de 15 itens e a lista vazia ambígua foram observadas. Os limites da fonte estão **[parcial]**, porque a página oficial fica atrás de um captcha e foi lida por texto indexado. O comportamento em 429 e a lista das "APIs restritas" estão **[não verificado]**. Por isso o limite próprio fica em 120 por minuto, bem abaixo do menor limite citado (180) | ✅ |
| IV. Testes sem rede | `respx`, fixtures gravadas e datadas, rede bloqueada no `conftest.py`, relógio e sono falsos | ✅ |
| V. Resiliência | Prazo por pedido, fila com prioridade, limitador, backoff com jitter e `Retry-After`, cópia vencida em falha e consulta única por chave. Erros de domínio distintos para limite, credenciais e configuração. Uma parte que falha derruba a resposta inteira, nunca devolve uma resposta parcial em silêncio (FR-036) | ✅ |
| VI. Contrato como fronteira | OpenAPI 3.1 em `contracts/portal-transparencia/openapi.yaml`, validado com `openapi-spec-validator`; conformidade verificada nos testes. Nenhum código importado de outro experimento (R2) | ✅ |
| VII. Privacidade | Rotas por CPF, NIS e de beneficiários nunca são chamadas. Benefícios só agregados. Favorecido pessoa física vira `null`. O registro não guarda IP | ✅ |
| VIII. Cautela jurídica e política | O serviço apresenta valores como publicados, sem avaliar a gestão municipal. A licença cita a norma (Decreto nº 8.777/2016). O contrato traz o aviso sobre a defasagem e a lista vazia | ✅ |
| IX. Segredos fora do código | `TRANSPARENCIA_API_KEY` só no ambiente, lida do `.env` da raiz (não versionado) com `uv run --env-file`. Um tipo com representação mascarada e um teste com chave canário. As fixtures não têm a chave. `*.log` entrou no `.gitignore` | ✅ |
| X. Simplicidade | Um processo, fila e tarefas em memória com `asyncio`, sem broker, banco nem Docker. É o mínimo que a decisão 2 da spec exige. Nada de infraestrutura de produção (ADR 0004) | ✅ (ver Complexity Tracking) |

**Padrões de serviço (Additional Constraints)**:

- `/health` e `/metrics` ✅. O `/health` diz se a chave está configurada, sem consultar a fonte.
- `/v1/...` ✅.
- `X-Correlation-Id` ✅.
- Paginação: não há lista paginada para o consumidor. Um mês cabe numa resposta, e a série vem inteira no resultado da tarefa ✅.

**Reavaliação pós-design (Fase 1)**: o contrato e o modelo de dados não introduziram violação.

- O `meta` é obrigatório em toda resposta com dados e em cada mês de uma série.
- `ItemTransferencia.favorecido` é anulável, e nenhum schema tem campo de CPF, NIS ou nome de pessoa.
- Nenhum schema nem exemplo contém a chave.
- O contrato foi validado com `openapi-spec-validator`.

**Gate: PASS.**

## Project Structure

### Documentation (this feature)

```text
specs/009-portal-transparencia/
├── spec.md                  # ajustada no plano (US1 cenário 5, borda das transferências constitucionais)
├── plan.md                  # este arquivo
├── research.md              # decisões R1–R16
├── data-model.md            # entradas, entidades, transições da tarefa, estado em memória
├── quickstart.md            # validação ponta a ponta
├── sondagem-2026-12-13/     # 63 respostas reais do Portal, com cabeçalhos, sem a chave
├── contracts/
│   └── README.md            # aponta para o contrato em contracts/portal-transparencia/
├── checklists/
│   └── requirements.md
├── tasks.md                 # /speckit-tasks
└── RESULTS.md               # fechamento do experimento
```

### Source Code (repository root)

```text
contracts/portal-transparencia/
├── openapi.yaml                         # contrato v1 (OpenAPI 3.1)
├── README.md                            # rotas, fila e tarefas, configuração, condições de uso, aviso
└── fixtures-transparencia/              # respostas reais (da sondagem) + casos sintéticos, com README de origem

experiments/python/portal-transparencia/ # E6
├── pyproject.toml                       # projeto uv; script "portal-transparencia"
├── README.md
├── src/portal_transparencia/
│   ├── __init__.py                      # __version__
│   ├── __main__.py                      # python -m portal_transparencia (uvicorn com a configuração)
│   ├── config.py                        # Configuracao a partir de TRANSPARENCIA_*
│   ├── chave.py                         # Chave: segredo com repr "***"; leitura do ambiente
│   ├── programas.py                     # catálogo fixo dos 11 programas (R6)
│   ├── dominio.py                       # entradas, meses, dinheiro (texto BR → Decimal), entidades, premissas
│   ├── erros.py                         # erros de domínio, com Retry-After quando houver
│   ├── relogio.py                       # relógio e sono injetáveis
│   ├── limitador.py                     # janela deslizante de 60 s, duas classes, limite por horário (R7)
│   ├── backoff.py                       # novas tentativas com jitter e Retry-After, dentro do prazo (R8)
│   ├── fonte_transparencia.py           # cliente: cabeçalho da chave, páginas de 15, URLs sem a chave, classificação de falhas
│   ├── cache.py                         # cópia com validade, consulta única por chave, cópia vencida em falha (do E3)
│   ├── tarefas.py                       # fila, executor, estados, deduplicação, prazo e validade (R9)
│   ├── servico.py                       # casos de uso (mês de transferências, mês de benefícios, série); não importa FastAPI
│   ├── api.py                           # FastAPI: rotas v1, problem+json, correlação, /health, /metrics
│   ├── metricas.py                      # métricas transparencia_* (R16)
│   └── registro.py                      # log JSON por pedido, sem IP e sem a chave
└── tests/
    ├── conftest.py                      # bloqueio de rede, relógio falso, chave canário, fixtures
    ├── contrato.py                      # valida respostas contra o openapi.yaml (do E3)
    ├── unit/                            # dominio, limitador, backoff, chave, fonte, cache, tarefas, config
    └── integration/                     # API completa com TestClient + respx, um arquivo por história
```

**Structure Decision**:

- **Serviço:** fica em `experiments/python/portal-transparencia/`. Nenhum serviço deste repositório é permanente (ADR 0004). O que o E6 ensinar sobre fila, limite e tarefas vai para o `RESULTS.md` e para o material de system design, como insumo da fase de arquitetura do produto.
- **Contrato e fixtures:** ficam em `contracts/portal-transparencia/`, no padrão do E1 ao E3.
- **Código comum:** cache, problem+json, correlação, registro, métricas e o validador de contrato são copiados do E3 e adaptados (R2). Limitador, backoff, chave e tarefas são novos.

## Complexity Tracking

| Item | Por que é necessário | Alternativa mais simples rejeitada porque |
|---|---|---|
| Limitador de janela deslizante com duas classes de prioridade (R7) | O FR-013 exige um limite por minuto que vale para todo o processo. O FR-009d e o SC-003b exigem que um pedido de um mês não espere uma tarefa de 60 meses | Semáforo de concorrência: não limita por minuto. Balde único sem classes: uma tarefa ocuparia a janela inteira |
| Fila de tarefas e executor em memória (R9) | Decisão 2 da spec: um período de 60 meses passa de 600 consultas e não cabe num pedido de 10 s | Período síncrono: estoura o prazo. Broker externo ou banco: infraestrutura sem necessidade comprovada (Constituição X, ADR 0004) |
| Backoff com jitter e `Retry-After` (R8) | O FR-015 e o FR-016 exigem novas tentativas. A chave pode ser suspensa se o serviço insistir sem esperar | Falhar de imediato, como no E1 ao E3: uma tarefa longa falharia inteira por um 5xx passageiro |
| Tipo próprio para a chave (R10) | O FR-020 exige que a chave nunca vaze, nem por `repr` num traceback ou num log | `str` comum: um `repr` acidental vaza a chave |
