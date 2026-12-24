---
description: "Lista de tarefas do R1 — Embeddings abertos e comerciais na busca"
---

# Tasks: R1 — Embeddings abertos e comerciais na busca

**Input**: documentos de design em `specs/015-rag-embeddings/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [quickstart.md](quickstart.md)

**Tests**: incluídos, por exigência da constituição (princípio IV), da FR-013 e do SC-007. Em cada história:
1. escreva os testes e confirme que falham;
2. implemente;
3. rode a suíte inteira.

**Organization**: tarefas agrupadas por história de usuário.

- **Board (projeto 6):** cada fase tem uma issue mãe, e cada tarefa é uma sub-issue nativa dela, com o campo Priority:
  - setup, fundação, US1 e US2: P0;
  - US3 e fechamento: P1.

  A tabela "Board", no fim deste arquivo, traz os números.
- **Commits:** um por tarefa, com `Refs #<sub-issue>`. Feche a sub-issue logo depois do commit. A issue mãe vai para "In progress" quando a fase começa.
- **PRs:** um por história, aberto só com a aprovação do usuário, com `Closes #<mãe>`. Setup, fundação e US1 vão no primeiro PR.
- **Sem atribuição:** nenhum commit, PR, issue ou comentário leva atribuição ao Claude.

**Regras que valem em todas as tarefas:**
- **Orçamento:**
  - nenhuma chamada paga fora do `rag-trilha indexar` com `fornecedor: openrouter`, que respeita o teto de US$ 0,10 por indexação e o total de US$ 2,00;
  - o gasto do R1 fica abaixo de US$ 0,50 (SC-004);
  - explorar a API à mão também gasta, então fica de fora.
- **Segredos:** a `OPENROUTER_API_KEY` só vem do `.env`. Nunca aparece em argumento, índice, rodada, registro ou mensagem de erro (Constituição IX).
- **A régua do R0 não muda:** conjunto, corpus, trecho e busca são os do R0 (FR-003). Mudar qualquer um deles é parar e perguntar.
- **Parada para quem estuda:** a aprovação da lista de modelos e do gasto (T013). O `/speckit-implement` para nela e espera.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente).
- **[Story]**: história de usuário da spec (US1 a US3).

## Path Conventions

- `P/` = `experiments/python/rag-trilha/`
- `S/` = `specs/015-rag-embeddings/`
- `R0/` = `specs/014-rag-conjunto-avaliacao/`

---

## Phase 1: Setup

**Purpose**: o board.

- [x] T001 Puxar as issues do R1 (tabela "Board").
  - Atribuir a issue mãe de "Setup, fundação e US1" ao usuário.
  - No projeto 6, preencher o Status "In progress" e a Start date do dia.
  - Se algum passo falhar, pare e avise o usuário.

---

## Phase 2: Fundação (formato por modelo e índice guardado)

**Purpose**: o índice com estado e medidas, e a prova de que a régua do R0 não mudou. Bloqueia todas as histórias.

- [x] T002 [P] Testes em `P/tests/unit/test_formatos.py` e `P/tests/unit/test_indice.py`:
  - **formato** (research R3; data-model "Configuração"):
    - `{texto}` é trocado pela pergunta ou pelo trecho, e nada mais é interpretado;
    - sem `formato`, vale `{texto}` nos dois;
    - um formato sem `{texto}` é recusado com a mensagem do contrato;
  - **índice** (research R4 e R5; `S/contracts/indice.schema.json`):
    - `indexar` grava `trechos.npz`, `perguntas.npz` e `indice.json` em `dados/vetores/<modelo>/<versao>/` e copia o `indice.json` para `indices/<modelo>.json`;
    - o `indice.json` valida contra o schema, e o schema copiado para o pacote é igual ao do contrato;
    - a chave do vetor é o SHA-256 do texto formatado: mudar o formato invalida os vetores;
    - um índice `completo` com o mesmo formato não é refeito, e `--refazer` força;
    - a latência da pergunta é medida uma pergunta por vez, com p50 e p95;
    - `rodar` recusa um índice ausente, incompleto ou de outro formato (saída 2, mensagens do contrato);
    - `rodar` não vetoriza nada: usa as perguntas do índice (o embedding falso conta zero textos vetorizados);
    - o `rodada.json` traz o `indice` usado.
- [x] T003 Implementar o formato e o índice em `P/src/rag_trilha/embeddings.py` e `P/src/rag_trilha/rodada.py`:
  - o formato lido da configuração;
  - o índice com estado, medidas e cópia versionada;
  - a medição de memória, tempo, tamanho do modelo e trechos cortados pelo tokenizador nos locais;
  - a rodada sobre o índice guardado.

  O schema vai para `P/src/rag_trilha/esquemas/indice.schema.json`. O cache antigo do R0 (`dados/vetores/<modelo>/<versao>.npz`) deixa de ser lido, e o BGE-M3 é reindexado na T005. Rode a suíte inteira.
- [x] T004 Estender `indexar` e `rodar` em `P/src/rag_trilha/__main__.py`:
  - `indexar --refazer`;
  - as recusas novas de `S/contracts/cli.md`;
  - a saída de `indexar` com as medidas.

  Atualizar `P/README.md` (comandos e formato).
- [x] T005 **A régua não mudou** (verificação real, sem custo):
  - criar `P/configuracoes/r1-bge-m3.yaml`, igual à busca do `r0-ponto-de-partida`;
  - `rag-trilha indexar r1-bge-m3`, depois `rodar r1-bge-m3 --so-busca` duas vezes;
  - `comparar` com `2026-12-23-191149-r0-ponto-de-partida`.

  Feita; refeita depois de vetorizar cada texto distinto uma vez só (aprovado por quem estuda): 59 empates, sanções 6/39 nas duas. Esperado: 59 empates e o recall@30 de 0,474. Se diferir, pare e avise o usuário. Registrar em `S/verificacao-real-<data>.md` as medidas do índice do BGE-M3.

**Checkpoint**: o índice novo reproduz o R0.

---

## Phase 3: User Story 1 — Modelos comparados na busca (Priority: P1) 🎯 MVP

**Goal**: os abertos medidos e comparados com o BGE-M3, com o teste pareado e as sanções.

**Independent Test**: `comparar` entre a rodada do BGE-M3 e a de outro modelo mostra ganhou, perdeu e empatou por tipo, o teste do sinal, o intervalo e as sanções.

- [x] T006 [P] [US1] Testes em `P/tests/unit/test_estatistica.py`, `P/tests/unit/test_metricas.py` e `P/tests/unit/test_comparacao.py`:
  - **teste do sinal** exato e bilateral, conferido à mão:
    - 8 ganhos e 2 perdas dão p = 0,109;
    - 9 e 1 dão p = 0,021;
    - empates não contam;
    - sem ganhos nem perdas, p = 1 e "não passa do acaso";
  - **bootstrap pareado:**
    - é determinístico pela semente;
    - o intervalo contém a diferença média em dados sintéticos;
    - diferença zero dá um intervalo em torno de zero;
  - **sanções** (research R8): o recall@30 agregado dos essenciais com `_dpg` e dos demais, num exemplo de duas perguntas feito à mão;
  - **comparação:** traz `teste_sinal`, `bootstrap` e `sancoes` A → B, e a saída formatada os mostra.
- [x] T007 [US1] Implementar:
  - `P/src/rag_trilha/estatistica.py`, com `math.comb` e `numpy`, sem dependência nova;
  - as sanções em `P/src/rag_trilha/metricas.py` e em `rodada.py` (`metricas.total.sancoes` e `outros`);
  - o teste e as sanções em `P/src/rag_trilha/comparacao.py`.

  Atualizar `R0/contracts/rodada.schema.json` com os campos novos. Rode a suíte inteira.
- [x] T008 [P] [US1] Criar `P/configuracoes/r1-e5-large.yaml` e `P/configuracoes/r1-arctic-l-v2.yaml`, com os formatos do research R3. Conferir no lock que o `sentence-transformers` e o `transformers` atendem ao Arctic Embed. Se não atender, atualizar o lock e rodar a suíte; se o PyTorch mudar com isso, pare e avise o usuário.
- [x] T009 [US1] **Verificação real dos abertos** (sem custo):
  - `indexar` e `rodar --so-busca` duas vezes para o e5 e o Arctic Embed;
  - `comparar` cada um com o BGE-M3 da T005.

  Registrar em `S/verificacao-real-<data>.md`:
  - por modelo: tempo, memória, dimensão, espaço, trechos cortados e latência da pergunta;
  - as métricas por tipo, o teste e as sanções;
  - se as duas rodadas de cada modelo batem (SC-002).

  Um modelo que passar de 30 min ou de memória fica registrado como inviável (SC-003).

**Checkpoint**: US1 completa. Parar para o usuário aprovar o PR de setup, fundação e US1.

---

## Phase 4: User Story 2 — O custo de cada modelo e os comerciais (Priority: P1)

**Goal**: o adaptador do OpenRouter com custo e teto, e os comerciais medidos.

**Independent Test**: com o `respx`, `indexar` uma configuração `openrouter` grava um índice completo, lança o custo no orçamento e `rodar` funciona sem rede.

- [x] T010 [P] [US2] Testes em `P/tests/unit/test_openrouter.py`, com o `respx`:
  - **a chamada:**
    - o corpo é `{"model", "input": [...]}` com lotes de 64;
    - a ordem dos vetores segue a do `input`, mesmo que a resposta venha com `index` fora de ordem;
    - os vetores são normalizados;
  - **o custo:** com `usage.cost`, fonte "provedor"; sem ele, pelos `usage.prompt_tokens` e pelo preço da configuração, fonte "estimado";
  - **erros:**
    - 4xx, 5xx, prazo e JSON sem `data` dão `ErroModelo`, saída 3;
    - a mensagem não traz a chave, nem quando o provedor a devolve no corpo;
  - **teto:** atingido antes de um lote, nenhuma chamada sai, o índice fica `incompleto` com o motivo e o gasto dos lotes anteriores vai para o orçamento;
  - **configuração:** sem chave, saída 2 com `defina OPENROUTER_API_KEY no .env`; sem `preco` ou sem `teto_por_indexacao_usd`, saída 2.
- [x] T011 [US2] Implementar `P/src/rag_trilha/openrouter.py`:
  - `httpx` com o prazo de `RAG_TRILHA_PRAZO_MODELO_S`;
  - o pior caso de cada lote (caracteres ÷ 3 × preço);
  - `TetoDaRodada` e `Orcamento` do R0 aplicados à indexação, com o lançamento `indexacao:<modelo>:<data>`;
  - no índice comercial: tokens, custo, fonte e `custo_mil_perguntas_usd`.

  Ligar ao `criar_embedding` pelo `fornecedor`. Rode a suíte inteira.
- [x] T012 [US2] Teste de ponta a ponta em `P/tests/integration/test_indexar_comercial.py`, com o `respx`:
  - `indexar` uma configuração `openrouter` grava o índice completo e o lançamento;
  - `rodar --so-busca` funciona com a rede bloqueada e sem nova chamada;
  - a chave não aparece em nenhum arquivo gravado.
- [x] T013 [US2] **Parada para quem estuda: aprovar os modelos e o gasto.**
  - Criar `P/configuracoes/r1-openai-3-large.yaml` e `P/configuracoes/r1-gemini-2.yaml`, e o opcional `r1-voyage-4-large.yaml`. Todos com o preço do catálogo do OpenRouter na data e `teto_por_indexacao_usd: 0.10`.
  - Reconferir no catálogo (`/api/v1/embeddings/models`) que os modelos continuam lá, com os preços.
  - Apresentar ao usuário a lista, os preços e a estimativa de gasto (research R6), e esperar a aprovação. Ele pode tirar ou trocar modelos.
- [x] T014 [US2] **Verificação real dos comerciais** (gasto real, dentro dos tetos):
  - `orcamento`; `indexar` de cada configuração aprovada; `orcamento`; `rodar --so-busca` duas vezes por modelo; `comparar` com o BGE-M3;
  - conferir:
    - a dimensão de cada modelo;
    - se o `usage.cost` veio;
    - se o tipo de entrada fez falta (research R2);
  - prova da trava sem gasto: uma cópia da configuração com teto de US$ 0,00001 deixa o índice `incompleto` antes do primeiro lote.

  Registrar em `S/verificacao-real-<data>.md`.

**Checkpoint**: US2 completa. Parar para o usuário aprovar o PR da US2.

---

## Phase 5: User Story 3 — Hipótese conferida (Priority: P2)

**Goal**: a tabela lado a lado e o veredito de cada item da hipótese.

**Independent Test**: `rag-trilha tabela` com as rodadas de todos os modelos dá uma linha por modelo, com a busca por tipo, as sanções e o custo.

- [x] T015 [P] [US3] Testes em `P/tests/unit/test_tabela.py`:
  - uma linha por rodada, na ordem dada, com o modelo, o recall@30 total e por tipo, o nDCG@10, as sanções e as medidas do `indices/<modelo>.json`;
  - um índice ausente deixa as medidas como "—", sem falhar;
  - `--saida` grava o markdown;
  - sai em menos de 1 minuto sem modelo (SC-005).
- [x] T016 [US3] Implementar `P/src/rag_trilha/tabela.py` e o comando `tabela` em `__main__.py`. Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T017 [US3] Gerar `S/tabela.md` com as rodadas de todos os modelos medidos.

**Checkpoint**: US3 completa. Parar para o usuário aprovar o PR da US3.

---

## Phase 6: Fechamento

- [x] T018 [P] Percorrer o [quickstart.md](quickstart.md) e corrigir o que divergir em `P/README.md` ou no quickstart.
- [x] T019 [P] Conferir o SC-007: `uv run pytest` com a rede bloqueada, sem carregar modelo real (a trava do `conftest.py` do R0).
- [x] T020 Escrever `S/RESULTS.md` no modelo `docs/templates/RESULTS.md`:
  - a resposta à pergunta do experimento;
  - a tabela;
  - o veredito de cada item da hipótese, com o número que o decide (SC-006);
  - o recall das sanções contra o teto de 0,781;
  - o custo e o orçamento;
  - os SC-001 a SC-007, um a um;
  - as limitações;
  - o modelo escolhido para os passos seguintes, com o motivo.
- [x] T021 Atualizar:
  - `docs/trilha-rag.md`: o R1 feito, os números, a hipótese conferida, o modelo escolhido e a discussão do R2 aberta (FR-015);
  - a seção 8 de `docs/trilha-de-estudo.md`;
  - `docs/roteiro.md`;
  - o "Diário por experimento" de `docs/system-design.md`.

  Uma ADR só se surgir decisão que valha para o produto.
- [ ] T022 Rodar `/speckit-converge` e repetir implement e converge até `Converged`.

---

## Dependencies & Execution Order

- **Setup e fundação** (fases 1 e 2) bloqueiam tudo. A T005 prova a régua antes de qualquer modelo novo.
- **US1** (fase 3) depende da fundação.
- **US2** (fase 4) depende da US1, que traz a comparação com o teste e as sanções. A T013 para para quem estuda.
- **US3** (fase 5) depende das rodadas da US1 e da US2.
- **Fechamento** (fase 6) depende de todas.

**Dentro das histórias:**
- primeiro os testes, falhando; depois a implementação;
- `P/src/rag_trilha/__main__.py` é editado em sequência (T004, T011, T016), e `rodada.py` também (T003, T007).

**Paralelo:**
- T002 com a T006: arquivos de teste diferentes, se a fundação e a US1 andarem juntas;
- T008 com a T007;
- T010 com a T009;
- T015 com a T014;
- T018 com a T019.

## Implementation Strategy

1. **Setup, fundação e US1** (T001 a T009): os abertos medidos, sem gasto. Primeiro PR.
2. **US2** (T010 a T014): os comerciais, com a parada da T013. Segundo PR.
3. **US3 e fechamento** (T015 a T022): a hipótese conferida. Um PR para a US3 e outro para o fechamento.

**Timebox:** 2 sessões curtas. Se apertar, saem nesta ordem:
- o opcional da T013 (Voyage);
- depois o Gemini.

O corte vai para o `RESULTS.md`.

## Board

Issues criadas em 2026-12-23, no projeto 6, com as labels `agentic` e `R1`. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup, fundação e US1 (modelos abertos) | #440 | T001 #441, T002 #442, T003 #443, T004 #444, T005 #445, T006 #446, T007 #447, T008 #448, T009 #449 |
| US2 (custo e comerciais) | #450 | T010 #451, T011 #452, T012 #453, T013 #454, T014 #455 |
| US3 (hipótese conferida) | #456 | T015 #457, T016 #458, T017 #459 |
| Fechamento | #460 | T018 #461, T019 #462, T020 #463, T021 #464, T022 #465 |

## Phase 7: Convergence

- [x] T023 Registrar em cada rodada a latência p50/p95 da vetorização da pergunta e o custo por mil perguntas do índice usado (`rodada.indice`), com o `R0/contracts/rodada.schema.json` e os testes atualizados, per FR-007 (partial)
- [x] T024 Registrar nos índices comerciais o limite de tokens do modelo (da configuração, conferido no catálogo) e os trechos que passariam dele pelo pior caso de caracteres ÷ 3, per FR-006 (partial)
