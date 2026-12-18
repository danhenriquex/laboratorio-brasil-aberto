---
description: "Lista de tarefas do E10 — Normas de trânsito"
---

# Tasks: E10 — Normas de trânsito: texto vigente, alterações e orientações oficiais

**Input**: Documentos de design em `specs/012-normas-transito/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/README.md](contracts/README.md), [quickstart.md](quickstart.md)

**Tests**: incluídos. Pedem testes a constituição (princípio IV), a FR-014, o SC-007 (expressões proibidas) e o contrato. Em cada história:

1. escreva os testes primeiro e confirme que falham;
2. implemente;
3. rode a suíte inteira.

**Organization**: tarefas agrupadas por história de usuário.

- **Board (projeto 6):** cada fase tem uma issue mãe, e cada tarefa é uma sub-issue nativa dela, com o campo Priority:
  - setup, fundação, US1 e US2 → P0;
  - US3 e fechamento → P1;
  - US4 → P2.

  A tabela "Board" no fim deste arquivo traz os números.
- **Commits:** um por tarefa, com `Refs #<sub-issue>` na mensagem. Logo depois do commit, feche a sub-issue. A issue mãe vai para "In progress" quando a fase começa.
- **PRs:** um PR por história, aberto só quando o usuário aprovar, com `Closes #<mãe>`. Setup, fundação e US1 vão no primeiro PR.
- **Sem atribuição:** nenhum commit, PR, issue ou comentário leva atribuição ao Claude (`CLAUDE.md`).

**Regras que valem em todas as tarefas:**
- **Sem contorno de bloqueio:** nenhuma chamada finge ser navegador nem resolve desafio anti-robô. O User-Agent é sempre `laboratorio-brasil-aberto/0.1`. Uma fonte que recusar esse cliente fica registrada como achado (research R3).
- **Dados pessoais:** só o `<body>` da compilação é lido. As propriedades do documento (`<o:DocumentProperties>`, com o nome de um servidor) nunca são lidas, registradas, versionadas ou citadas (research R8).
- **Cautela jurídica:** nenhum texto fixo aconselha ou interpreta. Toda resposta com conteúdo traz o `aviso` do contrato (research R11).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente)
- **[Story]**: história de usuário da spec (US1 a US4)

## Path Conventions

- **Projeto:** `experiments/python/normas-transito/`, chamado de **`P/`** abaixo. Pacote: `P/src/normas_transito/`.
- **Referência de código:** o E3, `experiments/python/proposicoes-camara/`, chamado de **`E3/`**.
- **Contrato:** `contracts/normas-transito/openapi.yaml` (v1, já escrito no plano).
- **Comandos:**
  - testes: `(cd experiments/python/normas-transito && uv run pytest)`;
  - serviço: `uv run normas-transito` (porta 8010).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: board e esqueleto do projeto.

- [X] T001 Puxar as issues do E10, criadas logo depois do `/speckit-tasks` (tabela "Board"). Atribuir a issue mãe de "Setup, fundação e US1" ao usuário e preencher no projeto 6 Status "In progress" e Start date do dia. Se algum passo falhar, pare e avise o usuário.
- [X] T002 Criar o projeto `uv` em `P/`:
  - `P/pyproject.toml` com as dependências de `E3/pyproject.toml` (fastapi, uvicorn, httpx, prometheus-client; dev: pytest, respx, jsonschema, pyyaml, openapi-spec-validator), o script `normas-transito = "normas_transito.__main__:main"` e os mesmos `[tool.pytest.ini_options]`;
  - `P/src/normas_transito/__init__.py`, `__main__.py` e `P/README.md` (propósito, comandos, variáveis);
  - `P/uv.lock` com `uv lock`;
  - no `.gitignore` da raiz, a linha `experiments/python/normas-transito/dados/` (research R6).
- [X] T003 Copiar e adaptar de `E3/src/proposicoes_camara/` para `P/src/normas_transito/`: `erros.py` (problem+json, com o campo opcional `cobertura` no 404), `registro.py` (sem gravar parâmetros além de rótulos de dispositivo e tema; research R8), `metricas.py` (nomes do contrato: `normas_transito_pedidos_total`, `normas_transito_erros_total`, `normas_transito_copia_total`, `normas_transito_fonte_duracao_segundos`, `normas_transito_leitura_anotacoes`) e `relogio.py`. Escrever `config.py` com estas variáveis:

  | Variável | Padrão |
  |---|---|
  | `NORMAS_TRANSITO_HOST` | `127.0.0.1` |
  | `NORMAS_TRANSITO_PORTA` | `8010` |
  | `NORMAS_TRANSITO_URL_BASE` | `https://normas.leg.br/api/public/` |
  | `NORMAS_TRANSITO_PRAZO_FONTE_S` | `15` |
  | `NORMAS_TRANSITO_VALIDADE_H` | `24` |
  | `NORMAS_TRANSITO_DIR_DADOS` | `dados` |
  | `NORMAS_TRANSITO_MINIMO_ARTIGOS` | `341` |

  Copiar `E3/tests/conftest.py` (rede bloqueada) e `E3/tests/contrato.py` (validação de respostas pelo contrato) para `P/tests/`, apontando para `contracts/normas-transito/openapi.yaml`.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: fixtures, contrato e a casca da API, antes das histórias de código (US2 a US4). A US1 não depende desta fase.

- [X] T004 [P] Montar as fixtures em `P/tests/fixtures/`:
  - **Extrato da compilação:** `compilacao-extrato.html`, com só o `<body>`. Gerar com um script manual em `P/scripts/gerar_extrato.py` (com rede, User-Agent identificado), que baixa a compilação vigente (research R3) e guarda os parágrafos destes artigos com o contexto (título, capítulo) acima de cada um:
    - arts. 1º e 9º;
    - art. 124, que tem o inciso IX revogado pela Lei nº 9.602/1998;
    - art. 176, art. 177 e art. 187 (inciso II revogado);
    - arts. 302 a 305, 312 e 312-A;
    - art. 340.
  - **Metadados:** `metadados-maior-detalhe.json`, copiado de `specs/012-normas-transito/sondagem-2026-12-16/normas-maior-detalhe.json`.
  - **Casos difíceis:** `sintetico.html`, escrito à mão, com MP de vigência encerrada, expressão vetada num dispositivo vigente, parágrafo único transformado em § 1º, alteração "em vigor em 1º/1/2099" (vigência futura com data explícita), anotação fora da gramática, inciso com travessão `–`, `§ 1º-A.`, alínea e item.
  - **Estruturas quebradas** (para FR-012): `quebrado-fora-de-ordem.html`, `quebrado-rotulo-repetido.html` e `quebrado-paragrafo-sem-artigo.html`.

  Teste `P/tests/unit/test_fixtures_sem_dados_pessoais.py`: nenhum arquivo de `P/tests/fixtures/` nem de `specs/012-normas-transito/sondagem-2026-12-16/` contém `DocumentProperties`, `o:Author` ou `o:LastAuthor` (research R8).
- [X] T005 [P] Testes em `P/tests/unit/test_contrato.py`: o contrato é válido (`openapi-spec-validator`), e `/health` e `/metrics` respondem conforme o contrato. Teste em `P/tests/integration/test_api_base.py`:
  - rota inexistente → 404 `urn:brasil-aberto:problema:nao-encontrado`, com `cobertura`;
  - `X-Correlation-Id` devolvido ou gerado;
  - um erro interno → 500 sem detalhes internos.
- [X] T006 Em `P/src/normas_transito/api.py`, criar a aplicação FastAPI a partir de `E3/src/proposicoes_camara/api.py`, com correlação, problem+json, `/health`, `/metrics` e o tratamento de 404 genérico com `cobertura`. `cobertura` é um texto fixo em `P/src/normas_transito/textos.py`, que também guarda o `AVISO` do contrato e as mensagens "Não encontrei…". Todo texto fixo do serviço fica nesse módulo (para o teste do SC-007).

**Checkpoint**: `uv run pytest` passa, e `uv run normas-transito` responde `/health`.

---

## Phase 3: User Story 1 - Conhecer as fontes antes de usá-las (Priority: P1) 🎯 MVP

**Goal**: fichas das fontes de texto legal e de orientação, com grau de verificação e data, e catálogo atualizado.

**Independent Test**: cada afirmação de acesso, formato e termos nas fichas aponta para a página oficial ou para uma sondagem datada, com o grau (confirmado, parcial, não verificado).

- [X] T007 [P] [US1] Escrever `discovery/fichas/normas-leg-br.md` no modelo `discovery/fichas/_TEMPLATE.md`, a partir da research (R3, R4, R8) e de `specs/012-normas-transito/sondagem-2026-12-16/`:
  - as rotas `/api/public/normas?urn=…&tipo_documento=maior-detalhe`, `/api/public/metadados/simples` e `/api/public/binario/{uuid}/texto`;
  - o 404 de `/api/binario/` e o 400 sem `tipo_documento`;
  - as três versões em `encoding`, a licença CC BY 4.0, o formato HTML UTF-8 e as contagens de anotações;
  - a ausência de ETag e Last-Modified;
  - o aviso sobre o nome de servidor nas propriedades do documento.
- [X] T008 [P] [US1] Escrever `discovery/fichas/planalto-legislacao.md`:
  - a conexão encerrada para clientes identificados (com o User-Agent do laboratório e o padrão do curl) e a decisão de não contornar;
  - o `robots.txt` 404;
  - a estrutura do HTML (FrontPage, latin-1, `<strike>`/`<s>`, anotações com link);
  - o papel de referência da conferência manual, feita por uma pessoa no navegador.

  Conferir no texto oficial do art. 8º, IV, da Lei nº 9.610/1998 se textos de lei são excluídos da proteção autoral. Registrar com o grau, ou "não encontrei" se o texto oficial não estiver acessível sem contorno.
- [X] T009 [P] [US1] Escrever `discovery/fichas/lexml.md`:
  - a página da URN do CTB (200, metadados, publicação e retificação);
  - a busca SRU com o desafio anti-robô, não contornado;
  - o OAI-PMH 503.

  Conferir na documentação oficial do padrão LexML como são identificados os dispositivos (artigo com letra, parágrafo único, caput) e registrar o grau. Se a documentação estiver acessível, ajustar a descrição do `id` em `contracts/normas-transito/openapi.yaml` e em `data-model.md`. Se não, manter "convenção do serviço inspirada no LexML".
- [X] T010 [P] [US1] Escrever `discovery/fichas/senado-legislacao.md`:
  - `https://legis.senado.leg.br/dadosabertos/legislacao/lista` e `/legislacao/{codigo}` (código 551379 do CTB, XML e `.json`);
  - as 78 "vides" por tipo e os itens com o dispositivo;
  - a documentação em `/dadosabertos/v3/api-docs`;
  - o uso só na conferência (research R3, R5).
- [X] T011 [US1] Sondar as páginas de orientação candidatas com o User-Agent identificado: Polícia Rodoviária Federal e Secretaria Nacional de Trânsito no gov.br, e Detrans só se tiverem página oficial estável sobre o que fazer num sinistro. Escrever `discovery/fichas/orientacoes-transito.md` com uma tabela por página:
  - órgão, título, endereço, status HTTP e data;
  - o que cobre, se cita o CTB, se usa "acidente" ou "sinistro", e termos de uso.

  Escolher de 2 a 4 páginas para a US4 e descartar com o motivo as que não são oficiais ou que bloqueiam o cliente identificado.
- [X] T012 [US1] Atualizar `discovery/sources.json`:
  - `planalto-legislacao` e `lexml`: `verification`, `access_hypothesis`, `probe_url` e `notes` conferidos, com apontamento para as fichas;
  - novas entradas `normas-leg-br`, `senado-legislacao` e uma por órgão de orientação escolhido.

  Rodar os testes do catálogo em `experiments/python/discovery/`, se houver validação do esquema.

**Checkpoint**: as fichas existem, e o catálogo valida. A escolha das páginas de orientação (T011) alimenta a US4.

---

## Phase 4: User Story 2 - Consultar um dispositivo do CTB (Priority: P1)

**Goal**: `GET /v1/normas/{norma}/dispositivo` com texto vigente, estado, vigência, alterações e citação, servido de uma cópia guardada e renovada por versão.

**Independent Test**: `uv run pytest` passa, e os pedidos da seção 3 do [quickstart.md](quickstart.md) respondem como a tabela diz.

### Tests for User Story 2

- [X] T013 [P] [US2] Testes em `P/tests/unit/test_anotacoes.py`, para a gramática de `(<nível> <ação> pela <norma>, de <data>[, publicada no DOU de <data>][, em vigor <texto>])`, com as anotações reais do extrato e as do sintético:
  - o mapeamento de `tipo` (data-model: "`acrescido` → `incluido`; `com redação dada` → `redacao_dada`; `revogado` → `revogado`; `VETADO`, `vetada` → `vetado`; `renumerado`, `transformado` → `renumerado`; o resto → `outro`");
  - `Norma.data` de `19/6/2023` → `2023-06-19`; `numero` como na fonte (`14.599`);
  - `publicada_em` e `vigencia_texto` literal;
  - `vigencia_futura` verdadeiro só com data explícita posterior à coleta ("em vigor em 1º/1/2099"), e falso para prazos relativos ("180 dias após a publicação"), **sem somar dias**;
  - MP com vigência encerrada, MP convertida;
  - anotação fora da gramática → `outro`, com `anotacao_original` preenchida e sem exceção.
- [X] T014 [P] [US2] Testes em `P/tests/unit/test_leitura.py`:
  - **Art. 176 do extrato:** caput "Deixar o condutor envolvido em sinistro com vítima:", sem rótulo e sem anotação; incisos I a V; alteração `redacao_dada` da Lei nº 14.599/2023 no caput; "Prestar" com maiúscula mantido no inciso V.
  - **Art. 312-A:** `incluido`, com `publicada_em` 2016-05-05.
  - **Estados:** art. 124, IX `revogado` com `texto` nulo; um `§ (VETADO)` `vetado`; uma expressão vetada **não** muda o estado de um dispositivo vigente.
  - **Contexto:** os títulos e capítulos acima do artigo.
  - **Só o `<body>`:** um HTML com `<o:DocumentProperties>` no `<head>` não leva nada dele para a árvore.
  - **Falha explícita (FR-012):** `ErroLeitura` para os três arquivos `quebrado-*` e para menos artigos que `minimo_artigos`.
- [X] T015 [P] [US2] Testes em `P/tests/unit/test_dispositivos.py`:
  - **Parâmetros:** validação como no contrato (`artigo` `^[1-9]\d{0,3}(-[A-Z])?$`, `paragrafo` número, número com letra ou `unico`, `inciso` romano, `alinea` minúscula, `item` número). Cada nível exige o anterior: `alinea` sem `inciso` e `item` sem `alinea` → entrada inválida. `inciso` sem `paragrafo` é inciso do caput.
  - **`id` e `rotulo`:** `art176_cpt_inc5` / "art. 176, inciso V"; `art2_par1` / "art. 2º, parágrafo único"; `art312-1` / "art. 312-A"; `art96_cpt_inc2_ali6_ite1`; sanções `dpgN` (padrão LexML, research R7).
  - **Artigo inteiro:** `nivel = artigo`, com `texto` nulo e o caput como primeiro subdispositivo.
  - **Não encontrei:** dispositivo inexistente.
  - **Norma:** `ctb` e `lei-9503-1997` aceitas; outras → não encontrei.
  - **Vigência** (data-model "Vigencia"): `desde` e `descricao` da última alteração que deu o texto; texto original → `desde` nulo e `descricao` citando o art. 340; sem dado → "a fonte não informa a vigência desta alteração".
  - **Citação:** como no contrato, com a norma "Lei nº 9.503, de 23 de setembro de 1997 (Código de Trânsito Brasileiro)".
- [X] T016 [P] [US2] Testes em `P/tests/unit/test_fonte_normas.py`, com `respx`:
  - os metadados levam à versão `Current`, e o endereço do binário é montado como `/api/public/binario/{uuid}/texto` (não o `contentUrl` de `/api/binario/`);
  - o User-Agent é `laboratorio-brasil-aberto/0.1`;
  - estouro do prazo → fonte lenta;
  - 5xx ou conexão recusada → fonte indisponível;
  - JSON sem versão `Current` ou binário que não é `text/html` → resposta inesperada.
- [X] T017 [P] [US2] Testes em `P/tests/unit/test_copia.py`, com relógio e fonte falsos:
  - **Estados:** "`ausente` → `valida` (até 24 h) → `vencida`".
  - **Renovação:** UUID igual → não baixa o binário (`mesma_versao`); UUID novo → grava `ctb-compilacao.html` e `ctb-compilacao.json` (`url`, `uuid`, `coletado_em`, `sha256`, `tamanho`) e troca a árvore.
  - **Falhas:** falha da fonte ou `ErroLeitura` → mantém a anterior, marcada `desatualizado` (`falhou_mantida_anterior`), sem sobrescrever o disco.
  - **Reinício:** a cópia é lida do disco.
  - **Concorrência:** pedidos simultâneos aguardam uma única renovação.
- [X] T018 [P] [US2] Testes em `P/tests/integration/test_api_dispositivo.py`, com a fonte simulada servindo o extrato:
  - os pedidos da tabela da seção 3 do quickstart, cada resposta 200 validada pelo contrato, com `aviso`, `citacao`, `contexto` e `meta` (`versao`, `sha256`, `licenca`, `coletado_em`, `desatualizado`);
  - **SC-003**, parametrizado com 15 pedidos fora do escopo, todos 404 com `detail` começando com "Não encontrei" e `cobertura`:
    - 5 dispositivos inexistentes;
    - 4 resoluções do Contran;
    - 3 leis estaduais ou municipais;
    - 3 temas que são casos concretos em `/v1/roteiros/{tema}`, que continuam 404 depois da US3: `vou-ser-multado`, `quem-paga-o-conserto`, `perco-a-carteira`.
- [X] T019 [P] [US2] Testes em `P/tests/integration/test_api_falhas.py` e `P/tests/integration/test_api_operacao.py`:
  - fonte fora do ar sem cópia → 502; lenta sem cópia → 504; ambos com "Não encontrei" no `detail`;
  - com cópia → 200, `meta.desatualizado: true`;
  - `POST /v1/operacao/atualizar` → `renovada`, `mesma_versao` e `falhou_mantida_anterior`;
  - `/metrics` com `normas_transito_copia_total{resultado}` e `normas_transito_leitura_anotacoes{tipo}`.
- [X] T020 [P] [US2] Teste em `P/tests/unit/test_cautela.py` (SC-007). Percorre os textos de `P/src/normas_transito/textos.py` e de todo `P/curadoria/*.json` que existir, sem diferenciar maiúsculas, e falha se achar uma expressão proibida: "você deve", "recomendamos", "recomenda-se", "o certo é", "procure um advogado", "você será", "você tem direito". Confere também que `AVISO` é idêntico ao `const` do contrato.

### Implementation for User Story 2

- [X] T021 [US2] Implementar `P/src/normas_transito/anotacoes.py`: dataclasses `Norma` e `Alteracao` (data-model) e a função que lê uma anotação, até T013 passar.
- [X] T022 [US2] Implementar `P/src/normas_transito/leitura.py` com `html.parser`:
  - percorrer só o `<body>`, um parágrafo por vez, separando o texto das anotações (`<a><span>` em itálico, entre parênteses);
  - montar a árvore pelo rótulo (research R4) e registrar o contexto;
  - definir os estados;
  - levantar `ErroLeitura` nas regras da FR-012;
  - normalizar só os espaços.

  Até T014 passar.
- [X] T023 [US2] Implementar `P/src/normas_transito/dispositivos.py`: parâmetros, `id`, rótulo por extenso, busca na árvore, vigência e citação, até T015 passar.
- [X] T024 [US2] Implementar `P/src/normas_transito/fonte_normas.py`, com httpx assíncrono, prazo, User-Agent identificado e erros de domínio, até T016 passar.
- [X] T025 [US2] Implementar `P/src/normas_transito/copia.py`: arquivo em disco, validade, renovação por UUID e consulta única, adaptando a consulta única de `E3/src/proposicoes_camara/cache.py`. Atualizar as métricas de cópia e de anotações por tipo. Até T017 passar.
- [X] T026 [US2] Em `P/src/normas_transito/api.py`, criar `GET /v1/normas/{norma}/dispositivo` e `POST /v1/operacao/atualizar` conforme o contrato, até T018, T019 e T020 passarem. Rodar a suíte inteira.
- [X] T027 [US2] Escrever `P/scripts/verificar_compilacao.py` (manual, com rede) e rodá-lo contra a fonte real. Ele baixa a compilação vigente, lê com `minimo_artigos=341` e imprime:
  - artigos, dispositivos e estados;
  - alterações por tipo e as anotações `outro`, com o texto;
  - tempo de leitura;
  - a tabela de 30 dispositivos para o SC-001: pelo menos 10 alterados, 5 revogados ou vetados e 3 de artigo com letra, cada um com o texto e as alterações do serviço.

  Gravar em `specs/012-normas-transito/verificacao-real-AAAA-MM-DD.md`. Conferir as listas de alterações da tabela contra as "vides" do Senado (`/dadosabertos/legislacao/551379`). A conferência do texto contra o Planalto é feita **pelo usuário, no navegador**: peça a ele e registre o resultado. O Claude não acessa o Planalto.

**Checkpoint**: US2 completa; parar para o usuário aprovar o PR da US2.

---

## Phase 5: User Story 3 - Roteiro "acidente de trânsito" (Priority: P2)

**Goal**: `GET /v1/roteiros/acidente-de-transito` com assuntos e dispositivos curados, texto vigente na hora da resposta.

**Independent Test**: o roteiro responde num pedido; cada item tem texto, citação e motivo; nenhum texto aconselha.

### Tests for User Story 3

- [X] T028 [P] [US3] Testes em `P/tests/unit/test_roteiro.py`:
  - `P/curadoria/roteiro-acidente.json` carrega, com `tema`, `titulo`, `nota_terminologia`, `revisado_em` e `assuntos[].itens[]` (`motivo` e parâmetros do dispositivo);
  - todo dispositivo citado existe no extrato das fixtures;
  - um item curado que foi revogado na fonte sai com `estado: revogado` (US3, cenário 2, com uma variação do extrato);
  - um item que não existe na fonte derruba a montagem com uma mensagem clara.
- [X] T029 [P] [US3] Testes em `P/tests/integration/test_api_roteiro.py`:
  - `GET /v1/roteiros/acidente-de-transito` → 200 validado pelo contrato, com `aviso` e `meta`;
  - `nota_terminologia` cita a Lei nº 14.599/2023;
  - temas desconhecidos → 404 "Não encontrei" com `cobertura`.

### Implementation for User Story 3

- [X] T030 [US3] Escrever `P/curadoria/roteiro-acidente.json` (data-model "Roteiro"). Ler na compilação real o capítulo de normas gerais de circulação e conduta, o de infrações e o de crimes de trânsito. Escolher os dispositivos por assunto:
  - socorro e conduta no local: art. 176 e art. 177;
  - sinalização e remoção do veículo;
  - crimes ligados a sinistros: arts. 302 a 305 e 312;
  - penas: art. 312-A.

  Cada item leva um `motivo` que descreve o assunto do dispositivo, sem conselho. Se a escolha incluir dispositivos fora do extrato, ampliar `P/scripts/gerar_extrato.py` e regenerar `P/tests/fixtures/compilacao-extrato.html` (T004), mantendo só o `<body>`.
- [X] T031 [US3] Implementar `P/src/normas_transito/roteiro.py` e a rota `GET /v1/roteiros/{tema}` em `P/src/normas_transito/api.py`, montando cada item com `dispositivos.py`, até T028, T029 e T020 passarem.

**Checkpoint**: US3 completa; parar para o usuário aprovar o PR da US3.

---

## Phase 6: User Story 4 - Orientações oficiais sobre o que fazer (Priority: P3)

**Goal**: `GET /v1/roteiros/acidente-de-transito/orientacoes` com trechos literais de órgãos públicos, rotulados e separados do texto da lei.

**Independent Test**: cada trecho existe na página citada na data da coleta, e a resposta rotula orientação e texto da lei.

### Tests for User Story 4

- [X] T032 [P] [US4] Testes em `P/tests/unit/test_orientacoes.py` e `P/tests/integration/test_api_orientacoes.py`:
  - `P/curadoria/orientacoes.json` carrega (data-model "Orientacao": `orgao`, `titulo`, `url`, `coletado_em`, `trecho` literal, `dispositivos_citados`, `conferido_em`, `nota_divergencia`);
  - a URL é de domínio oficial (`gov.br` ou do órgão);
  - na resposta, `tipo = orientacao_orgao_publico` e `copia_guardada = true`;
  - os dispositivos citados saem com o texto vigente e a citação;
  - `nota_divergencia` sai quando existir;
  - tema sem orientações → 404 "Não encontrei";
  - validação pelo contrato.

### Implementation for User Story 4

- [X] T033 [US4] Escrever `P/curadoria/orientacoes.json` com as páginas escolhidas em `discovery/fichas/orientacoes-transito.md` (T011). Os trechos são copiados literalmente, com a data. Para cada trecho que cita o CTB com texto diferente do vigente (por exemplo, "acidente" em vez de "sinistro"), escrever a `nota_divergencia`, que descreve a diferença sem julgar.
- [X] T034 [US4] Implementar `P/src/normas_transito/orientacoes.py` e a rota `GET /v1/roteiros/{tema}/orientacoes`, até T032 e T020 passarem.
- [X] T035 [US4] Escrever `P/scripts/conferir_orientacoes.py` (manual, com rede, User-Agent identificado). Ele busca cada página e diz se o trecho ainda está lá. Rodar e registrar na verificação real. Uma página que bloquear o cliente fica registrada e não é contornada. Atualizar `conferido_em` na curadoria.

**Checkpoint**: US4 completa; parar para o usuário aprovar o PR da US4. Se o prazo apertar, esta fase sai primeiro, com o corte registrado no `RESULTS.md`.

---

## Phase 7: Polish & Cross-Cutting Concerns (fechamento)

- [X] T036 [P] Escrever `P/scripts/medir_p95.py`, que faz 1.000 pedidos alternando dispositivos e o roteiro, com o serviço local e a cópia já guardada. Medir o p95 (SC-006: < 500 ms) e, com `NORMAS_TRANSITO_URL_BASE` inválida e cópia em disco, conferir `desatualizado: true`. Registrar na verificação real.
- [ ] T037 [P] Percorrer o [quickstart.md](quickstart.md) de ponta a ponta com o serviço real e corrigir o que divergir em `P/README.md` ou no quickstart.
- [ ] T038 Escrever `specs/012-normas-transito/RESULTS.md` no modelo `docs/templates/RESULTS.md`:
  - a resposta à pergunta 4;
  - a troca da fonte principal e o motivo (bloqueios do Planalto e do LexML, não contornados);
  - os números da verificação real e o SC-001 a SC-008, um a um;
  - os limites: sem texto livre; vigência só como a fonte escreve, sem cálculo; curadoria não é interpretação; anotações `outro`; orientações como cópia;
  - os próximos passos para o RAG.
- [ ] T039 Atualizar `docs/roteiro.md` (linha do E10) e `docs/system-design.md` ("Diário por experimento", lição do E10: fonte que bloqueia cliente identificado; cópia por versão em vez de TTL cego; leitor que falha de forma explícita; separação entre texto, orientação e interpretação). Escrever uma ADR em `docs/adr/` só se surgir decisão de arquitetura que valha para o produto (por exemplo, "texto legal vem do normas.leg.br").
- [ ] T040 Rodar `/speckit-converge` e repetir implement e converge até `Converged`.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (fase 1):** sem dependências.
- **Fundação (fase 2):** depende do setup e bloqueia a US2, a US3 e a US4.
- **US1 (fase 3):** só documentos; não depende da fundação e pode andar em paralelo com ela. A T011 alimenta a US4.
- **US2 (fase 4):** depende da fundação.
- **US3 (fase 5):** depende da US2 (monta os itens com `dispositivos.py`).
- **US4 (fase 6):** depende da US2 e da T011.
- **Fechamento (fase 7):** depende de todas, ou do corte registrado da US4.

### Within Each User Story

- Primeiro os testes, falhando; depois a implementação.
- `api.py` é editado em sequência (T006, T026, T031, T034).
- `P/tests/fixtures/compilacao-extrato.html` pode ser regenerado na T030; os testes da US2 continuam valendo porque os artigos deles continuam no extrato.

### Parallel Opportunities

- **Fundação:** T004 e T005.
- **US1:** T007 a T010.
- **US2:** T013 a T020.
- **US3:** T028 e T029.
- **Fechamento:** T036 e T037.

## Parallel Example: User Story 2

```bash
Task: "T013 [US2] test_anotacoes.py — gramática, tipos, vigência sem cálculo"
Task: "T014 [US2] test_leitura.py — árvore, estados, só o body, falha explícita"
Task: "T015 [US2] test_dispositivos.py — parâmetros, id, rótulo, vigência, citação"
Task: "T016 [US2] test_fonte_normas.py — metadados, binário público, prazo"
Task: "T017 [US2] test_copia.py — validade, renovação por UUID, cópia anterior"
```

## Implementation Strategy

### MVP First (US1 + US2)

1. Setup, fundação e US1 (T001–T012): o projeto existe, e as fontes estão conhecidas. Primeiro PR.
2. US2 (T013–T027): consulta a dispositivo com a verificação real.
3. **Parar e validar:** `uv run pytest`, os pedidos do quickstart e a conferência do SC-001 pelo usuário.

### Incremental Delivery

Um `/speckit-implement` faz as fases em sequência, com um commit e uma sub-issue fechada por tarefa. Ele para:
- ao fim de cada história, para o usuário aprovar o PR dela;
- se algo falhar;
- se houver decisão do usuário, como a conferência no Planalto (T027).

Depois, o `/speckit-converge` roda até `Converged`, e o PR do fechamento é entregue.

### Timebox

São 4 sessões curtas. Se o prazo apertar, a US4 sai primeiro: fica registrada no `RESULTS.md` como não feita, e as sub-issues T032 a T035 continuam abertas.

## Board

Issues criadas em 2026-12-16, no projeto 6. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup, fundação e US1 (fases 1 a 3) | #295 | T001 #296, T002 #297, T003 #298, T004 #299, T005 #300, T006 #301, T007 #302, T008 #303, T009 #304, T010 #305, T011 #306, T012 #307 |
| US2 | #308 | T013 #309, T014 #310, T015 #311, T016 #312, T017 #313, T018 #314, T019 #315, T020 #316, T021 #317, T022 #318, T023 #319, T024 #320, T025 #321, T026 #322, T027 #323 |
| US3 | #324 | T028 #325, T029 #326, T030 #327, T031 #328 |
| US4 | #329 | T032 #330, T033 #331, T034 #332, T035 #333 |
| Fechamento (fase 7) | #334 | T036 #335, T037 #336, T038 #337, T039 #338, T040 #339 |
| Convergência (fase 8) | #334 | T041 #344, T042 #345, T043 #346, T044 #347 |

## Phase 8: Convergence

- [X] T041 Completar a conferência do SC-001: pedir ao usuário que confira no Planalto, no navegador, o texto e as alterações das 28 linhas da tabela de `specs/012-normas-transito/verificacao-real-2026-12-17.md` que ainda não foram conferidas (só art. 148-A, § 7º, II e art. 260, § 3º foram), e registrar o resultado linha a linha na seção "Texto contra o Planalto" per SC-001 (partial)
- [X] T042 Conferir contra o Planalto, pelo usuário, os 12 itens do roteiro ainda não conferidos (arts. 40, V, 46, 160, § 1º, 177, 178, 277, 279, 301, 302, 303, 304 e 305) e registrar o resultado na verificação real per SC-004 (partial)
- [ ] T043 Fazer `GET /v1/roteiros/{tema}/orientacoes` responder com as orientações guardadas mesmo sem cópia da compilação quando nenhuma orientação cita dispositivo (tornando `meta` anulável em `RespostaOrientacoes` no contrato, com teste de integração da fonte fora do ar sem cópia), ou registrar o limite com o motivo no `RESULTS.md` per Edge case "falha de uma fonte" e US4/AC3 (partial)
- [X] T044 Ajustar `AVISO_PRAZO_RELATIVO` em `P/src/normas_transito/textos.py` para dizer que a data de entrada em vigor está na norma alteradora, e `VIGENCIA_ORIGINAL` para citar também a publicação da Lei nº 9.503/1997 no DOU de 24/09/1997, mantendo o teste de cautela per plan: research R5 (partial)
