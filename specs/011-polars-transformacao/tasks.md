---
description: "Lista de tarefas do E11 — Terceira forma de transformar os dados da CVM (polars)"
---

# Tasks: E11 — Terceira forma de transformar os dados da CVM (polars)

**Input**: Documentos de design em `specs/011-polars-transformacao/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/mudancas-no-contrato.md](contracts/mudancas-no-contrato.md), [quickstart.md](quickstart.md)

**Tests**: incluídos. A constituição (princípio IV), a paridade bit a bit (FR-003, FR-004) e o contrato pedem testes. Em cada história:

1. escreva os testes primeiro e confirme que falham;
2. implemente;
3. rode a suíte inteira.

**Referência de comportamento**: a forma pandas (`P/src/indicadores_cvm/transformacao/pandas_.py`) e as regras do E9 (`specs/010-indicadores-cvm/research.md`, R7 a R9 e "Decisões da implementação") definem o resultado. A forma polars é escrita do zero, vetorizada (research R6), e não traduz o laço por documento.

**Organization**: tarefas agrupadas por história de usuário.

- **Board (projeto 6):** cada fase tem uma issue mãe, e cada tarefa é uma sub-issue nativa dela, com o campo Priority (US1 e US2 → P0, US3 → P2, setup e fundação → P0, fechamento → P1). A tabela "Board" no fim deste arquivo traz os números.
- **Commits:** um por tarefa, com `Refs #<sub-issue>` na mensagem. Logo depois do commit, feche a sub-issue com `gh issue close <n>`. A issue mãe vai para "In progress" quando a fase começa.
- **PRs:** um PR por história, aberto só quando o usuário aprovar, com `Closes #<mãe>`. Setup e fundação podem ir junto com a US1.
- **Sem atribuição:** nenhum commit, PR, issue ou comentário leva atribuição ao Claude (`CLAUDE.md`).

**Dados pessoais:** a forma polars lê o cadastro só com as colunas permitidas (`CNPJ_CIA`, `DENOM_SOCIAL`, `DENOM_COMERC`, `CD_CVM`, `SIT`, `DT_REG`, `DT_CANCEL`, `SETOR_ATIV`, `CATEG_REG`) e nunca lê o `parecer` (E9, R11).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente)
- **[Story]**: história de usuário da spec (US1 a US3)

## Path Conventions

- **Projeto:** `experiments/python/indicadores-cvm/`, chamado de **`P/`** abaixo.
- **Projeto dbt:** `P/transformacao_dbt/`, chamado de **`DBT/`**.
- **Contrato:** `contracts/indicadores-cvm/openapi.yaml`.
- **Comandos:** testes `(cd experiments/python/indicadores-cvm && uv run pytest)`; serviço `INDICADORES_TRANSFORMACAO=polars uv run indicadores-cvm --base-exemplo`.
- **Arquivos reais** (medição): os zips de 2010 a 2025 e o cadastro baixados no E9. O script baixa o que faltar numa pasta passada em `--dados`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: board e dependência.

- [X] T001 Puxar as issues do E11, criadas logo depois do `/speckit-tasks` (tabela "Board"). Atribuir a issue mãe de "Setup e fundação" ao usuário e preencher no projeto 6 Status "In progress" e Start date do dia, com `gh project item-edit`. Se algum passo falhar, pare e avise o usuário.
- [X] T002 Acrescentar `polars>=2.2,<3` às dependências de `P/pyproject.toml` e atualizar `P/uv.lock` com `uv lock`. Conferir no lock qual pacote traz o Arrow usado na passagem polars → DuckDB (`pyarrow` ou o suporte nativo do DuckDB a quadros polars) e, se nenhum, acrescentar o mínimo necessário. Acrescentar a forma `polars` ao `P/README.md` (seção das formas de transformar) (research R1, R2).

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: a terceira forma existe na configuração, no despachante, nas verificações e no contrato, mesmo antes de construir a base.

- [X] T003 [P] Testes em `P/tests/unit/test_config.py`: `INDICADORES_TRANSFORMACAO=polars` é aceito; um valor desconhecido recusa a configuração com uma mensagem que lista `pandas`, `dbt` e `polars` (data-model: "`pandas` (padrão) \| `dbt` \| `polars`").
- [X] T004 Em `P/src/indicadores_cvm/config.py`, acrescentar `polars` a `TRANSFORMACOES`. Em `P/src/indicadores_cvm/transformacao/__init__.py`, despachar `polars` para `transformacao.polars_.transformar` (módulo criado com a assinatura `transformar(brutos, cadastro, destino) -> list[Verificacao]` e, por enquanto, `NotImplementedError`) e atualizar o docstring para três formas. Em `P/src/indicadores_cvm/transformacao/verificacoes.py`, `verificar(destino, "polars")` usa as consultas da forma pandas (research R7).
- [X] T005 Em `contracts/indicadores-cvm/openapi.yaml`, trocar `enum: [dbt, pandas]` por `enum: [dbt, pandas, polars]` em `EstadoBase.transformacao` e em `Carga.transformacao`, e acrescentar `polars` aos valores do rótulo `transformacao` na descrição das métricas ([mudancas-no-contrato.md](contracts/mudancas-no-contrato.md)). Rodar `uv run pytest tests/unit/test_contrato.py` e `uvx --from openapi-spec-validator openapi-spec-validator contracts/indicadores-cvm/openapi.yaml`.

**Checkpoint**: a suíte do E9 continua passando; `INDICADORES_TRANSFORMACAO=polars` sobe o serviço, e uma carga falha com a mensagem fixa de `transformacao-falhou`.

---

## Phase 3: User Story 1 - A terceira forma constrói a mesma base (Priority: P1) 🎯 MVP

**Goal**: a forma polars grava uma base idêntica à da forma pandas, em todas as tabelas, bit a bit.

**Independent Test**: `uv run pytest tests/paridade tests/unit/test_transformacao_polars.py` passa, e `INDICADORES_TRANSFORMACAO=polars uv run indicadores-cvm --base-exemplo` responde `/v1/empresas/9512/indicadores` igual à forma pandas.

### Tests for User Story 1

- [X] T006 [P] [US1] Criar `P/tests/unit/test_transformacao_polars.py`:
  - arredondamento dos valores em reais **meio para cima, para longe do zero**: 0,125 → 0,13; −0,125 → −0,13; 0,135 → 0,14; 1,0049999999 → 1,00; 2,5550000001 → 2,56 (research R4);
  - leitura de um CSV latin-1 com `"Senior Notes" Reestruturados` e acentos, sem perder aspas nem acentos (research R3);
  - o cadastro lido tem só as colunas permitidas, mesmo com as colunas do responsável no arquivo (um CSV sintético, sem dados reais);
  - embaralhar a ordem das linhas dos CSVs das fixtures não muda a base (research R5);
  - a base das fixtures (`ZIPS_REAIS`) tem os valores à mão da forma pandas para WEG 2024 (receita 37.986.941.000,00 e margem bruta 33,73%) e o motivo `nao-se-aplica-ao-formato` no Banco do Brasil.
- [X] T007 [P] [US1] Em `P/tests/paridade/test_paridade.py`, passar `FORMAS` para `("pandas", "dbt", "polars")` e comparar cada forma com a pandas em todos os testes (fixtures, soma parcial, aspas soltas, casos sintéticos). Acrescentar `test_empate_no_arredondamento`: com `zip_modificado`, um `VL_CONTA` da Vivara (escala `UNIDADE`) passa a ter meio centavo exato (por exemplo `…,0050000000`), e as três bases ficam iguais.
- [X] T008 [P] [US1] Em `P/tests/integration/conftest.py`, acrescentar `polars` aos parâmetros de `base_fixtures`, para as rotas, as cargas e as falhas rodarem com a terceira forma.

### Implementation for User Story 1

- [X] T009 [US1] Em `P/src/indicadores_cvm/transformacao/polars_.py`, a leitura e a escolha (research R3, R5):
  - `_ler(caminho, colunas=None)` com `pl.read_csv(separator=";", encoding="latin-1", quote_char=None, infer_schema=False)` e as regras de texto do E9 (aparar só os espaços ASCII, vazio vira nulo onde a forma pandas faz isso, data só `AAAA-MM-DD`);
  - índices de todos os anos, documento escolhido por empresa e ano (`DT_REFER`, versão, `DT_RECEB` e `ID_DOC` com zeros à esquerda, decrescentes), situações `entregue`, `nao_entregue`, `fora_do_padrao` e os motivos do E9;
  - demonstrações filtradas às contas do catálogo (`CONTAS_USADAS`), sem linhas idênticas, com a escala e a demonstração (consolidada se houver DRE consolidada, senão individual);
  - formato pelas descrições (conjuntos de 1.01 e 3.01), como o R8 do E9;
  - `empresas` (cadastro com as colunas permitidas, cadastro repetido pela ordem das colunas, empresa sem cadastro pelo índice mais recente) e `nomes_anteriores`.
- [X] T010 [US1] Em `polars_.py`, o cálculo e a gravação (research R4, R6):
  - uma expressão por valor-base do catálogo: soma com sinal dos termos presentes, `conta-ausente` sem nenhum, premissa `soma-parcial` com parte; valor exato em `Decimal(38,10)` × escala, arredondado meio para cima em aritmética inteira e gravado em `DECIMAL(38,2)`;
  - uma expressão por indicador, em `Float64`, nas operações e na ordem do R9 do E9, com os motivos (`base-negativa-ou-zero`, `sem-patrimonio-do-inicio`, `nao-se-aplica-ao-formato`…);
  - `conta-repetida-com-valores-diferentes` marca o documento como `fora_do_padrao`;
  - gravação no DuckDB com a DDL da forma pandas (`pandas_.DDL`), via Arrow, com as tabelas ordenadas pela chave; devolve as verificações de `verificacoes.verificar(destino, "polars")`.
- [X] T011 [US1] Rodar a suíte inteira e corrigir até a paridade passar. Subir `INDICADORES_TRANSFORMACAO=polars uv run indicadores-cvm --base-exemplo` e conferir `/v1/base` (`"transformacao": "polars"`) e `/v1/empresas/9512/indicadores?inicio=2023&fim=2024` contra a forma pandas. Se algum valor não puder ficar bit a bit igual, registrar o caso em `specs/011-polars-transformacao/research.md`, sem arredondar para esconder (spec, casos de borda).

**Checkpoint**: três formas, uma base. MVP do experimento.

---

## Phase 4: User Story 2 - Medir as três formas com a mesma régua (Priority: P1)

**Goal**: o script de medição compara as três formas na mesma rodada.

**Independent Test**: `uv run pytest tests/unit/test_medir.py` passa, e `uv run python scripts/medir_transformacoes.py --anos 2023-2024 --repeticoes 1` (com os arquivos reais) gera o JSON com as três formas e a paridade.

- [X] T012 [P] [US2] Em `P/tests/unit/test_medir.py`: a medição com as fixtures traz `pandas`, `dbt` e `polars` em `formas`; `linhas.polars` conta `polars_.py` e `verificacoes.py` com `linhas_python`; o `ambiente` traz `polars` e `polars_threads`; com uma base adulterada, `paridade` lista a diferença e o resultado não é marcado como válido.
- [X] T013 [US2] Em `P/scripts/medir_transformacoes.py`: `FORMAS = ("pandas", "dbt", "polars")`; memória do polars pelo processo (threads, não subprocessos); `linhas` com a forma polars; `ambiente` com a versão do polars e `pl.thread_pool_size()`; `paridade` como dicionário `{dbt: [...], polars: [...]}` comparado à base pandas, no formato de [data-model.md](data-model.md).
- [X] T014 [US2] Medição preliminar com os arquivos reais de 2023 e 2024, três repetições, registrada em `specs/011-polars-transformacao/medicoes.md` com o ambiente, a tabela das três formas (transformação, verificação, total, memória máxima) e as linhas das regras.

**Checkpoint**: a pergunta já tem números com 2 anos.

---

## Phase 5: User Story 3 - O esforço de um indicador novo nas três formas (Priority: P3)

**Goal**: `giro_do_ativo = receita_liquida / ativo_total` nas três formas, com o esforço registrado (research R10).

**Independent Test**: a paridade continua passando com o indicador novo, e o valor à mão da WEG 2024 confere.

- [X] T015 [P] [US3] Testes: em `P/tests/unit/test_catalogo.py`, o indicador `giro_do_ativo` (unidade `vezes`, fórmula `receita_liquida / ativo_total`); em `P/tests/unit/test_transformacao_pandas.py` e `test_transformacao_polars.py`, WEG 2024 `37.986.941.000 / 41.489.701.000 = 0,9155751929858449` (resposta `0.92`) e Banco do Brasil `nao-se-aplica-ao-formato`; em `P/tests/integration/test_api_indicadores.py`, a propriedade nas respostas, validada pelo contrato.
- [X] T016 [US3] Acrescentar o indicador:
  - parte comum: `P/src/indicadores_cvm/catalogo.py` (vazio com receita ausente ou ativo total ausente ou ≤ 0) e `contracts/indicadores-cvm/openapi.yaml` (`IndicadoresAno.giro_do_ativo`);
  - pandas: `P/src/indicadores_cvm/transformacao/pandas_.py`;
  - dbt: `DBT/seeds/termos.csv`, `DBT/dbt_project.yml` e `DBT/macros/indicadores.sql`;
  - polars: `P/src/indicadores_cvm/transformacao/polars_.py`, se a expressão não sair só do catálogo.

  Registrar em `specs/011-polars-transformacao/medicoes.md` os arquivos tocados e as linhas mudadas por forma, separando a parte comum.

**Checkpoint**: três formas com o mesmo catálogo de 8 indicadores.

---

## Phase 6: Polish & Cross-Cutting Concerns (fechamento)

- [X] T017 Rodar a suíte inteira três vezes seguidas (SC-005), `validar_contrato()`, o `openapi-spec-validator` e `uv run python -m compileall -q P/src`.
- [X] T018 Execução real, registrada em `specs/011-polars-transformacao/verificacao-real-AAAA-MM-DD.md`:
  - `scripts/medir_transformacoes.py --anos 2023-2024 --repeticoes 3` e `--anos 2010-2025 --repeticoes 3`, com as três formas na mesma rodada (SC-001 a SC-003);
  - uma carga real de 2010 a 2025 pelo serviço com `INDICADORES_TRANSFORMACAO=polars` e o p95 de 200 pedidos de indicadores de uma empresa em 10 anos, sem o E2 (SC-004).
- [X] T019 [P] Criar `specs/011-polars-transformacao/RESULTS.md` a partir de `docs/templates/RESULTS.md`: a resposta à pergunta com os números das três formas, o esforço do indicador novo (ou o corte da US3), o que o polars exigiu (latin-1, arredondamento, determinismo) e o checklist da constituição.
- [X] T020 [P] Registrar as decisões: seção "Revisão no E11" em `docs/adr/0005-transformacao-de-dados-no-produto.md`, pelo critério do research R11; entrada do E11 em "Diário por experimento" de `docs/system-design.md`; em `docs/roteiro.md`, a linha do E11 na tabela e o experimento do polars marcado como feito nos "Experimentos futuros".
- [ ] T021 Rodar o `/speckit-converge` até `Converged`. Depois, fechar as sub-issues restantes, conferir as issues mãe e entregar ao usuário o título e a descrição do PR do fechamento para a `develop`, com `Closes #<mãe>`, sem atribuição ao Claude. Push e PR só quando o usuário pedir.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (fase 1):** sem dependências.
- **Fundação (fase 2):** depende do setup e bloqueia as histórias.
- **US1 (fase 3):** depende da fundação.
- **US2 (fase 4):** depende da US1 (só mede uma base que já é idêntica).
- **US3 (fase 5):** depende da US1. Pode andar em paralelo com a US2, mas `medicoes.md` é editado em sequência.
- **Fechamento (fase 6):** depende de todas, ou do corte registrado da US3.

### Within Each User Story

- Primeiro os testes, falhando; depois a implementação.
- `polars_.py` é editado em sequência (T009, T010, T016).

### Parallel Opportunities

- **Fundação:** T003 e T005.
- **US1:** T006, T007 e T008.
- **US2 e US3:** T012 e T015.
- **Fechamento:** T019 e T020.

## Parallel Example: User Story 1

```bash
Task: "T006 [US1] test_transformacao_polars.py — empates, latin-1 e aspas, colunas do cadastro, ordem"
Task: "T007 [US1] test_paridade.py — três formas e o empate no arredondamento"
Task: "T008 [US1] integration/conftest.py — base_fixtures com polars"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Setup e fundação (T001–T005).
2. US1 (T006–T011): a base da forma polars é idêntica às outras.
3. **Parar e validar:** `uv run pytest` e o serviço com `INDICADORES_TRANSFORMACAO=polars --base-exemplo`.

### Incremental Delivery

Um `/speckit-implement` faz as fases em sequência, com um commit e uma sub-issue fechada por tarefa. Ele para ao fim de cada história para o usuário aprovar o PR dela, se algo falhar ou se houver decisão do usuário. Depois, o `/speckit-converge` roda até `Converged`, e o PR do fechamento é entregue.

### Timebox

São 2 sessões curtas. Se o prazo apertar, a US3 é a primeira a sair: fica registrada no `RESULTS.md` como não feita, e as sub-issues T015 e T016 continuam abertas.

## Board

Issues criadas em 2026-12-15, no projeto 6. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup e fundação (fases 1 e 2) | #262 | T001 #263, T002 #264, T003 #265, T004 #266, T005 #267 |
| US1 | #268 | T006 #269, T007 #270, T008 #271, T009 #272, T010 #273, T011 #274 |
| US2 | #275 | T012 #276, T013 #277, T014 #278 |
| US3 | #279 | T015 #280, T016 #281 |
| Fechamento (fases 6 e 7) | #282 | T017 #283, T018 #284, T019 #285, T020 #286, T021 #287, T022 #291, T023 #292, T024 #293 |

## Phase 7: Convergence

- [X] T022 Em `P/src/indicadores_cvm/transformacao/polars_.py`, fazer a transformação falhar, como na forma pandas, quando um `VL_CONTA` das contas usadas não for um número (texto ilegível ou vazio): hoje `str.to_decimal` devolve nulo em silêncio e a conta vira `conta-ausente`. Teste de unidade em `P/tests/unit/test_transformacao_polars.py` com um valor ilegível e um vazio per Spec, casos de borda ("Falha da terceira forma") e FR-002 (contradicts)
- [X] T023 Em `P/tests/integration/test_api_falhas.py`, acrescentar `polars` à fixture `forma`, para os sintéticos, a escala MIL, a CVM fora ou lenta, o E2 lento e a transformação que falha (`transformacao-falhou`, sem detalhes internos, base anterior mantida) per FR-005 e research R9 (partial)
- [X] T024 Em `P/tests/integration/test_api_cargas.py`, um teste com o serviço em `transformacao="polars"`: a carga conclui, `/v1/base` e `ultima_carga` trazem `polars`, e `/metrics` traz `indicadores_cvm_cargas_total{transformacao="polars"}` e as etapas com o mesmo rótulo per FR-006 (partial)
