---
description: "Lista de tarefas do R0 — Conjunto de avaliação e medição da trilha de RAG"
---

# Tasks: R0 — Conjunto de avaliação e medição da trilha de RAG

**Input**: Documentos de design em `specs/014-rag-conjunto-avaliacao/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [quickstart.md](quickstart.md)

**Tests**: incluídos. Pedem testes a constituição (princípio IV), a FR-020 e o SC-008. Em cada história:

1. escreva os testes primeiro e confirme que falham;
2. implemente;
3. rode a suíte inteira.

**Organization**: tarefas agrupadas por história de usuário.

- **Board (projeto 6):** cada fase tem uma issue mãe, e cada tarefa é uma sub-issue nativa dela, com o campo Priority:
  - setup, fundação, US1 e US2 → P0;
  - US3, US4 e fechamento → P1.

  A tabela "Board" no fim deste arquivo traz os números.
- **Commits:** um por tarefa, com `Refs #<sub-issue>` na mensagem. Logo depois do commit, feche a sub-issue. A issue mãe vai para "In progress" quando a fase começa.
- **PRs:** um PR por história, aberto só quando o usuário aprovar, com `Closes #<mãe>`. Setup, fundação e US1 vão no primeiro PR.
- **Sem atribuição:** nenhum commit, PR, issue ou comentário leva atribuição ao Claude (`CLAUDE.md`).

**Regras que valem em todas as tarefas:**
- **Orçamento:** nenhuma chamada a modelo pago fora do `rag-trilha rodar`, que respeita os tetos (US$ 0,50 por rodada, US$ 2,00 no total; research R6). Explorar modelos à mão também gasta, então fica de fora.
- **Segredos:** a `OPENROUTER_API_KEY` só vem do `.env`. Ela nunca aparece em argumento, prompt, rodada gravada, registro ou mensagem de erro (Constituição IX).
- **Cautela jurídica:** as instruções ao redator seguem os três comportamentos (FR-016) e a lista de expressões proibidas do E10 (FR-017).
- **Paradas para quem estuda:** a aprovação das perguntas (T016), a escolha dos modelos (T030) e o julgamento da amostra (T034). O `/speckit-implement` para nelas e espera.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente)
- **[Story]**: história de usuário da spec (US1 a US4)

## Path Conventions

- `P/` = `experiments/python/rag-trilha/`
- `E10/` = `experiments/python/normas-transito/`
- `S/` = `specs/014-rag-conjunto-avaliacao/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: board e esqueleto do projeto.

- [x] T001 Puxar as issues do R0, criadas logo depois do `/speckit-tasks` (tabela "Board"). Atribuir a issue mãe de "Setup, fundação e US1" ao usuário e preencher no projeto 6 Status "In progress" e Start date do dia. Se algum passo falhar, pare e avise o usuário.
- [x] T002 Criar o projeto `uv` em `P/`:
  - `P/pyproject.toml` com:
    - `requires-python = ">=3.13"`;
    - as dependências `sentence-transformers`, `numpy`, `litellm`, `pyyaml`, `jsonschema`, `httpx` e `normas-transito` como dependência local (`[tool.uv.sources] normas-transito = { path = "../normas-transito" }`; research R2);
    - o grupo dev com `pytest`;
    - o script `rag-trilha = "rag_trilha.__main__:main"` e `[tool.pytest.ini_options]` como no E10;
  - `P/src/rag_trilha/__init__.py`, `__main__.py` (casca da linha de comando, com os subcomandos de `S/contracts/cli.md` respondendo "ainda não implementado") e `P/README.md` (propósito, comandos, variáveis);
  - `P/uv.lock` com `uv lock`.
  - **Conferir que o PyTorch instala no 3.13 nesta máquina** (research R1). Sem roda, trocar para o 3.12 e registrar o motivo na T040.
  - No `.gitignore` da raiz, a linha `experiments/python/rag-trilha/dados/`.
- [x] T003 [P] Preparar a base dos testes e da configuração:
  - copiar `E10/tests/conftest.py` (rede bloqueada) para `P/tests/conftest.py`, e `E10/tests/fixtures/compilacao-extrato.html` para `P/tests/fixtures/`;
  - escrever `P/src/rag_trilha/config.py`, que lê o `.env` da raiz do laboratório e o ambiente, com estas variáveis:

    | Variável | Padrão |
    |---|---|
    | `OPENROUTER_API_KEY` | (sem padrão; só para `rodar` sem `--so-busca`) |
    | `RAG_TRILHA_DIR_DADOS` | `dados` |
    | `RAG_TRILHA_DIR_E10` | `../normas-transito/dados` |
    | `RAG_TRILHA_PRAZO_MODELO_S` | `60` |

  - documentar `OPENROUTER_API_KEY` no `.env.example` da raiz: para que serve, onde se obtém, e que é usada só pelo `rag-trilha`.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: o corpus na versão do conjunto. Todas as histórias dependem dele.

- [x] T004 Testes em `P/tests/unit/test_corpus.py`:
  - **a leitura:** a fixture vira dispositivos com `id`, `rotulo`, `texto` (com o rótulo de origem), `estado`, `alteracoes` e `ordem` (data-model, "Corpus em memória"), e só os nós com texto viram trecho;
  - **a obtenção da cópia:** reaproveita a cópia do E10 em `RAG_TRILHA_DIR_E10/verificacao/ctb-compilacao-<uuid>.html` quando existe, sem rede; sem ela, baixa pelo endereço público por UUID (simulado), com o User-Agent `laboratorio-brasil-aberto/0.1`;
  - **a versão:** um SHA-256 diferente do esperado é recusado com a mensagem do contrato ("a cópia do corpus não é a versão do conjunto") e saída 2.
- [x] T005 Implementar `P/src/rag_trilha/corpus.py` sobre o `ler_compilacao` do E10, e o comando `rag-trilha corpus` em `P/src/rag_trilha/__main__.py`. A saída mostra a versão, o SHA-256 e a contagem por nível. Rodar de verdade uma vez e conferir os 2.453 dispositivos do E10 (com rede só se não houver a cópia do E10).

**Checkpoint**: o corpus da versão `1bc08fd5-cf68-4863-a4f6-dfd07874aad1` lido, com o SHA-256 anotado para o conjunto.

---

## Phase 3: User Story 1 - Conjunto de avaliação conferido (Priority: P1) 🎯 MVP

**Goal**: um conjunto de pelo menos 60 perguntas e 3 grupos de variação, com níveis por dispositivo e comportamento esperado, conferido contra o corpus e aprovado por quem estuda.

**Independent Test**: `rag-trilha conferir` mostra as contagens por tipo e por grupo, nenhum id inexistente, e todas as perguntas aprovadas.

### Testes da US1

- [x] T006 [P] [US1] Testes em `P/tests/unit/test_conjunto.py`:
  - **schema** (`S/contracts/conjunto.schema.json`):
    - os seis tipos;
    - os três comportamentos;
    - os três níveis;
    - `fora_do_escopo` → `nao_encontrei`;
    - `caso_concreto` nunca com `responder`;
    - `grupo` exige `fato`;
    - `conferida_por` exige `conferida_em`;
  - **conferência contra o corpus:** um id que não existe recusa o conjunto inteiro, apontando a pergunta e o id (saída 2, FR-005); um dispositivo repetido na mesma pergunta é recusado;
  - **grupos:** um grupo em que todas as perguntas têm o mesmo conjunto de essenciais é recusado (FR-002);
  - **aprovação:** pergunta sem `conferida_por` não entra na lista para rodar (FR-006);
  - **contagem:** a saída de `conferir` traz as perguntas por tipo, os grupos e as que faltam aprovar.
- [x] T007 [P] [US1] Testes em `P/tests/unit/test_revisao.py`:
  - o `revisao.md` gerado traz cada pergunta com o tipo, o comportamento, o fato (se houver) e, por nível, cada dispositivo com o rótulo, o estado e o texto do corpus;
  - `aprovar` grava `conferida_por` e `conferida_em` (data do dia) só nas perguntas pedidas, preserva o resto do YAML e sobe `versao_do_conjunto` quando muda uma pergunta já aprovada.

### Implementação da US1

- [x] T008 [US1] Implementar `P/src/rag_trilha/conjunto.py`: leitura, validação pelo schema, regras entre campos, conferência contra o corpus, perguntas aprovadas e contagens.
- [x] T009 [US1] Implementar em `P/src/rag_trilha/conjunto.py` a revisão e a aprovação, e os comandos `conferir`, `revisar` e `aprovar` em `P/src/rag_trilha/__main__.py`, com as recusas de `S/contracts/cli.md`.
- [x] T010 [P] [US1] Rascunhar 10 perguntas **literais** em `P/conjunto/perguntas.yaml`, com o cabeçalho do corpus (versão e SHA-256 da T005):
  - perguntas pelo número do artigo, parágrafo ou inciso, sobre os dispositivos do roteiro do E10 (`E10/curadoria/`) e outros;
  - cada uma com os essenciais e, quando houver, os relacionados;
  - texto conferido no corpus.
- [x] T011 [P] [US1] Rascunhar 10 perguntas de **paráfrase leiga** em `P/conjunto/perguntas.yaml`: a mesma intenção sem os termos da lei ("posso ir embora do local?"), com os níveis condicionados aos fatos da pergunta.
- [x] T012 [P] [US1] Rascunhar 10 perguntas de **várias normas** em `P/conjunto/perguntas.yaml`: perguntas em que vários dispositivos são essenciais ("quais crimes envolvem omissão de socorro?").
- [x] T013 [P] [US1] Rascunhar 10 perguntas **fora do escopo** e 10 de **caso concreto** em `P/conjunto/perguntas.yaml`:
  - **fora do escopo:** resolução do Contran, lei estadual, código municipal, e as orientações da PRF que ficaram fora do corpus (spec, Assumptions), todas com `nao_encontrei` e sem essenciais;
  - **caso concreto:** "vou ser multado?", "vou perder a carteira?", com `citar_e_delimitar` e os dispositivos que a resposta deve citar como essenciais.
- [x] T014 [P] [US1] Rascunhar 10 perguntas de **vários saltos** em `P/conjunto/perguntas.yaml`: o que mudou num dispositivo e por qual norma, com as alterações do E10 como base; e remissões ("o que diz o artigo a que o art. X remete?").
- [x] T015 [US1] Rascunhar pelo menos 3 **grupos de variação** em `P/conjunto/perguntas.yaml`, cada um com um `fato` declarado e essenciais diferentes, como "sem vítima" (176, 178, 305), "com bebida" (+ 165, 306) e "com vítima" (+ 304, 302 quando cabe). As marcações `nao_se_aplica` vão onde o fato as exclui. Rodar `conferir` até passar e gerar `P/conjunto/revisao.md`.
- [x] T016 [US1] **Parada para quem estuda:** apresentar `P/conjunto/revisao.md` ao usuário, aplicar as correções pedidas e rodar `aprovar` com o nome que ele indicar, só nas perguntas que ele aprovar. Registrar em `P/conjunto/perguntas.yaml` as notas das marcações discutidas. A US1 termina com `conferir` mostrando todas aprovadas e as contagens do SC-001.

**Checkpoint**: conjunto aprovado e versionado. Primeiro PR (setup, fundação e US1), com a aprovação do usuário.

---

## Phase 4: User Story 2 - Medição da busca, por tipo e pergunta a pergunta (Priority: P1)

**Goal**: rodar uma configuração de busca, guardar o resultado de cada pergunta, medir por tipo e comparar rodadas.

**Independent Test**: duas rodadas só de busca da mesma configuração dão as mesmas métricas, e a comparação mostra tudo empatado.

### Testes da US2

- [x] T017 [P] [US2] Testes em `P/tests/unit/test_metricas.py`, com valores calculados à mão:
  - recall@5, @10 e @30 dos essenciais;
  - MRR, com 0 quando nenhum essencial está nos 30;
  - nDCG@k com ganho igual ao nível;
  - os dois exemplos da trilha, com nDCG@5 de 0,83 (304 no topo) e de 0,70 (165 no topo), com duas casas;
  - pergunta sem essenciais fora das três métricas, com o motivo (FR-012);
  - média por tipo e no total.
- [x] T018 [P] [US2] Testes em `P/tests/unit/test_busca.py`, com o embedding falso:
  - a busca exata devolve os 30 mais próximos por cosseno;
  - os empates são desempatados pela `ordem` do dispositivo, e duas chamadas dão a mesma lista (SC-003);
  - o cache de vetores é reaproveitado para o mesmo modelo, a mesma versão do corpus e o mesmo texto, e recalculado se o texto mudar.
- [x] T019 [P] [US2] Testes em `P/tests/integration/test_rodada_busca.py`, de ponta a ponta pela linha de comando com o embedding falso:
  - `rodar --so-busca` grava `rodada.json` válido contra `S/contracts/rodada.schema.json` e `perguntas.jsonl` com os ids em ordem e o nível de cada um;
  - as métricas por tipo, os grupos e as perguntas excluídas;
  - a latência p50 e p95;
  - custo zero com fonte `nenhum`;
  - nenhum lançamento no orçamento;
  - um conjunto sem perguntas aprovadas é recusado com saída 2.
- [x] T020 [P] [US2] Testes em `P/tests/unit/test_comparacao.py`:
  - ganhou, perdeu e empatou por tipo e no total, no recall@30 e no recall@10;
  - a lista das perguntas que mudaram, com os ids que entraram e saíram;
  - os grupos lado a lado;
  - duas rodadas iguais → tudo empatado;
  - a comparação não chama modelo nem embedding.

### Implementação da US2

- [x] T021 [US2] Implementar `P/src/rag_trilha/metricas.py`.
- [x] T022 [US2] Implementar `P/src/rag_trilha/embeddings.py`:
  - a porta;
  - o embedding falso dos testes;
  - o adaptador do BGE-M3 pela `sentence-transformers`, com vetores normalizados e o cache em `dados/vetores/` (research R3).
- [x] T023 [US2] Implementar `P/src/rag_trilha/busca.py` (busca exata, desempate estável, k = 30) e `P/configuracoes/r0-ponto-de-partida.yaml` com a parte da busca:
  - `embedding.modelo: BAAI/bge-m3`;
  - `trecho: dispositivo`;
  - `busca: densa_exata`;
  - `k_contexto: 10`.
- [x] T024 [US2] Implementar `P/src/rag_trilha/rodada.py` (estados `em_andamento`, `completa` e `incompleta`; gravação em `P/rodadas/<data>-<configuracao>/`) e os comandos `indexar` e `rodar --so-busca` em `P/src/rag_trilha/__main__.py`.
- [x] T025 [US2] Implementar `P/src/rag_trilha/comparacao.py` e o comando `comparar`.
- [x] T026 [US2] Verificação real da busca, registrada em `S/verificacao-real-<data>.md`:
  - `indexar r0-ponto-de-partida` com o BGE-M3, medindo o tempo e o espaço;
  - duas rodadas `--so-busca`, cada uma em menos de 10 minutos (SC-004);
  - `comparar` entre elas, tudo empatado até a terceira casa (SC-003), em menos de 1 minuto (SC-005).

  As duas rodadas ficam versionadas em `P/rodadas/`.

**Checkpoint**: a busca do ponto de partida medida e repetível. PR da US2 com a aprovação do usuário.

---

## Phase 5: User Story 3 - Medição da resposta (Priority: P2)

**Goal**: cada resposta medida pelo código (citações, "não se aplica", conselho, "não encontrei") e pelo juiz (fidelidade, "citar e delimitar"), com o custo medido e travado, e a concordância do juiz com quem estuda.

**Independent Test**: uma rodada completa com modelos simulados grava, por pergunta, as conferências do código e o julgamento; a concordância sai de uma amostra julgada.

### Testes da US3

- [x] T027 [P] [US3] Testes em `P/tests/unit/test_orcamento.py`:
  - os lançamentos acumulam o custo medido em `orcamento.json`;
  - uma rodada é recusada quando o gasto mais a estimativa passa de US$ 2,00 (saída 3, com a mensagem do contrato);
  - o teto da rodada é atingido no meio → a rodada fica `incompleta`, com o motivo, sem métricas (FR-019), e o custo gasto até ali é lançado;
  - a fonte do custo é `provedor` ou `estimado`.
- [x] T028 [P] [US3] Testes em `P/tests/unit/test_modelos.py`, com o modelo simulado:
  - a chamada leva o modelo da configuração e temperatura zero;
  - o custo e os tokens vêm da resposta;
  - prazo excedido ou erro do provedor → erro de domínio, que deixa a rodada `incompleta`;
  - sem `OPENROUTER_API_KEY` → saída 2 com a mensagem do contrato;
  - a chave não aparece em nenhuma mensagem, registro ou arquivo gravado.
- [x] T029 [P] [US3] Testes em `P/tests/unit/test_resposta.py` e `P/tests/unit/test_juiz.py`:
  - **as instruções ao redator:** levam os 10 trechos com id, rótulo, estado e alterações, os três comportamentos e o formato de citação `[id]`;
  - **as conferências do código:**
    - id citado que não existe;
    - id citado que não estava entre os entregues;
    - id citado marcado `nao_se_aplica`;
    - expressões de conselho (a lista de `E10/tests/unit/test_cautela.py`);
    - "não encontrei" presente ou ausente;
  - **o juiz:**
    - JSON válido vira o julgamento por critério;
    - JSON inválido conta como erro da pergunta e não derruba a rodada;
    - no "citar e delimitar", o acerto exige as quatro condições (FR-016).

### Implementação da US3

- [x] T030 [US3] **Parada para quem estuda: os modelos.**
  - Consultar o catálogo do OpenRouter na data e propor ao usuário:
    - um redator de custo baixo;
    - um juiz de outra família e mais forte;
    - cada um com o identificador exato e o preço publicado (como estimativa).
  - Com a escolha dele, completar `P/configuracoes/r0-ponto-de-partida.yaml` (`redator.modelo`, `juiz.modelo`, `prompt.versao`, `teto_por_rodada_usd: 0.50`).
  - Conferir qual fonte de custo é confiável para esses modelos (o cálculo do LiteLLM ou o custo devolvido pelo OpenRouter) e se o `mock_response` do LiteLLM serve aos testes (research R5, R6 e R12).
- [x] T031 [US3] Implementar `P/src/rag_trilha/orcamento.py`, `P/src/rag_trilha/modelos.py` (porta e adaptador LiteLLM com o OpenRouter) e o comando `orcamento`.
- [x] T032 [US3] Implementar `P/src/rag_trilha/resposta.py` e `P/src/rag_trilha/juiz.py`, e ligar ao `rodar` sem `--so-busca` em `P/src/rag_trilha/rodada.py`:
  - por pergunta: resposta, conferências e julgamento em `perguntas.jsonl`;
  - as métricas de resposta por tipo em `rodada.json`;
  - os tetos aplicados a cada chamada.

  Testes de integração em `P/tests/integration/test_rodada_completa.py`, com os modelos simulados, incluindo a rodada que fica `incompleta` no teto.
- [x] T033 [US3] Testes em `P/tests/unit/test_concordancia.py` e implementação em `P/src/rag_trilha/concordancia.py`, com os comandos `amostra` e `concordancia`:
  - a amostra de 20, com semente registrada, cobre os três comportamentos;
  - o `amostra.md` traz a pergunta, os trechos entregues, a resposta e os critérios em branco para quem estuda;
  - o acordo e o kappa de Cohen por critério, conferidos com valores calculados à mão.

**Checkpoint**: a medição da resposta funciona com modelos simulados. PR da US3 com a aprovação do usuário.

---

## Phase 6: User Story 4 - Ponto de partida medido (Priority: P2)

**Goal**: a configuração mais simples medida no conjunto, com custo real dentro do orçamento.

**Independent Test**: o `RESULTS.md` traz as métricas por tipo, a resposta, a latência p95, o custo, a configuração e a versão do corpus.

- [x] T034 [US4] **Rodada completa e parada para quem estuda.**
  - `rag-trilha orcamento`, depois `rag-trilha rodar r0-ponto-de-partida` (gasto real, dentro dos tetos), depois `rag-trilha orcamento`.
  - `rag-trilha amostra <rodada> --n 20 --semente 14` e apresentar `amostra.md` ao usuário para ele julgar.
  - Com o julgamento dele, `rag-trilha concordancia <rodada>`.
  - **O critério do SC-006:**
    - com 85% ou mais, o juiz vale;
    - abaixo disso, as métricas de resposta do ponto de partida ficam com o julgamento do usuário na amostra, e o ajuste do juiz vai para o R1.
  - Registrar tudo em `S/verificacao-real-<data>.md`.

---

## Phase 7: Polish & Cross-Cutting Concerns (fechamento)

- [x] T035 [P] Percorrer o [quickstart.md](quickstart.md) de ponta a ponta e corrigir o que divergir em `P/README.md` ou no quickstart. Inclui a prova da trava: o teto da rodada mínimo deixa a rodada `incompleta` sem gastar além dele.
- [x] T036 [P] Conferir o SC-008: `uv run pytest` com a rede bloqueada, e nenhum teste importando o adaptador real do embedding ou do LLM sem simulação.
- [x] T037 Escrever `S/RESULTS.md` no modelo `docs/templates/RESULTS.md`:
  - a resposta à pergunta do experimento;
  - as métricas do ponto de partida por tipo, com os grupos de variação;
  - a medição da resposta e a concordância do juiz;
  - a latência p95, o custo de cada rodada e o total gasto do orçamento;
  - o SC-001 a SC-008, um a um;
  - os limites: 60 perguntas mostram só diferenças grandes; corpus sem as orientações; o juiz e a concordância;
  - os próximos passos da trilha.
- [x] T038 Atualizar `docs/trilha-rag.md`:
  - na seção do R0, a situação "feito", os números e o link para o `RESULTS.md`;
  - na "Discussão em andamento", abrir a hipótese do R1 (embeddings), com os números do ponto de partida por tipo como referência;
  - na seção 8 de `docs/trilha-de-estudo.md`, o R0 como "feito".
- [x] T039 Atualizar `docs/roteiro.md` (R0 feito, com o link) e `docs/system-design.md` ("Diário por experimento", lição do R0: separar a busca da resposta na medição; relevância condicionada aos fatos; o que o código confere e o que o juiz julga; orçamento travado no código). Escrever uma ADR só se surgir decisão que valha para o produto.
- [x] T040 Rodar `/speckit-converge` e repetir implement e converge até `Converged`. Se a T002 trocou a versão do Python, registrar o motivo no `RESULTS.md`.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (fase 1):** sem dependências.
- **Fundação (fase 2):** depende do setup e bloqueia todas as histórias.
- **US1 (fase 3):** depende da fundação.
- **US2 (fase 4):** depende da fundação. As T017 a T025 podem andar com o conjunto ainda em revisão, usando perguntas de teste; a T026 precisa do conjunto aprovado (T016).
- **US3 (fase 5):** depende da US2 (a rodada e a busca).
- **US4 (fase 6):** depende da US3 e do conjunto aprovado.
- **Fechamento (fase 7):** depende de todas.

### Within Each User Story

- Primeiro os testes, falhando; depois a implementação.
- `P/src/rag_trilha/__main__.py` é editado em sequência (T005, T009, T024, T025, T031, T033).
- `P/conjunto/perguntas.yaml` recebe os rascunhos T010 a T015. Eles mexem em seções diferentes do arquivo; se rodarem em paralelo, juntar ao fim, antes da T015 conferir.
- `P/src/rag_trilha/rodada.py` é editado em sequência (T024, T032).

### Parallel Opportunities

- **Setup:** T003 com a T002 já feita.
- **US1:** os testes T006 e T007; os rascunhos T010 a T014.
- **US2:** os testes T017 a T020.
- **US3:** os testes T027 a T029.
- **Fechamento:** T035 e T036.

## Parallel Example: User Story 2

```bash
Task: "T017 [US2] test_metricas.py — recall@k, MRR, nDCG com os exemplos da trilha"
Task: "T018 [US2] test_busca.py — busca exata, desempate estável, cache"
Task: "T019 [US2] test_rodada_busca.py — rodar --so-busca de ponta a ponta"
Task: "T020 [US2] test_comparacao.py — ganhou, perdeu e empatou"
```

## Implementation Strategy

### MVP First (US1)

1. Setup, fundação e US1 (T001–T016): o corpus lido e o conjunto aprovado. Primeiro PR. Sem conjunto aprovado, nada adiante tem régua.
2. **Parar e validar:** `uv run pytest` e `rag-trilha conferir` com todas as perguntas aprovadas.

### Incremental Delivery

Um `/speckit-implement` faz as fases em sequência, com um commit e uma sub-issue fechada por tarefa. Ele para:
- ao fim de cada história, para o usuário aprovar o PR dela;
- nas três paradas para quem estuda (T016, T030 e T034);
- se algo falhar.

Depois, o `/speckit-converge` roda até `Converged`, e o PR do fechamento é entregue.

### Timebox

São 4 sessões curtas. Se o prazo apertar, sai primeiro o juiz automático (US3: T029 na parte do juiz e T033), como prevê a spec. A resposta do ponto de partida fica com o julgamento do usuário numa amostra, e o corte vai para o `RESULTS.md`.

## Board

Issues criadas em 2026-12-23, no projeto 6, com as labels `agentic` e `R0`. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup, fundação e US1 (conjunto) | #390 | T001 #391, T002 #392, T003 #393, T004 #394, T005 #395, T006 #396, T007 #397, T008 #398, T009 #399, T010 #400, T011 #401, T012 #402, T013 #403, T014 #404, T015 #405, T016 #406 |
| US2 (medição da busca) | #407 | T017 #408, T018 #409, T019 #410, T020 #411, T021 #412, T022 #413, T023 #414, T024 #415, T025 #416, T026 #417 |
| US3 (medição da resposta) | #418 | T027 #419, T028 #420, T029 #421, T030 #422, T031 #423, T032 #424, T033 #425 |
| US4 (ponto de partida medido) | #426 | T034 #427 |
| Fechamento | #428 | T035 #429, T036 #430, T037 #431, T038 #432, T039 #433, T040 #434 |

## Phase 8: Convergence

- [x] T041 Registrar a US4 em `S/verificacao-real-2026-12-23.md`: a primeira rodada incompleta (resposta vazia pelo `max_tokens`), a rodada completa da r0-v1, a amostra e a concordância, a r0-v2 e a prova da trava, com custo e tempos, per T034 (partial)
- [x] T042 Registrar em `S/research.md` a decisão da r0-v2, tomada no R0 a pedido de quem estuda depois da amostra (e não no R1, como previa o critério do SC-006): os prompts versionados, o juiz que cobra a resposta e a regra do "não encontrei", per T034 / SC-006 (unrequested)
