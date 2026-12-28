---
description: "Lista de tarefas do R5 — Transformar a pergunta"
---

# Tasks: R5 — Transformar a pergunta

**Input**: documentos de design em `specs/020-rag-transformar-pergunta/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [contracts/transformacoes.schema.json](contracts/transformacoes.schema.json), [quickstart.md](quickstart.md)

**Tests**: incluídos, por exigência da constituição (princípio IV), da FR-014 e do SC-007. Em cada história:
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
- **Gasto só com aprovação:** nenhuma chamada paga sem o usuário aprovar antes, com a estimativa na mão (FR-011). O R5 inteiro fica abaixo de US$ 0,50. Se uma tarefa parecer pedir uma chamada não prevista, pare e avise.
- **Segredos:** a `OPENROUTER_API_KEY` só no `.env` da raiz do laboratório, carregada no ambiente para o comando, nunca lida, impressa ou passada como argumento (FR-013).
- **Prompts fixos:** os prompts `r5-v1` do research R2 entram no código antes de qualquer medição e não mudam olhando o conjunto. Uma correção de formato vira `r5-v2` e refaz todas as transformações da técnica; mudar o prompt para melhorar o número é parar e perguntar.
- **Nada ajustado no conjunto:** as três versões das múltiplas consultas, o `k = 60` da RRF, os 30 candidatos e o `max_tokens` de 300 ficam fixados aqui.
- **Nada ligado no fim:** nenhum processo do experimento fica rodando (SC-008).
- **Sem Qwen:** nenhum modelo Qwen, nem de base Qwen.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente).
- **[Story]**: história de usuário da spec (US1 a US3).

## Path Conventions

- `P/` = `experiments/python/rag-trilha/`
- `S/` = `specs/020-rag-transformar-pergunta/`
- `R0/` = `specs/014-rag-conjunto-avaliacao/`
- `R4/` = `specs/019-rag-reranker/`

---

## Phase 1: Setup

**Purpose**: as configurações, os contratos e a verificação real antes de escrever a transformação.

- [x] T001 Criar as configurações e os contratos:
  - `P/configuracoes/r5-reescrita.yaml`, `r5-multiplas.yaml` e `r5-hyde.yaml` (sem reranker), e as variantes `-original` e `-transformada` de cada uma: a configuração do `r4-voyage-artigo` mais o bloco `transformacao` do `S/data-model.md`, com o preço conferido em 2026-12-27 (research R1) e o teto de US$ 0,05 por técnica;
  - a pasta `P/transformacoes/`;
  - o `S/contracts/transformacoes.schema.json` copiado em `P/src/rag_trilha/esquemas/`;
  - o bloco opcional `transformacao` e o campo `reranker.pergunta` no `R0/contracts/rodada.schema.json`; `pergunta`, `versao` e `reaproveitado` no `R4/contracts/notas.schema.json` e na cópia do pacote.
- [x] T002 **Verificação real** (research R1 e R2), registrada em `S/verificacao-real-<data>.md`, com a fonte de cada número. **Com aprovação antes** (três chamadas, menos de US$ 0,01): uma pergunta do conjunto por técnica, com os prompts `r5-v1`, anotando:
  - se o provedor aceita desligar o raciocínio, e os tokens de raciocínio se vierem;
  - o formato da resposta (uma linha na reescrita, três nas múltiplas, o trecho do HyDE);
  - se vem o `usage` com o custo, o modelo devolvido e a latência.

  Se algo invalidar o plano (o raciocínio forçado com muitos tokens, o formato instável nas múltiplas), pare e avise o usuário.

---

## Phase 2: Fundação (a transformação guardada e a régua)

**Purpose**: a rodada busca com o vetor transformado, a partir de transformações guardadas, com a mesma entrega e as mesmas métricas do R4, e as duas referências reproduzem o ponto de partida. Bloqueia todas as histórias.

- [x] T003 [P] Escrever os testes da fundação, falhando:
  - `P/tests/unit/test_transformacao_config.py`: o bloco `transformacao` (técnicas, versões, `k_rrf` só nas múltiplas, recusa de modelo Qwen, `pergunta: transformada` sem transformação);
  - `P/tests/unit/test_transformacao_prompts.py`: os prompts `r5-v1` só com a pergunta; a leitura das versões por linha; o formato inválido;
  - `P/tests/unit/test_transformacoes.py`: gravar, retomar de uma pergunta, validar pelo esquema, recusar outra versão do corpus ou do conjunto, conferir o `sha256` dos vetores, a queda para a original;
  - `P/tests/unit/test_fusao.py`: a `rrf_varias` de N listas, igual à `rrf` com duas, com o empate pela ordem no corpus;
  - `P/tests/integration/test_rodada_transformada.py`: com o modelo e o embedding falsos, a busca com o vetor transformado, as múltiplas pela RRF com a original, o bloco `transformacao` na rodada, a recusa sem as transformações.
- [x] T004 Implementar a fundação:
  - `P/src/rag_trilha/transformacao/__init__.py`, `prompts.py`, `falso.py` e `guardadas.py`;
  - a `rrf_varias` em `P/src/rag_trilha/fusao.py`;
  - o comando `transformar` com o modelo falso, `--ate`, `--refazer`, `--vetorizar` e a retomada, em `P/src/rag_trilha/__main__.py`;
  - a rodada com transformação em `P/src/rag_trilha/rodada.py`: lê as transformações e os vetores, busca com o vetor transformado (ou funde as N buscas) e registra o bloco `transformacao`.
- [x] T005 Provar a régua: `rodar r2-pequeno-grande --so-busca` e `rodar r4-voyage-artigo --so-busca` com o código novo, conferindo 0,754, 0,939, MRR 0,936 e nDCG@10 0,564, e 0,842, 0,982, MRR 0,983 e nDCG@10 0,609 (SC-002). Registrar na verificação real.

**Checkpoint**: a rodada com transformação funciona com os falsos, e as duas referências estão reproduzidas.

---

## Phase 3: User Story 1 — A transformação sem reranker (Priority: P1) 🎯 MVP

**Goal**: as três técnicas transformam as 59 perguntas, e a comparação com a densa mostra o efeito isolado de cada uma.

**Independent Test**: as rodadas `r5-reescrita`, `r5-multiplas` e `r5-hyde` comparadas com a densa pelo `comparar`, por tipo e pergunta a pergunta.

- [x] T006 [P] [US1] Escrever os testes, falhando:
  - `P/tests/unit/test_transformacao_modelo.py`, com a função de chamada do LiteLLM substituída: a temperatura 0, o raciocínio desligado, o `max_tokens`, o custo pelo `usage` (e a estimativa sem ele), a nova tentativa com espera, o formato refeito uma vez, a mensagem sem a chave;
  - `P/tests/integration/test_transformar_cli.py`: o `--estimar` sem chamar, a recusa acima do teto e do que resta no orçamento, o lançamento no `orcamento.json` (transformação e embedding), as transformações incompletas depois de um erro, o `--vetorizar`.
- [x] T007 [US1] Implementar o modelo real no `transformar` (pelo `ModeloLiteLLM` do R0), a vetorização com o embedding do R1, a estimativa, o teto e o lançamento no orçamento, como em `S/contracts/cli.md`.
- [x] T008 [US1] **Parada para aprovar o gasto das transformações:** rodar `transformar --estimar` nas três técnicas e mostrar ao usuário a estimativa de cada uma (transformação e embedding), o total e o que resta no orçamento. Seguir só com a aprovação.
- [x] T009 [US1] Medir: as transformações das três técnicas, as três rodadas sem reranker com `--so-busca` e a comparação de cada uma com a densa. Registrar na verificação real: recall com 2.000 e 4.000, recall@30, MRR e nDCG@10 por tipo, teste do sinal e bootstrap, quedas para a original, latência p50 e p95 e custo de cada técnica.

**Checkpoint**: o MVP do R5 está medido: o efeito isolado de cada técnica.

---

## Phase 4: User Story 2 — A transformação com o reranker, e o que ele lê (Priority: P1)

**Goal**: as três técnicas com a Voyage lendo a pergunta original e a transformada, comparadas com a configuração de hoje.

**Independent Test**: as rodadas `r5-*-original` e `r5-*-transformada` comparadas com o `r4-voyage-artigo`.

- [x] T010 [P] [US2] Escrever os testes, falhando, em `P/tests/integration/test_reranquear_transformada.py` e `P/tests/unit/test_notas.py`:
  - os candidatos tirados da busca transformada;
  - o reranker lendo a original ou o texto transformado;
  - o reaproveitamento das notas do R4 (só com o mesmo reranker e versão), contado na estimativa e nas notas;
  - nas múltiplas com a pergunta transformada, a nota de cada versão e o máximo na rodada.
- [x] T011 [US2] Implementar em `P/src/rag_trilha/reranker/notas.py`, `P/src/rag_trilha/rodada.py` e `P/src/rag_trilha/__main__.py`, como em `S/contracts/cli.md`, e o custo por mil perguntas de cada etapa (transformação, embedding e reranker) na rodada.
- [x] T012 [US2] **Parada para aprovar o gasto do reranker:** rodar `reranquear --estimar` nas seis configurações e mostrar ao usuário os pares novos, os reaproveitados, a estimativa de cada uma, o total e o que resta no orçamento. Seguir só com a aprovação.
- [x] T013 [US2] Medir: as notas e as seis rodadas, e a comparação de cada uma com o `r4-voyage-artigo`. Depois, a latência somada (transformação, embedding e reranker) e o custo por mil perguntas de cada técnica, e o `posicao` nas perguntas que mudarem. Registrar na verificação real.

**Checkpoint**: as nove rodadas obrigatórias estão medidas, com o custo lançado no orçamento.

---

## Phase 5: Opcionais (FR-007)

**Purpose**: as técnicas somadas e o segundo modelo. Saem primeiro se o timebox ou o orçamento apertar.

- [x] ~~T014 Medir as múltiplas consultas com o HyDE como uma das versões (`r5-multiplas-hyde.yaml`, nas formas que valerem pela US1 e pela US2), com a estimativa aprovada antes. Registrar se as duas técnicas somam.~~ **Não medida, por decisão do usuário em 2026-12-27:** com o reranker, nenhuma das três técnicas saiu do empate, e o recall@30 já era 1,000; somar técnicas ou trocar o modelo que transforma não muda esse limite.
- [x] ~~T015 Medir a reescrita com o `deepseek/deepseek-v4.1-flash-1214` (preço conferido na data), nas formas que valerem, com a estimativa aprovada antes. Registrar se o resultado depende do modelo que transforma.~~ **Não medida, por decisão do usuário em 2026-12-27:** com o reranker, nenhuma das três técnicas saiu do empate, e o recall@30 já era 1,000; somar técnicas ou trocar o modelo que transforma não muda esse limite.

---

## Phase 6: User Story 3 — Hipótese conferida e o que vai para o produto (Priority: P2)

**Goal**: a tabela, o resumo, a página e o passo R5 da trilha com a hipótese conferida.

**Independent Test**: `tabela`, `resumo` e `pagina` mostram a técnica, a forma de leitura e o custo de cada etapa; o `docs/dados/trilha-rag.json` tem o passo R5.

- [x] T016 [P] [US3] Escrever os testes, falhando, em `P/tests/unit/test_tabela.py`, `P/tests/unit/test_resumo.py` e `P/tests/unit/test_pagina.py`: as colunas da técnica, da pergunta lida, da latência e do custo da transformação; o bloco `transformacao` na configuração do resumo e os dois campos novos da rodada; `—` e `null` nas rodadas sem transformação.
- [x] T017 [US3] Implementar em `P/src/rag_trilha/tabela.py`, `P/src/rag_trilha/resumo.py` e `P/src/rag_trilha/pagina.py`, com o contrato da trilha (`specs/017-rag-busca-hibrida/contracts/trilha.schema.json` e a cópia do pacote) atualizado, e gerar `S/tabela.md` com as referências e as rodadas do R5.
- [x] T018 [US3] Registrar o passo R5 em `P/referencias.yaml` (as rodadas de referência, a hipótese item a item com o número e o veredito, e a escolha) e gerar de novo `docs/dados/trilha-rag.json` com `rag-trilha resumo` e `docs/painel/trilha-rag.html` com `rag-trilha pagina`.

---

## Phase 7: Fechamento

**Purpose**: o quickstart conferido, nada ligado, o resultado escrito e a trilha atualizada.

- [x] T019 [P] Conferir o `S/quickstart.md` e o `P/README.md` contra os comandos reais, sem chamada paga (as transformações e as notas já existem), e corrigir o que divergir.
- [x] T020 [P] Conferir o SC-007 e o SC-008: a suíte inteira sem rede; nenhum processo do experimento rodando; o `orcamento.json` com o R5 abaixo de US$ 0,50 (SC-004); nenhuma chave nas transformações, notas, rodadas e orçamento. Registrar na verificação real.
- [x] T021 Escrever `S/RESULTS.md` no modelo `docs/templates/RESULTS.md`:
  - a resposta à pergunta e a tabela;
  - o veredito de cada item da hipótese, com o número (SC-006);
  - as três formas e as perguntas que mais mudaram;
  - o que cada técnica pediria no produto (a chamada a mais, o tempo antes da busca, o custo por mil perguntas, o que acontece se o modelo cair) e em que caminho valeria (normal, degradado ou nenhum);
  - os SC-001 a SC-008, um a um;
  - as limitações;
  - a escolha para os passos seguintes (com transformação ou sem), com o motivo.

  Depois, atualizar o veredito no `P/referencias.yaml` se mudar e gerar de novo o JSON e a página da trilha.
- [x] T022 Atualizar:
  - `docs/trilha-rag.md`: o R5 feito, os números, a hipótese conferida, a escolha e a discussão do R6 aberta (FR-016);
  - a seção 8 de `docs/trilha-de-estudo.md`;
  - `docs/roteiro.md`;
  - o "Diário por experimento" de `docs/system-design.md`.

  Uma ADR só se surgir decisão que valha para o produto.
- [x] T023 Rodar `/speckit-converge` e repetir implement e converge até `Converged`.

---

## Phase 8: Convergence

- [x] T024 Registrar nas limitações do `S/RESULTS.md` que o teto do R5 (US$ 0,50) foi garantido pelo teto de cada configuração, pela trava do orçamento da trilha e pela aprovação de cada etapa paga, sem uma trava própria do R5 no código (a soma dos tetos das configurações dá US$ 0,53), per Edge case "Teto do orçamento" e FR-011 (partial)

A discussão aberta na trilha é a do R7, e não a do R6 que o FR-016 previa, por decisão de quem estuda ao encurtar a trilha em 2026-12-27. Isso está registrado na trilha e no RESULTS, sem tarefa.

---

## Dependencies & Execution Order

- **Setup e fundação** (fases 1 e 2) bloqueiam tudo. A T002 confere o modelo e o formato antes do adaptador, e a T005 prova a régua antes das rodadas com transformação.
- **US1** (fase 3) depende da fundação. A T008 bloqueia a T009.
- **US2** (fase 4) depende da US1, porque usa as transformações da T009. A T012 bloqueia a T013.
- **Opcionais** (fase 5) dependem das fases 3 e 4.
- **US3** (fase 6) depende das rodadas das fases 3 a 5.
- **Fechamento** (fase 7) depende de todas.

**Dentro das histórias:**
- primeiro os testes, falhando; depois a implementação;
- `__main__.py` e `rodada.py` são editados em sequência (T004, T007, T011).

**Paralelo:**
- T003 com a T001 já feita;
- T016 com a T014 e a T015;
- T019 com a T020.

## Implementation Strategy

1. **Setup, fundação e US1** (T001 a T009): a régua e as três técnicas sem reranker. Primeiro PR.
2. **US2** (T010 a T013): o reranker lendo a original e a transformada, com a parada para aprovar o gasto. Segundo PR.
3. **Opcionais** (T014 e T015): terceiro PR, se couber.
4. **US3 e fechamento** (T016 a T023): a hipótese conferida, o JSON e a página da trilha. Um PR para a US3 e outro para o fechamento.

**Timebox:** 2 sessões curtas. Se apertar, sai primeiro a fase 5, inteira. O corte vai para o `RESULTS.md`.

## Board

Issues criadas em 2026-12-27, no projeto 6, com as labels `agentic` e `R5`. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Mãe | Priority | Tarefas (sub-issues) |
|---|---|---|---|
| Setup, fundação e US1: a transformação sem reranker | #609 | P0 | T001 #610, T002 #611, T003 #612, T004 #613, T005 #614, T006 #615, T007 #616, T008 #617, T009 #618 |
| US2: a transformação com o reranker, e o que ele lê | #619 | P0 | T010 #620, T011 #621, T012 #622, T013 #623 |
| Opcionais: as técnicas somadas e o segundo modelo | #624 | P1 | T014 #625, T015 #626 |
| US3: hipótese conferida e o que vai para o produto | #627 | P1 | T016 #628, T017 #629, T018 #630 |
| Fechamento | #631 | P1 | T019 #632, T020 #633, T021 #634, T022 #635, T023 #636 |
