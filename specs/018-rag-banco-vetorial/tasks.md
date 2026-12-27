---
description: "Lista de tarefas do S1 — Onde guardar os vetores: pgvector, ChromaDB e Qdrant"
---

# Tasks: S1 — Onde guardar os vetores: pgvector, ChromaDB e Qdrant

**Input**: documentos de design em `specs/018-rag-banco-vetorial/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [quickstart.md](quickstart.md)

**Tests**: incluídos, por exigência da constituição (princípio IV), da FR-015 e do SC-007. Em cada história:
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
- **Sem gasto:** o S1 não chama modelo (FR-013). Os bancos recebem os vetores guardados no R1. Se alguma tarefa parecer pedir uma chamada, pare e avise o usuário.
- **Segredos:** nenhum segredo novo. O PostgreSQL usa `trust`, e os três bancos só ouvem em `127.0.0.1` (research R9). A `OPENROUTER_API_KEY` continua só no `.env` e não é usada.
- **Contêiner desligado no fim:** toda tarefa que sobe um banco termina com `docker compose -f bancos/compose.yaml --profile <banco> down -v` e confere com `docker ps` (SC-008). Pare só os contêineres do experimento.
- **Um banco por vez**, para a memória de um não pesar no outro.
- **Nada ajustado no conjunto:** os parâmetros padrão são lidos da versão instalada, e a variante com mais candidatos é 100, fixada no plano. Mudar qualquer parâmetro para melhorar o número é parar e perguntar.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente).
- **[Story]**: história de usuário da spec (US1 a US3).

## Path Conventions

- `P/` = `experiments/python/rag-trilha/`
- `S/` = `specs/018-rag-banco-vetorial/`
- `R3/` = `specs/017-rag-busca-hibrida/`

---

## Phase 1: Setup

**Purpose**: o board, as versões e os contêineres.

- [x] T001 Puxar as issues do S1 (tabela "Board").
  - Atribuir a issue mãe de "Setup, fundação e US1" ao usuário.
  - No projeto 6, preencher o Status "In progress" e a Start date do dia.
  - Se algum passo falhar, pare e avise o usuário.
- [x] T002 Os contêineres e os clientes (research R2 e R9):
  - escrever `P/bancos/compose.yaml`, com um perfil por banco (`pgvector`, `qdrant`, `chroma`), as imagens fixadas por versão e digest, as portas em `127.0.0.1`, os volumes em `P/dados/bancos/<banco>/` e um healthcheck;
  - acrescentar `psycopg[binary]`, `qdrant-client` e `chromadb-client` ao `P/pyproject.toml`, nas versões estáveis vigentes;
  - pôr `P/dados/bancos/` no `.gitignore`;
  - acrescentar `psycopg`, `qdrant_client` e `chromadb` à trava de import de `P/tests/conftest.py`.

  Rode a suíte inteira.
- [x] T003 **Conferir os padrões na versão instalada** (verificação real, sem custo; research R3 a R5):
  - subir cada banco sozinho e anotar a versão;
  - **pgvector:** o limite de dimensões do HNSW em `vector` e `halfvec` e o `hnsw.ef_search`, `m` e `ef_construction` padrão;
  - **Qdrant:** `m`, `ef_construct`, `full_scan_threshold`, `indexing_threshold` e `default_segment_number` padrão, lidos de uma coleção criada sem parâmetros;
  - **ChromaDB:** a configuração devolvida por uma coleção criada sem parâmetros (distância, `max_neighbors`, `ef_construction`, `ef_search`), e se há busca exata.

  Registrar em `S/verificacao-real-<data>.md`, com a fonte de cada número. Desligar cada banco. Se algum padrão invalidar o plano, por exemplo o ChromaDB devolver menos de 100 vizinhos, pare e avise o usuário.

---

## Phase 2: Fundação (o protocolo, a rodada pelo banco e a régua)

**Purpose**: a rodada busca pelo banco com a mesma entrega e as mesmas métricas do R3, e a exata do pgvector reproduz a densa. Bloqueia todas as histórias.

- [x] T004 [P] Testes (data-model; `S/contracts/cli.md`; `S/contracts/carga.schema.json`):
  - `P/tests/unit/test_banco_config.py`: o bloco `banco` lido com o nome, o índice, a precisão, os parâmetros e os vizinhos; as recusas do contrato (banco desconhecido, parâmetro que o banco não tem, `halfvec` fora do pgvector, `hnsw` em `vector` no pgvector, `padrao` fora do Qdrant); sem o bloco, a densa continua em NumPy;
  - `P/tests/unit/test_vizinhos.py`: os vizinhos em comum com a exata nos 30 e nos 100, por conjunto e não por ordem; os vizinhos devolvidos (menor e mediana) quando o banco traz menos de 100;
  - `P/tests/integration/test_rodada_banco.py`, com um banco falso em NumPy:
    - o banco exato reproduz as listas da densa e dá vizinhos em comum 1,0;
    - um banco que "perde" vizinhos baixa os vizinhos em comum e muda a entrega;
    - a rodada registra o banco, os parâmetros da carga, a latência do cliente e valida contra o `rodada.schema.json`;
    - as recusas: sem `--so-busca`, banco desligado (com a mensagem que diz como subir) e carga de outra configuração;
  - o `carga.schema.json` do pacote igual ao do contrato, e uma carga do banco falso validando contra ele.
- [x] T005 Implementar:
  - `P/src/rag_trilha/banco/__init__.py`: o `Protocol` `Banco`, o `ErroBanco` (saída 2) e a leitura do bloco `banco`;
  - `P/src/rag_trilha/banco/medidas.py`: os vizinhos em comum, os devolvidos e a memória pelo `docker stats`;
  - na `P/src/rag_trilha/rodada.py`, a densa pelo banco, com os vizinhos em comum e a latência do cliente (5 consultas de aquecimento descartadas);
  - no `P/src/rag_trilha/__main__.py`, o `indexar` com banco grava `P/bancos/cargas/<configuração>.json`;
  - os campos novos no `rodada.schema.json` (opcionais) e o `P/src/rag_trilha/esquemas/carga.schema.json`.

  Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T006 O pgvector:
  - testes em `P/tests/unit/test_pgvector_sql.py`, só das funções puras: a tabela (`id`, `artigo`, `ordem`, `alteracoes text[]`, `embedding vector(3072)`), o índice sobre `(embedding::halfvec(3072)) halfvec_cosine_ops`, a consulta exata em `vector` e em `halfvec`, a consulta pelo índice com o mesmo cast, e o `SET hnsw.ef_search` só quando a configuração pede;
  - `P/src/rag_trilha/banco/pgvector.py`, com o `psycopg` importado só ao conectar; a carga em lotes; a versão do PostgreSQL e da extensão; o espaço por `pg_total_relation_size`;
  - as configurações `P/configuracoes/s1-pgvector-exato.yaml`, `s1-pgvector-exato-halfvec.yaml` e `s1-pgvector-hnsw.yaml`.

  Rode a suíte inteira.
- [x] T007 **A régua no banco** (verificação real, sem custo): subir o pgvector, rodar `indexar s1-pgvector-exato` e depois `rodar s1-pgvector-exato --so-busca`, e comparar com a densa do R3 (`2026-12-24-195147-r2-pequeno-grande`).

  Esperado:
  - 59 empates;
  - 0,754 com 2.000 caracteres e 0,939 com 4.000;
  - vizinhos em comum 1,000 nos 30 e nos 100 (SC-002).

  Se diferir, pare e avise o usuário. Desligar o banco. Registrar em `S/verificacao-real-<data>.md`.

**Checkpoint**: a rodada pelo banco reproduz a densa.

---

## Phase 3: User Story 1 — Os mesmos vizinhos em cada banco (Priority: P1) 🎯 MVP

**Goal**: cada banco medido com busca exata, quando houver, e com o HNSW padrão; os vizinhos em comum e o recall da trilha contra a densa do R3.

**Independent Test**: as rodadas de cada banco comparadas com a densa do R3: vizinhos em comum, recall com 2.000 e 4.000 caracteres e o teste pareado.

- [x] T008 [P] [US1] O Qdrant:
  - testes em `P/tests/unit/test_qdrant_filtro.py`, só das funções puras: a coleção com a distância `Cosine`; os parâmetros da busca exata (`exact`), do padrão e do HNSW forçado (`indexing_threshold = 1` e `full_scan_threshold = 10`; a T003 mostrou que 0 desliga a indexação); o filtro `must` sobre o payload;
  - `P/src/rag_trilha/banco/qdrant.py`, com o `qdrant_client` importado só ao conectar; a espera até a coleção ficar `green`; o `indexed_vectors_count` na carga;
  - as configurações `s1-qdrant-exato.yaml`, `s1-qdrant-padrao.yaml` e `s1-qdrant-hnsw.yaml`.

  Rode a suíte inteira.
- [x] T009 [P] [US1] O ChromaDB:
  - testes em `P/tests/unit/test_chroma_where.py`, só das funções puras: a coleção com `cosine` e os parâmetros padrão; a chave booleana por lei no metadado (research R7); o `where`;
  - `P/src/rag_trilha/banco/chroma.py`, com o `chromadb` importado só ao conectar; a espera até o buffer ir para o HNSW, registrando como foi confirmado; a configuração efetiva lida da coleção;
  - a configuração `s1-chroma-hnsw.yaml`.

  Rode a suíte inteira.
- [x] T010 [US1] **pgvector, aproximado** (verificação real, sem custo):
  - rodar duas vezes cada uma: `s1-pgvector-exato-halfvec` e `s1-pgvector-hnsw` (SC-003);
  - `comparar` cada uma com a exata em `vector` e com a densa do R3;
  - registrar quantos vizinhos o HNSW padrão devolveu (o achado possível do `ef_search` 40) e quantos artigos a entrega encheu;
  - desligar o banco e registrar.
- [x] T011 [US1] **Qdrant** (verificação real, sem custo):
  - rodar duas vezes cada uma: `s1-qdrant-exato`, `s1-qdrant-padrao` e `s1-qdrant-hnsw`;
  - registrar o `indexed_vectors_count` de cada carga: se o padrão montou o grafo ou buscou de forma exata;
  - comparar com a densa do R3; desligar o banco e registrar.
- [x] T012 [US1] **ChromaDB** (verificação real, sem custo):
  - rodar duas vezes a `s1-chroma-hnsw`;
  - comparar com a densa do R3, que é a referência dele se não houver busca exata;
  - desligar o banco e registrar.

**Checkpoint**: US1 completa. Parar para o usuário aprovar o PR de setup, fundação e US1.

---

## Phase 4: User Story 2 — Tempo, espaço e consulta (Priority: P1)

**Goal**: a carga, a latência, o filtro e a junção de cada banco.

**Independent Test**: a carga de cada banco com tempo, espaço e memória em repouso; a latência do cliente e, quando houver, a do banco; o filtro amplo e o seletivo; a junção no pgvector.

- [x] T013 [P] [US2] Testes:
  - `P/tests/unit/test_filtro.py`:
    - a escolha das leis pela contagem no corpus: a ampla e a seletiva, com cerca de 1% dos dispositivos;
    - a exata em NumPy sobre o subconjunto;
    - o registro por pergunta (quantos vieram, todos com o atributo, os vizinhos em comum);
    - o resumo;
  - `P/tests/integration/test_filtro_cli.py`, com o banco falso: o comando `filtro` grava `P/bancos/filtros/<configuração>--<lei>.json`, e um banco que devolve dispositivos fora do filtro é apontado;
  - a junção do pgvector em `P/tests/unit/test_pgvector_sql.py`: a busca com a tabela `fonte` (versão do corpus e data da cópia) numa consulta só;
  - a latência no banco: o `Execution Time` do `EXPLAIN (ANALYZE)` e o `time` do Qdrant, lidos de respostas gravadas.
- [x] T014 [US2] Implementar o comando `filtro`, a latência no banco onde ele informa e a junção no pgvector (`P/src/rag_trilha/banco/*.py`, `P/src/rag_trilha/__main__.py`). No pgvector, o filtro roda com e sem `hnsw.iterative_scan`. Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T015 [US2] **Carga, latência, filtro e junção** (verificação real, sem custo), um banco por vez:
  - a carga de cada configuração com HNSW: tempo, espaço e memória em repouso;
  - a latência do cliente e do banco, ao lado dos 1,5 ms da busca exata em NumPy;
  - os dois filtros em cada banco;
  - a junção no pgvector;
  - nos outros bancos, o que seria preciso fazer fora deles.

  Desligar cada banco e registrar em `S/verificacao-real-<data>.md`.

**Checkpoint**: US2 completa. Parar para o usuário aprovar o PR da US2.

---

## Phase 5: Opcionais (FR-005)

**Purpose**: mais candidatos no HNSW e a tendência com mais vetores. Saem primeiro se o timebox apertar.

- [x] T016 Criar `s1-pgvector-hnsw-ef100.yaml`, `s1-qdrant-hnsw-ef100.yaml` e, se o `ef_search` padrão do ChromaDB for menor que 100, `s1-chroma-hnsw-ef100.yaml`. Rodar cada uma duas vezes, comparar com a do padrão e com a densa do R3, e registrar em `S/verificacao-real-<data>.md` quanto recall voltou e quanto tempo custou.
- [x] T017 O corpus sintético (research R10): o comando `sintetico <configuração> --n 20000`, com testes de geração (semente fixa, norma 1, a dimensão) e de registro, com o banco falso. Medir, em cada banco, a carga, o índice, o espaço, a memória e a latência com busca exata e com HNSW. Tentar 50.000 só se couber na memória. Registrar.

**Checkpoint**: parar para o usuário aprovar o PR das opcionais.

---

## Phase 6: User Story 3 — Hipótese conferida e o que operar (Priority: P2)

**Goal**: a tabela por banco, o passo S1 no JSON da trilha e o que cada banco pediria para operar.

**Independent Test**: `tabela` com as rodadas do S1 traz o banco, o índice, os vizinhos em comum e a latência; `resumo` traz o passo S1 e valida contra o contrato.

- [x] T018 [P] [US3] Testes:
  - `P/tests/unit/test_tabela.py`: as colunas banco (nome, índice, precisão) e vizinhos em comum nos 30 e nos 100; a densa em NumPy mostra "memória"; o tamanho do índice vem da carga do banco;
  - `P/tests/unit/test_resumo.py`: a configuração resumida ganha o banco (nulo nas rodadas antigas), e o JSON valida contra o `trilha.schema.json` revisado.
- [x] T019 [US3] Implementar as colunas em `P/src/rag_trilha/tabela.py`, o banco no `P/src/rag_trilha/resumo.py` e no `R3/contracts/trilha.schema.json` (e na cópia do pacote). Atualizar `P/README.md`. Rode a suíte inteira.
- [x] T020 [US3] O bloco do S1 em `P/referencias.yaml`, com a hipótese e as rodadas de referência, e o `docs/dados/trilha-rag.json` gerado de novo. Gerar `S/tabela.md` com as rodadas de todos os bancos, cada uma contra a densa do R3.

**Checkpoint**: US3 completa. Parar para o usuário aprovar o PR da US3.

---

## Phase 7: Fechamento

- [x] T021 [P] Percorrer o [quickstart.md](quickstart.md) e corrigir o que divergir em `P/README.md` ou no quickstart.
- [x] T022 [P] Conferir:
  - **SC-007:** `uv run pytest` com a rede bloqueada, sem nenhum cliente de banco importado;
  - **SC-008:** nenhum contêiner nem volume do experimento ligado (`docker ps -a`, `docker volume ls`).
- [x] T023 Escrever `S/RESULTS.md` no modelo `docs/templates/RESULTS.md`:
  - a resposta à pergunta e a tabela;
  - o veredito de cada item da hipótese, com o número (SC-006);
  - os achados do "padrão": o `ef_search` do pgvector e o grafo do Qdrant;
  - o filtro e a junção;
  - o que cada banco pediria para operar no produto, contra o Postgres que já existe (ADR 0012);
  - os SC-001 a SC-008, um a um;
  - as limitações, incluindo:
    - o ChromaDB em contêiner e não embutido;
    - o filtro pela lei no lugar da vigência;
    - os vetores aleatórios do sintético;
  - o banco escolhido, com o motivo.

  Depois, atualizar o veredito do S1 no `P/referencias.yaml` e gerar de novo o `docs/dados/trilha-rag.json`.
- [x] T024 Atualizar:
  - `docs/trilha-rag.md`: o S1 feito, os números, a hipótese conferida, o banco escolhido e a discussão do R4 aberta (FR-017);
  - a seção 8 de `docs/trilha-de-estudo.md`;
  - `docs/roteiro.md`;
  - o "Diário por experimento" de `docs/system-design.md`.

  Uma ADR só se surgir decisão que valha para o produto.
- [x] T025 Rodar `/speckit-converge` e repetir implement e converge até `Converged`.

---

## Dependencies & Execution Order

- **Setup e fundação** (fases 1 e 2) bloqueiam tudo. A T003 confere os padrões antes de escrever os adaptadores, e a T007 prova a régua antes das rodadas aproximadas.
- **US1** (fase 3) depende da fundação. A T008 e a T009 são independentes entre si.
- **US2** (fase 4) depende dos três adaptadores da US1.
- **Opcionais** (fase 5) dependem da US1. A T017 depende também da T015.
- **US3** (fase 6) depende das rodadas das fases 3 a 5.
- **Fechamento** (fase 7) depende de todas.

**Dentro das histórias:**
- primeiro os testes, falhando; depois a implementação;
- `rodada.py` e `__main__.py` são editados em sequência (T005, T014, T017).

**Paralelo:**
- T004 com a T006 (arquivos diferentes);
- T008 com a T009;
- T013 com a T018;
- T021 com a T022.

## Implementation Strategy

1. **Setup, fundação e US1** (T001 a T012): a régua no banco e os três bancos medidos. Primeiro PR.
2. **US2** (T013 a T015): carga, latência, filtro e junção. Segundo PR.
3. **Opcionais** (T016 e T017): terceiro PR, se couber.
4. **US3 e fechamento** (T018 a T025): a hipótese conferida e o JSON da trilha. Um PR para a US3 e outro para o fechamento.

**Timebox:** 2 sessões curtas. Se apertar, sai primeiro a fase 5, inteira. O corte vai para o `RESULTS.md`.

## Board

Issues criadas em 2026-12-26, no projeto 6, com as labels `agentic` e `S1`. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup, fundação e US1 (os mesmos vizinhos) | #540 | T001 #541, T002 #542, T003 #543, T004 #544, T005 #545, T006 #546, T007 #547, T008 #548, T009 #549, T010 #550, T011 #551, T012 #552 |
| US2 (tempo, espaço e consulta) | #553 | T013 #554, T014 #555, T015 #556 |
| Opcionais (mais candidatos e o sintético) | #557 | T016 #558, T017 #559 |
| US3 (hipótese conferida e o que operar) | #560 | T018 #561, T019 #562, T020 #563 |
| Fechamento | #564 | T021 #565, T022 #566, T023 #567, T024 #568, T025 #569 |

## Phase 8: Convergence

- [x] T026 Trazer para o `S/RESULTS.md`, por banco, o tempo de carga e o de montar o índice com os 1.910 vetores, ao lado do espaço e da memória em repouso, per FR-009 (partial)
