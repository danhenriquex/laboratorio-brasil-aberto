---
description: "Lista de tarefas do R4 — Reranker sobre os 30 primeiros"
---

# Tasks: R4 — Reranker sobre os 30 primeiros

**Input**: documentos de design em `specs/019-rag-reranker/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [contracts/notas.schema.json](contracts/notas.schema.json), [quickstart.md](quickstart.md)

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
- **Gasto só com aprovação:** nenhuma chamada paga sem o usuário aprovar antes, com a estimativa na mão (FR-011). O R4 inteiro fica abaixo de US$ 0,50. Se uma tarefa parecer pedir uma chamada não prevista, pare e avise.
- **Segredos:** a `OPENROUTER_API_KEY` só no `.env` da raiz do laboratório, carregada no ambiente para o comando, nunca lida, impressa ou passada como argumento (FR-013).
- **Calor:** o modelo aberto roda com 4 threads. Medições longas de CPU cheia ficam em partes (`--ate`), com pausas; se a máquina esquentar, pare o processo que você iniciou e avise.
- **Nada ligado no fim:** nenhum processo do experimento fica rodando (SC-008).
- **Nada ajustado no conjunto:** o limite de 1.024 tokens vem do cartão do modelo, os 30 candidatos vêm da trilha, e os 50 da variante opcional ficam fixados aqui. Mudar qualquer parâmetro para melhorar o número é parar e perguntar.
- **Sem Qwen:** nenhum modelo Qwen, nem de base Qwen.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente).
- **[Story]**: história de usuário da spec (US1 a US3).

## Path Conventions

- `P/` = `experiments/python/rag-trilha/`
- `S/` = `specs/019-rag-reranker/`
- `R0/` = `specs/014-rag-conjunto-avaliacao/`

---

## Phase 1: Setup

**Purpose**: as configurações, os contratos e a verificação real antes de escrever os adaptadores.

- [x] T001 Criar as configurações e os contratos:
  - `P/configuracoes/r4-bge-artigo.yaml`, `r4-bge-dispositivo.yaml`, `r4-cohere-artigo.yaml`, `r4-cohere-dispositivo.yaml`, `r4-voyage-artigo.yaml` e `r4-voyage-dispositivo.yaml`: a configuração do `r2-pequeno-grande` mais o bloco `reranker` do `S/data-model.md`, com o preço e o limite conferidos em 2026-12-27 (research R3 e R4) e o teto de US$ 0,10 por configuração comercial;
  - a pasta `P/notas/`;
  - o `S/contracts/notas.schema.json` copiado em `P/src/rag_trilha/esquemas/`;
  - o bloco opcional `reranker` no `R0/contracts/rodada.schema.json` (o pacote não tem cópia dele: os testes leem o da spec 014; a `ordem_densa` fica nas linhas do `perguntas.jsonl`, que não têm esquema).
- [x] T002 **Verificação real** (research R3 e R4), registrada em `S/verificacao-real-<data>.md`, com a fonte de cada número:
  - **aberto, sem custo:**
    - baixar o `BAAI/bge-reranker-v2-m3` para `P/dados/modelos/` e anotar a revisão;
    - conferir que o `CrossEncoder` (com `max_length=1024`) dá a mesma ordem do exemplo do cartão do modelo;
    - medir, com 4 threads, o tempo de 3 perguntas em cada leitura e projetar as 69;
    - contar os artigos dos 30 primeiros que passam de 1.024 tokens, e os pares por pergunta na leitura do dispositivo;
  - **comercial, com aprovação antes:** uma chamada a cada modelo (`cohere/rerank-5-pro` e `mongodb/rerank-3`) com uma pergunta e 3 documentos, anotando o formato da resposta, se vem o `usage` com o custo, o modelo devolvido e a latência.

  Se algo invalidar o plano (o endpoint sem a nota por documento, a projeção do aberto acima de 1 hora), pare e avise o usuário.

---

## Phase 2: Fundação (o protocolo, a leitura e a régua)

**Purpose**: a rodada reordena os 30 a partir de notas guardadas, com a mesma entrega e as mesmas métricas do R3, e a rodada sem reranker reproduz o ponto de partida. Bloqueia todas as histórias.

- [x] T003 [P] Escrever os testes da fundação, falhando:
  - `P/tests/unit/test_leitura.py`: os pares de cada leitura (o artigo; os dispositivos achados até o 30º artigo); a nota do artigo pelo máximo; a ordem estável, com o empate na ordem da densa; a cauda do 31º em diante intacta;
  - `P/tests/unit/test_notas.py`: gravar, retomar de uma pergunta, validar pelo esquema, recusar notas de outra versão do corpus ou do conjunto;
  - `P/tests/unit/test_reranker_config.py`: o bloco `reranker` (campos, recusa de modelo Qwen, `openrouter` sem preço ou teto);
  - `P/tests/integration/test_rodada_reranker.py`: com o reranker falso, o recall@30 igual ao da densa, a entrega na ordem nova, o bloco `reranker` e a `ordem_densa` na rodada.
- [x] T004 Implementar a fundação:
  - `P/src/rag_trilha/reranker/__init__.py` (o `Protocol` `Reranker`, a configuração e o `ErroReranker`), `leitura.py`, `falso.py` e `notas.py`;
  - o comando `reranquear` com o fornecedor falso, `--ate`, `--refazer` e a retomada, em `P/src/rag_trilha/__main__.py`;
  - a rodada com reranker em `P/src/rag_trilha/rodada.py`: lê as notas, reordena os 30 e registra o bloco `reranker` e a `ordem_densa`; recusa notas incompletas.
- [x] T005 Provar a régua: `rodar r2-pequeno-grande --so-busca` com o código novo, conferindo 0,754, 0,939, MRR 0,936 e nDCG@10 0,564 (SC-002). Registrar na verificação real.

**Checkpoint**: a rodada com reranker funciona com o falso, e o ponto de partida está reproduzido.

---

## Phase 3: User Story 1 — A ordem com e sem reranker (Priority: P1) 🎯 MVP

**Goal**: o reranker aberto reordena os 30, e a comparação com a densa mostra quanto a ordem melhora e em quais tipos.

**Independent Test**: as rodadas `r4-bge-*` comparadas com a densa pelo `comparar`, por tipo e pergunta a pergunta.

- [x] T006 [P] [US1] Escrever os testes do adaptador do `CrossEncoder`, falhando, em `P/tests/unit/test_cross_encoder.py`: os pares enviados, o corte contado com um tokenizador falso, as threads, e nenhum import de `sentence_transformers` fora do carregamento.
- [x] T007 [US1] Implementar `P/src/rag_trilha/reranker/cross_encoder.py` e ligá-lo ao `reranquear`: carrega o modelo de `P/dados/modelos/` com 4 threads, mede a carga à parte, dá as notas em lotes de 8, mostra o progresso e grava a cada pergunta.
- [x] T008 [US1] Medir o aberto: as notas de `r4-bge-artigo` e de `r4-bge-dispositivo` (em partes com `--ate` se a projeção da T002 passar de 15 minutos), as duas rodadas com `--so-busca` e a comparação de cada uma com a densa. Registrar na verificação real: recall com 2.000 e 4.000, MRR e nDCG@10 por tipo, teste do sinal e bootstrap, latência p50 e p95, cortes e o tempo total.

**Checkpoint**: o MVP do R4 está medido: o aberto, nas duas leituras.

---

## Phase 4: User Story 2 — O que ele lê, aberto contra comercial, tempo e custo (Priority: P1)

**Goal**: os comerciais medidos nas duas leituras, com a latência, o custo e a posição do essencial nos gêmeos.

**Independent Test**: as rodadas `r4-cohere-*` e `r4-voyage-*` comparadas com a densa e com as do aberto; o `posicao` nas três perguntas dos gêmeos.

- [x] T009 [P] [US2] Escrever os testes, falhando:
  - `P/tests/unit/test_reranker_openrouter.py`, com `respx`: o corpo enviado, a ordem pelo `index`, o custo pelo `usage` (e a estimativa quando ele não vem), a nova tentativa com espera nos erros 429 e 5xx, a mensagem sem a chave;
  - `P/tests/integration/test_reranquear_cli.py`: o `--estimar` sem chamar, a recusa acima do teto e do que resta no orçamento, o lançamento no `orcamento.json`, as notas incompletas depois de um erro;
  - `P/tests/unit/test_posicao.py`: a posição do primeiro essencial antes e depois.
- [x] T010 [US2] Implementar `P/src/rag_trilha/reranker/openrouter.py`, a estimativa e o teto no `reranquear`, e o comando `posicao`, como em `S/contracts/cli.md`.
- [x] T011 [US2] **Parada para aprovar o gasto:** rodar `reranquear --estimar` nas quatro configurações comerciais e mostrar ao usuário a estimativa de cada uma, o total e o que resta no orçamento. Seguir só com a aprovação.
- [x] T012 [US2] Medir a Cohere: as notas e as rodadas de `r4-cohere-artigo` e `r4-cohere-dispositivo`, e a comparação com a densa e com o aberto. Registrar na verificação real, com o custo de cada uma.
- [x] T013 [US2] Medir a Voyage: as notas e as rodadas de `r4-voyage-artigo` e `r4-voyage-dispositivo`, e a comparação. Depois, o `posicao` de todas as rodadas do R4 em par-07, cc-10 e vs-03 (FR-010), a latência e o custo por mil perguntas de cada reranker. Registrar na verificação real.

**Checkpoint**: as seis rodadas obrigatórias estão medidas, com o custo lançado no orçamento.

---

## Phase 5: Opcionais (FR-006)

**Purpose**: mais candidatos e o *late interaction*. Saem primeiro se o timebox ou o orçamento apertar.

- [x] T014 Medir o reranker de maior recall com 2.000 caracteres entre as seis rodadas, na mesma leitura, sobre 50 candidatos (`r4-<melhor>-50.yaml`), com a estimativa aprovada antes se for comercial. Registrar se a ordem melhora quando há mais de onde escolher.
- [x] T015 Escolher um ColBERT aberto, multilíngue, de licença que permita uso comercial e sem base Qwen, conferindo a licença no cartão. Se houver, medir na leitura do artigo; se não houver, registrar o motivo e encerrar a tarefa sem medir.

---

## Phase 6: User Story 3 — Hipótese conferida e o que vai para o produto (Priority: P2)

**Goal**: a tabela, o resumo e o passo R4 da trilha com a hipótese conferida.

**Independent Test**: `tabela` e `resumo` mostram o reranker e a leitura; o `docs/dados/trilha-rag.json` tem o passo R4.

- [x] T016 [P] [US3] Escrever os testes, falhando, em `P/tests/unit/test_tabela.py` e `P/tests/unit/test_resumo.py`: as colunas do reranker, da leitura e da latência dele; o bloco `reranker` na configuração do resumo; `—` nas rodadas sem reranker.
- [x] T017 [US3] Implementar em `P/src/rag_trilha/tabela.py` e `P/src/rag_trilha/resumo.py`, e gerar `S/tabela.md` com o ponto de partida e as rodadas do R4.
- [x] T018 [US3] Registrar o passo R4 em `P/referencias.yaml` (as rodadas de referência, a hipótese item a item com o número e o veredito, e a escolha) e gerar de novo `docs/dados/trilha-rag.json` com `rag-trilha resumo`.

---

## Phase 7: Fechamento

**Purpose**: o quickstart conferido, nada ligado, o resultado escrito e a trilha atualizada.

- [x] T019 [P] Conferir o `S/quickstart.md` e o `P/README.md` contra os comandos reais, sem chamada paga (as notas já existem), e corrigir o que divergir.
- [x] T020 [P] Conferir o SC-007 e o SC-008: a suíte inteira sem rede e sem modelo real; nenhum processo do experimento rodando; o `orcamento.json` com o R4 abaixo de US$ 0,50 (SC-004). Registrar na verificação real.
- [x] T021 Escrever `S/RESULTS.md` no modelo `docs/templates/RESULTS.md`:
  - a resposta à pergunta e a tabela;
  - o veredito de cada item da hipótese, com o número (SC-006);
  - as duas leituras e os gêmeos;
  - o que cada reranker pediria no produto (processo ou chamada externa, memória, latência, custo por mil perguntas, o que acontece se o provedor cair);
  - os SC-001 a SC-008, um a um;
  - as limitações;
  - a escolha para os passos seguintes (com reranker ou sem), com o motivo.

  Depois, atualizar o veredito no `P/referencias.yaml` se mudar e gerar de novo o `docs/dados/trilha-rag.json`.
- [x] T022 Atualizar:
  - `docs/trilha-rag.md`: o R4 feito, os números, a hipótese conferida, a escolha e a discussão do R5 aberta (FR-016);
  - a seção 8 de `docs/trilha-de-estudo.md`;
  - `docs/roteiro.md`;
  - o "Diário por experimento" de `docs/system-design.md`.

  Uma ADR só se surgir decisão que valha para o produto.
- [ ] T023 Rodar `/speckit-converge` e repetir implement e converge até `Converged`.

---

## Dependencies & Execution Order

- **Setup e fundação** (fases 1 e 2) bloqueiam tudo. A T002 confere o modelo e o endpoint antes dos adaptadores, e a T005 prova a régua antes das rodadas com reranker.
- **US1** (fase 3) depende da fundação.
- **US2** (fase 4) depende da fundação; a comparação com o aberto depende da T008. A T011 bloqueia a T012 e a T013.
- **Opcionais** (fase 5) dependem das fases 3 e 4.
- **US3** (fase 6) depende das rodadas das fases 3 a 5.
- **Fechamento** (fase 7) depende de todas.

**Dentro das histórias:**
- primeiro os testes, falhando; depois a implementação;
- `__main__.py` é editado em sequência (T004, T007, T010).

**Paralelo:**
- T003 com a T001 já feita;
- T006 com a T009 (arquivos diferentes);
- T016 com a T014 e a T015;
- T019 com a T020.

## Implementation Strategy

1. **Setup, fundação e US1** (T001 a T008): a régua e o reranker aberto nas duas leituras. Primeiro PR.
2. **US2** (T009 a T013): os comerciais, com a parada para aprovar o gasto. Segundo PR.
3. **Opcionais** (T014 e T015): terceiro PR, se couber.
4. **US3 e fechamento** (T016 a T023): a hipótese conferida e o JSON da trilha. Um PR para a US3 e outro para o fechamento.

**Timebox:** 2 sessões curtas. Se apertar, sai primeiro a fase 5, inteira. O corte vai para o `RESULTS.md`.

## Board

Issues criadas em 2026-12-27, no projeto 6, com as labels `agentic` e `R4`. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup, fundação e US1 (a ordem com e sem reranker) | #575 | T001 #576, T002 #577, T003 #578, T004 #579, T005 #580, T006 #581, T007 #582, T008 #583 |
| US2 (leitura, aberto contra comercial, tempo e custo) | #584 | T009 #585, T010 #586, T011 #587, T012 #588, T013 #589 |
| Opcionais (50 candidatos e ColBERT) | #590 | T014 #591, T015 #592 |
| US3 (hipótese conferida e o que vai para o produto) | #593 | T016 #594, T017 #595, T018 #596 |
| Fechamento | #597 | T019 #598, T020 #599, T021 #600, T022 #601, T023 #602 |

## Phase 8: Convergence

- [x] T024 Pôr o MRR no `comparar` (`P/src/rag_trilha/comparacao.py`), no total e por tipo, ao lado do recall e do nDCG@10, com teste per FR-009 (partial)
