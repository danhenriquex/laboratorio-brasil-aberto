---
description: "Lista de tarefas do E2 — Séries do Banco Central (SGS) e expectativas de mercado (Focus)"
---

# Tasks: E2 — Séries do Banco Central (SGS) e expectativas de mercado (Focus)

**Input**: Documentos de design em `specs/006-series-bcb/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/series-bcb/openapi.yaml](../../contracts/series-bcb/openapi.yaml), [quickstart.md](quickstart.md)

**Tests**: incluídos. A constituição (princípio IV) exige testes sem rede, e FR-019 e FR-022 pedem conformidade com o contrato verificada automaticamente. Em cada história:

1. escreva os testes primeiro e confirme que falham;
2. implemente;
3. rode a suíte inteira.

Todo teste de integração valida o corpo da resposta contra o `openapi.yaml` (R11).

**Referência de comportamento**: o código do E1 (`experiments/python/localidades/`) é a referência executável de cache, problem+json, correlação, registro, métricas e configuração. As peças são **copiadas e adaptadas**, nunca importadas (R2).

**Organization**: tarefas agrupadas por história de usuário. O experimento inteiro vai numa branch (`006-series-bcb`) e num PR para a `develop`, com **um commit por fase**: setup e fundação juntos, depois US1 a US6 e o fechamento. A issue única do experimento no board espelha estas fases em checkboxes.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente)
- **[Story]**: história de usuário da spec (US1 a US6)

## Path Conventions

- **Projeto:** `experiments/python/series-bcb/`, chamado de **`S/`** abaixo.
- **Código:** `S/src/series_bcb/<módulo>.py`; testes em `S/tests/unit/` e `S/tests/integration/`.
- **Fixtures:** `contracts/series-bcb/fixtures-bcb/`, chamado de **`F/`** abaixo.
- **Comandos:** `(cd experiments/python/series-bcb && uv run pytest)` para os testes; `uv run series-bcb` para subir o serviço.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: projeto `uv`, dependências, fixtures das fontes e a issue do board.

- [ ] T001 Puxar a issue única do E2 ([#108](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/108)): atribuir ao usuário, Status "In progress" e Start date do dia (`puxar.sh 108 47fc9ee4`). A issue foi criada logo depois do `/speckit-tasks` (2026-12-06), com labels `E2` e `backend`, tipo `Feature`, Priority P0, Size L e Status Backlog, e traz as fases deste arquivo em checkboxes.
- [X] T002 Criar o projeto `uv` em `S/`, espelhando o `pyproject.toml` do E1: nome `series-bcb`, `requires-python = ">=3.11"`, dependências `fastapi>=0.115`, `uvicorn>=0.30`, `httpx>=0.27` e `prometheus-client>=0.20`; grupo `dev` com `pytest>=8`, `respx>=0.21`, `jsonschema>=4`, `pyyaml>=6` e `openapi-spec-validator>=0.7`; script `series-bcb = "series_bcb.__main__:main"`; build com `hatchling` e pacote `src/series_bcb`; pytest com `testpaths = ["tests"]`, `addopts = "-q"` e o mesmo `filterwarnings` do E1. Criar `S/src/series_bcb/__init__.py` com `__version__ = "0.1.0"` e rodar `uv sync` para gerar o `S/uv.lock`, que é versionado.
- [X] T003 [P] Criar as fixtures em `F/` a partir de `specs/006-series-bcb/sondagem-2026-12-05/`, com nomes estáveis e um `F/README.md` que diz, para cada arquivo, a URL de origem, a data e hora da coleta (2026-12-05, UTC) e se é real ou sintético:
  - reais: `sgs-432-2010-a-2019.json`, `sgs-433-ultimos-2.json`, `sgs-13522-ultimos-2.json`, `sgs-433-1970-a-1985.json`, `sgs-433-2024-01-a-03.json`, `sgs-432-mais-de-10-anos-406.json`, `sgs-433-futuro-404.json`, `focus-anuais-ipca-e-selic-top40.json` e `focus-filtro-malformado-400.txt`;
  - sintéticos, derivados dos reais: `sgs-432-ultimo.json` (`[{"data":"05/12/2026","valor":"15.00"}]`, sintético, porque a sondagem não gravou um `ultimos/1` da 432), `sgs-13522-ultimo.json` (o último item de `sgs-13522-ultimos-2.json`), `sgs-432-2000-a-2009.json` e `sgs-432-2020-a-hoje.json` (sequências diárias contínuas, sem repetição, geradas por um script em `F/gerar_sinteticos.py`, que fica versionado), `sgs-valor-nao-numerico.json` (`"valor":"n/d"`), `sgs-data-invalida.json` (`"data":"2026-12-01"`), `sgs-campo-ausente.json` (sem `valor`), `sgs-pagina-html.html` e `focus-sem-value.json` (`{"@odata.context":"x"}`).
- [X] T004 [P] Criar `S/README.md`: a pergunta do E2, pré-requisitos (`uv`), comandos de teste e de execução, a tabela de rotas e as variáveis `SERIES_BCB_*` (copiadas de `contracts/series-bcb/README.md`), o aviso da Constituição VIII e links para o quickstart e o contrato.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: configuração, domínio, erros, catálogo, cache, saída JSON exata, cliente SGS, aplicação com problem+json, correlação e validação de contrato.

**⚠️ CRITICAL**: nenhuma história começa antes desta fase terminar.

### Testes da fundação (escrever primeiro)

- [X] T005 [P] Criar `S/tests/conftest.py`, adaptado do E1:
  - o bloqueio de rede externa (`_sem_rede_externa`, autouse), que recusa qualquer conexão e resolução fora de `127.0.0.1`, `::1` e `localhost`;
  - a localização da raiz do repositório subindo até achar `contracts/series-bcb`, com `ler_fixture(nome)` e `fixture_json(nome)` lendo de `F/`;
  - um `RelogioFalso` com `agora()` (UTC, inicial `2026-12-05T15:00:00.123Z`), `hoje_sp()` (data em `America/Sao_Paulo`), `monotonic()` e `avancar(segundos)`;
  - as constantes `SGS = "https://api.bcb.gov.br/dados/serie"` e `EXPECTATIVAS = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata"`.
- [X] T006 [P] Criar `S/tests/contrato.py`, com:
  - `validar_contrato()`, que valida o `contracts/series-bcb/openapi.yaml` com `openapi-spec-validator`;
  - `validar_resposta(metodo, modelo_da_rota, resposta)`, que acha no contrato o schema do status e do `Content-Type` da resposta, resolve os `$ref` e valida o corpo com `jsonschema` (Draft 2020-12, com `format` checado para `date`, `date-time` e `uri`). A função falha se a rota ou o status não estiverem no contrato.

  Criar também `S/tests/unit/test_contrato.py`, com um teste que chama `validar_contrato()` e outro que confirma que um corpo inválido (sem `meta`) é recusado.
- [X] T007 [P] Escrever `S/tests/unit/test_config.py`:
  - os padrões do R12: `127.0.0.1`, `8002`, as duas URLs, `10`, `3600` e `30`;
  - a leitura de cada `SERIES_BCB_*`, com URLs sem barra final;
  - a recusa, com mensagem que cita a variável e o valor, de `abc`, `0`, `-1`, `NaN`, `inf` e `infinity` em prazo e validade; de `0`, `1.5` e `abc` em `SERIES_BCB_PERIODO_MAX_ANOS`; de `ftp://x` nas duas URLs; e de `abc` e `99999` em `SERIES_BCB_PORTA` (lição do E4, do E7 e do E8: "toda leitura de número de configuração precisa recusar valores não finitos explicitamente").
- [X] T008 [P] Escrever `S/tests/unit/test_dominio.py`:
  - `ler_data_sgs("05/12/2026")` → `date(2026, 12, 5)`, e `"31/02/2026"`, `"2026-12-01"` e `""` → `RespostaInesperada`;
  - `ler_valor_sgs("0.82")` → `Decimal("0.82")`, `"-0.21"` e `"15"` aceitos; `"n/d"`, `"1,5"`, `""`, `None` e `"1e3"` → `RespostaInesperada` (regra "`^-?\d+(\.\d+)?$`");
  - `validar_periodo(inicio, fim, hoje, max_anos)`, com: datas ISO válidas; `"2024-02-31"` → `EntradaInvalida`; `inicio > fim` → `EntradaInvalida`; `fim − inicio` acima de `max_anos` anos → `EntradaInvalida` com o limite no detalhe; exatamente `max_anos` anos aceito;
  - os padrões do R13: sem nada → `(date(2025, 12, 1), hoje)` com hoje `2026-12-05`; só `inicio` → `fim = hoje`; só `fim = 2026-03-10` → `inicio = 2025-03-01`;
  - `validar_codigo("432")` aceito, e `"abc"`, `""`, `"123456"` e `"４３２"` → `EntradaInvalida` (regra "`^\d{1,5}$`", só ASCII).
- [X] T009 [P] Escrever `S/tests/unit/test_saida_json.py` para a saída de números exatos (R6):
  - `Decimal("0.82")` sai como `0.82` e `Decimal("15.00")` como `15.0`;
  - `Decimal("5.1715")` sai como `5.1715`;
  - um `Decimal` com mais de 15 dígitos significativos (`Decimal("0.1234567890123456789")`) levanta `RespostaInesperada`;
  - um `date` sai como `"AAAA-MM-DD"`, e um `datetime` UTC sai com milissegundos e `Z` (`2026-12-05T15:00:00.123Z`, inclusive quando os milissegundos são zero: `.000Z`).
- [X] T010 [P] Escrever `S/tests/unit/test_cache.py`, adaptado do `test_cache.py` do E1:
  - cópia válida servida sem nova busca;
  - cópia vencida substituída quando a busca dá certo;
  - cópia vencida servida com `desatualizado = True` quando a busca falha;
  - erro sem cópia propagado e nada guardado;
  - consulta única por chave: 10 pedidos simultâneos pela mesma chave geram 1 busca e recebem o mesmo resultado, inclusive o mesmo erro;
  - chaves diferentes não se bloqueiam;
  - o resultado de cada `obter` informa `acerto`, `falta` ou `desatualizado`.
- [X] T011 [P] Escrever `S/tests/unit/test_fonte_sgs.py` com `respx`:
  - `ultimo(codigo)` pede `{SGS}/bcdata.sgs.{codigo}/dados/ultimos/1?formato=json` e devolve uma `Observacao` com `Decimal`, mais a URL consultada;
  - `periodo(codigo, inicio, fim)` pede `{SGS}/bcdata.sgs.{codigo}/dados?formato=json&dataInicial=dd/MM/aaaa&dataFinal=dd/MM/aaaa` e devolve a lista em ordem;
  - 404 com `Value(s) not found` → lista vazia; 404 com outro corpo → `RespostaInesperada`;
  - 406 → `RespostaInesperada`, e o evento é registrado;
  - 500, 503, conexão recusada e DNS → `FonteIndisponivel`;
  - HTML, JSON que não é lista, item sem `valor`, valor não numérico e data fora do formato → `RespostaInesperada`;
  - a mensagem do erro nunca contém o corpo bruto da fonte (FR-013).

### Implementação da fundação

- [X] T012 [P] Implementar `S/src/series_bcb/config.py`: `Configuracao` (frozen dataclass) com `host`, `porta`, `sgs_url`, `expectativas_url`, `prazo_fonte_s`, `validade_s` e `periodo_max_anos`, e `do_ambiente(env)` lendo `SERIES_BCB_*` com as regras do T007 (`math.isfinite` antes de comparar).
- [X] T013 [P] Implementar `S/src/series_bcb/erros.py`, adaptado do E1: `ErroDominio` com `tipo`, `titulo`, `status` e `detalhe`, e as subclasses `EntradaInvalida` (400), `NaoEncontrado` (404), `FonteIndisponivel` (502), `FonteLenta` (504), `RespostaInesperada` (502) e `ErroInterno` (500), com os URNs `urn:brasil-aberto:problema:<tipo>` da ADR 0001. Os erros de fonte aceitam um `serie` opcional (código e nome), que entra no `detalhe` como "série 13522 (IPCA acumulado em 12 meses)" (FR-013).
- [X] T014 [P] Implementar `S/src/series_bcb/catalogo.py` com as 3 séries do R3, na ordem 432, 433 e 13522, e os campos do data-model:
  - `codigo`, `nome`, `unidade`, `periodicidade` (`diaria` ou `mensal`), `inicio` (`1999-03-05`, `1980-01-01` e `1980-12-01`), `url_documentacao` e `verificacao` (`confirmado` na 432; `nao-verificado` na 433 e na 13522);
  - a URL de documentação é a página de metadados do SGS de cada código (`https://www3.bcb.gov.br/sgspub/consultarmetadados/consultarMetadadosSeries.do?method=consultarMetadadosSeriesInternet&hdOidSerieSelecionada={codigo}`), e, na 432, a página do conjunto no portal (`https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom`);
  - `VERIFICADO_EM = date(2026, 12, 5)` e `buscar(codigo)`, que devolve a série ou levanta `NaoEncontrado`.
- [X] T015 Implementar `S/src/series_bcb/dominio.py`: os tipos `Observacao(data, valor: Decimal)`, `Consulta(url_fonte, coletado_em, desatualizado)` e `Procedencia` (com a regra do R9 para várias consultas: `url_fonte` base, `coletado_em` mais antigo e `desatualizado` se qualquer uma for), mais `ler_data_sgs`, `ler_valor_sgs`, `validar_codigo` e `validar_periodo`, com as regras do T008. Os testes do T008 passam.
- [X] T016 Implementar `S/src/series_bcb/saida_json.py`: `RespostaJSON(JSONResponse)` com `render` próprio, que converte `Decimal` em número só depois de verificar `Decimal(repr(float(v))) == v` (senão, `RespostaInesperada`), `date` em `AAAA-MM-DD` e `datetime` em ISO UTC com milissegundos fixos e `Z`. Os testes do T009 passam.
- [X] T017 Implementar `S/src/series_bcb/cache.py`, copiado e adaptado do `cache.py` do E1, com validade configurável, consulta única por chave via tarefa compartilhada e cópia vencida em caso de falha. `obter(chave, buscar)` devolve o valor, o `Consulta` e o resultado (`acerto`, `falta` ou `desatualizado`). Os testes do T010 passam.
- [X] T018 Implementar `S/src/series_bcb/fonte_sgs.py`: `ClienteSGS` com um `httpx.AsyncClient` próprio (sem prazo interno, porque o prazo é do pedido, R4), os métodos `ultimo(codigo)` e `periodo(codigo, inicio, fim)` e a classificação de falhas do R10. Cada chamada devolve as observações e a URL consultada e informa a duração a um observador (para as métricas da US6). Os testes do T011 passam.
- [X] T019 Implementar `S/src/series_bcb/api.py` (só o esqueleto) e `S/src/series_bcb/__main__.py`, adaptados do E1:
  - `criar_app(config, *, cliente_sgs=None, cliente_expectativas=None, relogio=None)`, com geradores automáticos de OpenAPI desligados (`openapi_url=None`, `docs_url=None`, `redoc_url=None`; ADR 0001);
  - middleware de correlação (`X-Correlation-Id` aceito se "de 1 a 64 caracteres em `[A-Za-z0-9._-]`", senão UUID v4, devolvido em toda resposta);
  - tratadores que convertem `ErroDominio`, erros de validação, rotas inexistentes (404), método não permitido e exceções inesperadas (500 `erro-interno`, sem rastro) em `application/problem+json` com `correlacao_id`;
  - `GET /health` devolvendo `{"status":"ok"}` sem consultar fonte;
  - `__main__.py` sobe o uvicorn com `Configuracao.do_ambiente()`.
- [X] T020 Escrever `S/tests/integration/conftest.py` (cliente `TestClient` com relógio falso, `respx` montado nas duas bases de fonte e um atalho `pedir(rota, modelo)` que já chama `validar_resposta`) e `S/tests/integration/test_api_base.py`:
  - `/health` responde 200 sem nenhuma rota `respx` chamada;
  - a correlação é devolvida quando válida e gerada quando ausente ou inválida (65 caracteres, `a b`);
  - rota inexistente → 404 `nao-encontrado` em problem+json;
  - `POST /health` → problem+json;
  - entrada mal formada no caminho (`/v1/series/%ZZ`, `/v1/series/4%332`) → problem+json, e nunca texto puro (regra do E7 na ADR 0001);
  - `/openapi.json` e `/docs` → 404.

**Checkpoint**: fundação pronta. Commit "E2: setup e fundação (T001–T020)".

---

## Phase 3: User Story 1 — Saber a Selic atual e a inflação em 12 meses (Priority: P1) 🎯 MVP

**Goal**: `GET /v1/indicadores/atuais` devolve a meta Selic (432) e o IPCA em 12 meses (13522) mais recentes num único pedido, com data de referência, unidade, código e procedência (FR-001, SC-001).

**Independent Test**: com `respx` servindo `sgs-432-ultimo.json` e `sgs-13522-ultimo.json`, pedir os indicadores e conferir valores, datas, unidades, as duas `consultas` no `meta` e a validade do corpo contra o contrato.

### Testes da US1

- [X] T021 [P] [US1] Escrever `S/tests/integration/test_api_indicadores.py`:
  - cenário 1: os dois indicadores, com `serie` resumida, `data_referencia` (`2026-12-05` e `2026-10-01`), `valor` numérico exato, `meta.fonte = "Banco Central do Brasil — SGS"`, `meta.licenca = "ODbL"`, `meta.url_fonte` = base do SGS, duas `consultas` com a URL de `ultimos/1` de cada série e `coletado_em` igual ao do relógio falso;
  - cenário 2: com a 13522 devolvendo o mês de setembro, a resposta traz `2026-09-01`, sem estimar outubro;
  - cenário 3: com a 13522 respondendo 503 e sem cópia → 502 `fonte-indisponivel`, com "13522" e "IPCA acumulado em 12 meses" no `detail`; com a 432 respondendo HTML → 502 `resposta-inesperada-da-fonte` citando a 432;
  - as duas séries são pedidas em paralelo: com cada uma atrasada 0,3 s no `respx` (efeito colateral assíncrono), o pedido leva menos de 0,5 s;
  - a fonte é consultada uma vez por série; um segundo pedido não gera nenhuma.

### Implementação da US1

- [X] T022 [US1] Implementar em `S/src/series_bcb/servico.py` (sem importar FastAPI) `ServicoSeries.indicadores_atuais()`: obtém `sgs:432:ultimo` e `sgs:13522:ultimo` pelo cache, em paralelo com `asyncio.gather`, dentro de `asyncio.timeout(prazo_fonte_s)` (estourou → `FonteLenta` com as séries pendentes no detalhe). Uma falha leva o código e o nome da série (FR-013). Devolve os dois indicadores e a `Procedencia` combinada (R9).
- [X] T023 [US1] Expor `GET /v1/indicadores/atuais` em `S/src/series_bcb/api.py`, com o envelope `{dados: {selic_meta, ipca_12_meses}, meta}` e a `RespostaJSON`. Os testes do T021 passam.

**Checkpoint**: MVP. A pergunta-guia nº 1 é respondida. Commit "E2: US1, Selic atual e inflação em 12 meses (T021–T023)".

---

## Phase 4: User Story 2 — Consultar os valores de uma série num período (Priority: P1)

**Goal**: `GET /v1/series/{codigo}/observacoes` devolve as observações do período em ordem, montadas a partir de blocos de década, sem lacunas nem repetições (FR-003 a FR-007, SC-003).

**Independent Test**: com `respx` servindo os blocos 2000, 2010 e 2020 da 432, pedir 2000-01-01 a 2024-12-31 e conferir a contagem, a ordem, a ausência de repetição, as 3 `consultas` e a validade contra o contrato. Pedir também um período curto, um período no futuro e o padrão.

### Testes da US2

- [X] T024 [P] [US2] Escrever `S/tests/unit/test_blocos.py`:
  - `blocos(inicio, fim, hoje)` para 2000-01-01..2024-12-31 com hoje 2026-12-05 → anos iniciais `[2000, 2010, 2020]`;
  - o intervalo consultado de cada bloco é de `AAA0-01-01` até o menor entre `AAA9-12-31` e hoje (bloco 2020 → até `2026-12-05`);
  - um período inteiro no futuro → nenhum bloco;
  - um período dentro de um só bloco → 1 bloco;
  - `fim` depois de hoje → o último bloco é o de hoje;
  - nenhum bloco passa de 10 anos (diferença menor que 10 anos entre início e fim consultados);
  - `recortar(observacoes, inicio, fim)` mantém `inicio ≤ data ≤ fim`;
  - `juntar` de blocos adjacentes não repete datas e mantém a ordem.
- [X] T025 [P] [US2] Escrever `S/tests/integration/test_api_observacoes.py`:
  - cenário 1: `433` de `2024-01-01` a `2024-03-31` → 3 observações (`0.42`, `0.83`, `0.16`) com datas `2024-01-01`, `2024-02-01` e `2024-03-01`, `serie` resumida, `inicio` e `fim` ecoados;
  - cenário 2: `432` de `2000-01-01` a `2024-12-31` → todas as datas de 2000-01-01 a 2024-12-31 que as fixtures trazem, sem repetição, em ordem crescente, com `meta.consultas` de 3 itens, e cada bloco pedido com `dataInicial`/`dataFinal` exatos;
  - cenário 3: um período no futuro (`2030-01-01` a `2030-12-31`) → `observacoes: []` e nenhuma chamada à fonte; um bloco que a fonte responde com 404 `Value(s) not found` → lista vazia; um período antes do início da série → só o que existe;
  - cenário 4: sem parâmetros, com hoje `2026-12-05` → `inicio = 2025-12-01` e `fim = 2026-12-05`;
  - reaproveitamento: um segundo pedido de outro período dentro dos mesmos blocos não gera nova consulta;
  - um pedido de 25 anos com cada bloco atrasado 0,3 s leva menos de 0,6 s (blocos em paralelo).

### Implementação da US2

- [X] T026 [US2] Implementar `S/src/series_bcb/blocos.py` (`blocos`, `recortar` e `juntar`) com as regras do data-model, seção "Blocos". Os testes do T024 passam.
- [X] T027 [US2] Implementar `ServicoSeries.observacoes(codigo, inicio, fim)` em `S/src/series_bcb/servico.py`: valida código e período antes de qualquer consulta (FR-012), busca a série no catálogo, obtém os blocos pelo cache (`sgs:{codigo}:{ano_inicial}`) em paralelo dentro do prazo do pedido, junta, recorta e devolve a `SerieObservada` com a `Procedencia` combinada.
- [X] T028 [US2] Expor `GET /v1/series/{codigo}/observacoes` em `S/src/series_bcb/api.py`, lendo `inicio` e `fim` crus da *query* (sem validação automática do FastAPI, para que o erro saia como `entrada-invalida` em problem+json). Os testes do T025 passam.

**Checkpoint**: Commit "E2: US2, valores de uma série num período (T024–T028)".

---

## Phase 5: User Story 3 — Comportamento previsível quando o Banco Central falha ou muda (Priority: P2)

**Goal**: erros padronizados por tipo, cópia guardada reaproveitada e cópia vencida servida quando a fonte falha (FR-011 a FR-018, SC-005, SC-006).

**Independent Test**: com `respx` simulando fonte fora do ar, lenta, recusando o período e respondendo lixo, com e sem cópia guardada, conferir o tipo do erro, o tempo até a resposta e o `desatualizado`.

### Testes da US3

- [X] T029 [P] [US3] Escrever `S/tests/integration/test_api_falhas.py`, para `/v1/indicadores/atuais` e `/v1/series/432/observacoes`:
  - cenário 1: repetido dentro da validade → mesmo `coletado_em` e nenhuma consulta nova;
  - cenário 2: conexão recusada → 502 `fonte-indisponivel`; fonte travada (efeito colateral que dorme mais que o prazo, com `SERIES_BCB_PRAZO_FONTE_S=0.2`) → 504 `fonte-lenta` em menos de 0,2 s + 2 s (SC-006);
  - cenário 3: cópia guardada, relógio avançado além da validade e fonte fora → 200 com `meta.desatualizado = true`, o `coletado_em` original e a consulta marcada; só um dos blocos vencido e com falha → `desatualizado` no `meta` e só naquela consulta;
  - cenário 4: `sgs-pagina-html.html`, `sgs-valor-nao-numerico.json`, `sgs-data-invalida.json`, `sgs-campo-ausente.json` e o 406 → 502 `resposta-inesperada-da-fonte`, sem valor parcial e sem o corpo da fonte no `detail`;
  - pedidos simultâneos (20, via `asyncio` e `httpx.AsyncClient` com `ASGITransport`) pelo mesmo dado não guardado → 1 consulta à fonte, inclusive quando ela falha (FR-017);
  - uma falha num pedido não afeta o seguinte (FR-018).
- [X] T030 [P] [US3] Escrever o caso de "número inexato" em `S/tests/integration/test_api_falhas.py`: uma fixture inline com `"valor":"0.1234567890123456789"` → 502 `resposta-inesperada-da-fonte` (R6).

### Implementação da US3

- [X] T031 [US3] Ajustar `S/src/series_bcb/servico.py` e `S/src/series_bcb/cache.py` para que os comportamentos do T029 e do T030 passem. Pontos esperados:
  - o prazo do pedido cancela as buscas pendentes, mas não descarta as cópias vencidas já disponíveis: quando o prazo estoura e há cópia vencida da chave, ela é servida;
  - o erro de uma busca compartilhada chega igual a todos os que esperavam por ela.

  Registrar no `research.md` qualquer decisão nova, como atualização do R4 ou do R10.

**Checkpoint**: Commit "E2: US3, falhas e cópia guardada (T029–T031)".

---

## Phase 6: User Story 4 — Conhecer as séries disponíveis (Priority: P2)

**Goal**: `GET /v1/series` e `GET /v1/series/{codigo}` devolvem o catálogo sem consultar a fonte (FR-002).

**Independent Test**: pedir o catálogo e uma série, conferir os campos e o `MetaCatalogo`, e confirmar que nenhuma rota `respx` foi chamada. Pedir uma série fora do catálogo e uma mal formada.

### Testes da US4

- [X] T032 [P] [US4] Escrever `S/tests/integration/test_api_catalogo.py`:
  - cenário 1: `GET /v1/series` → 3 séries na ordem 432, 433, 13522, cada uma com `codigo`, `nome`, `unidade`, `periodicidade`, `inicio`, `url_documentacao` e `verificacao`; `meta` com `fonte`, `url_documentacao`, `licenca` e `verificado_em = "2026-12-05"`; nenhuma chamada à fonte;
  - `GET /v1/series/13522` → a série, com `verificacao = "nao-verificado"`;
  - cenário 2: `GET /v1/series/9999` e `GET /v1/series/9999/observacoes` → 404 `nao-encontrado`, sem consultar a fonte; `GET /v1/series/abc` e `GET /v1/series/abc/observacoes` → 400 `entrada-invalida`.

### Implementação da US4

- [X] T033 [US4] Expor `GET /v1/series` e `GET /v1/series/{codigo}` em `S/src/series_bcb/api.py`, a partir de `catalogo.py`, com o `MetaCatalogo` do data-model. Os testes do T032 passam.
- [ ] T034 [US4] Tentar confirmar o nome oficial e a unidade da 433 e da 13522 na página de metadados do SGS. O acesso automatizado deu 403 em 2026-12-05, então **pedir ao usuário** que confira no navegador (`https://www3.bcb.gov.br/sgspub/`, códigos 433 e 13522). Com a confirmação, atualizar `nome`, `unidade` e `verificacao` em `S/src/series_bcb/catalogo.py`, o R3 do `research.md` e a ficha `discovery/fichas/bcb-sgs.md`. Sem ela, manter `nao-verificado` e registrar a pendência no `RESULTS.md`. A tarefa não bloqueia as seguintes.

**Checkpoint**: Commit "E2: US4, catálogo de séries (T032–T034)".

---

## Phase 7: User Story 5 — Expectativas de mercado para a Selic e o IPCA (Priority: P3)

**Goal**: `GET /v1/expectativas` e `GET /v1/expectativas/{indicador}` devolvem as medianas da pesquisa Focus para o ano corrente e o seguinte, separadas dos valores realizados (FR-023 a FR-026, SC-009).

**Independent Test**: com `respx` servindo `focus-anuais-ipca-e-selic-top40.json`, conferir `data_pesquisa = 2026-11-27`, as 4 expectativas de 2026 e 2027, os respondentes, `ausentes: []` e a procedência. Com a fonte de expectativas fora do ar, `/v1/indicadores/atuais` continua respondendo.

- [X] T035 [US5] Criar a ficha `discovery/fichas/bcb-expectativas.md` a partir de `discovery/fichas/_TEMPLATE.md` e do R8 do `research.md`, com o grau de verificação de cada campo:
  - acesso anônimo, licença ODbL, formatos e entidades: [confirmado];
  - limite de `$top` e de taxa: [confirmado] como ausentes da documentação;
  - semântica da Selic anual: [não verificado];
  - erros 400 embrulhados em `/* */`: [confirmado].

  Acrescentar a fonte a `discovery/sources.json`, seguindo o formato das demais entradas (id `bcb-expectativas`). Se a ficha mostrar um impedimento, parar a história e registrar o motivo no `RESULTS.md`.

### Testes da US5

- [X] T036 [P] [US5] Escrever `S/tests/unit/test_fonte_expectativas.py` com `respx`:
  - a consulta pedida tem exatamente o `$filter` `(Indicador eq 'IPCA' or Indicador eq 'Selic') and baseCalculo eq 0`, `$orderby=Data desc`, `$top=40`, o `$select` do R8 e `$format=json`, sem espaços extras;
  - os números são lidos como `Decimal` (`5.1715` exato);
  - envelope sem `value`, JSON inválido, 400 com corpo `/* ... */` e sem `Content-Type`, e item sem `Mediana` → `RespostaInesperada`, sem o corpo da fonte na mensagem;
  - 5xx e conexão recusada → `FonteIndisponivel`.
- [X] T037 [P] [US5] Escrever `S/tests/integration/test_api_expectativas.py`, com hoje `2026-12-05`:
  - cenário 1: `/v1/expectativas` → `data_pesquisa = "2026-11-27"`, `base_calculo` com o texto fixo do contrato e `expectativas` na ordem `selic 2026`, `selic 2027`, `ipca 2026`, `ipca 2027` (Selic 2026 = `13.75` com 144 respondentes; IPCA 2026 = `5.1715` com 147); `ausentes: []`; `meta.fonte = "Banco Central do Brasil — Expectativas de Mercado (Focus)"` e uma consulta com a URL OData;
  - `/v1/expectativas/ipca` → só as 2 do IPCA;
  - cenário 2: expectativas fora do ar → 502 em `/v1/expectativas`, enquanto `/v1/indicadores/atuais` responde 200;
  - cenário 3: `/v1/expectativas/cambio` → 404 `nao-encontrado`, sem consultar a fonte;
  - cenário 4: com uma fixture em que a data mais recente não tem `Selic 2027` → a Selic 2027 aparece em `ausentes`, e nenhum valor é estimado; com hoje `2027-01-02` e pesquisa de `2026-12-31` → os anos pedidos são 2027 e 2028, explícitos em `ano_referencia`;
  - repetido dentro da validade → nenhuma consulta nova; vencido e com falha → cópia com `desatualizado`;
  - o corpo nunca traz diferença, projeção ou comparação com valores realizados (FR-024): as chaves de cada item são exatamente as do contrato.

### Implementação da US5

- [X] T038 [US5] Implementar `S/src/series_bcb/fonte_expectativas.py`: `ClienteExpectativas` com a consulta do R8 (parâmetros montados com `httpx.QueryParams`), leitura com `json.loads(parse_float=Decimal)` e a classificação de falhas do R10 para esta fonte. O `@odata.context` é ignorado. Os testes do T036 passam.
- [X] T039 [US5] Implementar `ServicoExpectativas.recentes(indicador=None)` em `S/src/series_bcb/servico.py`: obtém `expectativas:anuais` pelo cache, dentro do prazo; acha a `Data` mais recente; filtra o ano corrente e o seguinte de `hoje_sp()`; monta `expectativas` na ordem do contrato e `ausentes`; valida `indicador` em `selic` ou `ipca` antes de consultar (`NaoEncontrado`).
- [X] T040 [US5] Expor `GET /v1/expectativas` e `GET /v1/expectativas/{indicador}` em `S/src/series_bcb/api.py`. Os testes do T037 passam.

**Checkpoint**: Commit "E2: US5, expectativas de mercado (Focus, OData) (T035–T040)".

---

## Phase 8: User Story 6 — Saber se o serviço está saudável e como está sendo usado (Priority: P3)

**Goal**: `/metrics` com as métricas do R14, registro JSON por pedido e correlação (FR-020).

**Independent Test**: fazer pedidos simulados com acerto, falta e falha da cópia, consultar `/metrics` e conferir as contagens; enviar um `X-Correlation-Id` e achá-lo na resposta e no registro.

### Testes da US6

- [X] T041 [P] [US6] Escrever `S/tests/integration/test_api_operacao.py`:
  - depois de um pedido de indicadores (falta), outro igual (acerto) e um de expectativas com a fonte fora (erro), `/metrics` mostra:
    - `series_bcb_pedidos_total{rota="/v1/indicadores/atuais",status="200"} 2.0`;
    - `series_bcb_cache_total{fonte="sgs",resultado="falta"}` e `{...,resultado="acerto"}`;
    - `series_bcb_erros_total{tipo="fonte-indisponivel"} 1.0`;
    - o histograma `series_bcb_fonte_duracao_segundos` com `fonte="sgs"` e `fonte="expectativas"`;
  - o rótulo `rota` usa o modelo da rota (`/v1/series/{codigo}/observacoes`), nunca o caminho real;
  - o registro (capturado com `caplog` ou um *handler* em memória) tem uma linha JSON por pedido, com `correlacao_id`, `metodo`, `rota`, `status`, `duracao_ms` e `cache`, e sem IP;
  - um 406 do SGS gera um evento a mais no registro (R14).

### Implementação da US6

- [X] T042 [P] [US6] Implementar `S/src/series_bcb/metricas.py`, adaptado do E1, com os nomes e rótulos do contrato (`/metrics`) e um registro próprio (`CollectorRegistry`), para que os testes não compartilhem contadores.
- [X] T043 [P] [US6] Implementar `S/src/series_bcb/registro.py`, adaptado do E1: uma linha JSON por pedido e o evento de "resposta que o serviço não deveria provocar".
- [X] T044 [US6] Ligar métricas e registro em `S/src/series_bcb/api.py` (middleware de medição, observador de duração nos dois clientes e resultado do cache por fonte) e expor `GET /metrics`. Os testes do T041 passam.

**Checkpoint**: Commit "E2: US6, saúde, métricas e correlação (T041–T044)".

---

## Phase 9: Polish & Cross-Cutting Concerns (fechamento)

**Purpose**: execução real, medições, documentação e registro do experimento.

- [X] T045 Rodar a suíte inteira com a rede bloqueada (o `conftest.py` já bloqueia) e confirmar que passa (SC-007). Rodar também `validar_contrato()` e um `uv run python -m compileall -q S/src`.
- [X] T046 Execução real (com rede), seguindo o passo 3 do `quickstart.md`: registrar em `specs/006-series-bcb/verificacao-real-AAAA-MM-DD.md` cada pedido, o status e o tempo. Comparar valor a valor:
  - os indicadores atuais com `ultimos/1` da 432 e da 13522 (SC-002);
  - as observações de um mês da 433 com a consulta direta ao SGS (SC-002);
  - as medianas com a consulta OData do R8 (SC-009);
  - a contagem de 2000-01-01 a 2024-12-31 da 432 com a soma das três consultas diretas por década (SC-003).
- [X] T047 Medir, no mesmo arquivo:
  - p95 de 200 pedidos com o dado guardado em `/v1/indicadores/atuais` e em `/v1/series/432/observacoes` de 25 anos (SC-005, meta < 500 ms);
  - o tempo do clone limpo à primeira resposta, seguindo o passo 5 do quickstart (SC-008, meta < 5 min);
  - o passo 4 do quickstart, com a fonte inexistente (SC-006).
- [X] T048 [P] Criar `specs/006-series-bcb/RESULTS.md` a partir de `docs/templates/RESULTS.md`, com:
  - a resposta à pergunta do experimento, os critérios SC-001 a SC-009 com o resultado medido e as dificuldades;
  - o que o SGS ensinou: o 406 só nas séries diárias e o 404 para período vazio, que contrariam a documentação;
  - o que o OData ensinou: `$top` conta linhas, erros em `/* */` e o host interno no `@odata.context`;
  - as pendências: nome e unidade da 433 e da 13522 se o T034 não fechar, semântica da Selic anual e licença inferida;
  - a duplicação de código com o E1 (R2), como candidata a biblioteca comum no E3;
  - o checklist de conclusão da constituição.
- [X] T049 [P] Acrescentar a `docs/adr/0001-convencoes-comuns-de-api.md` uma seção "Uso no E2", com:
  - a extensão `consultas` no `meta` e a regra da coleta mais antiga (R9);
  - o `MetaCatalogo` para dados que não vêm de consulta;
  - números exatos como `number`, com verificação de ida e volta (R6);
  - verificação do contrato nos próprios testes quando há uma só implementação (R11).
- [X] T050 [P] Atualizar `docs/roteiro.md`: o E2 como concluído, com o link para o `RESULTS.md`, e a linha do E2 citando as expectativas Focus como a lição de OData. Atualizar `discovery/fichas/bcb-sgs.md` com o comportamento do 406 e do 404 observado em 2026-12-05 e os códigos 433 e 13522.
- [ ] T051 Sincronizar a issue do E2 no board com este arquivo, marcando os checkboxes. Entregar ao usuário o título e a descrição do PR único para a `develop`, com `Closes #<issue do E2>`, sem atribuição. Commit "E2: fechamento (T045–T051)". O `/speckit-converge` roda antes da entrega do PR.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (fase 1):** sem dependências.
- **Fundação (fase 2):** depende do setup e bloqueia todas as histórias.
- **US1 (fase 3) e US2 (fase 4):** dependem só da fundação. São independentes entre si, mas ambas mexem em `servico.py` e `api.py`, então correm em sequência.
- **US3 (fase 5):** testa as rotas da US1 e da US2, então vem depois delas.
- **US4 (fase 6):** depende só da fundação (o catálogo é da fundação). A US2 já usa o `NaoEncontrado` do catálogo.
- **US5 (fase 7):** depende da fundação. O T037 (cenário 2) usa a rota da US1.
- **US6 (fase 8):** mede todas as rotas, então vem depois delas.
- **Fechamento (fase 9):** depende de todas.

### Within Each User Story

- Testes primeiro, falhando; depois serviço, depois rota.
- Arquivos compartilhados (`servico.py`, `api.py`) não são editados em paralelo.

### Parallel Opportunities

- Setup: T003 e T004.
- Fundação: os testes T005 a T011 são todos [P]; T012, T013 e T014 são [P] entre si; T015 a T019 em sequência (dependências de import).
- US1: T021 sozinho; US2: T024 e T025; US3: T029 e T030 (mesmo arquivo, então escritos juntos); US5: T036 e T037; US6: T041, T042 e T043.
- Fechamento: T048, T049 e T050.

## Parallel Example: User Story 2

```bash
# Testes da US2 em paralelo (arquivos diferentes):
Task: "T024 [US2] test_blocos.py — blocos, recortar e juntar"
Task: "T025 [US2] test_api_observacoes.py — cenários 1 a 4, reaproveitamento e paralelismo"
```

## Parallel Example: Fundação

```bash
Task: "T007 test_config.py"
Task: "T008 test_dominio.py"
Task: "T009 test_saida_json.py"
Task: "T010 test_cache.py"
Task: "T011 test_fonte_sgs.py"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Setup e fundação (T001–T020).
2. US1 (T021–T023): a pergunta-guia nº 1 já é respondida com procedência.
3. **Parar e validar:** `uv run pytest` e um `curl` real em `/v1/indicadores/atuais`.

### Incremental Delivery

Um `/speckit-implement` faz todas as fases em sequência, com um commit por fase. Só para se algo falhar ou houver decisão do usuário (T001, se a criação da issue falhar; T034, a conferência no navegador; T035, se a ficha mostrar impedimento). Depois, o `/speckit-converge` roda até `Converged`, e o PR único é entregue.

### Timebox

Três sessões curtas. Se o prazo apertar, a US5 é a primeira a sair. Ela fica registrada no `RESULTS.md` como não feita, e as tarefas T035 a T040 continuam abertas na issue.

---

## Phase 10: Convergence

- [X] T052 Registrar no `research.md` (seção "Decisões da implementação") que a consulta OData do `S/src/series_bcb/fonte_expectativas.py` é montada com `urllib.parse.quote` e espaços como `%20`, em vez do `httpx.QueryParams` previsto, e por quê (o `+` de formulário não é garantidamente lido como espaço pelo OData; a forma com `%20` foi confirmada contra o Olinda em 2026-12-13) per T038 (partial)
- [X] T053 Alinhar `specs/006-series-bcb/RESULTS.md` e `specs/006-series-bcb/verificacao-real-2026-12-13.md` com o caso de borda "Selic entre reuniões do Copom" da spec (a pergunta "Selic atual" usa a observação mais recente e informa a data dela): tratar a data futura de `ultimos/1` da 432 como comportamento conforme a spec, com a explicação do achado, e não como decisão pendente per spec Edge Cases/Selic entre reuniões (partial)
