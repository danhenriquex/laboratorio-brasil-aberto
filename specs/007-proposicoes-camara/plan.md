# Implementation Plan: E3 — Proposições da Câmara dos Deputados

**Branch**: `007-proposicoes-camara` | **Date**: 2026-12-13 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/007-proposicoes-camara/spec.md`

## Summary

Serviço HTTP somente leitura sobre a API de dados abertos da Câmara dos Deputados. Ele responde "em que fase está este projeto de lei e como cada partido votou?" em até quatro pedidos encadeados:

1. a busca, que encontra a proposição pela identificação usual;
2. a proposição, com a situação atual;
3. as votações da proposição;
4. uma votação, com o resumo por partido.

O serviço esconde a paginação da fonte (máximo silencioso de 100 itens, total que some além do fim), normaliza datas, votos e orientações, e devolve só dados mínimos de deputados. Toda resposta leva procedência, e o serviço é previsível quando a fonte falha.

Abordagem:

- **Mesma pilha do E1 e do E2:** Python, FastAPI e httpx assíncrono, com contrato OpenAPI 3.1 escrito à mão em `contracts/proposicoes-camara/`, `problem+json`, cópia guardada com validade e consulta única por chave. O código comum é copiado do E2; a biblioteca comum fica para uma ADR depois do E3 (R2).
- **Recurso pelo identificador da fonte:** a identificação usual não é única na Câmara (a PEC 45/2019 tem dois registros), então ela é um filtro da busca, e a proposição é pedida pelo `id` (R4).
- **Páginas do consumidor sobre páginas da fonte:** cada página do consumidor vira no máximo 2 páginas de 100 da fonte, guardadas por página da fonte, com uma consulta a mais quando é preciso recuperar o total (R5).
- **Resumo por partido contado dos votos:** sai dos votos individuais, pelo partido registrado no voto. A orientação de um partido só aparece quando a fonte a publica para ele (R7).
- **Sondagem real antes do plano:** 30 chamadas em 2026-12-13, guardadas em [sondagem-2026-12-13/](sondagem-2026-12-13/). Elas mudaram quatro pontos da spec, ajustada junto com este plano (R4, R5, R7 e R8).

Detalhes em [research.md](research.md).

## Technical Context

**Language/Version**: Python ≥ 3.11 (`requires-python = ">=3.11"`), como o E1 e o E2

**Primary Dependencies**:

- runtime: `fastapi` (traz `pydantic` e `starlette`), `uvicorn`, `httpx` (cliente assíncrono) e `prometheus-client`, as mesmas do E2;
- biblioteca padrão: `asyncio` (prazo total, consultas em paralelo, semáforo e consulta única por chave), `urllib.parse` (codificação da busca), `zoneinfo` (o "hoje" em `America/Sao_Paulo`) e `logging` (registro em JSON).

**Storage**: nenhum banco. A cópia guardada fica na memória do processo, e as respostas gravadas da fonte ficam versionadas em `contracts/proposicoes-camara/fixtures-camara/`, sem e-mails e fotos

**Testing**:

- `pytest`, `respx` e o `TestClient` do FastAPI;
- `jsonschema` e `pyyaml` para validar cada resposta dos testes de integração contra o `openapi.yaml` (R13);
- `openapi-spec-validator` para validar o próprio contrato;
- rede externa bloqueada no `conftest.py`, como no E1 e no E2.

**Target Platform**: máquina local (macOS). Escuta em `127.0.0.1:8003`

**Project Type**: web service (API HTTP somente leitura)

**Performance Goals**: com o dado guardado, p95 < 500 ms por pedido (SC-006). A primeira consulta custa o tempo da Câmara: de 0,3 a 2,4 s na maioria das rotas, e até 10,4 s na busca por autor (R3)

**Constraints**:

- prazo de 15 s por pedido, contando todas as consultas que ele dispara (FR-026, SC-007; R10);
- no máximo 4 consultas simultâneas à Câmara no processo, sem nova tentativa automática (FR-031; R10);
- no máximo 100 itens por página na fonte, aplicado em silêncio; o serviço nunca pede mais (R5);
- no máximo 4 consultas por pedido, por construção (busca: 3; proposição: 3; votação: 4);
- validade de 1 h, e de 24 h para votações encerradas e órgãos (FR-027; R10);
- nenhum dado pessoal além de id, nome, partido e UF, nem nas respostas nem no registro (FR-022);
- testes sem rede externa (FR-035).

**Scale/Scope**: 7 tipos de proposição, 6 rotas de dados. A maior resposta é a lista de votos de uma votação nominal: cerca de 500 deputados e algumas dezenas de KB depois de descartar os campos pessoais (a resposta bruta da fonte tem cerca de 200 KB). A PEC 45/2019 tem 111 votações na lista. A memória da cópia guardada fica em poucas dezenas de MB no pior caso de uso local

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | Só a API oficial da Câmara. Endereços, filtros e comportamentos foram confirmados em chamadas reais datadas e confrontados com a ficha (R3) | ✅ |
| II. Rastreabilidade | Toda resposta com dados tem `{dados, meta}`, com fonte, URL consultada, documentação, licença, `coletado_em` da consulta original, `desatualizado` e a lista de `consultas`. Toda proposição e votação levam o `id` da Câmara (R11) | ✅ |
| III. Verificar antes de afirmar | O máximo de 100 itens, o `X-Total-Count`, a identificação não única, a falta de paginação na tramitação e nos votos e o 400 em HTML foram observados em chamadas reais. O partido da época no voto está marcado como **[inferido]**, e o limite de taxa como **[não verificado]**. O serviço não deduz a orientação de um partido a partir do bloco, porque a fonte não informa a composição (R7) | ✅ |
| IV. Testes sem rede | `respx` nos testes, fixtures gravadas e datadas, rede externa bloqueada no `conftest.py` | ✅ |
| V. Resiliência | Prazo por pedido, erros de domínio, cópia com validade e cópia vencida em caso de falha, consulta única por chave, semáforo de 4 consultas e nenhuma nova tentativa. Uma parte que falha derruba o pedido inteiro, com aviso, e nunca gera uma resposta parcial silenciosa (FR-030) | ✅ |
| VI. Contrato como fronteira | OpenAPI 3.1 em `contracts/proposicoes-camara/openapi.yaml`, erros em `application/problem+json`, conformidade verificada nos testes (R13). Nenhum código é importado do E1 nem do E2 (R2) | ✅ |
| VII. Privacidade | Deputados aparecem só com id, nome parlamentar, partido e UF. E-mail, foto e os demais campos são descartados na leitura, as fixtures e a sondagem foram limpas, e o registro não guarda nomes nem IP (FR-022) | ✅ |
| VIII. Cautela jurídica e política | O serviço apresenta situação, resultados, votos e orientações como publicados, sem qualificar proposições, votos ou partidos, e sem atribuir a orientação de um bloco aos partidos. O contrato traz o aviso | ✅ |
| IX. Segredos fora do código | Nenhuma credencial; configuração por variáveis `PROPOSICOES_CAMARA_*` | ✅ |
| X. Simplicidade | Um processo, cache em memória, sem banco e sem Docker. É um serviço separado porque a fonte e o ciclo de dados são outros. A biblioteca comum fica para depois, com base nas três cópias (R2) | ✅ (ver Complexity Tracking) |

**Padrões de serviço (Additional Constraints)**:

- `/health` e `/metrics` ✅;
- `/v1/...` ✅;
- paginação: a busca é a primeira lista paginada desde o E1, com `pagina`, `itens` (máximo de 100) e `paginacao: {pagina, itens, total, paginas}`, conforme a ADR 0001 ✅;
- `X-Correlation-Id` ✅.

**Reavaliação pós-design (Fase 1)**: o contrato e o modelo de dados não introduziram violação. O `meta` é obrigatório em todo schema com dados, o schema de `Voto` só admite os quatro campos permitidos de deputado (`additionalProperties: false`), e a orientação por partido é anulável, sem campo para orientação deduzida. O contrato foi validado com `openapi-spec-validator`. **Gate: PASS.**

## Project Structure

### Documentation (this feature)

```text
specs/007-proposicoes-camara/
├── spec.md                  # ajustada no plano (SC-001, US1–US3, FR-001, FR-005, FR-006, Autor)
├── plan.md                  # este arquivo
├── research.md              # decisões R1–R15
├── data-model.md            # entidades, vocabulários, chaves e validade da cópia guardada
├── quickstart.md            # validação ponta a ponta
├── sondagem-2026-12-13/     # 30 respostas reais da Câmara, com cabeçalhos, sem e-mails e fotos
├── contracts/
│   └── README.md            # aponta para o contrato em contracts/proposicoes-camara/
├── checklists/
│   └── requirements.md
├── tasks.md                 # /speckit-tasks
└── RESULTS.md               # fechamento do experimento
```

### Source Code (repository root)

```text
contracts/proposicoes-camara/
├── openapi.yaml                        # contrato v1 (OpenAPI 3.1)
├── README.md                           # rotas, configuração, condições de uso, aviso da Constituição VIII
└── fixtures-camara/                    # respostas reais (da sondagem) + casos sintéticos, com README de origem

experiments/python/proposicoes-camara/  # E3
├── pyproject.toml                      # projeto uv; script "proposicoes-camara"
├── README.md
├── src/proposicoes_camara/
│   ├── __init__.py                     # __version__
│   ├── __main__.py                     # python -m proposicoes_camara (uvicorn com a configuração)
│   ├── config.py                       # Configuracao a partir de PROPOSICOES_CAMARA_*
│   ├── tipos.py                        # catálogo fixo dos 7 tipos
│   ├── dominio.py                      # entidades, validação de entradas, vocabulários de voto e orientação, datas
│   ├── paginas.py                      # tradução da página do consumidor para páginas da fonte, e o recorte
│   ├── resumo.py                       # resumo por partido a partir dos votos; casamento com orientações de partido
│   ├── erros.py                        # erros de domínio, com a parte que falhou
│   ├── fonte_camara.py                 # cliente: URLs, envelope `dados`, X-Total-Count, descarte de dados pessoais, classificação de falhas
│   ├── cache.py                        # cópia com validade por recurso, consulta única por chave, cópia vencida em falha (do E2)
│   ├── servico.py                      # casos de uso; não importa FastAPI
│   ├── api.py                          # FastAPI: rotas v1, problem+json, correlação, /health, /metrics
│   ├── metricas.py                     # contadores e histogramas Prometheus, rótulo `recurso`
│   └── registro.py                     # log JSON por pedido, sem IP e sem nomes
└── tests/
    ├── conftest.py                     # bloqueio de rede externa, relógio falso, fixtures da Câmara
    ├── contrato.py                     # valida respostas contra o openapi.yaml (do E2)
    ├── unit/                           # dominio, paginas, resumo, fonte_camara, cache, config
    └── integration/                    # API completa com TestClient + respx, uma pasta de testes por história
```

**Structure Decision**:

- **Serviço:** fica em `experiments/python/proposicoes-camara/`, conforme a estrutura do repositório. Só passa para `services/` se "se graduar" (Constituição X).
- **Contrato e fixtures:** ficam em `contracts/proposicoes-camara/`, no padrão do E1 e do E2.
- **Código comum:** cache, problem+json, correlação, registro, métricas e o validador de contrato são copiados do E2 e adaptados. O `RESULTS.md` do E3 compara as três cópias e decide, numa ADR, se a biblioteca comum vale a pena (R2).

## Complexity Tracking

| Item | Por que é necessário | Alternativa mais simples rejeitada porque |
|---|---|---|
| Tradução de páginas com cópia por página da fonte e consulta extra para o total (R5) | FR-012 e FR-013 pedem a paginação da ADR 0001 independente da fonte. A fonte limita a 100 itens em silêncio e devolve total 0 além do fim | Repassar a paginação da fonte expõe o limite de 100 e o total errado. Baixar tudo e paginar no serviço custaria 48 consultas para PL de 2020 |
| Duas rotas para votações (lista e detalhe) (R7) | O resumo por partido exige os votos de cada votação. Na lista, isso seria uma consulta por votação: 111 na PEC 45/2019 | Resumo na lista: muito além do prazo e da cortesia com a fonte. Ler as contagens do texto da descrição: sem partido e sem o Artigo 17 |
| Duas validades de cópia (R10) | Votações encerradas não mudam; situação e tramitação mudam durante as sessões. Uma validade só ou deixa a situação velha, ou consulta de novo, toda hora, votos que não mudam | Uma validade única de 1 h: refaz consultas de 200 KB sem necessidade |
