---
description: "Lista de tarefas do R7 — Gate de abstenção por nota mínima"
---

# Tasks: R7 — Gate de abstenção por nota mínima

**Input**: documentos de design em `specs/021-rag-gate-abstencao/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [contracts/gate.schema.json](contracts/gate.schema.json), [quickstart.md](quickstart.md)

**Tests**: incluídos, por exigência da constituição (princípio IV), da FR-010 e do SC-006. Em cada história:
1. escreva os testes e confirme que falham;
2. implemente;
3. rode a suíte inteira.

**Organization**: tarefas agrupadas por história de usuário.

- **Board (projeto 6):** cada fase tem uma issue mãe, e cada tarefa é uma sub-issue nativa dela, com o campo Priority:
  - setup, fundação, US1 e US2: P0;
  - US3 e fechamento: P1.

  A tabela "Board", no fim deste arquivo, traz os números.
- **Commits:** um por tarefa, com `Refs #<sub-issue>`. Feche a sub-issue logo depois do commit. A issue mãe vai para "In progress" quando a fase começa.
- **PRs:** um por fase, aberto só com a aprovação do usuário, com `Closes #<mãe>`.
- **Sem atribuição:** nenhum commit, PR, issue ou comentário leva atribuição ao Claude.

**Regras que valem em todas as tarefas:**
- **Sem gasto:** o R7 não chama nenhum modelo, embedding ou reranker, e o comando `gate` nunca revela a chave (FR-002). Se uma tarefa parecer pedir uma chamada, pare e avise.
- **Nada ajustado no conjunto:** a nota (a maior), a regra do limiar (Youden deixando uma de fora), o ponto médio, o desempate pelo limiar mais baixo, a semente 14 e as 10.000 reamostragens ficam fixados no research, antes de ler as notas. Mudar qualquer um deles depois da T010 é parar e perguntar.
- **As notas só são lidas para o gate na T010.** Até lá, os testes usam notas inventadas.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente).
- **[Story]**: história de usuário da spec (US1 a US3).

## Path Conventions

- `P/` = `experiments/python/rag-trilha/`
- `S/` = `specs/021-rag-gate-abstencao/`
- `R3/` = `specs/017-rag-busca-hibrida/`

---

## Phase 1: Setup

**Purpose**: a configuração e os contratos.

- [x] T001 Criar:
  - `P/configuracoes/r7-gate-voyage.yaml`, com o bloco `gate` do `S/data-model.md`;
  - a cópia de `S/contracts/gate.schema.json` em `P/src/rag_trilha/esquemas/`;
  - o campo opcional `gate` do passo em `R3/contracts/trilha.schema.json` e na cópia do pacote.

---

## Phase 2: Fundação (a configuração e a conferência das notas)

**Purpose**: ler a configuração do gate e recusar notas que não servem, antes de qualquer conta.

- [x] T002 Escrever os testes em `P/tests/unit/test_gate.py`, falhando, para:
  - a leitura do bloco `gate`: recusa campos desconhecidos, `nota` diferente de `maior` e `limiar` diferente de `youden-loo`;
  - a conferência das notas: incompletas, de outra versão do corpus ou do conjunto, ou faltando alguma pergunta aprovada, cada uma com a mensagem do `S/contracts/cli.md`.
- [x] T003 Implementar em `P/src/rag_trilha/gate.py` a configuração do gate (`ConfigGate`) e a conferência das notas (sobre o dicionário já lido, sem E/S), até os testes da T002 passarem.

---

## Phase 3: User Story 1 — A maior nota separa as fora do escopo? (Priority: P1) 🎯 MVP

**Goal**: a maior nota de cada pergunta e a AUC, com o intervalo.

**Independent Test**: com notas inventadas de resultado conhecido, a AUC e a distribuição saem como esperado.

- [x] T004 [US1] Escrever os testes em `P/tests/unit/test_gate.py`, falhando, para:
  - a maior nota de cada pergunta, com o artigo e se o par foi cortado;
  - a AUC de Mann–Whitney: 1 com separação perfeita, 0,5 com notas iguais, empate valendo meio;
  - o bootstrap estratificado: toda reamostragem mantém o número de cada grupo; a mesma semente dá o mesmo intervalo;
  - o mínimo, a mediana e o máximo por comportamento e por tipo.
- [x] T005 [US1] Implementar em `P/src/rag_trilha/gate.py` a maior nota, a AUC, o intervalo e a distribuição (research R1 e R2), até os testes passarem.

---

## Phase 4: User Story 2 — O gate com o limiar da validação cruzada (Priority: P1)

**Goal**: as recusas de cada lado, com o limiar escolhido sem a pergunta medida, e a rodada gravada.

**Independent Test**: com notas inventadas, a LOO não usa a pergunta medida, e as recusas, os intervalos e a rodada saem como o contrato.

- [x] T006 [US2] Escrever os testes em `P/tests/unit/test_gate.py`, falhando, para:
  - o Youden com os candidatos a limiar do research R3 (pontos médios, abaixo da menor e acima da maior) e o desempate pelo mais baixo;
  - a LOO: mudar a nota ou o comportamento da pergunta medida não muda o limiar dela;
  - as recusas certas e sem motivo, por comportamento e por tipo, com a lista das perguntas;
  - o intervalo por bootstrap estratificado e o de Wilson, inclusive em 0/10 e 10/10;
  - o limiar do produto, com as 69, à parte das métricas.
- [x] T007 [US2] Implementar em `P/src/rag_trilha/gate.py` o Youden, a LOO, as recusas e os intervalos (research R3 e R4), até os testes passarem.
- [x] T008 [US2] Escrever os testes em `P/tests/integration/test_gate_cli.py`, falhando, com notas, conjunto e configuração simulados em pasta temporária:
  - `gate r7-gate-voyage` grava `gate.json` válido pelo `esquemas/gate.schema.json` e o `gate.md`, e imprime as linhas do contrato;
  - cada erro do `S/contracts/cli.md` sai com a mensagem e o código 2;
  - repetir a rodada dá o mesmo `gate.json`, fora o `criada_em`;
  - o comando não abre rede, nunca revela a chave e não muda o `orcamento.json`.
- [x] T009 [US2] Implementar o comando `gate` em `P/src/rag_trilha/__main__.py`: ler a configuração, o conjunto aprovado e as notas, conferir, calcular com `gate.py`, validar e gravar `rodadas/<data>-r7-gate-voyage/gate.json` (com o `sha256` das notas) e `gate.md` (a separação, as recusas de cada lado com a nota e o limiar de cada pergunta, o limiar do produto marcado como só registro). Até os testes da T008 passarem.
- [x] T010 [US2] **A rodada real**, a primeira leitura das notas para o gate: rodar `gate r7-gate-voyage`, conferir 69 perguntas (10 e 59), rodar de novo e confirmar os mesmos números (SC-003) e o tempo abaixo de 1 minuto (SC-004). Registrar em `S/verificacao-2026-12-28.md`.

---

## Phase 5: User Story 3 — Hipótese conferida e o que vai para o produto (Priority: P2)

**Goal**: o passo R7 no resumo e na página da trilha.

**Independent Test**: o resumo e a página trazem o bloco do gate do R7 a partir da rodada guardada.

- [x] T011 [US3] Escrever os testes do bloco `gate` em `P/tests/unit/test_resumo.py` e `P/tests/unit/test_pagina.py`, falhando: o resumo lê o `gate` do passo no `referencias.yaml` e a rodada do gate; um passo sem `gate` fica como antes; a página mostra a AUC, as recusas de cada lado e os intervalos no passo R7.
- [x] T012 [US3] Implementar o bloco `gate` em `P/src/rag_trilha/resumo.py` e `P/src/rag_trilha/pagina.py`, validado pelo schema da trilha, até os testes passarem.
- [x] T013 [US3] Registrar o passo R7 em `P/referencias.yaml` (a `r4-voyage-artigo` como ponto de partida, o `gate` apontando a rodada da T010, a hipótese item a item com o número e o veredito, e a escolha) e gerar de novo `docs/dados/trilha-rag.json` com `rag-trilha resumo` e `docs/painel/trilha-rag.html` com `rag-trilha pagina`.

---

## Phase 6: Fechamento

**Purpose**: o quickstart conferido, o resultado escrito e a trilha atualizada.

- [x] T014 [P] Conferir o `S/quickstart.md` e o `P/README.md` (com a seção do R7) contra os comandos reais e corrigir o que divergir.
- [x] T015 [P] Conferir o SC-002 e o SC-006: o `orcamento.json` sem gasto novo; a suíte inteira sem rede. Registrar em `S/verificacao-2026-12-28.md`.
- [x] T016 Escrever `S/RESULTS.md` no modelo `docs/templates/RESULTS.md`:
  - a resposta à pergunta e a tabela;
  - o veredito de cada item da hipótese, com o número (SC-005);
  - as perguntas recusadas de cada lado, e por quê, olhando o artigo da maior nota;
  - o critério do produto aplicado, e o que o gate pediria no produto (o limiar fixo, preso à versão do reranker, o que fazer quando o reranker cai, a resposta "não encontrei" com o que o serviço cobre) ou por que o "não encontrei" fica com o redator;
  - os SC-001 a SC-006, um a um;
  - as limitações (10 fora do escopo, todas de trânsito; um só reranker; sem medir a resposta escrita).

  Depois, atualizar o veredito no `P/referencias.yaml` se mudar e gerar de novo o JSON e a página da trilha.
- [x] T017 Atualizar:
  - `docs/trilha-rag.md`: o R7 feito, os números, a hipótese conferida, a escolha e a discussão da nota para o produto aberta (FR-012);
  - a seção 8 de `docs/trilha-de-estudo.md`;
  - `docs/roteiro.md`;
  - o "Diário por experimento" de `docs/system-design.md`.
- [x] T018 Rodar `/speckit-converge` e repetir implement e converge até `Converged`.


---

## Phase 7: Convergence

- [x] T019 Registrar em `S/contracts/cli.md` as duas mensagens que o comando `gate` já dá e os testes já cobrem: `configuração <nome> não encontrada em <caminho>` e `o gate precisa de pelo menos duas perguntas de cada lado, para a LOO ter os dois grupos`, per plan: Constitution VI (partial)
- [x] T020 Acrescentar em `P/tests/unit/test_gate.py` o teste de que `S/contracts/gate.schema.json` e a cópia do pacote são iguais, como o da trilha, per plan: Structure "igual ao contracts/" (partial)
---

## Dependencies & Execution Order

- **Setup e fundação** (fases 1 e 2) bloqueiam tudo.
- **US1** (fase 3) depende da fundação.
- **US2** (fase 4) depende da US1, porque usa a maior nota. A T009 bloqueia a T010.
- **US3** (fase 5) depende da rodada da T010.
- **Fechamento** (fase 6) depende de todas.

**Dentro das histórias:** primeiro os testes, falhando; depois a implementação. `gate.py` é editado em sequência (T003, T005, T007).

**Paralelo:** T014 com a T015.

## Implementation Strategy

1. **Setup, fundação e US1** (T001 a T005): a separação, testada com números inventados. Primeiro PR.
2. **US2** (T006 a T010): o gate, o comando e a rodada real. Segundo PR.
3. **US3** (T011 a T013): o passo R7 no resumo e na página. Terceiro PR.
4. **Fechamento** (T014 a T018). Quarto PR.

**Timebox:** 1 sessão curta. O que não couber vai para o backlog (#642), com o corte no `RESULTS.md`.

## Board

Issues criadas em 2026-12-28, no projeto 6, com as labels `agentic` e `R7`. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Mãe | Priority | Tarefas (sub-issues) |
|---|---|---|---|
| Setup, fundação e US1: a maior nota separa as fora do escopo? | #645 | P0 | T001 #646, T002 #647, T003 #648, T004 #649, T005 #650 |
| US2: o gate com o limiar da validação cruzada | #651 | P0 | T006 #652, T007 #653, T008 #654, T009 #655, T010 #656 |
| US3: hipótese conferida e o que vai para o produto | #657 | P1 | T011 #658, T012 #659, T013 #660 |
| Fechamento | #661 | P1 | T014 #662, T015 #663, T016 #664, T017 #665, T018 #666 |
