---
description: "Lista de tarefas do E3 — Proposições da Câmara dos Deputados"
---

# Tasks: E3 — Proposições da Câmara dos Deputados

**Input**: Documentos de design em `specs/007-proposicoes-camara/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/proposicoes-camara/openapi.yaml](../../contracts/proposicoes-camara/openapi.yaml), [quickstart.md](quickstart.md)

**Tests**: incluídos. A constituição (princípio IV) exige testes sem rede, e FR-032 e FR-035 pedem conformidade com o contrato verificada automaticamente. Em cada história:

1. escreva os testes primeiro e confirme que falham;
2. implemente;
3. rode a suíte inteira.

Todo teste de integração valida o corpo da resposta contra o `openapi.yaml` (R13).

**Referência de comportamento**: o código do E2 (`experiments/python/series-bcb/`) é a referência executável de cache, problem+json, correlação, relógio, registro, métricas, configuração e validação de contrato. As peças são **copiadas e adaptadas**, nunca importadas (R2).

**Organization**: tarefas agrupadas por história de usuário. O experimento inteiro vai numa branch (`007-proposicoes-camara`) e num PR para a `develop`, com **um commit por fase**: setup e fundação juntos, depois US1 a US6 e o fechamento. A issue única do experimento no board espelha estas fases em checkboxes. **Nenhum commit, PR, issue ou comentário leva atribuição ao Claude** (`CLAUDE.md`).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente)
- **[Story]**: história de usuário da spec (US1 a US6)

## Path Conventions

- **Projeto:** `experiments/python/proposicoes-camara/`, chamado de **`P/`** abaixo.
- **Código:** `P/src/proposicoes_camara/<módulo>.py`; testes em `P/tests/unit/` e `P/tests/integration/`.
- **Fixtures:** `contracts/proposicoes-camara/fixtures-camara/`, chamado de **`F/`** abaixo.
- **Sondagem:** `specs/007-proposicoes-camara/sondagem-2026-12-13/`, chamada de **`SD/`** abaixo.
- **Comandos:** `(cd experiments/python/proposicoes-camara && uv run pytest)` para os testes; `uv run proposicoes-camara` para subir o serviço.
- **Base da fonte nos testes:** `CAMARA = "https://dadosabertos.camara.leg.br/api/v2"`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: issue no board, projeto `uv`, fixtures da fonte e README.

- [X] T001 Puxar a issue única do E3 ([#110](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/110)), criada logo depois do `/speckit-tasks` (2026-12-13) com labels `E3` e `backend`, tipo `Feature`, Priority P0, Size L e Status Backlog: atribuir ao usuário, Status "In progress" e Start date do dia. Referência de como ela foi criada, sem atribuição ao Claude:
  - título "Proposições da Câmara dos Deputados", labels `E3` (criar se não existir, com a descrição "Experimento E3: proposições da Câmara dos Deputados") e `backend`;
  - corpo no formato da issue #108 do E2: a pergunta-guia, os caminhos da spec e do contrato, a frase "A fonte da verdade é o `specs/007-proposicoes-camara/tasks.md`; esta issue espelha as fases. O PR único do experimento fecha a issue." e as fases deste arquivo em checkboxes;
  - adicionar ao projeto 6 ("Laboratório Brasil Aberto", dono `danhenriquex`) com `gh project item-add`, e preencher Status "In progress", Priority P0, Size L e Start date do dia com `gh project item-edit` (ids dos campos e das opções via `gh project field-list 6 --owner danhenriquex --format json`);
  - atribuir ao usuário (`gh issue edit --add-assignee @me`).

  Se algum passo falhar, parar e avisar o usuário.
- [X] T002 Criar o projeto `uv` em `P/`, espelhando o `pyproject.toml` do E2: nome `proposicoes-camara`, `requires-python = ">=3.11"`, dependências `fastapi`, `uvicorn`, `httpx` e `prometheus-client` com os mesmos mínimos do E2; grupo `dev` com `pytest`, `respx`, `jsonschema`, `pyyaml` e `openapi-spec-validator`; script `proposicoes-camara = "proposicoes_camara.__main__:main"`; build com `hatchling` e pacote `src/proposicoes_camara`; a mesma configuração de pytest do E2. Criar `P/src/proposicoes_camara/__init__.py` com `__version__ = "0.1.0"` e rodar `uv sync` para gerar o `P/uv.lock`, que é versionado.
- [X] T003 [P] Criar as fixtures em `F/` a partir de `SD/`, com nomes estáveis e um `F/README.md` que diz, para cada arquivo, a URL de origem, a data e hora da coleta (2026-12-13, UTC), se é real ou sintético e, para as buscas, o valor do cabeçalho `X-Total-Count` gravado (os testes o repassam ao `respx`). Nenhuma fixture pode conter `email` ou `urlFoto`:
  - **reais:** `busca-pl-2630-2020.json` (total 1), `busca-pec-45-2019.json` (total 2), `busca-pl-2020-pagina-1.json` (de `busca-pl-2020-itens100.json`, total 4757), `busca-alem-do-fim.json` (total 0), `busca-palavra-chave.json` (de `busca-keywords-sem-acento.json`, total 8), `busca-acento-sem-codificacao-400.html`, `proposicao-2256735.json`, `autores-2256735.json`, `tramitacoes-2256735.json`, `votacoes-2256735.json`, `votacoes-2196833.json` (de `votacoes-pec-45-2019.json`), `votacao-2310837-8.json`, `votos-2310837-8.json`, `orientacoes-2310837-8.json`, `votacao-2196833-373.json`, `votos-2196833-373.json`, `orientacoes-2196833-373.json`, `votos-vazio.json` (de `votos-2196833-312.json`), `orientacoes-vazio.json` (de `orientacoes-2256735-128.json`), `orgao-180.json` e `nao-encontrado-404.json` (de `proposicao-inexistente.json`);
  - **sintéticos**, gerados por `F/gerar_sinteticos.py` (versionado) a partir dos reais: `busca-pl-2020-pagina-2.json` (100 itens com ids decrescentes, continuando a página 1, sem repetir nenhum id), `votacao-2196833-312.json` (a votação sem registro nominal, montada a partir do item `2196833-312` de `votacoes-2196833.json`), `orgao-4.json` (`MESA`, "Mesa Diretora da Câmara dos Deputados") e `orgao-2002.json` (`CCTI`), `votos-deputado-repetido.json`, `votos-tipo-desconhecido.json` (um `tipoVoto` "Presidente"), `orientacoes-tipo-lideranca-desconhecido.json` (`codTipoLideranca` "X"), `tramitacoes-sequencia-repetida.json`, `proposicao-sem-status.json` (sem `statusProposicao`), `envelope-sem-dados.json` (`{"links": []}`) e `pagina-html-503.html`.
- [X] T004 [P] Criar `P/README.md`: a pergunta do E3, pré-requisitos (`uv`), comandos de teste e de execução, a tabela de rotas, a sequência de 4 pedidos da pergunta-guia e as variáveis `PROPOSICOES_CAMARA_*` (copiadas de `contracts/proposicoes-camara/README.md`), o aviso da Constituição VIII, a nota sobre dados pessoais e links para o quickstart e o contrato.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: configuração, relógio, domínio, erros, tipos, cache, cliente da Câmara, aplicação com problem+json, correlação e validação de contrato.

**⚠️ CRITICAL**: nenhuma história começa antes desta fase terminar.

### Testes da fundação (escrever primeiro)

- [X] T005 [P] Criar `P/tests/conftest.py`, adaptado do E2:
  - o bloqueio de rede externa (autouse), que recusa qualquer conexão e resolução fora de `127.0.0.1`, `::1` e `localhost`;
  - a localização da raiz do repositório subindo até achar `contracts/proposicoes-camara`, com `ler_fixture(nome)` e `fixture_json(nome)` lendo de `F/`;
  - o `RelogioFalso` do E2 (inicial `2026-12-13T15:00:00.123Z`, `hoje_sp()` em `America/Sao_Paulo`, `monotonic()` e `avancar(segundos)`);
  - a constante `CAMARA` e um atalho `resposta_camara(nome_fixture, total=None, status=200)` que monta o `httpx.Response` com `X-Total-Count` quando `total` é dado.
- [X] T006 [P] Copiar `P/tests/contrato.py` do E2, apontando para `contracts/proposicoes-camara/openapi.yaml`, e garantir que ele resolve `allOf` com `unevaluatedProperties: false` (Draft 2020-12). Criar `P/tests/unit/test_contrato.py`: o contrato é válido; um corpo sem `meta` é recusado; um `Voto` com um campo `email` a mais é recusado (FR-022).
- [X] T007 [P] Escrever `P/tests/unit/test_config.py`:
  - os padrões do R14: `127.0.0.1`, `8003`, `https://dadosabertos.camara.leg.br/api/v2`, `15`, `3600`, `86400` e `4`;
  - a leitura de cada `PROPOSICOES_CAMARA_*`, com a URL sem barra final;
  - a recusa, com mensagem que cita a variável e o valor, de `abc`, `0`, `-1`, `NaN`, `inf` e `infinity` em prazo, validade e validade longa; de `0`, `1.5` e `abc` em consultas paralelas; de `ftp://x` na URL; e de `abc` e `99999` na porta (regra da ADR 0001 sobre valores não finitos).
- [X] T008 [P] Escrever `P/tests/unit/test_dominio.py`, com as regras do data-model:
  - `validar_id_proposicao`: `"2256735"` aceito; `"0"`, `"-1"`, `"abc"`, `""`, `"12345678901"` (11 dígitos) e `"２２５"` → `EntradaInvalida` ("inteiro positivo, até 10 dígitos", só ASCII);
  - `validar_id_votacao`: `"2196833-373"` aceito; `"2196833"`, `"abc"`, `"1-"`, `"-1"` e `"1-1234567"` → `EntradaInvalida` (regra "`^\d{1,10}-\d{1,6}$`");
  - `validar_filtros` (hoje `2026-12-13`): `tipo` "uma sigla do catálogo de tipos, em maiúsculas" (`pl` → `PL`; `XYZ` → `EntradaInvalida`); `numero` "inteiro de 1 a 99999; só vale com outro filtro"; `ano` "inteiro de 1800 até o ano corrente em `America/Sao_Paulo`" (`1799` e `2027` recusados); `palavra_chave` e `autor` "texto de 1 a 100 caracteres, aparado" (só espaços → `EntradaInvalida`); `pagina` "inteiro ≥ 1, padrão 1"; `itens` "inteiro de 1 a 100, padrão 100"; "pelo menos um de `tipo`, `ano`, `palavra_chave` ou `autor`" (só `numero` e nada → `EntradaInvalida` com a explicação);
  - `chave_filtros`: a mesma busca com espaços, minúsculas no tipo e ordem diferente dos parâmetros dá a mesma chave;
  - `ler_data_hora("2020-07-03T16:28")` → `"2020-07-03T16:28:00"`; `"2023-04-25T19:09:51"` mantido; `"03/07/2020"`, `""` e `None` → `RespostaInesperada`; `ler_data("2023-04-25")` → `date`;
  - `normalizar_voto`: `Sim` → `sim`, `Não` → `nao`, `Abstenção` → `abstencao`, `Obstrução` → `obstrucao`, `Artigo 17` → `artigo_17`, `" sim "` → `sim`, `Presidente` → `outro`; `normalizar_orientacao` com `Liberado` → `liberado` e o mesmo `outro` (a comparação "ignora maiúsculas e espaços nas pontas");
  - `ler_resultado`: `1` → `aprovada`, `0` → `rejeitada`, `None` → `nao_informado`, `2` → `RespostaInesperada`;
  - `id_da_uri("https://dadosabertos.camara.leg.br/api/v2/orgaos/180")` → `180`; `deputado_id_da_uri` só devolve id quando a URI aponta para `/deputados/`.
- [X] T009 [P] Escrever `P/tests/unit/test_cache.py`, adaptado do E2:
  - cópia válida servida sem nova busca; cópia vencida substituída quando a busca dá certo; cópia vencida servida com `desatualizado = True` quando a busca falha; erro sem cópia propagado e nada guardado;
  - consulta única por chave (10 pedidos simultâneos → 1 busca, mesmo resultado e mesmo erro); chaves diferentes não se bloqueiam;
  - **validade por chave:** `obter(chave, buscar, validade_s=...)` respeita a validade passada (1 h e 24 h), e o resultado informa `acerto`, `falta` ou `desatualizado`.
- [X] T010 [P] Escrever `P/tests/unit/test_fonte_camara.py` com `respx`, para a parte comum do cliente:
  - cada chamada pede a URL esperada com `Accept: application/json` e devolve os dados, a URL consultada e, nas buscas, o `X-Total-Count` como inteiro;
  - a busca monta `?siglaTipo=&numero=&ano=&keywords=&autor=&pagina=&itens=100&ordem=DESC&ordenarPor=id` só com os filtros presentes, e `keywords=notícia falsa` sai como `keywords=not%C3%ADcia%20falsa` (R5);
  - 404 com `"code": 6` → `NaoEncontrado`; 404 com outro corpo → `RespostaInesperada`;
  - 400 com HTML do Tomcat (`busca-acento-sem-codificacao-400.html`) e qualquer outro 4xx → `RespostaInesperada`, com o evento registrado;
  - 500, 503 (`pagina-html-503.html`), conexão recusada e DNS → `FonteIndisponivel`;
  - JSON inválido, envelope sem `dados` (`envelope-sem-dados.json`) e busca sem `X-Total-Count` → `RespostaInesperada`;
  - a mensagem do erro nunca contém o corpo bruto da fonte (FR-025);
  - **semáforo:** com `consultas_paralelas = 2` e 5 chamadas simultâneas a uma rota `respx` que espera um evento, no máximo 2 ficam em andamento ao mesmo tempo (FR-031);
  - **dados pessoais:** `votos(id)` com `votos-2310837-8.json` acrescido de `email` e `urlFoto` devolve itens sem nenhum desses campos (FR-022).

### Implementação da fundação

- [X] T011 [P] Implementar `P/src/proposicoes_camara/config.py`: `Configuracao` (frozen dataclass) com `host`, `porta`, `url`, `prazo_fonte_s`, `validade_s`, `validade_longa_s` e `consultas_paralelas`, e `do_ambiente(env)` lendo `PROPOSICOES_CAMARA_*` com as regras do T007 (`math.isfinite` antes de comparar). Copiar `P/src/proposicoes_camara/relogio.py` do E2.
- [X] T012 [P] Implementar `P/src/proposicoes_camara/erros.py`, copiado do E2: `ErroDominio` e as subclasses `EntradaInvalida` (400), `NaoEncontrado` (404), `FonteIndisponivel` (502), `FonteLenta` (504), `RespostaInesperada` (502) e `ErroInterno` (500), com os URNs da ADR 0001. Os erros de fonte aceitam uma `parte` opcional (por exemplo, "autores da proposição 2256735" ou "votos da votação 2196833-373"), que entra no `detalhe` (FR-030).
- [X] T013 [P] Implementar `P/src/proposicoes_camara/tipos.py` com o catálogo fixo do data-model, nesta ordem: `PL` (Projeto de Lei), `PLP` (Projeto de Lei Complementar), `PEC` (Proposta de Emenda à Constituição), `MPV` (Medida Provisória), `PDL` (Projeto de Decreto Legislativo), `PDC` (Projeto de Decreto Legislativo, sigla anterior a 2019) e `PLV` (Projeto de Lei de Conversão), e `validar_tipo(sigla)`.
- [X] T014 Implementar `P/src/proposicoes_camara/dominio.py`: as funções do T008; os tipos `Consulta` e `Procedencia` do E2 (com a regra do R11 para várias consultas: `url_fonte` base, `coletado_em` mais antigo e `desatualizado` se qualquer uma for) e as constantes `FONTE = "Câmara dos Deputados — Dados Abertos"`, `URL_DOCUMENTACAO = "https://dadosabertos.camara.leg.br/swagger/api.html"` e `LICENCA = "sem licença formal; dados públicos e gratuitos (FAQ da Câmara)"`. Os testes do T008 passam.
- [X] T015 Implementar `P/src/proposicoes_camara/cache.py`, copiado do E2, com a validade por chave do T009. Os testes do T009 passam.
- [X] T016 Implementar `P/src/proposicoes_camara/fonte_camara.py`: `ClienteCamara` com um `httpx.AsyncClient` próprio (o `timeout` é só a rede de segurança do E2; o prazo é do pedido), um `asyncio.Semaphore(consultas_paralelas)` em volta de toda chamada, a montagem de URL com `urllib.parse.quote` (R5) e a classificação de falhas do R12. Métodos: `buscar(filtros, pagina_fonte, itens_fonte)`, `proposicao(id)`, `autores(id)`, `tramitacoes(id)`, `votacoes_da_proposicao(id)`, `votacao(id)`, `votos(id)`, `orientacoes(id)` e `orgao(id)`. Cada um devolve o JSON de `dados` cru (os votos já sem os campos pessoais), a URL consultada e, na busca, o total; e informa a duração a um observador, com o nome do recurso, para as métricas da US6. Os testes do T010 passam.
- [X] T017 Implementar `P/src/proposicoes_camara/api.py` (só o esqueleto) e `P/src/proposicoes_camara/__main__.py`, adaptados do E2:
  - `criar_app(config, *, cliente=None, relogio=None)`, com os geradores automáticos de OpenAPI desligados (ADR 0001);
  - middleware de correlação ("de 1 a 64 caracteres em `[A-Za-z0-9._-]`", senão UUID v4, devolvido em toda resposta);
  - tratadores que convertem `ErroDominio`, erros de validação, rotas inexistentes, método não permitido e exceções inesperadas em `application/problem+json` com `correlacao_id`;
  - `GET /health` devolvendo `{"status":"ok"}` sem consultar a fonte;
  - `__main__.py` sobe o uvicorn com `Configuracao.do_ambiente()`.
- [X] T018 Escrever `P/tests/integration/conftest.py` (cliente `TestClient` com relógio falso, `respx` montado na base `CAMARA` e um atalho `pedir(rota, modelo)` que já chama `validar_resposta`) e `P/tests/integration/test_api_base.py`:
  - `/health` responde 200 sem nenhuma rota `respx` chamada;
  - a correlação é devolvida quando válida e gerada quando ausente ou inválida;
  - rota inexistente → 404 `nao-encontrado`; `POST /health` → problem+json;
  - entrada mal formada no caminho (`/v1/proposicoes/%ZZ`, `/v1/votacoes/1%ZZ`) → problem+json, e nunca texto puro (regra do E7 na ADR 0001);
  - `/openapi.json` e `/docs` → 404.

**Checkpoint**: fundação pronta. Commit "E3: setup e fundação (T001–T018)".

---

## Phase 3: User Story 1 — Saber em que fase está uma proposição (Priority: P1) 🎯 MVP

**Goal**: `GET /v1/proposicoes/{id}` devolve a proposição com autores e situação atual, e `GET /v1/proposicoes/{id}/tramitacao` devolve todos os andamentos em ordem (FR-001 a FR-004, FR-018, FR-019).

**Independent Test**: com `respx` servindo `proposicao-2256735.json`, `autores-2256735.json`, `orgao-180.json` e `tramitacoes-2256735.json`, pedir a proposição e a tramitação e conferir os campos, a ordem, as 3 `consultas` no `meta` e a validade contra o contrato.

### Testes da US1

- [X] T019 [P] [US1] Escrever `P/tests/integration/test_api_proposicao.py`:
  - cenário 1: `id` 2256735, `tipo` `PL`, `numero` 2630, `ano` 2020, `identificacao` "PL 2630/2020", `tipo_nome` "Projeto de Lei", `data_apresentacao` "2020-07-03T16:28:00", um autor "Senado Federal - Alessandro Vieira" com `deputado_id: null` e `proponente: true`, e `situacao` com `descricao` "Pronta para Pauta", `orgao` `{id: 180, sigla: "PLEN", nome: "Plenário"}`, `ultimo_andamento` "Apresentação de Requerimento", `despacho` iniciado por "Apresentação do REQ n. 1358/2024" e `data_hora` "2024-04-24T15:57:00";
  - `meta` com `fonte`, `licenca`, `url_fonte` = base, 3 `consultas` (proposição, autores e órgão) e `coletado_em` do relógio falso;
  - a ementa e o despacho saem como publicados, aparados, sem interpretação (FR-004);
  - cenário 4: com a situação da PEC 45/2019 ("Transformado em Norma Jurídica"), a `descricao` sai igual;
  - cenário 3: id 999999999 com `nao-encontrado-404.json` → 404 `nao-encontrado`;
  - id `abc` → 400 sem nenhuma rota `respx` chamada;
  - `proposicao-sem-status.json` → 502 `resposta-inesperada-da-fonte`.
- [X] T020 [P] [US1] Escrever `P/tests/integration/test_api_tramitacao.py`:
  - cenário 2: os 76 andamentos de `tramitacoes-2256735.json`, ordenados por `(data_hora, sequencia)`, sem `sequencia` repetida, o primeiro com `sequencia` 1 e `orgao_sigla` `MESA` e o último com `sequencia` 128;
  - cada andamento tem `data_hora` sem fuso, `orgao_sigla`, `descricao`, `situacao` e `despacho`;
  - `tramitacoes-sequencia-repetida.json` → 502 `resposta-inesperada-da-fonte`;
  - `meta` com 1 `consulta`.

### Implementação da US1

- [X] T021 [US1] Implementar em `P/src/proposicoes_camara/servico.py` (sem importar FastAPI) `ServicoProposicoes.proposicao(id)`: valida o id antes de consultar (FR-024); obtém `proposicao:{id}` e `autores:{id}` pelo cache, em paralelo, dentro do prazo do pedido; depois `orgao:{id}` (validade longa) com o id tirado de `statusProposicao.uriOrgao`; monta `Proposicao`, `Situacao`, `Orgao` e `Autor` com as regras do data-model (`ementa_detalhada` "vazio vira nulo"; autores "na ordem de assinatura"); e devolve a `Procedencia` das 3 consultas. Campo obrigatório ausente → `RespostaInesperada` com a parte.
- [X] T022 [US1] Implementar `ServicoProposicoes.tramitacao(id)` em `P/src/proposicoes_camara/servico.py`: `tramitacao:{id}` pelo cache, ordenação `(data_hora, sequencia)` e recusa de `sequencia` repetida.
- [X] T023 [US1] Expor `GET /v1/proposicoes/{id}` e `GET /v1/proposicoes/{id}/tramitacao` em `P/src/proposicoes_camara/api.py`, lendo o id cru do caminho (sem validação automática do FastAPI, para que o erro saia como `entrada-invalida` em problem+json). Os testes do T019 e do T020 passam.

**Checkpoint**: MVP. A primeira metade da pergunta-guia nº 3 é respondida. Commit "E3: US1, situação e tramitação de uma proposição (T019–T023)".

---

## Phase 4: User Story 2 — Saber como cada partido votou (Priority: P1)

**Goal**: `GET /v1/proposicoes/{id}/votacoes` lista as votações, e `GET /v1/votacoes/{id}` traz uma votação com o resultado, o resumo por partido e as orientações publicadas (FR-005 a FR-009, SC-003).

**Independent Test**: com `respx` servindo a lista de votações do PL 2630/2020 e a votação `2310837-8` (votação, votos, orientações e órgão), conferir a ordem da lista, o `objeto`, as contagens por partido que somam `total_votos`, o `artigo_17` à parte e as orientações separadas. Com `2196833-312`, conferir `nominal: false`.

### Testes da US2

- [X] T024 [P] [US2] Escrever `P/tests/unit/test_resumo.py` para `P/src/proposicoes_camara/resumo.py`:
  - com `votos-2310837-8.json`: `total_votos` 431; a soma de todas as contagens do resumo é 431 (invariante do data-model); há exatamente 1 `artigo_17`; os partidos saem em ordem alfabética "sem diferenciar maiúsculas" (`PCdoB` entre `PATRIOTA` e `PDT`);
  - com `votos-2196833-373.json`: 491 votos, 375 `sim`, 113 `nao` e 3 `abstencao`; 21 partidos; `PL` com 92 votos;
  - com `orientacoes-2196833-373.json`: só `NOVO` (`liberado`) e `PL` (`nao`) têm `orientacao` no resumo, porque são as únicas com `codTipoLideranca = P`; os demais partidos ficam com `orientacao: null`, mesmo os que estão em federações ou blocos (R7);
  - a lista de orientações tem as 10 entradas, com `tipo` `partido` para `P` e `bloco_federacao_ou_lideranca` para `B`, e `nome` como publicado (inclusive "Bl UniPpFdrPsdbCid...");
  - `votos-tipo-desconhecido.json` → contado em `outro`; `votos-deputado-repetido.json` → `RespostaInesperada`; `orientacoes-tipo-lideranca-desconhecido.json` → `RespostaInesperada`;
  - votos vazios → `nominal = False`, `total_votos = None` e `resumo_por_partido = None`.
- [X] T025 [P] [US2] Escrever `P/tests/integration/test_api_votacoes.py`:
  - lista do PL 2630/2020 (`votacoes-2256735.json`): 4 votações em ordem `(data, data_hora_registro, id)`; `2310837-8` com `objeto` "REQ 2721/2021", `orgao_sigla` `PLEN` e `resultado` `aprovada`; `2256735-128` com `objeto: null`; `meta` com 1 consulta;
  - cenário 4: uma proposição com lista vazia → `dados: []`, sem erro;
  - detalhe `2310837-8`: `nominal: true`, `total_votos` 431, `orgao` `{id: 180, sigla: "PLEN", nome: "Plenário"}`, resumo e orientações como no T024, e `meta` com 4 `consultas` (votação, votos, orientações e órgão);
  - cenário 2: a soma das contagens de `resumo_por_partido` é igual a `total_votos`;
  - cenário 3: detalhe `2196833-312` (`votacao-2196833-312.json`, `votos-vazio.json`, `orientacoes-vazio.json`) → `nominal: false`, `resumo_por_partido: null`, `total_votos: null`;
  - cenário 5: um partido sem orientação própria sai com `orientacao: null`;
  - id `abc` → 400 sem consulta; votação inexistente → 404.

### Implementação da US2

- [X] T026 [US2] Implementar `P/src/proposicoes_camara/resumo.py`: `resumir(votos, orientacoes)` com as regras do T024 e do data-model (`ResumoPartido` com `votos` "objeto com `sim`, `nao`, `abstencao`, `obstrucao`, `artigo_17` e `outro` (inteiros ≥ 0)", `total` e `orientacao` "só quando há orientação com `codTipoLideranca = P` e a mesma sigla"). Os testes do T024 passam.
- [X] T027 [US2] Implementar em `P/src/proposicoes_camara/servico.py`:
  - `ServicoVotacoes.da_proposicao(id)`: `votacoes:{id}` pelo cache, cada item como `VotacaoResumo` (`objeto` de `proposicaoObjeto`; os campos em texto com representação Python, como `efeitosRegistrados`, são ignorados), em ordem;
  - `ServicoVotacoes.votacao(id)`: `votacao:{id}`, `votos:{id}` e `orientacoes:{id}` em paralelo, depois `orgao:{idOrgao}`; a validade é a longa (24 h) "se `data` < hoje; senão 1 h" e para o órgão; monta `Votacao` com `resumir`.
- [X] T028 [US2] Expor `GET /v1/proposicoes/{id}/votacoes` e `GET /v1/votacoes/{id}` em `P/src/proposicoes_camara/api.py`. Os testes do T025 passam.

**Checkpoint**: a pergunta-guia nº 3 é respondida por inteiro. Commit "E3: US2, votações e resumo por partido (T024–T028)".

---

## Phase 5: User Story 3 — Buscar proposições (Priority: P2)

**Goal**: `GET /v1/proposicoes` busca com filtros combinados e pagina conforme a ADR 0001, sobre as páginas de 100 da fonte (FR-011 a FR-015, SC-004).

**Independent Test**: com `respx` servindo as páginas 1 e 2 de PL de 2020 (total 4757), pedir páginas de tamanhos diferentes de 100 e conferir que, percorridas em sequência, elas cobrem exatamente os mesmos ids das páginas da fonte, sem repetição nem falta; conferir a página além do fim com o total certo.

### Testes da US3

- [X] T029 [P] [US3] Escrever `P/tests/unit/test_paginas.py` para `P/src/proposicoes_camara/paginas.py`:
  - `paginas_da_fonte(pagina, itens)` com fonte de 100: `(1, 100)` → `[1]`; `(2, 30)` → `[1]` (posições 30 a 59); `(4, 30)` → `[1, 2]` (posições 90 a 119); `(1, 1)` → `[1]`; `(100, 100)` → `[100]`; nunca mais de 2 páginas;
  - `recortar(paginas_obtidas, pagina, itens)` devolve exatamente as posições `[(pagina−1)·itens, pagina·itens)`;
  - percorrer `itens = 30` da página 1 à 7 sobre as fixtures de 200 itens dá os 200 ids na ordem, sem repetição;
  - `paginacao(pagina, itens, total)`: `paginas = ceil(total / itens)`; "com `total = 0`, `paginas = 0`".
- [X] T030 [P] [US3] Escrever `P/tests/integration/test_api_busca.py`:
  - `?tipo=PL&numero=2630&ano=2020` → 1 item, `paginacao` `{pagina: 1, itens: 100, total: 1, paginas: 1}`, e a URL consultada tem `siglaTipo=PL&numero=2630&ano=2020&pagina=1&itens=100&ordem=DESC&ordenarPor=id`;
  - US1, cenário 5: `?tipo=PEC&numero=45&ano=2019` → as 2 candidatas (2196833 e 2403910), cada uma com `id`, `ementa` e `data_apresentacao`;
  - cenário 2: `?tipo=PL&ano=2020&itens=30&pagina=4` consulta as páginas 1 e 2 da fonte e devolve os 30 itens das posições 90 a 119; uma segunda página do consumidor que cai na mesma página da fonte não consulta de novo (cópia por página da fonte);
  - cenário 3: `?tipo=PL&ano=2020&pagina=999` com `busca-alem-do-fim.json` (total 0) → `dados: []` e uma consulta a mais (`pagina=1&itens=1`) que devolve o total 4757, com `paginacao.total = 4757`;
  - cenário 4: sem filtro, só `numero`, `tipo=XYZ`, `itens=0`, `itens=101`, `pagina=0` e `ano=2027` → 400 `entrada-invalida` sem nenhuma consulta;
  - cenário 5: `palavra_chave=notícia falsa` consulta `keywords=not%C3%ADcia%20falsa`;
  - `meta` com uma `consulta` por página da fonte usada.

### Implementação da US3

- [X] T031 [US3] Implementar `P/src/proposicoes_camara/paginas.py` (`paginas_da_fonte`, `recortar` e `paginacao`) com as regras do R5 e do data-model. Os testes do T029 passam.
- [X] T032 [US3] Implementar `ServicoBusca.buscar(filtros)` em `P/src/proposicoes_camara/servico.py`: valida os filtros antes de qualquer consulta (FR-024); obtém as páginas da fonte pelo cache (`busca:{filtros normalizados}:{página da fonte}`), em paralelo; usa o total da primeira página consultada e, se ela vier vazia com total 0 e a página pedida for maior que 1, obtém `busca-total:{filtros normalizados}` com `pagina=1&itens=1`; recorta e monta `ProposicaoResumo` e `Paginacao`.
- [X] T033 [US3] Expor `GET /v1/proposicoes` em `P/src/proposicoes_camara/api.py`, lendo os parâmetros crus da *query* (sem validação automática do FastAPI). Os testes do T030 passam.

**Checkpoint**: Commit "E3: US3, busca e paginação (T029–T033)".

---

## Phase 6: User Story 4 — Comportamento previsível quando a Câmara falha (Priority: P2)

**Goal**: erros padronizados por tipo, cópia guardada reaproveitada e cópia vencida servida quando a fonte falha, inclusive em respostas montadas de várias consultas (FR-023 a FR-031, SC-006, SC-007).

**Independent Test**: com `respx` simulando a Câmara fora do ar, lenta e respondendo lixo numa das consultas de um pedido, com e sem cópia guardada, conferir o tipo do erro, a parte citada no `detail`, o tempo até a resposta e o `desatualizado`.

### Testes da US4

- [X] T034 [P] [US4] Escrever `P/tests/integration/test_api_falhas.py`, para `/v1/proposicoes/{id}`, `/v1/votacoes/{id}` e `/v1/proposicoes?tipo=PL&ano=2020&itens=30&pagina=4`:
  - cenário 1: o segundo pedido igual, dentro da validade, não consulta a fonte e repete o `coletado_em`;
  - cenário 2: 503 sem cópia → 502 `fonte-indisponivel`; fonte que não responde (rota `respx` que espera além do prazo, com prazo de teste de 0,2 s) → 504 `fonte-lenta` em menos de prazo + 2 s;
  - cenário 3: cópia vencida e fonte fora do ar → 200 com `desatualizado: true` no `meta` e na `consulta` afetada, e o `coletado_em` original;
  - cenário 4: na proposição, autores falham e a proposição responde → 502, com "autores da proposição 2256735" no `detail`, e nunca um 200 sem autores; na votação, só os votos falham → 502 citando os votos; na busca, a página 2 da fonte falha → 502;
  - cenário 4, com cópia: só os autores têm cópia vencida e a fonte falha neles → 200 com `desatualizado: true`, e a `consulta` dos autores marcada;
  - cenário 5: `envelope-sem-dados.json` e JSON inválido → 502 `resposta-inesperada-da-fonte`, sem o corpo da fonte no `detail`;
  - **validade longa:** a votação `2310837-8` (de 2023) continua servida da cópia depois de 2 h no relógio falso, e a proposição não;
  - pedidos simultâneos: 10 pedidos iguais ao mesmo tempo geram uma consulta por chave, inclusive quando ela falha;
  - a falha de um pedido não afeta o seguinte (FR-018 do E2, aqui FR-030).

### Implementação da US4

- [X] T035 [US4] Ajustar `P/src/proposicoes_camara/servico.py` e `P/src/proposicoes_camara/cache.py` para que os comportamentos do T034 passem, reaproveitando as "Decisões da implementação" do E2: limite único por pedido com `asyncio.timeout_at`; cópia vencida servida por chave quando o limite estoura; consulta compartilhada protegida por `shield`; e, quando mais de uma parte falha, o tipo da primeira falha com o `detail` juntando todas. Registrar no `research.md` (seção "Decisões da implementação") o que divergir do plano.

**Checkpoint**: Commit "E3: US4, falhas e cópia guardada (T034–T035)".

---

## Phase 7: User Story 5 — Ver os votos individuais de uma votação (Priority: P3)

**Goal**: `GET /v1/votacoes/{id}/votos` devolve cada deputado uma vez, com id, nome, partido e UF e o voto, sem nenhum outro dado pessoal (FR-010, FR-022, SC-005).

**Independent Test**: com `respx` servindo `votos-2196833-373.json`, conferir os 491 votos, a ordem, os campos permitidos e a igualdade da contagem por partido com o resumo da US2.

### Testes da US5

- [X] T036 [P] [US5] Escrever `P/tests/integration/test_api_votos.py`:
  - cenário 1: 491 votos, cada um com exatamente `deputado_id`, `nome`, `partido`, `uf`, `voto` e `voto_fonte`, em ordem de "`nome`, depois `deputado_id`"; nenhum `deputado_id` repetido;
  - a resposta inteira, serializada, não contém `email`, `urlFoto`, `@camara.leg.br` nem `bandep` (FR-022), mesmo quando a fixture servida contém esses campos;
  - cenário 2: `votos-vazio.json` → `nominal: false` e `votos: []`;
  - cenário 3: contar os votos por partido dá o mesmo `resumo_por_partido` de `/v1/votacoes/2196833-373`;
  - `votos-deputado-repetido.json` → 502; id mal formado → 400.

### Implementação da US5

- [X] T037 [US5] Implementar `ServicoVotacoes.votos(id)` em `P/src/proposicoes_camara/servico.py` (reaproveitando a chave `votos:{id}` e a validade da US2; quando a votação ainda não está em cache, a validade é a de 1 h) e expor `GET /v1/votacoes/{id}/votos` em `P/src/proposicoes_camara/api.py`. Os testes do T036 passam.

**Checkpoint**: Commit "E3: US5, votos individuais (T036–T037)".

---

## Phase 8: User Story 6 — Saber se o serviço está saudável e como está sendo usado (Priority: P3)

**Goal**: `/metrics` com as métricas do R15, registro JSON por pedido sem nomes de deputados e correlação (FR-033).

**Independent Test**: fazer pedidos simulados com acerto, falta e falha da cópia, consultar `/metrics` e conferir as contagens e o histograma de consultas por pedido; enviar um `X-Correlation-Id` e achá-lo na resposta e no registro.

### Testes da US6

- [X] T038 [P] [US6] Escrever `P/tests/integration/test_api_operacao.py`:
  - cenário 1: `/health` imediato, sem consulta;
  - cenário 2: depois de uma falta e um acerto em `/v1/votacoes/2310837-8` e um 502, `/metrics` mostra `proposicoes_camara_pedidos_total{rota="/v1/votacoes/{id}",status="200"} 2`, `proposicoes_camara_cache_total{recurso="votos",resultado="falta"} 1` e `{...resultado="acerto"} 1`, `proposicoes_camara_erros_total{tipo="fonte-indisponivel"} 1`, `proposicoes_camara_fonte_duracao_segundos_count{recurso="votos"}` ≥ 1 e `proposicoes_camara_consultas_por_pedido_count` ≥ 1, com o rótulo `rota` igual ao modelo, e não ao caminho real;
  - cenário 3: o `X-Correlation-Id` enviado volta na resposta e aparece na linha JSON do registro; sem ele, um UUID gerado aparece nos dois;
  - a linha do registro de `/v1/votacoes/2196833-373/votos` não contém nenhum nome de deputado nem IP (FR-022).

### Implementação da US6

- [X] T039 [P] [US6] Implementar `P/src/proposicoes_camara/metricas.py`, adaptado do E2, com os nomes e rótulos do contrato (`/metrics`), o histograma `proposicoes_camara_consultas_por_pedido` e um registro próprio (`CollectorRegistry`).
- [X] T040 [P] [US6] Implementar `P/src/proposicoes_camara/registro.py`, adaptado do E2: uma linha JSON por pedido (método, modelo da rota, status, duração, correlação e número de consultas), sem IP e sem corpo de resposta, e o evento de "resposta que o serviço não deveria provocar" (4xx da fonte).
- [X] T041 [US6] Ligar métricas e registro em `P/src/proposicoes_camara/api.py` (middleware de medição, observador de duração no cliente, resultado do cache por recurso e contagem de consultas por pedido) e expor `GET /metrics`. Os testes do T038 passam.

**Checkpoint**: Commit "E3: US6, saúde, métricas e correlação (T038–T041)".

---

## Phase 9: Polish & Cross-Cutting Concerns (fechamento)

**Purpose**: execução real, medições, documentação e registro do experimento.

- [X] T042 Rodar a suíte inteira com a rede bloqueada e confirmar que passa (SC-008). Rodar também `validar_contrato()` e `uv run python -m compileall -q P/src`. Confirmar com `grep -rE '"email"|urlFoto' F/` que nenhuma fixture tem dados pessoais além dos permitidos.
- [X] T043 Execução real (com rede), seguindo o passo 3 do `quickstart.md`: registrar em `specs/007-proposicoes-camara/verificacao-real-AAAA-MM-DD.md` cada pedido, o status, o tempo e o número de consultas. Comparar:
  - a situação, os andamentos e os resultados de 3 proposições (PL 2630/2020, PEC 45/2019 e uma terceira escolhida na hora, com votação nominal em plenário) com a API da Câmara e com a página de cada uma no portal (SC-002);
  - o `resumo_por_partido` de uma votação nominal com a contagem dos votos individuais da fonte (SC-003);
  - todas as páginas de uma busca com `itens = 30` contra as páginas de 100 da fonte, por id (SC-004; escolher uma busca com menos de 300 resultados);
  - a ausência de `email` e `urlFoto` em todas as respostas (SC-005).
- [X] T044 Medir, no mesmo arquivo:
  - p95 de 200 pedidos com o dado guardado em `/v1/proposicoes/{id}`, `/v1/votacoes/{id}` e numa busca (SC-006, meta < 500 ms);
  - o passo 4 do quickstart, com a fonte inexistente (SC-007, meta: prazo + 2 s);
  - o tempo do clone limpo à primeira resposta (SC-009, meta < 5 min).
- [X] T045 [P] Criar `specs/007-proposicoes-camara/RESULTS.md` a partir de `docs/templates/RESULTS.md`, com:
  - a resposta à pergunta do experimento, os critérios SC-001 a SC-009 com o resultado medido e as dificuldades;
  - o que a Câmara ensinou: o limite silencioso de 100 itens, o total que some além do fim, a identificação não única, o 400 em HTML, os campos em representação Python, a tramitação e os votos sem paginação, e as orientações por bloco que não dizem como cada partido orientou;
  - as pendências: o partido da época no voto como [inferido], o limite de taxa [não verificado], o apensamento sem a proposição principal (R8) e o partido e a UF dos autores;
  - **a comparação das três cópias de código comum** (E1, E2 e E3: cache, erros, correlação, registro, métricas, configuração e validador de contrato), com o que se repetiu igual e o que precisou mudar, e a recomendação sobre a biblioteca comum, a decidir numa ADR (R2);
  - o checklist de conclusão da constituição.
- [X] T046 [P] Acrescentar a `docs/adr/0001-convencoes-comuns-de-api.md` uma seção "Uso no E3", com:
  - a paginação traduzida sobre a fonte, com cópia por página da fonte e a consulta extra para o total (R5);
  - recursos endereçados pelo identificador da fonte quando a identificação usual não é única (R4);
  - validade de cópia por recurso (R10).
- [X] T047 [P] Atualizar `docs/roteiro.md` (E3 concluído, com o link para o `RESULTS.md`) e `discovery/fichas/camara-dados-abertos.md`, conforme a seção "Pendências para a ficha da fonte" do `research.md`: endereços, máximo de 100 itens, `X-Total-Count`, listas sem paginação, 400 em HTML e identificação não única como [confirmado]; o partido da época no voto como [inferido]; "Última verificação" 2026-12-13. Atualizar a entrada `camara-dados-abertos` em `discovery/sources.json`, se a ficha mudar algum campo dela.
- [X] T048 Sincronizar a issue do E3 no board com este arquivo, marcando os checkboxes. Entregar ao usuário o título e a descrição do PR único para a `develop`, com `Closes #<issue do E3>`, **sem nenhuma atribuição ao Claude**. Commit "E3: fechamento (T042–T048)". O `/speckit-converge` roda antes da entrega do PR.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (fase 1):** sem dependências.
- **Fundação (fase 2):** depende do setup e bloqueia todas as histórias.
- **US1 (fase 3) e US2 (fase 4):** dependem só da fundação e são independentes entre si (a US2 não precisa da rota da proposição). Ambas mexem em `servico.py` e `api.py`, então correm em sequência.
- **US3 (fase 5):** depende só da fundação. O cenário 5 da US1 (candidatas da PEC 45/2019) é testado aqui.
- **US4 (fase 6):** testa as rotas da US1, da US2 e da US3, então vem depois delas.
- **US5 (fase 7):** depende da US2 (reaproveita a chave `votos:{id}` e compara com o resumo).
- **US6 (fase 8):** mede todas as rotas, então vem depois delas.
- **Fechamento (fase 9):** depende de todas.

### Within Each User Story

- Testes primeiro, falhando; depois módulos puros (`resumo.py`, `paginas.py`), depois serviço, depois rota.
- Arquivos compartilhados (`servico.py`, `api.py`) não são editados em paralelo.

### Parallel Opportunities

- Setup: T003 e T004.
- Fundação: os testes T005 a T010 são todos [P]; T011, T012 e T013 são [P] entre si; T014 a T017 em sequência (dependências de import).
- US1: T019 e T020; US2: T024 e T025; US3: T029 e T030; US6: T038, T039 e T040.
- Fechamento: T045, T046 e T047.

## Parallel Example: User Story 2

```bash
# Testes da US2 em paralelo (arquivos diferentes):
Task: "T024 [US2] test_resumo.py — contagens, ordem, orientação só de partido"
Task: "T025 [US2] test_api_votacoes.py — lista, detalhe, não nominal"
```

## Parallel Example: Fundação

```bash
Task: "T007 test_config.py"
Task: "T008 test_dominio.py"
Task: "T009 test_cache.py"
Task: "T010 test_fonte_camara.py"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Setup e fundação (T001–T018).
2. US1 (T019–T023): a situação de uma proposição já sai com procedência.
3. **Parar e validar:** `uv run pytest` e um `curl` real em `/v1/proposicoes/2256735`.

### Incremental Delivery

Um `/speckit-implement` faz todas as fases em sequência, com um commit por fase. Só para se algo falhar ou houver decisão do usuário (T001, se a criação da issue ou a edição do board falhar). Depois, o `/speckit-converge` roda até `Converged`, e o PR único é entregue.

### Timebox

Três sessões curtas. Se o prazo apertar, a US5 é a primeira a sair. Ela fica registrada no `RESULTS.md` como não feita, e as tarefas T036 e T037 continuam abertas na issue.

## Phase 10: Convergence

- [X] T049 Documentar na descrição de `GET /v1/proposicoes` em `contracts/proposicoes-camara/openapi.yaml` o limite de consultas à fonte por pedido de busca (no máximo 2 páginas da Câmara, mais 1 consulta para o total quando a página pedida passa do fim), e revalidar o contrato per FR-015 (partial)
- [X] T050 Documentar em `contracts/proposicoes-camara/openapi.yaml` (parâmetro `autor` e resposta `FonteLenta`) que a busca por autor tem prazo próprio, configurável por `PROPOSICOES_CAMARA_PRAZO_BUSCA_AUTOR_S` (padrão 30 s), decidido na verificação real (research.md, "Decisões da implementação") per FR-026 (unrequested)
- [X] T051 Registrar que o comportamento de `sequencia` repetida pedido no T020 e no T022 (502 `resposta-inesperada-da-fonte`) foi substituído pela decisão R8 de "Decisões da implementação" (andamentos mantidos como publicados), e confirmar que `P/tests/integration/test_api_tramitacao.py` cobre o novo comportamento com a fixture real `tramitacoes-2196833.json` per T020/T022 (contradicts)

## Phase 11: Convergence

- [X] T052 Acrescentar `PROPOSICOES_CAMARA_PRAZO_BUSCA_AUTOR_S` (padrão `30`, só a busca por autor, pedido e consulta) à tabela de configuração de `contracts/proposicoes-camara/README.md`, logo depois de `PROPOSICOES_CAMARA_PRAZO_FONTE_S`, para que ela volte a ser a fonte da tabela copiada em `P/README.md` (T004) e bata com o R14 do `research.md` per FR-034 (partial)
