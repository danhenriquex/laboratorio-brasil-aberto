# Implementation Plan: E11 — Terceira forma de transformar os dados da CVM (polars)

**Branch**: `011-polars-transformacao` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/011-polars-transformacao/spec.md`

## Summary

O serviço do E9 ganha uma terceira forma de transformar, `polars`, ao lado de `pandas` e `dbt`, escolhida por `INDICADORES_TRANSFORMACAO`. Ela lê os mesmos CSVs (latin-1, aspas como texto) e calcula de forma vetorizada, com expressões geradas do catálogo. Grava as mesmas tabelas no mesmo arquivo DuckDB e passa pelas mesmas verificações SQL. A paridade com as outras duas formas é bit a bit, inclusive no arredondamento dos centavos, feito meio para cima em aritmética inteira, porque o polars arredonda meio para o par (research R4). O script de medição passa a medir as três formas na mesma rodada, com 2 e com 16 anos. O resultado revisa a ADR 0005.

## Technical Context

**Language/Version**: Python 3.11+ (local 3.15.3 via `uv`), como o E9

**Primary Dependencies**: as do E9 (FastAPI, httpx, DuckDB 2.0.1, pandas 3.1.2, dbt-core 1.12.8 e dbt-duckdb 1.12.0) mais **polars 2.2.0** (`>=2.2,<3`) [confirmado por execução]. Arrow para a passagem polars → DuckDB, pela dependência já trazida pelo polars ou pelo DuckDB (a conferir no `uv.lock` na implementação).

**Storage**: o mesmo arquivo DuckDB por carga do E9 (`dados/base/base-{carga}.duckdb`)

**Testing**: pytest, respx, jsonschema e openapi-spec-validator, com a rede bloqueada; paridade com três formas; o dbt de verdade, em subprocesso, como no E9

**Target Platform**: máquina local (macOS arm64, 8 CPUs), a mesma das medições do E9

**Project Type**: web service, o do E9 (`experiments/python/indicadores-cvm/`)

**Performance Goals**: nenhuma meta para a forma em si: o objetivo é medir. O serviço mantém o p95 < 500 ms das consultas (SC-004).

**Constraints**: bases idênticas bit a bit às das outras formas; regras explícitas, sem depender da ordem das linhas; colunas de pessoa do cadastro nunca lidas; sem infraestrutura nova

**Scale/Scope**: 16 anos (2010–2025), cerca de 8 milhões de linhas brutas e 10.837 documentos; 2 sessões curtas

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | A fonte é a mesma do E9 (CVM, ficha confirmada). Sobre o polars, só se afirma o que foi executado; as notas de versão não lidas ficam [não verificado] (R1) | ✅ |
| II. Rastreabilidade | As respostas e a procedência não mudam. A tabela `construcao` registra a forma `polars` | ✅ |
| III. Verificar antes de afirmar | Latin-1, aspas, decimal, arredondamento e divisão conferidos por execução (R3, R4), com grau registrado | ✅ |
| IV. Testes sem rede | A suíte continua com a rede bloqueada. A medição real usa os arquivos já baixados | ✅ |
| V. Resiliência | Download, prazo e E2 não mudam. Uma falha da forma vira a mesma mensagem fixa da carga e preserva a base | ✅ |
| VI. Contrato como fronteira | O enum `transformacao` ganha `polars` no contrato, validado pelos testes; `giro_do_ativo` só se a US3 entrar | ✅ |
| VII. Privacidade | O cadastro é lido com `columns=` e a lista permitida; o teste `empresas_sem_colunas_de_pessoa` vale para a forma | ✅ |
| VIII. Cautela financeira | Nenhuma resposta nova; o indicador da US3 vem com fórmula e motivo, sem juízo | ✅ |
| IX. Segredos | Nenhum | ✅ |
| X. Simplicidade | Uma dependência a mais, que é o objeto do experimento; nenhum serviço ou infraestrutura nova; leitura eager com plano adiado, em vez de converter arquivos (R3) | ✅ |
| Fluxo: comparação sem vencedor antes de medir | Critério de revisão da ADR 0005 definido antes das medições (R11) | ✅ |

Pós-design: sem mudança. Nada a justificar em Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/011-polars-transformacao/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── mudancas-no-contrato.md
├── checklists/requirements.md
└── tasks.md                 # /speckit-tasks
```

### Source Code (repository root)

```text
experiments/python/indicadores-cvm/          # P/
├── pyproject.toml                           # + polars>=2.2,<3
├── src/indicadores_cvm/
│   ├── config.py                            # TRANSFORMACOES + "polars"
│   └── transformacao/
│       ├── __init__.py                      # despacha "polars"
│       ├── polars_.py                       # NOVO: leitura, escolha, cálculo vetorizado, gravação
│       └── verificacoes.py                  # "polars" usa as consultas da forma pandas
├── scripts/medir_transformacoes.py          # FORMAS com polars; linhas de polars_.py; versão e threads
├── tests/
│   ├── unit/test_transformacao_polars.py    # NOVO: empates, latin-1 e aspas, colunas do cadastro, ordem
│   ├── unit/test_config.py                  # aceita polars
│   ├── unit/test_medir.py                   # três formas
│   ├── paridade/test_paridade.py            # FORMAS com três formas
│   └── integration/conftest.py              # base_fixtures com polars
contracts/indicadores-cvm/openapi.yaml       # enum transformacao + polars (2 lugares); giro_do_ativo (US3)
specs/011-polars-transformacao/RESULTS.md    # fechamento
docs/adr/0005-transformacao-de-dados-no-produto.md   # "Revisão no E11"
docs/roteiro.md, docs/system-design.md       # fechamento
```

**Structure Decision**: tudo dentro do serviço do E9, como decidido na spec. Nenhum diretório novo além do módulo e do teste da forma.

## Complexity Tracking

Sem violações.
