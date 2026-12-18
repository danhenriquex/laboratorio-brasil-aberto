---
description: "Lista de tarefas do E12 — Custo das peças sempre ligadas do produto"
---

# Tasks: E12 — Custo das peças sempre ligadas do produto

**Input**: Documentos de design em `specs/013-pecas-sempre-ligadas/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [quickstart.md](quickstart.md)

**Tests**: incluídos só para as funções puras. A constituição (princípio IV) e a FR-012 pedem testes sem rede. As medições reais são verificações manuais, registradas com data em `specs/013-pecas-sempre-ligadas/medidas/`. Nas tarefas com teste:

1. escreva o teste primeiro e confirme que falha;
2. implemente;
3. rode a suíte inteira.

**Organization**: tarefas agrupadas por história de usuário.

- **Board (projeto 6):** cada fase tem uma issue mãe, e cada tarefa é uma sub-issue nativa dela, com o campo Priority:
  - setup, fundação, US1 e US2 → P0;
  - US3 e fechamento → P1.

  A tabela "Board" no fim deste arquivo traz os números.
- **Commits:** um por tarefa, com `Refs #<sub-issue>` na mensagem. Logo depois do commit, feche a sub-issue. A issue mãe vai para "In progress" quando a fase começa.
- **PRs:** um PR por história, aberto só quando o usuário aprovar, com `Closes #<mãe>`. Setup, fundação e US1 vão no primeiro PR.
- **Sem atribuição:** nenhum commit, PR, issue ou comentário leva atribuição ao Claude (`CLAUDE.md`).

**Regras que valem em todas as tarefas:**
- **Nada vai para a nuvem:** nenhum deploy, nenhum recurso do GCP criado, nenhuma imagem publicada em registro, nenhuma infraestrutura como código (FR-010, ADR 0004).
- **Segredos só no `.env`:** senhas do Postgres, do administrador do Keycloak e das contas de teste nunca aparecem em arquivo versionado, argumento de linha de comando registrado ou saída gravada em `medidas/` (Constituição IX).
- **Toda medida com procedência:** método, data UTC, configuração (versão da peça, limite de memória, máquina local) e número de repetições (FR-009).
- **User-Agent** `laboratorio-brasil-aberto/0.1` nas chamadas reais à CVM e ao SGS.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente)
- **[Story]**: a história de usuário da tarefa (US1, US2, US3)

## Path Conventions

- `P/` = `experiments/python/pecas-sempre-ligadas/`
- `M/` = `specs/013-pecas-sempre-ligadas/medidas/`
- `E9/` = `experiments/python/indicadores-cvm/` (só leitura; o código do E9 não muda)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: projeto, versões conferidas e as peças locais configuradas.

- [X] T001 Conferir na documentação oficial: a tag exata da série 26.8 do Keycloak (keycloak.org), a versão estável do Postgres 18 (postgresql.org) e as versões de PostgreSQL oferecidas pelo Cloud SQL (cloud.google.com). Registrar cada uma com o grau de verificação em `specs/013-pecas-sempre-ligadas/research.md` (R1). Se o Cloud SQL oferecer o 19, anotar a decisão de manter o 18 ou trocar, com o porquê
- [X] T002 Criar o projeto em `P/pyproject.toml` (Python 3.12, `httpx`, `psycopg[binary]` 3, `duckdb`; `pytest` no grupo de desenvolvimento), `P/README.md` com a pergunta e o timebox, e `P/.env.exemplo` só com os nomes `POSTGRES_SENHA`, `KEYCLOAK_ADMIN_SENHA`, `CONTA_USUARIO_SENHA`, `CONTA_ADMIN_SENHA` e `KEYCLOAK_LIMITE_MEMORIA`. Conferir que o `.gitignore` da raiz ignora `P/.env`
- [X] T003 [P] Criar `P/keycloak/Dockerfile` a partir da imagem oficial com a tag de T001, com `KC_DB=postgres`, `KC_HEALTH_ENABLED=true` e `kc.sh build`, e o comando `start --optimized --import-realm` com HTTP ligado e hostname não estrito (research R3). A imagem é só local, nunca publicada
- [X] T004 [P] Criar `P/keycloak/realm-produto.json` com o realm `produto`, o client `produto-web` (público, Authorization Code com PKCE S256, redirecionamento para `http://localhost`), o client `medicao` (público, só direct access grant, marcado na descrição como "só para medição") e os papéis de realm `usuario` (padrão) e `admin`. **Sem usuários nem senhas** (research R6)
- [X] T005 Criar `P/compose.yaml` com o Postgres 18 (script de inicialização que cria os bancos `produto` e `keycloak`, cada um com usuário próprio, ADR 0007) e o Keycloak construído de `P/keycloak/`, com `mem_limit` lido de `KEYCLOAK_LIMITE_MEMORIA`, as portas 8080 e 9000 só em `127.0.0.1` e o realm montado para importação. Subir uma vez e confirmar que `/health/ready` responde 200

**Checkpoint**: `docker compose up` sobe as duas peças e o realm aparece importado.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: as funções puras que todas as histórias usam, com testes sem rede.

- [X] T006 [P] Escrever `P/tests/unit/test_estatistica.py` e implementar `P/src/pecas/estatistica.py`: `mediana` e `percentil(valores, p)` por interpolação linear (o método padrão do numpy, citado na docstring), com erro para lista vazia. Casos: lista de 1 item, valores repetidos, p50/p95/p99 de 1 a 100
- [X] T007 [P] Escrever `P/tests/unit/test_memoria.py` e implementar `P/src/pecas/memoria.py`: ler `memory.current` e `memory.stat` do cgroup v2 do contêiner (via `docker exec ... cat /sys/fs/cgroup/...`), uso = `memory.current − inactive_file` em MB (research R4), e um amostrador que lê a cada 1 s e guarda o máximo. Testes com o conteúdo de `memory.stat` fixo como texto
- [X] T008 [P] Escrever `P/tests/unit/test_medidas.py` e implementar `P/src/pecas/medidas.py`: gravar uma Medida em JSON em `M/` com os campos do data-model. Regras: "`valor` não negativo", "`repeticoes` ≥ 1; partida ≥ 3 (FR-001); latência ≥ 100 (SC-003)", "`limite_memoria_mb` obrigatório para o Keycloak (R4)", `medido_em` em UTC. Recusar a gravação se algum campo tiver o valor de uma variável de senha do ambiente

**Checkpoint**: `uv run pytest` passa sem rede.

---

## Phase 3: User Story 1 - Consumo do provedor de identidade (Priority: P1) 🎯 MVP

**Goal**: memória em repouso, memória sob carga leve e partida a frio do Keycloak em modo de produção, em três limites de memória.

**Independent Test**: os três JSON `M/keycloak-<limite>.json` trazem as partidas (3 ou mais), a memória em repouso, a máxima, os logins falhos e o papel `admin` no token da conta admin.

- [X] T009 [US1] Escrever `P/tests/unit/test_keycloak.py` e implementar `P/src/pecas/keycloak.py`: token de administrador, criação das contas de teste `usuario` e `admin` (com o papel `admin`) pela API de administração, com as senhas do `.env`; login por senha no client `medicao`; renovação; busca do JWKS; e a extração dos papéis do payload do token. O teste cobre a extração com um token fixo montado no próprio teste
- [X] T010 [US1] Implementar `P/src/pecas/partida.py`: com o Postgres de pé e um limite de memória, repetir 3 vezes "remover o contêiner do Keycloak, subir de novo, medir o tempo até `/health/ready` e até o primeiro token". Mais de 180 s ou o processo morto por memória marcam a rodada como `falhou`, com o motivo (data-model, estados da Rodada)
- [X] T011 [US1] Implementar `P/src/pecas/carga.py`: 5 minutos sem uso e a leitura da memória em repouso; depois a carga da research R5 (1 login por segundo por 120 s, uma renovação por login, JWKS a cada 10 s), com o amostrador de memória de T007 rodando junto; contar logins e falhas
- [X] T012 [US1] Verificação manual: rodar partida e carga com os limites de 512, 768 e 1.024 MB e gravar `M/keycloak-512.json`, `M/keycloak-768.json` e `M/keycloak-1024.json`. Confirmar que o token da conta `admin` traz o papel `admin` (US1 cenário 4). Um limite em que o Keycloak não parte fica registrado como `falhou`, sem repetir à força
- [X] T013 [US1] Escrever a seção "Keycloak" do rascunho `specs/013-pecas-sempre-ligadas/RESULTS.md`: tabela por limite, o menor limite que funciona com folga e a comparação com os 1.250 MB do guia oficial (research R2)

**Checkpoint**: US1 respondida. O tamanho do Keycloak para o custo está definido.

---

## Phase 4: User Story 2 - Tamanho da base e latência da pergunta 6 (Priority: P1)

**Goal**: a base da CVM de 16 anos no Postgres, com tamanho medido, conferência contra o E9 e p95 da pergunta 6.

**Independent Test**: `M/tamanho.json`, `M/conferencia.json` (100% idêntica) e `M/latencia.json` (200 execuções ou mais, p95 contra 300 ms) existem, com procedência.

- [X] T014 [P] [US2] Criar `P/sql/esquema.sql`: as tabelas de `E9/src/indicadores_cvm/transformacao/tabelas.py` e a tabela `arquivos` do E9 em Postgres, com `varchar` → `text`, `decimal(38,2)` → `numeric(38,2)`, `double` → `double precision`; as mesmas chaves primárias; índices em `(codigo_cvm, ano)` para `motivos` e `premissas_aplicadas`; e `series_anuais (ano primary key, selic_ano numeric, ipca_ano numeric, fonte text, coletado_em timestamptz)` (research R7, R8)
- [X] T015 [P] [US2] Escrever `P/tests/unit/test_series.py` e implementar `P/src/pecas/series.py`: buscar no SGS as séries 4390 e 13522 de 2010 a 2025 e calcular a Selic e o IPCA do ano com as mesmas regras de `selic_do_ano` e `ipca_do_ano` de `E9/src/indicadores_cvm/cliente_e2.py`, gravando `M/series-anuais-<data>.csv` com fonte e `coletado_em`. Teste com uma série fixa, sem rede
- [X] T016 [US2] Verificação manual: gerar a base real de 2010 a 2025 com o serviço do E9 (`uv run indicadores-cvm` em `E9/`, depois `POST /v1/cargas` com o período) e registrar em `M/base-e9.json` a data, o caminho do DuckDB e, por ano, o `etag`, o SHA-256 e a data do arquivo (tabela `arquivos`)
- [X] T017 [US2] Escrever `P/tests/unit/test_conferencia.py` e implementar `P/src/pecas/copiar_base.py`: aplicar `P/sql/esquema.sql`, copiar as tabelas do DuckDB do E9 para o banco `produto` com a extensão `postgres` do DuckDB (`INSERT INTO pg.tabela SELECT ...`), rodar `VACUUM ANALYZE`, carregar o CSV de `series_anuais` e conferir a amostra de 10 empresas × 3 anos em todas as colunas de `resultados` e `documentos`. Decimais são comparados como decimais. A função de comparação é testada com linhas fixas
- [X] T018 [US2] Implementar `P/src/pecas/tamanho.py`: por tabela, `pg_relation_size`, `pg_indexes_size`, `pg_total_relation_size` e o número de linhas; o `pg_database_size` do banco `produto` e, à parte, o do banco `keycloak`. Gravar `M/tamanho.json`
- [X] T019 [US2] Criar `P/sql/pergunta6.sql` com as leituras de um pedido da pergunta 6 (empresa, documentos, resultados, motivos, premissas e `series_anuais` do período), como em `E9/src/indicadores_cvm/base.py`, e implementar `P/src/pecas/latencia.py`: 20 empresas variadas (grandes, pequenas, com motivos de vazio; o critério fica registrado), período de 2010 a 2025, 10 aquecimentos descartados, 200 execuções em ordem aleatória com a conexão aberta, p50/p95/p99/máximo, `EXPLAIN (ANALYZE, BUFFERS)` de cada consulta para uma empresa, e uma execução com cache frio depois de reiniciar o Postgres
- [X] T020 [US2] Verificação manual: rodar cópia, conferência, tamanho e latência, e gravar `M/conferencia.json` (SC-004: 100% idêntica), `M/tamanho.json`, `M/latencia.json` e `M/explain-pergunta6.txt`. Uma conferência diferente para tudo e vira achado
- [X] T021 [US2] Escrever a seção "Base e pergunta 6" do rascunho `specs/013-pecas-sempre-ligadas/RESULTS.md`: tamanho contra a estimativa do bloco 3 (perto de 1 milhão de linhas, centenas de MB), p95 contra 300 ms, índices usados e a margem que falta para a rede até o Cloud SQL

**Checkpoint**: US2 respondida. O tamanho do banco para o custo está definido.

---

## Phase 5: User Story 3 - Custo mensal e cabimento nos créditos (Priority: P2)

**Goal**: o custo mensal de cada peça dimensionada, os meses cobertos pelos créditos e uma alternativa para a peça mais cara.

**Independent Test**: `M/custo.json` traz cada peça com a configuração, a folga, o custo e os meses de crédito, e cada preço de `M/precos.json` tem fonte oficial, região, data e grau de verificação.

- [X] T022 [US3] Conferir na página oficial "Free Google Cloud features and trial offer" o valor, o prazo e as restrições dos créditos de avaliação, e gravar em `M/precos.json` (bloco `creditos`) com a URL, a data e o grau (research R10)
- [X] T023 [US3] Coletar nas páginas de preço oficiais, para `southamerica-east1` e, se a diferença for grande, `us-central1`: Cloud SQL para PostgreSQL (menor edição e máquina que comportam a base de T020, disco por GB-mês, backup), Cloud Run com cobrança por instância (vCPU-segundo e GiB-segundo, instância mínima) e Compute Engine (máquina pequena e disco) para a alternativa. Gravar cada item em `M/precos.json` com os campos do data-model: "`regiao`", "`valor_usd` por unidade", "`fonte` página oficial ou calculadora", "`consultado_em`", "`verificacao` confirmado, parcial ou nao_verificado"
- [X] T024 [US3] Escrever `P/tests/unit/test_custo.py` e implementar `P/src/pecas/custo.py`: dimensionar cada peça a partir das medidas (medida mais folga, com o porquê), calcular o custo mensal com 730 horas por mês e os meses cobertos como `min(valor_usd / custo_mensal_total, prazo_dias / 30)` (data-model). Testes com preços e medidas fixos
- [X] T025 [US3] Verificação manual: rodar o cálculo para as opções "Keycloak no Cloud Run com instância mínima 1 + Cloud SQL menor" e, como alternativas, "Keycloak numa VM pequena + Cloud SQL" e "Keycloak e Postgres na mesma VM", registrando o que cada uma perde (operação, disponibilidade). Gravar `M/custo.json` e escrever a seção "Custo" do rascunho do `RESULTS.md`

**Checkpoint**: a pergunta do experimento tem um número (SC-002).

---

## Phase 6: Polish & Cross-Cutting Concerns (fechamento)

- [X] T026 Fechar `specs/013-pecas-sempre-ligadas/RESULTS.md` pelo modelo `docs/templates/RESULTS.md`: a resposta à pergunta, as medidas, as premissas, os limites (medida local como indício) e os próximos passos
- [X] T027 [P] Atualizar o bloco 3 de `docs/arquitetura-produto.md` com as medidas, trocando "a medir" pelos números e mantendo a coluna "Conceito para estudar" (SC-001); atualizar a linha de custo do bloco 2
- [X] T028 [P] Acrescentar a entrada do E12 ao "Diário por experimento" de `docs/system-design.md` e a linha e o parágrafo do E12 em `docs/roteiro.md`
- [X] T029 [P] Completar `P/README.md` com os comandos de cada passo do `quickstart.md` e conferir que um passo a passo limpo reproduz as medidas na mesma ordem de grandeza (SC-006)
- [X] T030 Desligar as peças locais (`docker compose down -v`), conferir que nenhum segredo entrou em `M/` nem no histórico (`git grep` pelos nomes das variáveis de senha) e rodar a suíte final

---

## Dependencies & Execution Order

- **Setup (T001–T005)** → **Fundação (T006–T008)** → histórias.
- **US1 (T009–T013)** e **US2 (T014–T021)** são independentes entre si e podem correr em paralelo depois da fundação. Na máquina local, rode as medições de memória do Keycloak (T012) sem a carga do E9 (T016) ao mesmo tempo, para uma não distorcer a outra.
- **US3 (T022–T025)** depende das medidas de US1 (T012) e US2 (T020). T022 e T023 podem começar antes.
- **Fechamento (T026–T030)** depende de tudo.

## Parallel Example: User Story 2

```text
T014 esquema.sql  ─┐
T015 series.py    ─┼─> T017 copiar_base.py ─> T018, T019 ─> T020 ─> T021
T016 base do E9   ─┘
```

## Implementation Strategy

1. **MVP = US1.** O Keycloak é a peça com menos informação e provavelmente a mais cara. Com US1 pronta, o custo já tem o termo mais incerto.
2. **US2** fecha o tamanho do banco e valida o requisito de latência do bloco 2.
3. **US3** junta tudo num número.
4. **Corte no timebox:** se o prazo apertar, sai primeiro a carga leve (T011, e T012 fica só com partida e repouso), como a spec permite. O corte fica no `RESULTS.md`.

## Board

Issues criadas em 2026-12-18, no projeto 6. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup, fundação e US1 (fases 1 a 3) | #350 | T001 #351, T002 #352, T003 #353, T004 #354, T005 #355, T006 #356, T007 #357, T008 #358, T009 #359, T010 #360, T011 #361, T012 #362, T013 #363 |
| US2 | #364 | T014 #365, T015 #366, T016 #367, T017 #368, T018 #369, T019 #370, T020 #371, T021 #372 |
| US3 | #373 | T022 #374, T023 #375, T024 #376, T025 #377 |
| Fechamento (fase 6) | #378 | T026 #379, T027 #380, T028 #381, T029 #382, T030 #383, T031 #384, T032 #385 |

## Phase 7: Convergence

- [X] T031 Refazer o passo a passo do `experiments/python/pecas-sempre-ligadas/README.md` a partir de um ambiente limpo (volume removido, `.env` novo), ao menos `uv run pecas keycloak 768m`, `uv run pecas base` e `uv run pecas custo`, e registrar no `specs/013-pecas-sempre-ligadas/RESULTS.md` se as medidas ficam na mesma ordem de grandeza, retirando a limitação correspondente per SC-006 (partial)
- [X] T032 Fazer `custo()` em `experiments/python/pecas-sempre-ligadas/src/pecas/__main__.py` gravar em `specs/013-pecas-sempre-ligadas/medidas/custo.json` a data do cálculo, o método e os arquivos de medida e de preços usados como entrada, e regravar o arquivo per FR-009 (partial)
