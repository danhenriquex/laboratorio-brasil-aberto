# Implementation Plan: E9 — Indicadores de empresas abertas (CVM)

**Branch**: `010-indicadores-cvm` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/010-indicadores-cvm/spec.md`

## Summary

Serviço HTTP sobre uma base local, carregada a partir dos arquivos anuais de demonstrações financeiras (DFP) da CVM. Ele responde "como esta empresa aberta se saiu nos últimos anos, comparada com a Selic e a inflação?" com um item por ano: os valores das demonstrações, seis indicadores com fórmula e premissas, o motivo de cada vazio, a procedência ano a ano e, a pedido, a Selic e o IPCA do ano pelo serviço do E2.

É o primeiro serviço do laboratório que **não consulta a fonte a cada pedido**: a fonte são arquivos de 13 MB por ano, e a base é reconstruída por uma carga em segundo plano. É também o primeiro com **duas implementações da mesma etapa** dentro de um só serviço, para medir se uma transformação declarativa com testes nos dados compensa contra código de propósito geral.

Abordagem:

- **Mesma pilha do E1 ao E6:** Python, FastAPI, httpx e prometheus-client, com contrato OpenAPI 3.1 escrito à mão em `contracts/indicadores-cvm/`, `problem+json` e correlação. A base é um arquivo DuckDB (R1).
- **Carga em segundo plano, base trocada de uma vez:** a carga baixa os zips que mudaram (SHA-256), extrai só 7 dos 19 CSVs, reconstrói a base inteira num arquivo novo, roda as verificações nos dados e só então troca o ponteiro. Durante a carga, as consultas usam a base anterior. Uma falha deixa a base anterior (R5, R6).
- **Duas formas de transformar, as mesmas tabelas finais:** `dbt-core` 1.12 com `dbt-duckdb`, em subprocesso, e `pandas` puro. Um teste de paridade compara as tabelas bit a bit (R2, R4, R13).
- **Premissas explícitas:** consolidada quando existe; versão mais recente; o início do ano e o ano anterior vêm do comparativo do mesmo documento; instituições financeiras e seguradoras só com ativo e lucros; todo vazio com motivo; arredondamento só na resposta (R7 a R9).
- **Selic e IPCA pelo E2:** IPCA de dezembro da série 13522; Selic composta dos 12 meses da série 4390, que entra no catálogo do E2. Falha do E2 não impede os indicadores (R10).
- **Sondagem real antes do plano:** 4 zips do DFP, o cadastro, o catálogo oficial e o SGS, em 2026-12-15 ([sondagem-2026-12-15/](sondagem-2026-12-15/README.md)). Ela mostrou que só a versão mais recente fica nos arquivos, que há linhas repetidas, escalas misturadas, bancos com outro plano de contas e dados de pessoas no cadastro. A spec foi ajustada (ver abaixo).

Detalhes em [research.md](research.md).

## Technical Context

**Language/Version**: Python ≥ 3.11 (`requires-python = ">=3.11"`), como o E1 ao E6. O dbt 1.12 rodou no 3.15.3 da máquina (R3)

**Primary Dependencies**:

- runtime: `fastapi`, `uvicorn`, `httpx`, `prometheus-client` (como o E6), `duckdb` 2.x (base e leitura), `pandas` 3.x (forma de propósito geral), `dbt-core` 1.12 e `dbt-duckdb` 1.12 (forma declarativa, em subprocesso);
- biblioteca padrão:
  - `zipfile` e `hashlib`: validação e SHA-256 dos arquivos;
  - `decimal`: dinheiro exato e arredondamento da resposta;
  - `asyncio`: carga em segundo plano (com `asyncio.to_thread` para o trabalho pesado), cópia do E2 com consulta única;
  - `subprocess`: o `dbt build`;
  - `unicodedata`: busca sem acentos;
  - `zoneinfo`: ano possivelmente incompleto;
  - `resource`: memória máxima nas medições;
  - `logging`: registro em JSON.

**Storage**: um arquivo DuckDB por base, em `INDICADORES_DADOS/base/` (fora do Git), com as duas últimas mantidas. Os zips baixados e os CSVs extraídos ficam na mesma pasta. Cargas e cópia do E2 ficam na memória. As fixtures (recortes reais dos zips e do cadastro) ficam versionadas em `contracts/indicadores-cvm/fixtures-cvm/`

**Testing**:

- `pytest`, `respx` (download da CVM e E2) e o `TestClient` do FastAPI;
- `jsonschema` e `pyyaml` para validar respostas contra o `openapi.yaml`, e `openapi-spec-validator` para o contrato;
- rede bloqueada no `conftest.py`;
- paridade dbt × pandas sobre as fixtures, com o dbt de verdade em subprocesso;
- valores esperados dos casos de referência escritos à mão, com a conta no comentário (SC-003).

**Target Platform**: máquina local (macOS). O serviço escuta em `127.0.0.1:8009`

**Project Type**: web service (API HTTP de consulta, com carga em segundo plano)

**Performance Goals**:

- consulta de uma empresa em 10 anos: p95 < 500 ms, sem o E2 (SC-006). Uma consulta lê umas 20 linhas de `resultados` por chave;
- carga de um ano: cerca de 1,3 s de download (13 MB) e a transformação de cerca de 500 mil linhas brutas, das quais cerca de 20 mil passam pelo filtro de contas;
- carga de um ano sem mudança: < 10 s (SC-005), sem transformar;
- carga de 16 anos (2010 a 2025): medida e registrada para cada forma (SC-005, US5).

**Constraints**:

- a consulta nunca baixa arquivos (FR-001);
- a base só muda por troca atômica, depois das verificações (FR-002);
- uma carga por vez (FR-006);
- só as colunas permitidas do cadastro entram na base (R11, Constituição VII);
- nenhuma palavra de juízo nas respostas (FR-017);
- testes sem rede (FR-032).

**Scale/Scope**:

- cerca de 700 a 900 empresas por ano, 16 anos, cerca de 12 mil documentos;
- base final: alguns MB;
- 7 rotas de dados e operação, mais `/health` e `/metrics`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | Só os arquivos oficiais da CVM e o catálogo oficial (CKAN) para licença e frequência. A Selic e o IPCA vêm do E2, que lê o SGS do Banco Central | ✅ |
| II. Rastreabilidade | `meta` com fonte, licença, arquivos usados (URL, data do arquivo, coleta). Cada ano traz a versão, a data de entrega e o link do documento na CVM. A comparação traz o `meta` do E2 | ✅ |
| III. Verificar antes de afirmar | Formato, versões, escalas, licença e frequência **[confirmados]** na sondagem. Os anos antes de 2021 estão **[parcial]** (o catálogo diz "últimos cinco anos", a pasta tem desde 2010). O prazo de entrega da DFP está **[não verificado]**. As verificações de plausibilidade são avisos, não descartes | ✅ |
| IV. Testes sem rede | `respx`, fixtures recortadas dos arquivos reais e datadas, rede bloqueada. O dbt roda de verdade nos testes, sem rede | ✅ |
| V. Resiliência | Prazo no download e no E2; novas tentativas só no download; base anterior preservada em falha; cópia do E2 com validade e uso da cópia vencida; a queda da CVM afeta só a carga, e a do E2 só a comparação | ✅ |
| VI. Contrato como fronteira | OpenAPI 3.1 em `contracts/indicadores-cvm/openapi.yaml`, validado com `openapi-spec-validator`; conformidade verificada nos testes. O E9 fala com o E2 pelo contrato do E2, e não importa código dele | ✅ |
| VII. Privacidade | O cadastro tem nome, telefone e e-mail do responsável pela empresa: o leitor usa uma lista de colunas permitidas, e um teste procura essas colunas na base. O `parecer` do DFP não é lido | ✅ |
| VIII. Cautela financeira | Números, fórmulas e premissas, sem classificação nem recomendação. Um teste procura palavras de juízo nas respostas. O contrato traz o aviso | ✅ |
| IX. Segredos | Nenhuma credencial | ✅ |
| X. Simplicidade | Um processo e um arquivo DuckDB, sem servidor de banco, broker ou agendador. A carga é pedida pelo operador. A segunda forma de transformar é o objeto do experimento (decisão 1 da spec), e não infraestrutura | ✅ (ver Complexity Tracking) |

**Padrões de serviço (Additional Constraints)**:

- `/health` e `/metrics` ✅. O `/health` diz se há base carregada, sem consultar a CVM nem o E2.
- `/v1/...` ✅.
- `X-Correlation-Id` ✅, repassado ao E2.
- Paginação da ADR 0001 na busca de empresas ✅ (`itens` até 100).
- **Licença** registrada no contrato (ODbL) ✅.

**Reavaliação pós-design (Fase 1)**: o contrato e o modelo de dados não introduziram violação.

- `meta` é obrigatório em toda resposta com dados de empresa.
- Nenhum schema tem campo de pessoa física.
- Todo valor e indicador nulo tem `motivo` com enum fechado.
- O contrato foi validado com `openapi-spec-validator` (9 rotas, 29 schemas).

**Gate: PASS.**

## Ajustes na spec feitos pelo plano

A sondagem mudou três premissas da spec, ajustadas no plano:

1. **Comparativo do mesmo documento** (casos de borda): o início do ano e o ano anterior vêm do comparativo publicado no próprio documento, porque cerca de 5% dos números mudam no comparativo do ano seguinte (R9).
2. **Dados pessoais** (casos de borda e premissas): o cadastro, e não só os formulários de referência, tem dados do responsável pela empresa; o leitor usa uma lista de colunas permitidas (R11).
3. **Anos** (premissas): o arquivo de um ano traz os exercícios terminados naquele ano, e o catálogo oficial fala em "últimos cinco anos", embora os arquivos comecem em 2010 (sondagem).

## Project Structure

### Documentation (this feature)

```text
specs/010-indicadores-cvm/
├── spec.md                  # ajustada no plano (comparativo, dados pessoais, anos)
├── plan.md                  # este arquivo
├── research.md              # decisões R1–R16
├── data-model.md            # entradas, tabelas finais, respostas, carga
├── quickstart.md            # validação ponta a ponta
├── sondagem-2026-12-15/     # o que a sondagem real observou
├── contracts/
│   └── README.md            # aponta para contracts/indicadores-cvm/
├── checklists/
│   └── requirements.md
├── tasks.md                 # /speckit-tasks
└── RESULTS.md               # fechamento do experimento
```

### Source Code (repository root)

```text
contracts/indicadores-cvm/
├── openapi.yaml                         # contrato v1 (OpenAPI 3.1)
├── README.md                            # rotas, carga, configuração, licença, aviso
└── fixtures-cvm/                        # zips recortados (2023, 2024), cadastro sem colunas de pessoas,
                                         # casos sintéticos, gerar_fixtures.py e README de origem

discovery/fichas/cvm-dados-abertos.md    # ficha da fonte (primeira tarefa, R15)

experiments/python/series-bcb/           # E2: só a série 4390 entra no catálogo, com fixture e teste (R10)

experiments/python/indicadores-cvm/      # E9
├── pyproject.toml                       # projeto uv; script "indicadores-cvm"
├── README.md
├── scripts/medir_transformacoes.py      # medições da US5 (R16)
├── transformacao_dbt/                   # projeto dbt
│   ├── dbt_project.yml
│   ├── profiles.yml                     # caminho da base e dos CSVs por --vars
│   ├── models/
│   │   ├── staging/                     # stg_documentos, stg_contas, stg_cadastro (fontes = CSVs)
│   │   ├── intermediate/                # escolha do documento e da demonstração, escala, formato, repetições
│   │   └── marts/                       # empresas, nomes_anteriores, documentos, resultados, motivos, premissas_aplicadas, arquivos
│   └── tests/                           # testes nos dados (singulares) + schema.yml (genéricos)
├── src/indicadores_cvm/
│   ├── __init__.py
│   ├── __main__.py                      # uvicorn com a configuração; --base-exemplo
│   ├── config.py                        # INDICADORES_*
│   ├── catalogo.py                      # valores, indicadores, premissas e motivos (fonte única do /v1/indicadores)
│   ├── entradas.py                      # validação das entradas do consumidor
│   ├── erros.py                         # erros de domínio
│   ├── fonte_cvm.py                     # download em fluxo, SHA-256, validação do zip, extração dos 7 membros
│   ├── transformacao/
│   │   ├── __init__.py                  # interface comum: transformar(brutos, destino) -> verificações
│   │   ├── pandas_.py                   # forma de propósito geral
│   │   ├── dbt_.py                      # forma declarativa: dbt build em subprocesso + leitura do run_results
│   │   └── verificacoes.py              # as verificações do pandas (as mesmas do dbt)
│   ├── base.py                          # base atual só leitura, troca atômica, contador de uso, consultas SQL
│   ├── cargas.py                        # carga em segundo plano: estados, etapas, uma por vez
│   ├── cliente_e2.py                    # séries 4390 e 13522, cópia com validade, consulta única
│   ├── servico.py                       # casos de uso (indicadores, comparação, busca, estado); não importa FastAPI
│   ├── respostas.py                     # montagem das respostas e arredondamento final
│   ├── api.py                           # FastAPI: rotas v1, problem+json, correlação, /health, /metrics
│   ├── metricas.py                      # indicadores_cvm_*
│   └── registro.py                      # log JSON por pedido e por carga
└── tests/
    ├── conftest.py                      # bloqueio de rede, base de fixtures construída uma vez por sessão
    ├── contrato.py                      # valida respostas contra o openapi.yaml (do E6)
    ├── unit/                            # entradas, catálogo, fonte, cada regra do pandas, respostas, cliente E2
    ├── paridade/                        # dbt × pandas sobre as fixtures
    └── integration/                     # API completa com TestClient + respx, um arquivo por história
```

**Structure Decision**:

- **Serviço:** fica em `experiments/python/indicadores-cvm/`. Nenhum serviço deste repositório é permanente (ADR 0004). A conclusão sobre a forma de transformar vai para o `RESULTS.md` e para uma ADR, como insumo da fase de arquitetura do produto.
- **Contrato e fixtures:** em `contracts/indicadores-cvm/`, no padrão do E1 ao E6.
- **Código comum:** problem+json, correlação, registro, métricas e o validador de contrato são copiados do E6 e adaptados, como nos experimentos anteriores (R2 do E6).
- **E2:** a mudança é só no catálogo (uma série), com a fixture e o teste, na mesma branch, porque o E9 depende dela.

## Complexity Tracking

| Item | Por que é necessário | Alternativa mais simples rejeitada porque |
|---|---|---|
| Duas formas de transformar no mesmo serviço (R2) | Decisão 1 da spec: medir se a forma declarativa compensa, com os mesmos casos de referência (US5, SC-004) | Uma forma só: não responderia à pergunta do roteiro. Dois serviços: duplicaria a API e a extração, e a medição não isolaria a transformação |
| dbt em subprocesso (R4) | O `dbt-duckdb` segura a conexão com o arquivo da base no mesmo processo (sondagem) | `dbtRunner` no processo: o serviço não consegue abrir a base que acabou de ser escrita |
| Troca atômica da base com contador de uso (R6) | FR-002: a carga é atômica, e as consultas continuam durante ela | Escrever na base em uso: o DuckDB tem um só escritor, e as consultas veriam um ano pela metade |
| Carga em segundo plano com estados (R6) | Uma carga de vários anos leva dezenas de segundos ou minutos e não cabe num pedido | Carga síncrona: o pedido estouraria o tempo, e o estado das etapas não seria visível |
