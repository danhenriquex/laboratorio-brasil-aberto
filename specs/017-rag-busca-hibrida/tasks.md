---
description: "Lista de tarefas do R3 — Busca densa, esparsa e híbrida"
---

# Tasks: R3 — Busca densa, esparsa e híbrida

**Input**: documentos de design em `specs/017-rag-busca-hibrida/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [quickstart.md](quickstart.md)

**Tests**: incluídos, por exigência da constituição (princípio IV), da FR-012 e do SC-007. Em cada história:
1. escreva os testes e confirme que falham;
2. implemente;
3. rode a suíte inteira.

**Organization**: tarefas agrupadas por história de usuário.

- **Board (projeto 6):** cada fase tem uma issue mãe, e cada tarefa é uma sub-issue nativa dela, com o campo Priority:
  - setup, fundação, US1 e US2: P0;
  - opcionais, US3 e fechamento: P1.

  A tabela "Board", no fim deste arquivo, traz os números.
- **Commits:** um por tarefa, com `Refs #<sub-issue>`. Feche a sub-issue logo depois do commit. A issue mãe vai para "In progress" quando a fase começa.
- **PRs:** um por fase, aberto só com a aprovação do usuário, com `Closes #<mãe>`.
- **Sem atribuição:** nenhum commit, PR, issue ou comentário leva atribuição ao Claude.

**Regras que valem em todas as tarefas:**
- **Sem gasto:** o R3 não chama modelo pago (FR-010). A densa e a híbrida leem os vetores guardados no R1, e a esparsa roda local. Se alguma tarefa parecer pedir uma chamada, pare e avise o usuário.
- **Segredos:** a `OPENROUTER_API_KEY` só vem do `.env`. Nunca aparece em argumento, índice, rodada, registro ou mensagem de erro (Constituição IX).
- **A régua do R2 não muda:** o conjunto, o corpus, o embedding, a divisão e a entrega são os do R2. Só a busca muda.
- **Nada ajustado no conjunto:** `k1 = 1,2`, `b = 0,75`, o preparo `portugues` e `k_rrf = 60` estão fixados no plano. Mudar qualquer um para melhorar o número é parar e perguntar.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente).
- **[Story]**: história de usuário da spec (US1 a US3).

## Path Conventions

- `P/` = `experiments/python/rag-trilha/`
- `S/` = `specs/017-rag-busca-hibrida/`
- `R2/` = `specs/016-rag-divisao/`
- `R0/` = `specs/014-rag-conjunto-avaliacao/`

---

## Phase 1: Setup

**Purpose**: o board.

- [x] T001 Puxar as issues do R3 (tabela "Board").
  - Atribuir a issue mãe de "Setup, fundação e US1" ao usuário.
  - No projeto 6, preencher o Status "In progress" e a Start date do dia.
  - Se algum passo falhar, pare e avise o usuário.

---

## Phase 2: Fundação (a busca na configuração e a comparação com 2.000 caracteres)

**Purpose**: a configuração aceita os três tipos de busca, a comparação usa a medida principal do R3, e a régua do R2 é reproduzida. Bloqueia todas as histórias.

- [x] T002 [P] Testes em `P/tests/unit/test_busca_config.py` e `P/tests/unit/test_comparacao.py` (data-model "Configuração" e "Comparação e tabela"; `S/contracts/cli.md`):
  - **configuração:** o texto `densa_exata` é o mesmo que `{tipo: densa}`; os blocos da esparsa e da híbrida são lidos com `preparo`, `k1`, `b`, `k_rrf` e a divisão da esparsa; tipo desconhecido, `preparo` diferente de `portugues`, `k1` ≤ 0, `b` fora de 0 a 1 e `k_rrf` ≤ 0 são recusados com as mensagens do contrato; a esparsa não exige o bloco `embedding`, e a densa e a híbrida exigem;
  - **comparação:** o teste do sinal e o bootstrap com 2.000 e com 4.000 caracteres, nessa ordem; a saída do `comparar` traz as duas frases, com o número formatado como no R2; rodadas do R2, que já registram os dois orçamentos, comparam sem mudança.
- [x] T003 Implementar a leitura da busca (em `P/src/rag_trilha/rodada.py` ou num módulo `busca_config.py`, conforme couber) e a comparação com os dois orçamentos em `P/src/rag_trilha/comparacao.py`. Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T004 **A régua não mudou** (verificação real, sem custo):
  - `rag-trilha rodar r2-pequeno-grande --so-busca`;
  - `comparar` com `2026-12-24-143222-r2-pequeno-grande`.

  Esperado: 59 empates, 0,754 com 2.000 caracteres e 0,939 com 4.000 (SC-002). Se diferir, pare e avise o usuário. Registrar em `S/verificacao-real-<data>.md`.

**Checkpoint**: a configuração lê as buscas novas, e a densa reproduz o R2.

---

## Phase 3: User Story 1 — Esparsa contra densa (Priority: P1) 🎯 MVP

**Goal**: o BM25 sobre o dispositivo e sobre o artigo, medido e comparado com a densa.

**Independent Test**: `comparar` entre a densa e a esparsa sobre o artigo mostra ganhou, perdeu e empatou por tipo, o teste do sinal e o bootstrap com 2.000 e 4.000 caracteres, e as sanções.

- [x] T005 [P] [US1] Testes em `P/tests/unit/test_esparsa.py` (research R2, R3 e R6; `S/contracts/indice-esparso.schema.json`):
  - **preparo:** minúsculas; palavras por `\w+`; "art. 165-A" dá `art`, `165` e `a`, e o `a` sai como palavra vazia; os números ficam; o plural e o singular dão o mesmo radical; o mesmo preparo para o trecho e para a pergunta;
  - **BM25:** a nota de três trechos pequenos bate com uma conta feita à mão (IDF do Lucene, `k1 = 1,2`, `b = 0,75`), até a sexta casa; a palavra repetida na pergunta conta a cada repetição; o trecho mais longo, com a mesma frequência, fica abaixo;
  - **ordem:** todos os trechos são ordenados; empate de nota vai para a ordem no corpus; os de nota zero vão para o fim, na ordem do corpus; a pergunta sem nenhuma palavra do corpus é marcada;
  - **índice:** o nome `<divisão>--portugues-k1-1.2-b-0.75`; gravar em `dados/esparso/<versao>/<nome>/` e copiar o `indice.json` para `indices/esparso--<nome>.json`; o `indice.json` valida contra o schema e registra a versão do `snowballstemmer`; carregar devolve o mesmo índice; o índice com outros ids ou outros resumos dos textos é recusado; mudar `k1` ou `b` dá outro nome, sem sobrescrever.
- [x] T006 [US1] Implementar `P/src/rag_trilha/esparsa.py` (o preparo, o BM25 em NumPy sobre as listas invertidas e o índice esparso):
  - acrescentar o `snowballstemmer` com `uv add` e conferir a versão e a licença;
  - copiar a lista de palavras vazias portuguesa do Snowball para `P/src/rag_trilha/dados/portugues.stop`, com a fonte, a data e o número de palavras no cabeçalho;
  - copiar o schema para `P/src/rag_trilha/esquemas/indice-esparso.schema.json`.

  Rode a suíte inteira.
- [x] T007 [P] [US1] Testes em `P/tests/integration/test_rodada_hibrida.py` (research R5; data-model "Rodada"), com um corpus pequeno de teste:
  - `indexar` com a esparsa monta o índice local, sem lançamento no `orcamento.json` e sem tocar o embedding;
  - `rodar --so-busca` com a esparsa sobre o dispositivo entrega os artigos na ordem do primeiro dispositivo achado; com a esparsa sobre o artigo, na ordem da esparsa; as métricas são as do R2;
  - o `rodada.json` traz `indice.busca`, `indice.esparsa`, `latencia_busca_ms` (que já existe) e `perguntas_sem_termo`, e valida no `R0/contracts/rodada.schema.json` com os campos novos opcionais, sem invalidar as rodadas do R0 ao R2;
  - recusas: a esparsa sem `--so-busca`; o índice esparso ausente, incompleto ou de outra divisão;
  - a trava do R0 continua: nenhum modelo carregado, nenhuma rede.
- [x] T008 [US1] Ligar a esparsa ao `indexar` e ao `rodar` em `P/src/rag_trilha/__main__.py` e `P/src/rag_trilha/rodada.py`, com o tempo de busca e as perguntas sem palavra. Acrescentar os campos ao `R0/contracts/rodada.schema.json`. Criar `P/configuracoes/r3-esparsa-dispositivo.yaml` e `P/configuracoes/r3-esparsa-artigo.yaml`. Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T009 [US1] **Verificação real das esparsas** (sem custo):
  - `indexar` das duas, com o tempo, as palavras distintas e o tamanho;
  - `rodar --so-busca` duas vezes cada (SC-003);
  - `comparar` cada uma com a densa da T004, e a esparsa sobre o dispositivo com a sobre o artigo;
  - `orcamento`, que não pode ter mudado.

  Registrar em `S/verificacao-real-<data>.md` e **escolher a esparsa da híbrida**: a de maior recall com 2.000 caracteres, registrada antes de rodar a híbrida.

**Checkpoint**: US1 completa. Parar para o usuário aprovar o PR de setup, fundação e US1.

---

## Phase 4: User Story 2 — Híbrida com RRF (Priority: P1)

**Goal**: a densa e a melhor esparsa fundidas pela posição, medidas contra cada uma.

**Independent Test**: `comparar` entre a densa e a híbrida mostra o teste do sinal e o bootstrap com 2.000 caracteres, ao lado do de 4.000 e do recall@30.

- [x] T010 [P] [US2] Testes em `P/tests/unit/test_fusao.py` e `P/tests/integration/test_rodada_hibrida.py` (research R4):
  - **artigos na ordem do primeiro achado:** uma lista de dispositivos vira a lista de artigos, cada artigo na posição do seu primeiro dispositivo; uma lista de artigos fica igual;
  - **RRF:** a nota é a soma de `1 / (k + posição)`, com a posição a partir de 1, conferida à mão com k = 60; um artigo que só está numa lista soma só ela; da esparsa entram só os artigos com nota maior que zero; empate pela ordem no corpus;
  - **rodada:** a híbrida lê o índice denso e o esparso, funde e entrega os artigos; registra as duas buscas, a unidade de cada uma e o `k_rrf`; recusa a densa sem `entrega: artigo` e o índice denso ausente, com as mensagens do contrato;
  - a pergunta sem palavra do corpus é decidida só pela densa.
- [x] T011 [US2] Implementar `P/src/rag_trilha/fusao.py` e a híbrida em `P/src/rag_trilha/rodada.py`. Criar `P/configuracoes/r3-hibrida.yaml` com a esparsa escolhida na T009. Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T012 [US2] **Verificação real da híbrida** (sem custo):
  - `rodar r3-hibrida --so-busca` duas vezes (SC-003);
  - `comparar` com a densa da T004 e com a esparsa escolhida.

  Registrar em `S/verificacao-real-<data>.md`, com o tempo de busca de cada uma.

**Checkpoint**: US2 completa. Parar para o usuário aprovar o PR da US2.

---

## Phase 5: Opcionais (FR-004)

**Goal**: a unidade da esparsa na fusão e a sensibilidade ao k, sem escolher nada pelo resultado.

- [x] T013 Criar `P/configuracoes/r3-hibrida-outra.yaml` (a híbrida com a outra esparsa), `r3-hibrida-k10.yaml` e `r3-hibrida-k100.yaml`. Rodar cada uma duas vezes e comparar com a `r3-hibrida`. Registrar em `S/verificacao-real-<data>.md`. O k da híbrida principal continua 60, qualquer que seja o resultado.

**Checkpoint**: parar para o usuário aprovar o PR das opcionais.

---

## Phase 6: User Story 3 — Hipótese conferida (Priority: P2)

**Goal**: a tabela, o número do artigo citado e o JSON consolidado da trilha.

**Independent Test**: `tabela` com as rodadas do R3 gera uma linha por busca com o recall com 2.000 e 4.000 caracteres por tipo e o tempo de busca; `resumo` gera o JSON da trilha, que valida contra o schema.

- [x] T014 [P] [US3] Testes em `P/tests/unit/test_tabela.py`: as colunas `busca` (densa, esparsa ou híbrida, com a unidade da esparsa), `recall com 2.000 caracteres` e `busca p50`; a rodada do R1 e do R2 sem esses campos mostra `densa` e traço no tempo; a esparsa mostra traço no modelo, no custo e na coluna `pergunta p50`.
- [x] T015 [US3] Implementar as colunas em `P/src/rag_trilha/tabela.py`. Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T016 [P] [US3] Testes do resumo da trilha em `P/tests/unit/test_resumo.py`, com um contrato novo em `S/contracts/trilha.schema.json`:
  - o `rag-trilha resumo` lê a lista de rodadas de referência de `P/referencias.yaml` (passo, papel, rodada) e grava um JSON só;
  - para cada rodada: o passo (R0 a R3), o papel ("ponto de partida", "escolhido", "comparada"), a configuração resumida (embedding, divisão, entrega, busca), as métricas no total e por tipo (recall@5, @10 e @30, MRR, nDCG@10, o recall com 2.000, 4.000 e 8.000 caracteres quando houver, a citação exata, as sanções), o tempo de busca e o custo do índice;
  - para cada passo: a pergunta, a hipótese e o veredito de cada item, lidos de um bloco do `referencias.yaml`, e o link do `RESULTS.md`;
  - o gasto acumulado do `orcamento.json`;
  - campo ausente numa rodada antiga sai como `null`, e o JSON valida contra o schema;
  - nenhum texto de pergunta do conjunto vai para o JSON sem o id (o conjunto é do laboratório, mas o resumo fica pequeno e estável).
- [x] T017 [US3] Implementar `P/src/rag_trilha/resumo.py` e o comando `resumo`. Escrever `P/referencias.yaml` com as rodadas de referência do R0 ao R3 e as hipóteses dos `RESULTS.md`. Gerar `docs/dados/trilha-rag.json`. Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T018 [US3] O artigo citado (research R8): para as 17 perguntas que citam um artigo, conferir em cada rodada se o artigo citado entra nos entregues com 2.000 caracteres. Registrar a conta e o resultado em `S/verificacao-real-<data>.md`.
- [x] T019 [US3] Gerar `S/tabela.md` com as rodadas de todas as buscas e a comparação de cada uma com a densa, com 2.000 e 4.000 caracteres.

**Checkpoint**: US3 completa. Parar para o usuário aprovar o PR da US3.

---

## Phase 7: Fechamento

- [x] T020 [P] Percorrer o [quickstart.md](quickstart.md) e corrigir o que divergir em `P/README.md` ou no quickstart.
- [x] T021 [P] Conferir o SC-007: `uv run pytest` com a rede bloqueada, sem carregar modelo real (a trava do `conftest.py` do R0).
- [x] T022 Escrever `S/RESULTS.md` no modelo `docs/templates/RESULTS.md`:
  - a resposta à pergunta do experimento;
  - a tabela;
  - o veredito de cada item da hipótese, com o número que o decide (SC-006);
  - o artigo citado nas 17 perguntas;
  - o tempo de busca e o tamanho do índice de cada busca, para o S1;
  - o custo (nenhum) e o orçamento;
  - os SC-001 a SC-007, um a um;
  - as limitações, incluindo a escolha da esparsa da híbrida pelo mesmo conjunto;
  - a busca escolhida para os passos seguintes, com o motivo.

  Depois, atualizar o bloco do R3 no `P/referencias.yaml` com o veredito e gerar de novo o `docs/dados/trilha-rag.json`.
- [x] T023 Atualizar:
  - `docs/trilha-rag.md`: o R3 feito, os números, a hipótese conferida, a busca escolhida e a discussão do S1 aberta (FR-014), com o que o R3 deixa para ele (research R9);
  - a seção 8 de `docs/trilha-de-estudo.md`;
  - `docs/roteiro.md`;
  - o "Diário por experimento" de `docs/system-design.md`.

  Uma ADR só se surgir decisão que valha para o produto.
- [x] T024 Rodar `/speckit-converge` e repetir implement e converge até `Converged`.

---

## Dependencies & Execution Order

- **Setup e fundação** (fases 1 e 2) bloqueiam tudo. A T004 prova a régua antes das buscas novas.
- **US1** (fase 3) depende da fundação.
- **US2** (fase 4) depende da US1, porque a híbrida usa a esparsa escolhida na T009.
- **Opcionais** (fase 5) dependem da US2.
- **US3** (fase 6) depende das rodadas das fases 3 a 5. O resumo da trilha (T016 e T017) só depende das rodadas que já existem e pode começar antes.
- **Fechamento** (fase 7) depende de todas.

**Dentro das histórias:**
- primeiro os testes, falhando; depois a implementação;
- `rodada.py` é editado em sequência (T003, T008, T011).

**Paralelo:**
- T002 com o início da T005;
- T007 com a T006;
- T014 com a T016;
- T020 com a T021.

## Implementation Strategy

1. **Setup, fundação e US1** (T001 a T009): a régua provada e as duas esparsas medidas. Primeiro PR.
2. **US2** (T010 a T012): a híbrida. Segundo PR.
3. **Opcionais** (T013): terceiro PR, se couber.
4. **US3 e fechamento** (T014 a T024): a hipótese conferida e o JSON da trilha. Um PR para a US3 e outro para o fechamento.

**Timebox:** 2 sessões curtas. Se apertar, sai primeiro a fase 5, inteira. O corte vai para o `RESULTS.md`.

## Board

Issues criadas em 2026-12-24, no projeto 6, com as labels `agentic` e `R3`. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup, fundação e US1 (as esparsas) | #504 | T001 #505, T002 #506, T003 #507, T004 #508, T005 #509, T006 #510, T007 #511, T008 #512, T009 #513 |
| US2 (híbrida) | #514 | T010 #515, T011 #516, T012 #517 |
| Opcionais (outra esparsa e o k) | #518 | T013 #519 |
| US3 (hipótese conferida e JSON da trilha) | #520 | T014 #521, T015 #522, T016 #523, T017 #524, T018 #525, T019 #526 |
| Fechamento | #527 | T020 #528, T021 #529, T022 #530, T023 #531, T024 #532; convergência: T025 #537, T026 #538 |

## Phase 8: Convergence

- [x] T025 Recusar em `P/src/rag_trilha/esparsa.py` (`carregar_indice_esparso`) o índice esparso cujo `preparo` gravado no `indice.json` (radical e palavras vazias) difere do atual, com a mensagem de "não bate" e o teste em `P/tests/unit/test_esparsa.py` per FR-005 (partial)
- [x] T026 Mostrar na `rag-trilha tabela` o tamanho do índice esparso (`bytes_indice` de `indices/esparso--<nome>.json`) na coluna do tamanho do índice, com o teste em `P/tests/unit/test_tabela.py`, e gerar de novo `S/tabela.md` per FR-009 (partial)
