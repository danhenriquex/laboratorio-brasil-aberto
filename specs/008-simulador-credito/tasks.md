---
description: "Lista de tarefas do E5 — Simulador de crédito (SAC e Price)"
---

# Tasks: E5 — Simulador de crédito (SAC e Price)

**Input**: Documentos de design em `specs/008-simulador-credito/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/simulador-credito/openapi.yaml](../../contracts/simulador-credito/openapi.yaml), [quickstart.md](quickstart.md)

**Tests**: incluídos. A constituição (princípio IV) exige testes sem rede, e os FR-037 e FR-040 pedem a conformidade com o contrato verificada automaticamente. Em cada história:

1. escreva os testes primeiro e confirme que falham;
2. implemente;
3. rode a suíte inteira.

Todo teste de integração valida o corpo da resposta contra o `openapi.yaml` (R15). Toda simulação feita em teste passa pela verificação das invariantes do data-model (`Invariantes.verificar`, T017).

**Referência de comportamento**: o E4 (`experiments/java/localidades/`) é a referência executável de configuração, erros, problem+json, correlação, cache, registro, métricas e testes com WireMock. As peças são **copiadas e adaptadas**, nunca importadas (R2; ADR 0003).

**Organization**: tarefas agrupadas por história de usuário. O experimento inteiro vai numa branch (`008-simulador-credito`) e num PR para a `develop`, com **um commit por fase**: setup e fundação juntos, depois US1 a US7 e o fechamento. A mudança no E2 entra no mesmo PR, na fase da US4 (ADR 0003, regra 4). A issue única do experimento no board espelha estas fases em checkboxes. **Nenhum commit, PR, issue ou comentário leva atribuição ao Claude** (`CLAUDE.md`).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente)
- **[Story]**: história de usuário da spec (US1 a US7)

## Path Conventions

- **Projeto:** `experiments/java/simulador-credito/`, chamado de **`P/`** abaixo.
- **Código:** `P/src/main/java/io/github/danhenriquex/brasilaberto/simulador/`, chamado de **`J/`**; testes em `P/src/test/java/io/github/danhenriquex/brasilaberto/simulador/`, chamado de **`T/`**.
- **Contrato e casos de referência:** `contracts/simulador-credito/`, chamado de **`C/`**; casos em `C/casos-referencia/`, chamado de **`CR/`**.
- **E2:** `experiments/python/series-bcb/`, chamado de **`E2/`**; fixtures em `contracts/series-bcb/fixtures-bcb/`.
- **E4 (referência):** `experiments/java/localidades/`, chamado de **`E4/`**.
- **Comandos:** `(cd experiments/java/simulador-credito && ./mvnw verify)` para os testes; `./mvnw spring-boot:run` para subir o serviço; `(cd contracts/simulador-credito/casos-referencia && uv run --no-project python gerar_casos.py)` para os casos.
- **Base do E2 nos testes:** o WireMock, numa porta livre, no lugar de `SIMULADOR_CREDITO_SERIES_URL`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: issue no board, JDK, projeto Maven, gerador de casos de referência e README.

- [X] T001 Criar a issue única do E5 no GitHub, no formato da issue #110 do E3, **sem atribuição ao Claude**, e anotar o número dela neste arquivo (substituindo "a criar" nesta tarefa):
  - título "Simulador de crédito (SAC e Price)", labels `E5` (criar se não existir, com a descrição "Experimento E5: simulador de crédito (SAC e Price)") e `backend`;
  - corpo: a pergunta do experimento, os caminhos da spec e do contrato, a frase "A fonte da verdade é o `specs/008-simulador-credito/tasks.md`; esta issue espelha as fases. O PR único do experimento fecha a issue." e as fases deste arquivo em checkboxes;
  - adicionar ao projeto 6 ("Laboratório Brasil Aberto", dono `danhenriquex`) com `gh project item-add`, e preencher Status "In progress", Priority P0, Size L e Start date do dia com `gh project item-edit` (ids via `gh project field-list 6 --owner danhenriquex --format json`);
  - atribuir ao usuário (`gh issue edit --add-assignee @me`).

  Issue: [#112](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/112), criada em 2026-12-13 antes do `/speckit-implement`, já no board (In progress, P0, L).
- [X] T002 Instalar e confirmar o JDK (R1): `brew install --cask temurin@25` e `java -version` (deve mostrar 25). Se a instalação pedir senha ou falhar, parar e pedir ao usuário que a rode. Registrar a versão exata em `specs/008-simulador-credito/research.md`, seção "Decisões da implementação".
- [X] T003 Criar o projeto Maven em `P/`, espelhando o `E4/pom.xml` e o wrapper (`E4/mvnw`, `E4/mvnw.cmd`, `E4/.mvn/`):
  - `groupId` `io.github.danhenriquex.brasilaberto`, `artifactId` e `finalName` `simulador-credito`, versão `0.1.0`, `java.version` 25, pai `spring-boot-starter-parent` 4.1.3;
  - dependências do E4 (`webmvc`, `validation`, `actuator`, `micrometer-registry-prometheus`; testes `webmvc-test`, `actuator-test`, `wiremock-standalone` 3.13.2) mais, em teste, `com.networknt:json-schema-validator` e `com.fasterxml.jackson.dataformat:jackson-dataformat-yaml` (versões conferidas no Maven Central na hora e registradas em "Decisões da implementação");
  - `J/SimuladorApplication.java` com `main`;
  - rodar `./mvnw verify` uma vez com rede para baixar as dependências; depois disso, `./mvnw -o verify` deve passar.
- [X] T004 [P] Criar o gerador independente `CR/gerar_casos.py` (Python 3.11+, só biblioteca padrão: `decimal` com `getcontext().prec = 34`, `ROUND_HALF_UP` para dinheiro; R3, R15), que **não** compartilha código nem estrutura com o Java:
  - implementa as fórmulas do research R4 a R6 (Price, SAC, trechos, última parcela com `A = S`, taxa anual para mensal por equivalência composta, vencimentos com `k` meses a partir da contratação e último dia do mês quando o dia não existe);
  - escreve um JSON por caso em `CR/` (`{"pedido": {...}, "esperado": {"parcelas": [...], "totais": {...}}}`, com dinheiro como texto de 2 casas, como no contrato);
  - nesta fase, os casos sem custos, carência nem extras, **10 por sistema** (SC-001): `price-1290-4m-1_99am` (prestação `338.70`, a da Calculadora do Cidadão; R10), `sac-1290-4m-1_99am` (amortização `322.50`), taxa zero (`100000.00`, 12 meses: 11 × `8333.33` e a última `8333.37`), prazo de 1 mês, prazo de 600 meses, valor mínimo (`100.00`), valor máximo (`100000000.00`), taxa anual (`12` % a.a.), taxa alta (`30` % a.m.) e contratação em 31 de janeiro (vencimento em 28 ou 29 de fevereiro);
  - `CR/README.md` com as fórmulas, a origem de cada caso, a data (2026-12-13) e o comando para regenerar. Rodar o gerador e versionar os JSON.
- [X] T005 [P] Criar `P/README.md`: a pergunta do E5, os pré-requisitos (JDK 25, `uv` para o E2 e os casos), os comandos de teste e de execução, a tabela de rotas e as variáveis `SIMULADOR_CREDITO_*` (copiadas de `C/README.md`), o aviso da Constituição VIII e links para o quickstart, o contrato e a ADR 0003.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: configuração, relógio, erros, números exatos, leitura do pedido, aplicação com problem+json, correlação e validação de contrato.

**⚠️ CRITICAL**: nenhuma história começa antes desta fase terminar.

### Testes da fundação (escrever primeiro)

- [X] T006 [P] Criar o apoio de testes em `T/apoio/`, adaptado do `E4/src/test/.../apoio/`:
  - `RelogioFalso` (instante inicial `2026-12-13T15:00:00.123Z`, "hoje" em `America/Sao_Paulo`, `avancar(segundos)`);
  - `Contrato.java`: carrega `C/openapi.yaml` com `jackson-dataformat-yaml`, monta os schemas de `components.schemas` num `JsonSchemaFactory` Draft 2020-12 (resolvendo `$ref` locais, `allOf` com `unevaluatedProperties: false` e `oneOf` com `type: 'null'`) e oferece `validarResposta(status, corpo, schema)` e `validarProblema(corpo)`;
  - `CasosReferencia.java`: lê os JSON de `CR/` a partir da raiz do repositório (sobe até achar `contracts/simulador-credito`);
  - bloqueio de rede: um `ProxySelector` padrão que recusa qualquer destino fora de `127.0.0.1`, `::1` e `localhost` nos testes, registrado numa extensão JUnit aplicada a todas as classes (como o `conftest.py` dos serviços Python).
- [X] T007 [P] Escrever `T/apoio/ContratoTest.java`: o `openapi.yaml` é carregado; um corpo de `RespostaSimulacao` sem `meta` é recusado; um `PedidoSimulacao` com um campo `cpf` a mais é recusado (FR-035); um `Dinheiro` `"1.5"` é recusado e `"1.50"` aceito.
- [X] T008 [P] Escrever `T/config/ConfiguracaoTest.java`, adaptado do E4:
  - os padrões do R14 e R13: `127.0.0.1`, `8005`, `http://127.0.0.1:8002`, `12`, `3600` e os limites de entrada;
  - a leitura de cada `SIMULADOR_CREDITO_*`, com a URL sem barra final;
  - a recusa, com mensagem que cita a variável e o valor, de `abc`, `0`, `-1`, `NaN`, `inf` e `infinity` em prazo e validade; de `ftp://x` na URL; de `abc` e `99999` na porta (regra da ADR 0001 sobre valores não finitos).
- [X] T009 [P] Escrever `T/dominio/NumerosTest.java` para `Dinheiro`, `Percentual` e `Matematica` (R3):
  - `Dinheiro.ler`: `"100000.00"`, `"100000"`, `"0.1"` e o número JSON `100000.5` aceitos; `"1.005"`, `"abc"`, `""`, `"1e3"` e `"-0.001"` recusados com `EntradaInvalida`; o número JSON é lido pelo texto original, nunca por `double` (`0.1` sai `"0.10"`);
  - `Dinheiro.arredondar`: `0.005` → `0.01`, `0.004999` → `0.00`, `-0.005` → `-0.01` (`HALF_UP`); `formatar` sempre com 2 casas;
  - `Percentual.ler`: até 6 casas; `"1.0000001"` recusado; `formatar` com 6 casas;
  - `Matematica.raiz(x, n)`, `exp`, `ln` e `potencia(base, expoenteFracionario)` com 34 dígitos: `(1.12)^(1/12)` igual a `1.009488792934583...` nos 20 primeiros dígitos (valor conferido pelo `CR/gerar_casos.py`); `exp(ln(x)) = x` até 10⁻³⁰ para valores de 0,5 a 50; nenhum método aceita ou devolve `double`.
- [X] T010 [P] Escrever `T/api/LeituraPedidoTest.java` para a leitura do corpo cru (FR-029, FR-031):
  - corpo vazio, JSON inválido, raiz que não é objeto e campo desconhecido → `entrada-invalida` em problem+json, com `erros` não vazio;
  - **todos** os campos recusados vêm juntos: `{"valor":"-1","prazo_meses":0,"sistema":"xyz","taxa":{}}` → 4 itens em `erros`, com `campo` em notação de caminho (`valor`, `prazo_meses`, `sistema`, `taxa`);
  - a regra de cada campo da US1, citada do data-model: `valor` "de `100.00` a `100000000.00`; no máximo 2 casas"; `prazo_meses` "de 1 a 600"; `sistema` "`sac` \| `price`"; `data_contratacao` "de `2000-01-01` até hoje + 1 ano"; `taxa` "exatamente uma forma", `informada` com `valor` "≥ 0, até 6 casas" e `periodo` "`mensal` \| `anual`", e "a taxa mensal resultante ≤ 30%".

### Implementação da fundação

- [X] T011 [P] Implementar `J/config/Configuracao.java` (record com `host`, `porta`, `seriesUrl`, `prazoSeries`, `validade` e os limites do R13; `doAmbiente(Map<String,String>)` com as regras do T008, recusando não finitos antes de comparar) e copiar `J/config/Montagem.java` e o relógio do E4, adaptados. Os testes do T008 passam.
- [X] T012 [P] Copiar e adaptar os erros do E4 em `J/erros/`: `ErroDominio` e as subclasses `EntradaInvalida` (400, com a lista `erros` de `{campo, mensagem}`), `FonteIndisponivel` (502), `FonteLenta` (504), `RespostaInesperadaDaFonte` (502) e `ErroInterno` (500), com os URNs da ADR 0001. Os erros de fonte citam "o serviço de séries (E2)" no `detail` e nunca o corpo da resposta.
- [X] T013 Implementar `J/dominio/Dinheiro.java`, `J/dominio/Percentual.java` e `J/dominio/Matematica.java` (R3): `BigDecimal` em tudo, `MathContext.DECIMAL128` para taxas, raiz enésima por Newton, `exp` e `ln` por série com redução de argumento. Os testes do T009 passam.
- [X] T014 Implementar `J/api/LeitorPedido.java` (sem anotações de validação do Spring no corpo, para que todo erro saia como `entrada-invalida` em problem+json): lê o corpo como árvore Jackson com `USE_BIG_DECIMAL_FOR_FLOATS`, converte cada campo pelas regras do data-model e acumula **todos** os erros antes de lançar `EntradaInvalida`. Nesta fase, só os campos da US1 (`valor`, `prazo_meses`, `sistema`, `data_contratacao`, `taxa` informada); as histórias seguintes acrescentam os seus. Os testes do T010 passam.
- [X] T015 Implementar o esqueleto da API, adaptado do E4:
  - `J/operacao/FiltroCorrelacao.java` ("de 1 a 64 caracteres em `[A-Za-z0-9._-]`", senão UUID v4, devolvido em toda resposta);
  - `J/api/TratadorDeErros.java`, que converte `ErroDominio`, corpo ilegível, rota inexistente, método não permitido (405), tipo de conteúdo não aceito e exceções inesperadas em `application/problem+json` com `correlacao_id` (e `erros` na entrada inválida);
  - `J/operacao/SaudeController.java` com `GET /health` → `{"status":"ok"}`;
  - os geradores automáticos de OpenAPI e os endpoints do actuator desligados, e a configuração do Tomcat e o `DespachanteSemEco` copiados do E4 (`E4/.../operacao/`), para que nenhum erro do contêiner saia fora do formato.
- [X] T016 Escrever `T/api/ApiBaseTest.java` com `MockMvc`: `/health` responde 200 sem nenhuma chamada ao WireMock; a correlação é devolvida quando válida e gerada quando ausente ou inválida; rota inexistente → 404 `nao-encontrado`; `GET /v1/simulacoes` → 405 em problem+json; `POST /v1/simulacoes` com `Content-Type: text/plain` → problem+json; `/v3/api-docs` e `/actuator` → 404. Todas as respostas validadas pelo `Contrato`.
- [X] T017 [P] Implementar `T/apoio/Invariantes.java`: dado o JSON de uma simulação, verifica as invariantes do data-model ("`amortizacao total = valor_financiado + juros_incorporados`", "o `saldo` da última parcela é `0.00`", "cada total é exatamente a soma da sua coluna", `valor = juros_pagos + amortizacao + seguro` em cada linha, vencimentos crescentes) e falha com a linha culpada.

**Checkpoint**: fundação pronta. Commit "E5: setup e fundação (T001–T017)".

---

## Phase 3: User Story 1 — Simular um financiamento em SAC ou Price (Priority: P1) 🎯 MVP

**Goal**: `POST /v1/simulacoes` com taxa informada devolve a tabela completa, os totais e as premissas, com centavos que fecham (FR-001 a FR-008, FR-029, FR-031 a FR-034).

**Independent Test**: com os 20 casos de referência do T004, simular cada um e comparar todas as linhas, centavo a centavo; conferir as invariantes, o `meta` e a validade contra o contrato.

### Testes da US1

- [X] T018 [P] [US1] Escrever `T/dominio/MotorCronogramaTest.java` (Java puro, sem Spring): para cada caso de `CR/` sem custos, carência nem extras, o cronograma do motor é **idêntico** ao esperado (número, vencimento, juros, amortização, valor e saldo de cada parcela, e os totais); no Price, `juros + amortizacao` é igual em todas as parcelas, exceto a última; no SAC, `amortizacao` é igual em todas, exceto a última (FR-004); a taxa anual informada aparece convertida em `TaxaUsada.mensal` com 6 casas.
- [X] T019 [P] [US1] Escrever `T/dominio/PropriedadesTest.java`: 2.000 entradas geradas com `java.util.random.RandomGenerator` e semente fixa (valor de `100.00` a `100000000.00`, prazo de 1 a 600, taxa de 0 a 30% a.m. com até 6 casas, os dois sistemas), cada uma passando por `Invariantes` (SC-004). A semente e o número de casos ficam em constantes, citados no nome do teste.
- [X] T020 [P] [US1] Escrever `T/api/ApiSimulacaoTest.java`:
  - cenário 1: o Price de `1290.00`, 4 meses, `1.99` % a.m. → 4 parcelas, a prestação `"338.70"`, saldo final `"0.00"`;
  - cenário 2: o mesmo em SAC → amortização `"322.50"` e parcelas decrescentes;
  - cenário 3: as invariantes em todas as respostas;
  - cenário 4: taxa `12` % a.a. → `taxa.mensal` `"0.948879"` e a premissa `conversao-taxa`;
  - cenário 5: taxa zero → parcelas sem juros que somam o valor;
  - cenário 6: o pedido do T010 com 4 erros → 400 com 4 itens em `erros`;
  - `meta`: `calculado_em` do relógio falso, `versao_regras` `"2026-12-13"`, `aviso` presente, `taxa_referencia: null`, e as premissas `arredondamento`, `conversao-taxa`, `vencimento` e `juros-mensais`;
  - a resposta inteira não contém "recomend", "melhor" nem "vantajos" (FR-034).

### Implementação da US1

- [X] T021 [US1] Implementar em `J/dominio/` (sem Spring) a interface `SistemaAmortizacao` e as classes `Sac` e `Price` com as fórmulas do R4 (valor de referência do trecho; amortização da parcela a partir dos juros; `i = 0` no Price como `round(S/n)`), e `Taxa` com a conversão do R6.
- [X] T022 [US1] Implementar `J/dominio/MotorCronograma.java`: percorre os meses, calcula vencimentos (R5), juros `round(S·i)`, amortização e saldo, e fecha cada trecho com `A = S` na última parcela. Nesta fase, um único trecho; o motor já recebe as regras de carência e de pagamentos extras como interfaces com implementação "nenhuma", para que a US5 e a US6 só acrescentem classes (FR-008). Os testes do T018 e do T019 passam.
- [X] T023 [US1] Implementar `J/dominio/Premissas.java` (lista fixa de `{id, texto}` por regra usada, com `versao_regras` e o `aviso` do FR-033) e `J/dominio/Simulador.java` (monta `Simulacao` e `Totais` a partir do pedido lido e do cronograma; `iof`, `seguro`, `tarifas`, `cet` e `economia_juros` ficam nulos ou zerados até as suas histórias, com o `cet` calculado na US3).
- [X] T024 [US1] Expor `POST /v1/simulacoes` em `J/api/SimulacoesController.java`, lendo o corpo cru com o `LeitorPedido` e escrevendo dinheiro e taxas como texto (R12). Os testes do T020 passam.

**Checkpoint**: MVP. A simulação básica sai com procedência e premissas. Commit "E5: US1, simulação em SAC e Price (T018–T024)".

---

## Phase 4: User Story 2 — Comparar SAC e Price para a mesma entrada (Priority: P2)

**Goal**: `POST /v1/simulacoes/comparacao` devolve os dois resumos e as diferenças (FR-009, FR-010, FR-034).

**Independent Test**: comparar o caso `1290.00`/4 meses/`1.99` % e conferir que cada lado é idêntico à simulação isolada e que as diferenças são `price − sac`.

- [X] T025 [P] [US2] Escrever `T/api/ApiComparacaoTest.java`:
  - cenário 1: para 5 casos de `CR/`, cada `ResumoSistema` (`primeira_parcela`, `ultima_parcela`, `maior_parcela`, `valor_pago`, `juros`, `cet_anual`, `prazo_final_meses`) é igual ao tirado de `POST /v1/simulacoes` com o mesmo corpo e o `sistema` correspondente;
  - `diferencas.valor_pago` e `diferencas.juros` = `price − sac`;
  - cenário 2: a resposta não contém "recomend", "melhor" nem "vantajos";
  - um corpo com `sistema` → 400 (`unevaluatedProperties`), como diz o contrato.
- [X] T026 [US2] Implementar `Simulador.comparar(pedido)` em `J/dominio/Simulador.java` (roda o motor duas vezes com o mesmo pedido; FR-010) e expor `POST /v1/simulacoes/comparacao` em `J/api/SimulacoesController.java`. Os testes do T025 passam.

**Checkpoint**: Commit "E5: US2, comparação SAC e Price (T025–T026)".

---

## Phase 5: User Story 3 — Ver o custo total: IOF, seguro, tarifas e CET (Priority: P2)

**Goal**: IOF por período e tomador, seguro, tarifas, valor liberado, valor financiado e CET pela Resolução CMN 4.881/2020 (FR-011 a FR-019).

**Independent Test**: com os casos de custos de `CR/`, conferir o IOF, o valor liberado, o valor financiado e o CET; conferir a recusa do período não oferecido e a tabela de `GET /v1/iof/aliquotas`.

### Testes da US3

- [X] T027 [US3] Estender `CR/gerar_casos.py` com IOF, seguro, tarifas e CET (R8, R9), sem olhar o Java: IOF diário `Σ A_k × alíquota × min(dias_k, 365)` arredondado uma vez; adicional `round(F × 0,38%)`; IOF incorporado por ponto fixo em centavos; seguro fixo e percentual do saldo antes da parcela; CET por bisseção com `(d_j − d_0)/365`, arredondado com `ROUND_HALF_EVEN` em 2 casas. Gerar pelo menos **5 casos com custos** (SC-003): PF com IOF à vista; PF com IOF incorporado e uma tarifa incorporada; PJ em 2024 (`0.0041` % ao dia) e PJ em 2026 (`0.0082` %); seguro percentual com tarifa à vista; e um prazo de 24 meses que passa do teto de 365 dias. Documentar cada caso no `CR/README.md`.
- [X] T028 [P] [US3] Escrever `T/dominio/IofTest.java`:
  - `AliquotasIof` tem exatamente as 4 linhas do R8, com "teto de dias (365)", a norma e o grau de cada uma; a linha de PJ de `2025-05-23` a `2025-07-15` é **não oferecida**, com o motivo;
  - a consulta por data: PF em `2022-01-01` e em `2026-12-13` → `0.0082` / `0.38`; PJ em `2025-05-22` → `0.0041`; PJ em `2025-07-16` → `0.0082`; PJ em `2025-06-15` → `EntradaInvalida` com o motivo; qualquer tomador em `2021-12-31` → `EntradaInvalida` com o período coberto (FR-019);
  - os casos de IOF de `CR/` batem ao centavo, inclusive o incorporado (ponto fixo) e o teto de 365 dias;
  - isenção declarada → IOF zero, `isencao_declarada: true`, e a premissa cita o art. 9º, I, e o art. 8º, XXVI, como exemplos (FR-012).
- [X] T029 [P] [US3] Escrever `T/dominio/CetTest.java`:
  - os casos de custos de `CR/` dão o mesmo `cet.anual` (2 casas, `HALF_EVEN`) e o mesmo `mensal_equivalente` (6 casas);
  - FR-017: sem custos, com prazos de 12, 24, 60, 120 e 360 meses, taxas de 0,5%, 1%, 2% e 3% a.m. e contratação nos dias 1, 15 e 28, `|CET anual − ((1+i)^12 − 1)| ≤ 0,10` p.p. (R9). Se o limite não se confirmar, registrar o maior desvio medido em "Decisões da implementação" e ajustar o teste e o R9 juntos;
  - fluxo com `FC_0 ≤ 0` → recusado antes, na leitura (T030); a guarda do FR-018 (bisseção sem raiz) devolve `anual: null` com `motivo`.
- [X] T030 [P] [US3] Estender `T/api/LeituraPedidoTest.java` com as regras do data-model para `tomador` ("`pessoa_fisica` \| `pessoa_juridica`", padrão `pessoa_fisica`), `iof` (`forma_pagamento` "`a_vista` \| `incorporado`" obrigatório quando não isento; `isento` booleano), `seguro` (`tipo` "`fixo` \| `percentual_saldo`"; fixo "de `0.01` a `100000.00`"; percentual "de `0.000001` a `5.000000`") e `tarifas` ("até 10"; `nome` "de 1 a 60 caracteres, aparado"; `valor` "de `0.01` a `1000000.00`"; `forma_pagamento` "`a_vista` \| `incorporada`"), e com a recusa de `valor_liberado ≤ 0` (tarifas e IOF à vista que consomem o crédito).
- [X] T031 [P] [US3] Escrever `T/api/ApiCustosTest.java`:
  - cenário 1: PF sem outros custos → `iof` com `aliquota_diaria` `"0.008200"`, `aliquota_adicional` `"0.380000"`, `diario`, `adicional`, `total`, `norma` e `vigencia`;
  - cenário 2: IOF incorporado → `valor_financiado` = desejado + IOF e `valor_liberado` = desejado; à vista → `valor_liberado` = desejado − IOF;
  - cenário 3: seguro fixo e percentual aparecem em cada parcela, separados de juros e amortização;
  - cenário 4: duas tarifas com nomes informados, uma à vista e uma incorporada, saem com nome e forma, e entram no CET;
  - cenários 5 e 6: o CET e a tolerância do FR-017 pela API;
  - cenário 7: PJ em `2025-06-15` → 400 com o motivo; PF em `2021-06-01` → 400 com o período coberto;
  - `GET /v1/iof/aliquotas` → as 4 linhas, `meta.verificado_em` `"2026-12-13"` e as URLs das normas, sem consulta ao WireMock.

### Implementação da US3

- [X] T032 [US3] Implementar em `J/dominio/`: `AliquotasIof` (tabela do R8, com norma, vigência, grau e o período não oferecido), `Iof` (diário com teto, adicional, carência com a parte de principal e o ponto fixo do incorporado, no máximo 50 iterações, senão `ErroInterno`), a interface `Seguro` com `SemSeguro`, `SeguroFixo` e `SeguroPercentualSaldo` e `Tarifas`. Os testes do T028 passam.
- [X] T033 [US3] Implementar `J/dominio/Cet.java` (fluxo com `FC_0` = valor liberado e `FC_j` = valor de cada parcela e pagamento extra, nas datas de vencimento; bisseção em `BigDecimal` de 0 a 100.000% a.a. até 10⁻¹⁴; anual com `HALF_EVEN` em 2 casas; mensal equivalente derivado; `null` com motivo quando não houver raiz) e ligar seguro, tarifas, IOF e CET ao `Simulador` e ao motor (o seguro em cada parcela; o valor financiado e o liberado nos totais). Os testes do T029 passam.
- [X] T034 [US3] Estender o `LeitorPedido` com os campos do T030 e expor `GET /v1/iof/aliquotas` em `J/api/CatalogosController.java`. Acrescentar as premissas de IOF (`iof-calculo`, `iof-incorporado` como interpretação do serviço, `iof-isencao-declarada`) e de CET (`cet-norma`, `cet-dias-corridos`, `cet-mensal-derivado`, `cet-tomador` para quem está fora do art. 1º). Os testes do T030 e do T031 passam.

**Checkpoint**: Commit "E5: US3, IOF, seguro, tarifas e CET (T027–T034)".

---

## Phase 6: User Story 4 — Usar uma taxa de referência: a Selic ou a taxa média de mercado (Priority: P2)

**Goal**: a taxa pode vir da Selic ou da taxa média de uma modalidade, pedidas ao E2, com procedência e resiliência (FR-020 a FR-023, SC-007, SC-011). O E2 passa a servir as 6 séries de taxa média (R7, R11).

**Independent Test**: com o WireMock no lugar do E2, simular com a Selic e com cada modalidade, com e sem spread; derrubar o E2, deixá-lo lento e fazê-lo responder lixo, com e sem cópia guardada; no E2, consultar uma série nova com `respx`.

### Mudança no E2 (Python)

- [X] T035 [P] [US4] Criar as fixtures do E2 em `contracts/series-bcb/fixtures-bcb/`, com os valores da sondagem do E5 (`specs/008-simulador-credito/sondagem-2026-12-13/README.md`) e marcadas como sintéticas derivadas de real no `README.md` delas: `sgs-20749-periodo.json` (01/09/2026 `26.18` e 01/10/2026 `26.32`, em ordem crescente) e `sgs-25497-ultimos-desordenado.json` (01/10/2026 `1.10` antes de 01/09/2026 `1.11`, a ordem observada). *Feito com `sgs-20749-desordenado.json` (os pontos da 20749 em ordem decrescente), porque a 25497 não entra no catálogo do E2; o comportamento testado é o mesmo.*
- [X] T036 [P] [US4] Escrever no E2, antes de mexer no código: em `E2/tests/integration/test_api_catalogo.py`, `GET /v1/series` lista 9 séries, e `GET /v1/series/20749` traz o nome oficial "Taxa média de juros das operações de crédito com recursos livres - Pessoas físicas - Aquisição de veículos", `unidade` `"% a.a."`, `periodicidade` `"mensal"` e `verificacao` `"confirmado"`; em `E2/tests/integration/test_api_observacoes.py`, `GET /v1/series/20749/observacoes` com `sgs-20749-periodo.json` devolve as 2 observações com a data do dia 1º do mês; em `E2/tests/unit/test_fonte_sgs.py`, um 200 com HTML (`sgs-pagina-html.html`) vira `RespostaInesperada` (o comportamento da sondagem, R11).
- [X] T037 [US4] Acrescentar as 6 séries do R11 ao catálogo `E2/src/series_bcb/catalogo.py` (20749, 20772, 20773, 20742, 20746 e 20723), com o nome oficial completo do portal de dados abertos, `unidade = "% a.a."`, `periodicidade = "mensal"`, `inicio` conferido no portal e `url_documentacao` da página de cada série; atualizar `contracts/series-bcb/openapi.yaml` (descrição do catálogo e exemplos) e `contracts/series-bcb/README.md` (a tabela de rotas e a lista de séries). Os testes do T036 e a suíte inteira do E2 passam (`uv run pytest`).

### Testes da US4 (Java)

- [X] T038 [P] [US4] Criar `T/apoio/SeriesSimulado.java` (WireMock no lugar do E2, como o `IbgeSimulado` do E4) com respostas do E2 em JSON, escritas a partir do contrato do E2: `indicadores-atuais.json` (Selic `15.0`, data de referência e `meta` com `coletado_em`), `observacoes-20749.json`, `observacoes-20772.json`, `observacoes-desordenadas.json`, `observacoes-vazia.json`, `problema-502.json`, `problema-504.json` e `serie-fora-do-catalogo-404.json`, em `P/src/test/resources/e2/`.
- [X] T039 [P] [US4] Escrever `T/taxas/ClienteSeriesTest.java`:
  - pede `/v1/indicadores/atuais` e `/v1/series/{codigo}/observacoes` com `Accept: application/json` e o `X-Correlation-Id` do pedido;
  - lê a Selic e os valores pelo texto, como `BigDecimal` (R3);
  - ordena as observações por data e usa a última (`observacoes-desordenadas.json`);
  - lista vazia, JSON inválido, campo ausente e 404 → `RespostaInesperadaDaFonte`; 502 e conexão recusada → `FonteIndisponivel`; 504 e prazo estourado → `FonteLenta`;
  - o `detail` nunca contém o corpo do E2.
- [X] T040 [P] [US4] Escrever `T/taxas/CacheTaxasTest.java`, adaptado do `CacheComValidadeTest` do E4: cópia válida sem nova consulta; cópia vencida substituída quando a consulta dá certo; cópia vencida servida como `desatualizado` quando ela falha; erro sem cópia propagado e nada guardado; 10 pedidos simultâneos pela mesma chave → 1 consulta, mesmo resultado e mesmo erro; chaves diferentes não se bloqueiam.
- [X] T041 [P] [US4] Escrever `T/api/ApiTaxaReferenciaTest.java`:
  - cenário 1: `{"forma":"selic","spread":"0.5"}` → `taxa.anual` `"15.500000"`, `taxa.mensal` equivalente, `referencia.serie` `"432"`, e `meta.taxa_referencia` com `fonte`, `coletado_em` e `consultas` (a URL do E2);
  - cenário 2: `veiculos-pf` sem spread → série `"20749"`, `valor` `"26.320000"`, `data_referencia` `"2026-10-01"`;
  - cenário 3: modalidade `xyz` → 400, listando as modalidades;
  - cenário 4: duas formas de taxa → 400; modalidade de PJ (`capital-giro-pj`) com tomador PF → 400;
  - cenário 5: spread que deixa a taxa negativa → 400;
  - cenário 6: E2 em 502 sem cópia → 502 `fonte-indisponivel`; E2 que não responde (atraso maior que o prazo de teste de 0,3 s) → 504 `fonte-lenta` em menos de prazo + 2 s; e, no mesmo teste, uma simulação com taxa informada responde 200;
  - cenário 7: cópia vencida (relógio avançado além da validade) e E2 fora do ar → 200 com `desatualizado: true` e o `coletado_em` original;
  - cenário 8: as premissas `taxa-referencia` (o que é a Selic ou a média) e `sem-correcao-monetaria` presentes;
  - a validação de entrada acontece **antes** do E2: um pedido com a Selic e `prazo_meses` 0 → 400 sem nenhuma chamada ao WireMock (FR-029);
  - `GET /v1/modalidades` → a Selic e as 6 modalidades do R11, sem chamada ao WireMock.

### Implementação da US4 (Java)

- [X] T042 [US4] Implementar `J/taxas/ClienteSeries.java` (`java.net.http.HttpClient`, prazo `SIMULADOR_CREDITO_PRAZO_SERIES_S`, repasse da correlação, a classificação de falhas do R7, sem nova tentativa) e `J/taxas/CacheTaxas.java`, copiado e adaptado do `E4/.../cache/CacheComValidade.java` (validade, cópia vencida em falha, consulta única por chave inclusive na falha). Os testes do T039 e do T040 passam.
- [X] T043 [US4] Implementar `J/dominio/Modalidades.java` (o catálogo do R11 e a entrada da Selic, com `verificado_em` 2026-12-13) e `J/taxas/TaxasReferencia.java` (resolve a forma da taxa: aplica o spread na taxa anual, converte para mensal (R6), valida o limite de 30% a.m. e o tomador, e monta `ReferenciaTaxa` e a procedência do `meta`, com `desatualizado` verdadeiro se o E2 ou a cópia vencida o forem).
- [X] T044 [US4] Estender o `LeitorPedido` com as formas `selic` e `media_mercado` (data-model, "Taxa"), ligar `TaxasReferencia` ao `Simulador` (a validação termina antes de qualquer consulta) e expor `GET /v1/modalidades` em `J/api/CatalogosController.java`. Os testes do T041 passam.

**Checkpoint**: Commit "E5: US4, taxas de referência e catálogo do E2 (T035–T044)".

---

## Phase 7: User Story 5 — Simular com carência (Priority: P3)

**Goal**: carência com juros pagos ou incorporados, nos dois sistemas, com CET e IOF coerentes (FR-024, FR-025).

**Independent Test**: com os casos de carência de `CR/`, conferir as linhas da carência, o saldo no fim dela, o saldo final zero e o CET.

- [X] T045 [US5] Estender `CR/gerar_casos.py` com carência (R4, R5, R8): pelo menos **3 casos por sistema** (SC-005), com juros pagos e incorporados, um deles com IOF e seguro (a base do IOF com a parte de principal; o seguro também na carência).
- [X] T046 [P] [US5] Escrever `T/dominio/CarenciaTest.java` e estender `T/api/LeituraPedidoTest.java`:
  - os casos de carência de `CR/` batem linha a linha;
  - cenário 1: 6 meses com juros pagos → 6 linhas com `carencia: true`, `amortizacao` `"0.00"` e saldo igual ao valor financiado; amortização da 7ª à 6+n;
  - cenário 2: juros incorporados → `juros_pagos` `"0.00"`, saldo crescente e `totais.juros_incorporados` igual à soma dos juros da carência;
  - cenário 3: `carencia.meses` "de 1 a 60; menor que `prazo_meses`" e `juros` "`pagos` \| `incorporados`": 0, 61, igual ao prazo e modalidade desconhecida → 400;
  - cenário 4: o CET considera as parcelas da carência;
  - as classes `Sac` e `Price` não mudam nesta fase (FR-008): o teste confere que nenhuma delas conhece `Carencia` (por reflexão sobre os campos e os parâmetros dos métodos).
- [X] T047 [US5] Implementar `J/dominio/Carencia.java` e ligá-la ao `MotorCronograma` (os primeiros `c` meses; juros pagos ou somados ao saldo; o trecho de amortização começa no mês `c+1` sobre o saldo do fim da carência), ao `Iof` (a parte de principal) e ao `LeitorPedido`; acrescentar a premissa `carencia`. Os testes do T046 passam.

**Checkpoint**: Commit "E5: US5, carência (T045–T047)".

---

## Phase 8: User Story 6 — Simular amortizações extraordinárias (Priority: P3)

**Goal**: pagamentos extras que reduzem o prazo ou a parcela, quitação antecipada e economia de juros (FR-026 a FR-028). É a primeira história a sair se o prazo apertar (spec, Timebox).

**Independent Test**: com os casos de pagamentos extras de `CR/`, conferir a tabela recalculada, o prazo final, a quitação e a economia de juros.

- [X] T048 [US6] Estender `CR/gerar_casos.py` com pagamentos extras (R4: reduzir prazo mantém o valor de referência; reduzir parcela recalcula o valor de referência sobre o novo saldo com as parcelas restantes): pelo menos **3 casos por sistema** (SC-005), com um extra, com vários (os dois efeitos na mesma simulação) e com um que quita o saldo; um deles com IOF, carência e seguro.
- [X] T049 [P] [US6] Escrever `T/dominio/PagamentosExtrasTest.java` e estender `T/api/LeituraPedidoTest.java`:
  - os casos de pagamentos extras de `CR/` batem linha a linha, com `prazo_final_meses` e `economia_juros`;
  - cenário 1: um extra no mês 12 com `reduzir_prazo` → saldo cai pelo extra depois da parcela 12 e `prazo_final_meses` menor;
  - cenário 2: o mesmo com `reduzir_parcela` → mesmo prazo, parcelas seguintes recalculadas;
  - cenário 3: extra maior que o saldo → a tabela termina ali, com `pagamento_extra` igual ao saldo e saldo `"0.00"`;
  - cenário 4: `mes` "entre a 1ª e a última parcela de amortização (`carencia + 1` a `carencia + prazo_meses − 1`)": mês 0, um mês de carência, o mês da última parcela, valor zero, valor negativo e dois extras no mesmo mês → 400;
  - cenário 5: `economia_juros` = juros da mesma simulação sem extras − juros desta; nenhuma frase de recomendação;
  - cenário 6: o IOF é o do cronograma original (premissa `iof-pagamentos-extras`) e o CET usa o fluxo efetivo;
  - as classes `Sac` e `Price` não mudam nesta fase (FR-008), conferido como no T046.
- [X] T050 [US6] Implementar `J/dominio/PagamentosExtras.java` e ligá-lo ao `MotorCronograma` (novo trecho a cada extra com redução de parcela; quitação), ao `Simulador` (`economia_juros` rodando o motor sem os extras) e ao `LeitorPedido`; acrescentar a premissa `pagamentos-extras`. Os testes do T049 passam.

**Checkpoint**: Commit "E5: US6, pagamentos extras (T048–T050)".

---

## Phase 9: User Story 7 — Saber se o serviço está saudável e como está sendo usado (Priority: P3)

**Goal**: `/metrics` com as métricas do contrato, registro JSON sem valores simulados e correlação repassada ao E2 (FR-038).

**Independent Test**: fazer simulações válidas, inválidas e com a Selic (acerto, falta e desatualizado), consultar `/metrics` e conferir as contagens; enviar um `X-Correlation-Id` e achá-lo na resposta, no registro e no pedido recebido pelo WireMock.

- [X] T051 [P] [US7] Escrever `T/operacao/OperacaoTest.java`:
  - cenário 1: `/health` imediato, sem chamada ao WireMock;
  - cenário 2: depois de 2 simulações com a Selic (uma falta e um acerto), uma entrada inválida e um 502 do E2, `/metrics` mostra `simulador_credito_pedidos_total{rota="/v1/simulacoes",status="200"} 2`, `simulador_credito_cache_total{chave="selic",resultado="falta"} 1` e `{...resultado="acerto"} 1`, `simulador_credito_erros_total{tipo="entrada-invalida"} 1`, `simulador_credito_calculo_segundos_count{rota="/v1/simulacoes"}` ≥ 2 e `simulador_credito_series_duracao_segundos_count` ≥ 1;
  - cenário 3: o `X-Correlation-Id` enviado volta na resposta, aparece na linha JSON do registro e chega ao WireMock no pedido ao E2; sem ele, o UUID gerado aparece nos três;
  - a linha do registro não contém o valor simulado, a taxa, os nomes de tarifas nem o IP (FR-035).
- [X] T052 [P] [US7] Implementar `J/operacao/Metricas.java` e `J/operacao/MetricasController.java`, adaptados do E4, com os nomes e rótulos do contrato (`/metrics`) e o rótulo `rota` igual ao modelo.
- [X] T053 [P] [US7] Implementar `J/operacao/RegistroPedidos.java`, adaptado do E4: uma linha JSON por pedido (método, modelo da rota, status, duração, correlação, tempo de cálculo e se houve consulta ao E2), sem IP, sem corpo e sem valores do pedido.
- [X] T054 [US7] Ligar métricas e registro na aplicação (filtro de medição, tempo de cálculo no `Simulador`, resultado do cache por chave e duração das consultas no `ClienteSeries`). Os testes do T051 passam.

**Checkpoint**: Commit "E5: US7, saúde, métricas e correlação (T051–T054)".

---

## Phase 10: Polish & Cross-Cutting Concerns (fechamento)

**Purpose**: execução real, medições, documentação e registro do experimento.

- [X] T055 Rodar a suíte inteira com a rede bloqueada e confirmar que passa (SC-009): `./mvnw -o verify` no E5 e `uv run pytest` no E2. Regenerar os casos de referência e confirmar que o `git diff -- contracts/simulador-credito/casos-referencia` sai vazio. Validar `C/openapi.yaml` e `contracts/series-bcb/openapi.yaml` com `openapi-spec-validator`.
- [X] T056 Execução real, seguindo os passos 3 a 5 do `quickstart.md`, com o E2 no ar. Registrar em `specs/008-simulador-credito/verificacao-real-AAAA-MM-DD.md` cada pedido, o status e o tempo. Comparar:
  - a Selic e a taxa média de cada modalidade usadas com o último valor da série no SGS, com o mesmo período de referência (SC-011), com no máximo uma consulta por série e 3 s entre consultas (a lição da sondagem, R11);
  - 5 casos de Price com a Calculadora do Cidadão, à mão, com a prestação de cada um (SC-002);
  - o E2 parado: a taxa informada segue respondendo, e a Selic sai com erro ou cópia vencida (SC-007).

  Se o SGS recusar as consultas (o bloqueio da sondagem), registrar e repetir em outro horário, sem insistir.
- [X] T057 Medir, no mesmo arquivo: o p95 de 200 simulações com o prazo máximo (600 meses), carência de 60 meses, todos os custos e 120 pagamentos extras, com a taxa informada (SC-006, meta < 500 ms); e o tempo do clone limpo à primeira simulação, com o JDK já instalado (SC-010, meta < 5 min).
- [X] T058 [P] Criar `specs/008-simulador-credito/RESULTS.md` a partir de `docs/templates/RESULTS.md`, com:
  - a resposta à pergunta do experimento (o que a modelagem custou e o que devolveu quando as regras se combinaram), os critérios SC-001 a SC-011 com o resultado medido e as dificuldades;
  - o que as normas e as fontes ensinaram: o IOF de PJ em 2025, a norma do CET que mudou, a falta de regra para o IOF incorporado, a precisão do FR-017 pelo calendário e o SGS (recusa com 200, ordem não garantida, bloqueio);
  - a seção "Conceito de system design exercitado": a primeira comunicação entre serviços (E5 → E2), o dono dos dados e a modelagem de domínio com regras trocáveis;
  - as pendências: o mérito da ADC 96 [parcial], o indexador no imobiliário [não verificado], o IOF incorporado como interpretação e o Simples Nacional fora do escopo;
  - o checklist de conclusão da constituição.
- [X] T059 [P] Acrescentar a `docs/adr/0001-convencoes-comuns-de-api.md` uma seção "Uso no E5": a primeira rota POST (cálculo sem estado), dinheiro e taxas como texto com casas fixas (o contraste com os números exatos do E2), `erros` com todos os campos na entrada inválida, e a procedência repassada de outro serviço do laboratório (`meta.taxa_referencia`).
- [X] T060 [P] Atualizar a documentação do laboratório:
  - `docs/system-design.md`: trocar "E5 (em andamento)" do "Diário por experimento" pela lição do E5, com o link para o `RESULTS.md`;
  - `docs/roteiro.md`: o E5 concluído, com o link para o `RESULTS.md`;
  - `discovery/fichas/bcb-sgs.md`: as séries de taxa média e os comportamentos da sondagem (recusa com 200 e HTML, `ultimos/N` sem ordem garantida, bloqueio por volume) com o grau de verificação e "Última verificação" 2026-12-13; e `discovery/sources.json`, se a ficha mudar algum campo da entrada.

  Ao terminar, oferecer ao usuário a atualização da página "Monólito, modular e monorepo" a partir do `docs/system-design.md`.
- [X] T061 Sincronizar a issue do E5 no board com este arquivo, marcando os checkboxes. Entregar ao usuário o título e a descrição do PR único para a `develop`, no formato do PR #111 do E3, com `Closes #<issue do E5>`, **sem nenhuma atribuição ao Claude**. Commit "E5: fechamento (T055–T061)". O `/speckit-converge` roda antes da entrega do PR.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (fase 1):** sem dependências. O T002 (JDK) bloqueia o T003.
- **Fundação (fase 2):** depende do setup e bloqueia todas as histórias.
- **US1 (fase 3):** depende só da fundação. É o MVP.
- **US2 (fase 4):** depende da US1 (roda o mesmo motor duas vezes).
- **US3 (fase 5):** depende da US1. O CET da comparação (US2) passa a aparecer quando a US3 termina.
- **US4 (fase 6):** depende da US1. A mudança no E2 (T035–T037) não depende de nada do Java e pode correr em paralelo com qualquer fase depois do setup.
- **US5 (fase 7) e US6 (fase 8):** dependem da US1 e da US3 (IOF e CET com carência e extras). A US6 vem depois da US5 porque os pagamentos extras precisam respeitar os meses de carência.
- **US7 (fase 9):** mede todas as rotas, então vem depois delas.
- **Fechamento (fase 10):** depende de todas.

### Within Each User Story

- Testes primeiro, falhando; depois o domínio (Java puro), depois o `Simulador`, depois a rota.
- O gerador de casos (`CR/gerar_casos.py`) é estendido **antes** dos testes Java da mesma história, sem olhar o código Java.
- Arquivos compartilhados (`MotorCronograma.java`, `Simulador.java`, `LeitorPedido.java`, `SimulacoesController.java`) não são editados em paralelo.

### Parallel Opportunities

- Setup: T004 e T005 (depois do T001 e do T002/T003, em qualquer ordem entre si).
- Fundação: os testes T006 a T010 são todos [P]; T011 e T012 são [P] entre si; T017 é [P].
- US1: T018, T019 e T020. US3: T028 a T031, depois do T027. US4: T035 e T036 (E2), e T038 a T041 (Java). US7: T051, T052 e T053.
- Fechamento: T058, T059 e T060.

## Parallel Example: User Story 4

```bash
# E2 e Java em paralelo (projetos diferentes):
Task: "T035 [US4] fixtures das séries novas do E2"
Task: "T036 [US4] testes do catálogo e das observações no E2"
Task: "T038 [US4] SeriesSimulado (WireMock) e respostas do E2"
Task: "T039 [US4] ClienteSeriesTest"
Task: "T040 [US4] CacheTaxasTest"
```

## Parallel Example: Fundação

```bash
Task: "T007 ContratoTest.java"
Task: "T008 ConfiguracaoTest.java"
Task: "T009 NumerosTest.java"
Task: "T010 LeituraPedidoTest.java"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Setup e fundação (T001–T017).
2. US1 (T018–T024): a simulação em SAC e Price, com centavos que fecham e premissas.
3. **Parar e validar:** `./mvnw verify` e um `curl` em `POST /v1/simulacoes` com o caso da Calculadora do Cidadão.

### Incremental Delivery

Um `/speckit-implement` faz todas as fases em sequência, com um commit por fase. Só para se algo falhar ou houver decisão do usuário: o T002, se a instalação do JDK pedir senha. Depois, o `/speckit-converge` roda até `Converged`, e o PR único é entregue.

### Timebox

Quatro sessões curtas. Se o prazo apertar, sai primeiro a US6 (pagamentos extras) e depois a US5 (carência). O que sair fica registrado no `RESULTS.md` como não feito, e as tarefas continuam abertas na issue.

## Phase 11: Convergence

- [X] T062 Tornar configuráveis sem alterar o código os limites de entrada (valor mínimo e máximo, prazo máximo, taxa mensal máxima, carência máxima, número de tarifas e de pagamentos extras), com as variáveis `SIMULADOR_CREDITO_*_MIN`/`_MAX` da tabela de configuração do research (R14) mapeadas em `J/config/Configuracao.java` com validação na partida, os padrões atuais de `J/dominio/Limites.java` e o `LeitorPedido` lendo os valores configurados; documentar no contrato que os limites são os padrões e podem ser trocados na configuração; testes em `T/config/ConfiguracaoTest.java` e `T/api/LeituraPedidoTest.java` com um limite trocado; corrigir a nota "Limites de entrada" em "Decisões da implementação" do `research.md` per FR-030, FR-039 (contradicts)

## Phase 12: Convergence

- [X] T063 Tornar configuráveis sem alterar o código as casas decimais aceitas na entrada (dinheiro: padrão 2, faixa 0 a 2; taxas e percentuais: padrão 6, faixa 0 a 6), com `SIMULADOR_CREDITO_CASAS_DINHEIRO` e `SIMULADOR_CREDITO_CASAS_TAXA` em `J/config/Configuracao.java` (validação na partida), levadas a `J/dominio/Limites.java` e usadas pelo `J/api/LeitorPedido.java` na mensagem de `entrada-invalida`; a saída continua com casas fixas (R12); documentar no contrato e nas tabelas de configuração dos READMEs que "até 2 casas"/"até 6 casas" são os padrões; testes em `T/config/ConfiguracaoTest.java` e `T/api/LeituraPedidoTest.java` com casas trocadas; corrigir em "Decisões da implementação" do `research.md` a frase que diz que o FR-030 não cita outros limites per FR-030, R13 (partial)
