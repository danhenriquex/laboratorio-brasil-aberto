---
description: "Lista de tarefas do R2 — Divisão do texto na busca"
---

# Tasks: R2 — Divisão do texto na busca

**Input**: documentos de design em `specs/016-rag-divisao/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [quickstart.md](quickstart.md)

**Tests**: incluídos, por exigência da constituição (princípio IV), da FR-013 e do SC-007. Em cada história:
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
- **Orçamento:**
  - nenhuma chamada paga fora do `rag-trilha indexar` com `fornecedor: openrouter`, que respeita o teto de US$ 0,10 por indexação e o total de US$ 2,00;
  - o gasto do R2 fica abaixo de US$ 0,20 (SC-004), com a estimativa perto de US$ 0,04 (research R6);
  - explorar a API à mão também gasta, então fica de fora.
- **Segredos:** a `OPENROUTER_API_KEY` só vem do `.env`. Nunca aparece em argumento, índice, rodada, registro ou mensagem de erro (Constituição IX).
- **A régua do R1 não muda:** conjunto, corpus, modelo, formato e busca são os do R1 (FR-004). Só a divisão muda. Mudar qualquer outra coisa é parar e perguntar.
- **Sem parada para aprovar o gasto:** a lista de divisões e a estimativa foram aprovadas com o plano. Se uma indexação real for estimar mais de US$ 0,05, pare e avise o usuário antes.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente).
- **[Story]**: história de usuário da spec (US1 a US3).

## Path Conventions

- `P/` = `experiments/python/rag-trilha/`
- `S/` = `specs/016-rag-divisao/`
- `R1/` = `specs/015-rag-embeddings/`
- `R0/` = `specs/014-rag-conjunto-avaliacao/`

---

## Phase 1: Setup

**Purpose**: o board.

- [x] T001 Puxar as issues do R2 (tabela "Board").
  - Atribuir a issue mãe de "Setup, fundação e US1" ao usuário.
  - No projeto 6, preencher o Status "In progress" e a Start date do dia.
  - Se algum passo falhar, pare e avise o usuário.

---

## Phase 2: Fundação (divisão e métricas sobre a cobertura)

**Purpose**: a divisão como módulo, as métricas contando os dispositivos cobertos e a prova de que a régua do R1 não mudou. Bloqueia todas as histórias.

- [x] T002 [P] Testes em `P/tests/unit/test_divisao.py` (research R1 e R2; data-model "Configuração" e "Trecho"), com um corpus pequeno de teste:
  - **configuração:** o texto `dispositivo` é o mesmo que `{divisao: dispositivo}`; regra desconhecida, parâmetro faltando, `sobreposicao` maior ou igual a `palavras` e `trechos` fora de 1 a N são recusados com as mensagens de `S/contracts/cli.md`;
  - **nome:** `dispositivo`, `artigo`, `tamanho_fixo-110-22`, `semantica-364`;
  - **dispositivo:** um trecho por dispositivo com texto, com o id, o texto e a ordem do corpus, cobrindo só ele, inteiro;
  - **artigo:** um trecho por artigo com os dispositivos na ordem, separados por quebra de linha, começando pelo caput ("Art. N."); cobre todos, inteiros; artigos com letra (`art10-1`) ficam separados do `art10`; revogados e vetados não entram;
  - **tamanho fixo:** janelas de `palavras` com passo `palavras − sobreposicao` sobre o texto corrido, na ordem; a última janela pega o fim do corpus; a cobertura marca `inteiro` só quando todas as palavras do dispositivo estão na janela; um dispositivo maior que a janela aparece em mais de uma, como `parte`; ids `fixo-0000` em diante;
  - a divisão é determinística: duas chamadas dão os mesmos trechos.
- [x] T003 [P] Testes em `P/tests/unit/test_metricas_cobertura.py` (research R3), com rankings feitos à mão:
  - a expansão põe cada dispositivo na posição, em trechos, do primeiro trecho que o cobre, e conta uma vez só quem aparece em dois trechos (sobreposição);
  - recall@5, @10 e @30 contam os essenciais cobertos pelos k primeiros trechos;
  - o MRR usa a posição do primeiro trecho que cobre um essencial;
  - o nDCG@10 usa, por trecho, o maior nível entre os dispositivos relevantes cobertos pela primeira vez, e fica entre 0 e 1 mesmo com um artigo de vários relevantes na primeira posição;
  - **na divisão por dispositivo**, as cinco métricas dão exatamente o mesmo que as do R0 para o mesmo ranking;
  - sanções e demais (R1) contados sobre a cobertura.
- [x] T004 Implementar `P/src/rag_trilha/divisao.py` (Divisao, Trecho com `cobre`, as regras `dispositivo`, `artigo` e `tamanho_fixo`, o nome e a leitura da configuração) e as métricas sobre a cobertura em `P/src/rag_trilha/metricas.py`. A `semantica` fica para a T015. Rode a suíte inteira.
- [x] T005 Ligar a divisão à rodada em `P/src/rag_trilha/rodada.py`:
  - a rodada pega os trechos da divisão da configuração e calcula as métricas sobre a cobertura;
  - `devolvidos` traz, por trecho, os dispositivos cobertos;
  - `configuracao.trecho` e `indice.divisao` no `rodada.json`, opcionais no `R0/contracts/rodada.schema.json`;
  - com `dispositivo`, o índice do R1 serve sem mudança.

  Atualizar `P/tests/integration/test_rodada_busca.py` com uma rodada por dispositivo pelo embedding falso, igual à de antes. Rode a suíte inteira.
- [x] T006 **A régua não mudou** (verificação real, sem custo):
  - `rag-trilha rodar r1-gemini-2 --so-busca`;
  - `comparar` com `2026-12-24-025228-r1-gemini-2`.

  Esperado: 59 empates, recall@30 0,753, nDCG@10 0,566 e sanções 12/39. Se diferir, pare e avise o usuário. Registrar em `S/verificacao-real-<data>.md`.

**Checkpoint**: as métricas sobre a cobertura reproduzem o R1.

---

## Phase 3: User Story 1 — Divisões comparadas na busca (Priority: P1) 🎯 MVP

**Goal**: o artigo inteiro e o tamanho fixo indexados, medidos e comparados com o dispositivo.

**Independent Test**: `comparar` entre a rodada do dispositivo e a do artigo mostra ganhou, perdeu e empatou por tipo, o teste do sinal, o intervalo e as sanções.

- [x] T007 [P] [US1] Testes em `P/tests/unit/test_indice_divisao.py` e `P/tests/integration/test_indexar_comercial.py` (research R7 e R8; `S/contracts/indice.schema.json`):
  - a divisão `dispositivo` grava e lê na pasta do R1; as outras em `dados/vetores/<modelo>/<versao>/divisoes/<nome>/`, com a cópia em `indices/<modelo>--<nome>.json`;
  - o `indice.json` traz `divisao`, `tamanho_trechos` e `perguntas_reaproveitadas`, valida contra o schema do R2, e o schema do pacote é igual ao do contrato do R2 (o teste que comparava com o do R1 passa a comparar com o do R2);
  - os vetores das perguntas são copiados do índice por dispositivo completo com o mesmo formato, sem vetorizar pergunta nenhuma (o embedding falso conta só os trechos); sem ele, ou com outro formato, as perguntas são vetorizadas;
  - o índice de uma divisão só vale para os mesmos ids e resumos dos textos; mudar um parâmetro dá outro nome e outra pasta, sem sobrescrever;
  - `rodar` recusa o índice ausente, incompleto ou de outra divisão, com o nome da divisão na mensagem;
  - no comercial, com o `respx`: o lançamento é `indexacao:<modelo>:<divisão>:<data>`, e a chave não aparece em nenhum arquivo gravado.
- [x] T008 [US1] Implementar em `P/src/rag_trilha/indice.py` e `P/src/rag_trilha/__main__.py`:
  - a divisão na pasta, no nome, na validade e no `indice.json`;
  - as perguntas reaproveitadas;
  - o tamanho dos trechos;
  - `indexar` e `rodar` com a divisão da configuração e as recusas novas de `S/contracts/cli.md`.

  Copiar o schema para `P/src/rag_trilha/esquemas/indice.schema.json`. Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T009 [US1] Criar `P/configuracoes/r2-artigo.yaml` e `P/configuracoes/r2-tamanho-fixo.yaml`, com o bloco `embedding` igual ao do `r1-gemini-2`. Conferir sem rede o número de trechos e o tamanho de cada divisão, e a estimativa de custo pelo pior caso (caracteres ÷ 3 × preço). Se alguma passar de US$ 0,05, pare e avise o usuário.
- [x] T010 [US1] **Verificação real do artigo e do tamanho fixo** (gasto real, perto de US$ 0,03):
  - `orcamento`; `indexar` das duas; `orcamento`;
  - `rodar --so-busca` duas vezes cada (SC-003);
  - `comparar` cada uma com a rodada do dispositivo da T006.

  Registrar em `S/verificacao-real-<data>.md`: o número de trechos, o tamanho, o custo, a fonte do custo e as perguntas reaproveitadas.

**Checkpoint**: US1 completa. Parar para o usuário aprovar o PR de setup, fundação e US1.

---

## Phase 4: User Story 2 — Contexto igualado e citação (Priority: P1)

**Goal**: o recall com o mesmo volume de texto entregue, o texto entregue e a citação exata, com o teste pareado no recall com 4.000 caracteres.

**Independent Test**: `comparar` entre o dispositivo e o artigo mostra o recall@30 e o recall com 4.000 caracteres lado a lado, com o teste do sinal e o bootstrap nos dois.

- [x] T011 [P] [US2] Testes em `P/tests/unit/test_metricas_cobertura.py`, `P/tests/unit/test_comparacao.py` e `P/tests/integration/test_rodada_busca.py` (research R4 e R5):
  - **orçamento:** os trechos entram na ordem enquanto a soma cabe; o primeiro que não cabe encerra a entrega, sem pular para um menor; um trecho maior que o orçamento na primeira posição entrega nada e dá recall zero; registra quantos trechos couberam;
  - o orçamento olha além dos 30 primeiros: 8.000 caracteres com dispositivos usa cerca de 60 trechos;
  - **texto entregue:** os caracteres dos 30 primeiros;
  - **citação exata:** a fração dos essenciais encontrados nos 30 cujo primeiro trecho cobre só ele, inteiro, e a média de dispositivos por achado; na divisão por dispositivo, 100%;
  - os agregados por tipo e no total, e os campos novos validando no `rodada.schema.json`, sem invalidar as rodadas do R0 e do R1;
  - **comparação:** `contexto_igualado` com o teste do sinal e o bootstrap no recall com 4.000 caracteres, e a saída formatada mostrando os dois lado a lado.
- [x] T012 [US2] Implementar:
  - em `P/src/rag_trilha/rodada.py`, a busca ordenando todos os trechos para o orçamento, sem mudar os 30 primeiros;
  - em `P/src/rag_trilha/metricas.py`, o orçamento, o texto entregue e a citação;
  - em `P/src/rag_trilha/comparacao.py`, o `contexto_igualado`;
  - os campos opcionais no `R0/contracts/rodada.schema.json`;
  - `P/README.md`.

  Rode a suíte inteira.
- [x] T013 [US2] **Verificação real, sem custo:** `rodar --so-busca` de novo para o dispositivo, o artigo e o tamanho fixo, pelos índices guardados, e `comparar` cada um com o dispositivo. Conferir que o recall@30 é o mesmo da T010 e a citação do dispositivo é 100%. Registrar em `S/verificacao-real-<data>.md`.

**Checkpoint**: US2 completa. Parar para o usuário aprovar o PR da US2.

---

## Phase 5: Opcionais — semântica e busca no pequeno, entrega do grande (US1, FR-002)

**Goal**: as duas divisões opcionais, se couberem no timebox. São as primeiras a sair.

**Independent Test**: `rodar r2-pequeno-grande --so-busca` sai sem indexar nada, e `rodar r2-semantica --so-busca` sai sobre o índice semântico.

- [x] T014 [P] [US1] Testes em `P/tests/unit/test_divisao.py` e `P/tests/integration/test_rodada_busca.py`:
  - **semântica:** com vetores vizinhos feitos à mão, corta nas `trechos − 1` fronteiras de menor cosseno, desempatando pela ordem; dá exatamente `trechos` trechos; os cortes podem cruzar artigos; sem o índice por dispositivo completo do mesmo modelo, `indexar` recusa com a mensagem do contrato;
  - **entrega por artigo:** a busca no índice por dispositivo vira a lista de artigos na ordem do primeiro achado; as métricas contam os dispositivos cobertos pelos artigos; com divisão diferente de `dispositivo`, `rodar` recusa; `rodar` não indexa nem chama a rede.
- [x] T015 [US1] Implementar a `semantica` em `P/src/rag_trilha/divisao.py` (lendo os vetores do índice por dispositivo) e a entrega por artigo em `P/src/rag_trilha/rodada.py`. Criar `P/configuracoes/r2-semantica.yaml` e `P/configuracoes/r2-pequeno-grande.yaml`. Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T016 [US1] **Verificação real das opcionais** (gasto perto de US$ 0,012, só da semântica):
  - `indexar r2-semantica`, `rodar` duas vezes, `comparar` com o dispositivo;
  - `rodar r2-pequeno-grande` duas vezes, `comparar` com o dispositivo e com o artigo.

  Registrar em `S/verificacao-real-<data>.md`.

**Checkpoint**: opcionais completas. Parar para o usuário aprovar o PR.

---

## Phase 6: User Story 3 — Hipótese conferida (Priority: P2)

**Goal**: a tabela lado a lado e o veredito de cada item da hipótese.

**Independent Test**: `rag-trilha tabela` com as rodadas de todas as divisões dá uma linha por divisão.

- [x] T017 [P] [US3] Testes em `P/tests/unit/test_tabela.py`:
  - as colunas novas: a divisão, o recall com 4.000 caracteres, o texto entregue, a citação exata e o tamanho médio dos trechos;
  - uma rodada do R1, sem os campos novos, mostra "—" neles, sem falhar;
  - as medidas vêm do `indices/<modelo>--<divisão>.json` da divisão da rodada.
- [x] T018 [US3] Implementar as colunas novas em `P/src/rag_trilha/tabela.py`. Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T019 [US3] Gerar `S/tabela.md` com as rodadas de todas as divisões medidas, e a comparação de cada uma com o dispositivo.

**Checkpoint**: US3 completa. Parar para o usuário aprovar o PR da US3.

---

## Phase 7: Fechamento

- [x] T020 [P] Percorrer o [quickstart.md](quickstart.md) e corrigir o que divergir em `P/README.md` ou no quickstart.
- [x] T021 [P] Conferir o SC-007: `uv run pytest` com a rede bloqueada, sem carregar modelo real (a trava do `conftest.py` do R0).
- [x] T022 Escrever `S/RESULTS.md` no modelo `docs/templates/RESULTS.md`:
  - a resposta à pergunta do experimento;
  - a tabela;
  - o veredito de cada item da hipótese, com o número que o decide (SC-006);
  - a fração do caminho de 0,753 a 0,860 recuperada, com o contexto livre e igualado, e as sanções de texto repetido que passaram a ser encontradas;
  - o custo e o orçamento;
  - os SC-001 a SC-007, um a um;
  - as limitações;
  - a divisão escolhida para os passos seguintes, com o motivo.
- [x] T023 Atualizar:
  - `docs/trilha-rag.md`: o R2 feito, os números, a hipótese conferida, a divisão escolhida e a discussão do R3 aberta (FR-015);
  - a seção 8 de `docs/trilha-de-estudo.md`;
  - `docs/roteiro.md`;
  - o "Diário por experimento" de `docs/system-design.md`.

  Uma ADR só se surgir decisão que valha para o produto.
- [ ] T024 Rodar `/speckit-converge` e repetir implement e converge até `Converged`.


## Phase 8: Convergence

- [x] T025 Medir e registrar quantos essenciais achados nos 30 só foram cobertos por um pedaço (nenhum trecho até ali o cobre inteiro): `citacao` em `P/src/rag_trilha/metricas.py` passa a contar os parciais, o agregado da rodada ganha `achados_em_parte`, e o `RESULTS.md` traz o número do tamanho fixo e da semântica, per spec Edge Cases, "Trecho que cobre parte de um dispositivo" (missing)

---

## Dependencies & Execution Order

- **Setup e fundação** (fases 1 e 2) bloqueiam tudo. A T006 prova a régua antes de qualquer gasto.
- **US1** (fase 3) depende da fundação.
- **US2** (fase 4) depende da US1, porque mede as rodadas do artigo e do tamanho fixo.
- **Opcionais** (fase 5) dependem da US2, para já saírem com o orçamento e a citação.
- **US3** (fase 6) depende das rodadas das fases 3 a 5.
- **Fechamento** (fase 7) depende de todas.

**Dentro das histórias:**
- primeiro os testes, falhando; depois a implementação;
- `rodada.py` é editado em sequência (T005, T012, T015), e `metricas.py` também (T004, T012).

**Paralelo:**
- T002 com a T003;
- T007 com a T005;
- T011 com a T010;
- T017 com a T016;
- T020 com a T021.

## Implementation Strategy

1. **Setup, fundação e US1** (T001 a T010): a régua provada e o artigo e o tamanho fixo medidos. Primeiro PR.
2. **US2** (T011 a T013): o contexto igualado e a citação, sem gasto. Segundo PR.
3. **Opcionais** (T014 a T016): terceiro PR, se couberem.
4. **US3 e fechamento** (T017 a T024): a hipótese conferida. Um PR para a US3 e outro para o fechamento.

**Timebox:** 2 sessões curtas. Se apertar, saem nesta ordem:
- a semântica;
- depois a entrega por artigo, ou seja, a fase 5 inteira.

O corte vai para o `RESULTS.md`.

## Board

Issues criadas em 2026-12-24, no projeto 6, com as labels `agentic` e `R2`. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup, fundação e US1 (artigo e tamanho fixo) | #470 | T001 #471, T002 #472, T003 #473, T004 #474, T005 #475, T006 #476, T007 #477, T008 #478, T009 #479, T010 #480 |
| US2 (contexto igualado e citação) | #481 | T011 #482, T012 #483, T013 #484 |
| Opcionais (semântica e entrega por artigo) | #485 | T014 #486, T015 #487, T016 #488 |
| US3 (hipótese conferida) | #489 | T017 #490, T018 #491, T019 #492 |
| Fechamento | #493 | T020 #494, T021 #495, T022 #496, T023 #497, T024 #498 |
