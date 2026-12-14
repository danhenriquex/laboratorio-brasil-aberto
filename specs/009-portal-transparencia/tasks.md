---
description: "Lista de tarefas do E6 — Portal da Transparência: recursos federais por município"
---

# Tasks: E6 — Portal da Transparência: recursos federais por município

**Input**: Documentos de design em `specs/009-portal-transparencia/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/portal-transparencia/openapi.yaml](../../contracts/portal-transparencia/openapi.yaml), [quickstart.md](quickstart.md)

**Tests**: incluídos. A constituição (princípio IV) e o FR-040 exigem testes sem rede, e o FR-037 pede a conformidade com o contrato. Em cada história:

1. escreva os testes primeiro e confirme que falham;
2. implemente;
3. rode a suíte inteira.

Todo teste de integração valida o corpo da resposta contra o `openapi.yaml`.

**Referência de comportamento**: o código do E3 (`experiments/python/proposicoes-camara/`) é a referência executável de cache, problem+json, correlação, relógio, registro, métricas, configuração e validação de contrato. As peças são **copiadas e adaptadas**, nunca importadas (R2). Limitador, backoff, chave e tarefas são novos.

**Organization**: tarefas agrupadas por história de usuário. O experimento inteiro vai numa branch (`009-portal-transparencia`) e num PR para a `develop`.

- **Board (projeto 6):** cada fase tem uma issue mãe, e cada tarefa é uma sub-issue nativa dela. A tabela "Board" no fim deste arquivo traz os números.
- **Commits:** um por tarefa, com `Refs #<sub-issue>` na mensagem. Logo depois do commit, feche a sub-issue com `gh issue close <n>`. A issue mãe vai para "In progress" quando a fase começa.
- **PR:** o PR único final traz `Closes #<mãe>` de cada fase.
- **Sem atribuição:** nenhum commit, PR, issue ou comentário leva atribuição ao Claude (`CLAUDE.md`).

**A chave:** nenhuma tarefa imprime, grava, registra ou versiona o valor de `TRANSPARENCIA_API_KEY`. Testes usam só a chave canário. Na execução real, a chave é lida pelo serviço a partir do `.env` da raiz.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente)
- **[Story]**: história de usuário da spec (US1 a US7)

## Path Conventions

- **Projeto:** `experiments/python/portal-transparencia/`, chamado de **`P/`** abaixo.
- **Código:** `P/src/portal_transparencia/<módulo>.py`. Os testes ficam em `P/tests/unit/` e `P/tests/integration/`.
- **Fixtures:** `contracts/portal-transparencia/fixtures-transparencia/`, chamado de **`F/`** abaixo.
- **Sondagem:** `specs/009-portal-transparencia/sondagem-2026-12-13/`, chamada de **`SD/`** abaixo.
- **Comandos:**
  - testes: `(cd experiments/python/portal-transparencia && uv run pytest)`;
  - serviço: `uv run --env-file ../../../.env portal-transparencia`.
- **Base da fonte nos testes:** `PORTAL = "https://api.portaldatransparencia.gov.br/api-de-dados"`.
- **Chave canário nos testes:** `CANARIO = "canario-0123456789abcdef-canario"`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: board, projeto `uv`, fixtures da fonte e README.

- [X] T001 Puxar as issues do E6, criadas logo depois do `/speckit-tasks` (tabela "Board"). Atribuir a issue mãe de "Setup e fundação" ao usuário, e preencher no projeto 6 Status "In progress" e Start date do dia. Use `gh project item-edit`; os ids saem de `gh project field-list 6 --owner danhenriquex --format json`. Se algum passo falhar, pare e avise o usuário.
- [X] T002 Criar o projeto `uv` em `P/`, espelhando o `pyproject.toml` do E3:
  - nome `portal-transparencia` e `requires-python = ">=3.11"`;
  - dependências `fastapi`, `uvicorn`, `httpx` e `prometheus-client`, com os mesmos mínimos do E3;
  - grupo `dev` com `pytest`, `respx`, `jsonschema`, `pyyaml` e `openapi-spec-validator`;
  - script `portal-transparencia = "portal_transparencia.__main__:main"`;
  - build com `hatchling` e pacote `src/portal_transparencia`;
  - a mesma configuração de pytest do E3.

  Crie `P/src/portal_transparencia/__init__.py` com `__version__ = "0.1.0"` e rode `uv sync` para gerar o `P/uv.lock`, que é versionado.
- [X] T003 [P] Criar as fixtures em `F/` a partir de `SD/`, com nomes estáveis. O `F/README.md` diz, para cada arquivo, a URL de origem (sem a chave), a data e hora da coleta (2026-12-13, UTC) e se é real ou sintético.
  - **Reais:**
    - `tipos-transferencia.json`;
    - `transferencias-jp-202410.json` (de `mes-completo-jp-202410.json`: 164 itens, os testes fatiam em páginas de 15);
    - `transferencias-peq-202410.json` (de `mes-completo-peq-202410.json`, 20 itens);
    - `transferencias-sp-202410.json` (de `mes-completo-sp-202410.json`, 147 itens);
    - `lista-vazia.json` (de `transf-jp-futuro.json`);
    - `erro-mes-invalido-400.json` (de `transf-mes-invalido.json`);
    - `erro-sem-chave-401.txt` (de `transf-sem-chave.json`, em ISO-8859-1);
    - `erro-chave-errada-401.json` (de `transf-chave-errada.json`);
    - os benefícios `beneficio-novo-bolsa-familia-jp-202410.json`, `beneficio-bpc-jp-202410.json`, `beneficio-seguro-defeso-jp-202410.json` e `beneficio-pe-de-meia-jp-202410.json`, cada um com uma linha.
  - **Sintéticos**, gerados por `F/gerar_sinteticos.py` (versionado) a partir dos reais:
    - `transferencias-tipo-desconhecido.json`: 3 itens, um com `tipoTransferencia` "Tipo Novo";
    - `transferencias-valor-negativo.json`: um item com `"valor": "-1.234,56"`;
    - `transferencias-pessoa-fisica.json`: um item com `tipoFavorecido` "Pessoa Física" e `favorecido` `{"codigo": "***.456.789-**", "descricao": "FULANO DE TAL"}`;
    - `transferencias-valor-invalido.json`: `"valor": "1,2,3"`;
    - `transferencias-nao-lista.json`: `{"erro": "x"}`;
    - `beneficio-duas-linhas.json`: duas linhas do mesmo município e programa;
    - `beneficio-com-dados-pessoais.json`: uma linha acrescida de `cpf`, `nis` e `nome`;
    - `erro-ecoando-chave-500.json`: um corpo de 500 que contém o texto `canario-0123456789abcdef-canario`;
    - `pagina-html-503.html`.

  Ao fim, procure o valor real da chave em `F/` por script, sem imprimi-lo, e confirme que não há nenhuma ocorrência.
- [X] T004 [P] Criar `P/README.md` com:
  - a pergunta do E6 e os pré-requisitos (`uv` e a chave no `.env` da raiz, sem aspas);
  - os comandos de teste e de execução, com `--env-file`;
  - a tabela de rotas, a sequência mês → tarefa → série e as variáveis `TRANSPARENCIA_*` (copiadas de `contracts/portal-transparencia/README.md`);
  - o aviso sobre a chave, a nota sobre dados pessoais e o aviso da Constituição VIII;
  - links para o quickstart e o contrato.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: configuração, relógio, chave, domínio, erros, cache, cliente da fonte, aplicação com problem+json, correlação e validação de contrato.

**⚠️ CRITICAL**: nenhuma história começa antes desta fase terminar.

### Testes da fundação (escrever primeiro)

- [X] T005 [P] Criar `P/tests/conftest.py`, adaptado do E3:
  - **rede:** o bloqueio de rede externa (autouse), que recusa conexão e resolução fora de `127.0.0.1`, `::1` e `localhost`;
  - **fixtures:** a localização da raiz do repositório subindo até achar `contracts/portal-transparencia`, com `ler_fixture(nome)` e `fixture_json(nome)` lendo de `F/`, e `paginas(itens, tamanho=15)`, que fatia uma lista em páginas da fonte;
  - **relógio falso:** o `RelogioFalso` do E3 (inicial `2026-12-13T15:00:00.123Z`, `agora()`, `hoje_sp()`, `monotonic()` e `avancar(s)`), mais `async dormir(s)`, que avança o relógio e cede a vez com `asyncio.sleep(0)` em vez de esperar;
  - **fonte:** as constantes `PORTAL` e `CANARIO`, e `resposta_fonte(corpo, status=200, headers=None)`.
- [X] T006 [P] Copiar `P/tests/contrato.py` do E3, apontando para `contracts/portal-transparencia/openapi.yaml`. Criar `P/tests/unit/test_contrato.py` com quatro casos:
  - o contrato é válido;
  - um corpo de mês sem `meta` é recusado;
  - um `ItemTransferencia` com um campo `cpf` a mais é recusado (FR-027);
  - um `Problema` do tipo `urn:brasil-aberto:problema:servico-no-limite` com status 503 é aceito.
- [X] T007 [P] Escrever `P/tests/unit/test_config.py`:
  - os padrões do R15: `127.0.0.1`, `8006`, a URL da fonte, chave ausente, `10`, `86400`, `120`, `120`, `0.75`, `4`, `2`, `4`, `20`, `1800`, `3600` e `120`;
  - a leitura de cada `TRANSPARENCIA_*`, com a URL sem barra final;
  - a recusa, com mensagem que cita a variável e o motivo:
    - de `abc`, `0`, `-1`, `NaN`, `inf` e `infinity` nos prazos e validades;
    - de `0`, `401` e `1.5` nos limites por minuto ("só aceitam até 400, o limite publicado");
    - de `0`, `1.01` e `NaN` na fração de tarefas;
    - de `-1`, `11` e `abc` nas tentativas (de 0 a 10);
    - de `0` e `1.5` em consultas paralelas, máximo de tarefas e período máximo;
    - de `ftp://x` na URL e de `abc` e `99999` na porta.

    Todo valor não finito é recusado (regra da ADR 0001).
  - **A chave:** `TRANSPARENCIA_API_KEY` vazia ou só com espaços conta como ausente. `repr(config)` e `str(config)` com a chave `CANARIO` não contêm o canário.
- [X] T008 [P] Escrever `P/tests/unit/test_chave.py`:
  - `Chave(CANARIO)` tem `repr`, `str`, `format` e f-string iguais a `"***"`;
  - `Chave.valor()` devolve o texto;
  - duas chaves iguais são iguais;
  - `Chave("")` levanta `ValueError` sem citar o valor;
  - `pickle` e `json.dumps` de um objeto com a chave não contêm o canário.
- [X] T009 [P] Escrever `P/tests/unit/test_dominio.py`, com as regras do data-model:
  - **`validar_codigo_ibge`:** aceita `"2507507"` e `"3550308"`, e recusa com `EntradaInvalida` `"25"`, `"250750"`, `"25075071"`, `"9999999"` (UF 99), `"1007507"` (UF 10), `"abcdefg"` e `"２５０７５０７"`. A regra é "7 dígitos; os 2 primeiros são um código de UF válido (11–17, 21–29, 31–33, 35, 41–43, 50–53)", só ASCII, e a mensagem de UF diz que o serviço trata municípios.
  - **`validar_mes`** (hoje `2026-12-13` em `America/Sao_Paulo`): aceita `"2004-01"` e `"2026-12"`, e recusa `"2003-12"`, `"2027-01"`, `"2024-13"`, `"2024-00"`, `"24-10"`, `"2024-1"` e `"202410"`. A regra é "`AAAA-MM`, de `2004-01` até o mês corrente em `America/Sao_Paulo`". `mes_fonte("2024-10")` → `"202410"`.
  - **`validar_pedido_tarefa`:**
    - aceita `{dados, codigo_ibge, inicio, fim}` "sem outros campos";
    - recusa campo a mais, `dados` fora de "`transferencias` ou `beneficios`", `inicio` depois de `fim` e mais de `periodo_max` meses "contando os dois";
    - cada recusa traz um item em `erros` por campo, e a do período cita o máximo;
    - `meses_do_periodo("2024-11", "2025-02")` → 4 meses em ordem.
  - **`ler_valor_br`:**
    - `"1.547.928,64"` → `Decimal("1547928.64")`;
    - `"-1.234,56"` → `Decimal("-1234.56")`;
    - `"0,00"` → `Decimal("0.00")`;
    - `"2.451,00"` → `Decimal("2451.00")`;
    - `"1,2,3"`, `"1.234"`, `"abc"`, `""`, `None` e o número `12.5` → `RespostaInesperada`.
  - **`ler_valor_json`:** um `Decimal` vindo de `json.loads(..., parse_float=Decimal)` é aceito (`53530147.0` → `Decimal("53530147.0")`). `True`, texto e `None` → `RespostaInesperada`.
  - **`formatar_dinheiro`:** `Decimal("53530147.0")` → `"53530147.00"`, `Decimal("-1234.5")` → `"-1234.50"`, e `Decimal("0")` → `"0.00"`.
  - **Procedência:** `Procedencia` do E3, com a regra do R12 para várias consultas: `url_fonte` base, `coletado_em` mais antigo e `desatualizado` se qualquer consulta estiver. Valem as constantes `FONTE`, `URL_DOCUMENTACAO` e `LICENCA` do contrato.
- [X] T010 [P] Escrever `P/tests/unit/test_cache.py`, adaptado do E3:
  - cópia válida servida sem nova busca;
  - cópia vencida substituída quando a busca dá certo;
  - cópia vencida servida com `desatualizado = True` quando a busca falha, inclusive com `ServicoNaoConfigurado` e `CredenciaisRecusadas`;
  - erro sem cópia propagado, com nada guardado;
  - consulta única por chave: 10 pedidos simultâneos geram 1 busca, com o mesmo resultado e o mesmo erro;
  - validade por chave (24 h e 7 dias);
  - o resultado informa `acerto`, `falta` ou `desatualizado`;
  - o cancelamento de um pedido não cancela a busca compartilhada (`shield`).
- [X] T011 [P] Escrever `P/tests/unit/test_fonte_transparencia.py` com `respx`:
  - **pedido:** toda consulta leva o cabeçalho `chave-api-dados: CANARIO` e `Accept: application/json`, e a URL **não** contém o canário;
  - **mês de transferências:** `transferencias(ibge, "202410")` pede `/despesas/transferencias?mesAno=202410&codigoIbge=2507507&pagina=N` a partir de `pagina=1`. Ela para na primeira página com menos de 15 itens ou vazia. Com João Pessoa (164 itens), faz 11 consultas, e a 11ª tem 14 itens. Com Serra da Saudade (20), faz 2. Com 30 itens exatos, faz 3, e a 3ª vem vazia. Devolve todos os itens e a lista de `Consulta` (URL e instante), uma por página;
  - **benefícios e tipos:** `beneficio(rota, ibge, "202410")` pede só a página 1 e lê com `parse_float=Decimal`; `tipos()` pede `/despesas/tipo-transferencia`;
  - **classificação de falhas (R13):**
    - 400 → `RespostaInesperada`;
    - 401 e 403 → `CredenciaisRecusadas`;
    - 404 e outros 4xx → `RespostaInesperada`;
    - 429, 500, 502, 503 (`pagina-html-503.html`), conexão recusada e DNS → `FonteIndisponivel`, com `motivo` (`limite`, `5xx` ou `conexao`) e o `retry_after` em segundos quando houver o cabeçalho;
    - tempo esgotado → `FonteLenta` com `motivo` `tempo`;
    - JSON inválido e corpo que não é lista (`transferencias-nao-lista.json`) → `RespostaInesperada`;
  - **mensagens:** a mensagem do erro nunca contém o corpo da fonte nem o canário (`erro-ecoando-chave-500.json`);
  - **simultâneas:** com `consultas_paralelas = 2` e 5 chamadas simultâneas, no máximo 2 ficam em andamento.

### Implementação da fundação

- [X] T012 [P] Implementar `P/src/portal_transparencia/config.py`: `Configuracao` (frozen dataclass) com os campos do R15, a chave como `Chave | None`, e `do_ambiente(env)` com as regras do T007 (`math.isfinite` antes de comparar). Copiar `P/src/portal_transparencia/relogio.py` do E3, acrescentando `async dormir(s)` (o real usa `asyncio.sleep`).
- [X] T013 [P] Implementar `P/src/portal_transparencia/chave.py`: `Chave`, com `__slots__`, `__repr__`, `__str__` e `__format__` mascarados, `valor()`, `__eq__` e `__hash__`; `__reduce__` levanta erro, para a chave não ser serializada. Os testes do T008 passam.
- [X] T014 [P] Implementar `P/src/portal_transparencia/erros.py`, adaptado do E3: `ErroDominio` e as subclasses, com os URNs do contrato:
  - `EntradaInvalida` (400, com `erros`), `NaoEncontrado` (404) e `ErroInterno` (500);
  - `ServicoNaoConfigurado` (503);
  - `CredenciaisRecusadas` (502);
  - `ServicoNoLimite` (503, com `retry_after`);
  - `FonteIndisponivel` (502, com `motivo` e `retry_after`);
  - `FonteLenta` (504, com `motivo`);
  - `RespostaInesperada` (502).

  Os erros de fonte aceitam uma `parte` (por exemplo, "transferências de 2507507 em 2024-10, página 3"), que entra no `detalhe` (FR-036).
- [X] T015 Implementar `P/src/portal_transparencia/dominio.py`: as funções do T009, `Consulta` e `Procedencia`, e as constantes `FONTE = "Portal da Transparência do Governo Federal (CGU)"`, `URL_DOCUMENTACAO = "https://api.portaldatransparencia.gov.br/swagger-ui/index.html"` e `LICENCA = "Decreto nº 8.777/2016 (Política de Dados Abertos do Poder Executivo federal)"`. Os testes do T009 passam.
- [X] T016 Implementar `P/src/portal_transparencia/cache.py`, copiado do E3, com a validade por chave e o `shield` do T010. Os testes do T010 passam.
- [X] T017 Implementar `P/src/portal_transparencia/fonte_transparencia.py`: `ClienteTransparencia(config, relogio, observador=None)`.
  - Usa um `httpx.AsyncClient` próprio, com `timeout` como rede de segurança, e um `asyncio.Semaphore(consultas_paralelas)`.
  - A chave só sai de `Chave` na montagem do cabeçalho. Sem chave, as consultas levantam `ServicoNaoConfigurado` antes de qualquer rede.
  - Métodos: `transferencias(ibge, mes_fonte)`, `beneficio(rota, ibge, mes_fonte)` e `tipos()`.
  - Classifica as falhas como no T011.
  - Informa ao observador a duração, o recurso e o resultado de cada consulta, para a US7.
  - Desliga o registro do `httpx` abaixo de `WARNING`, para o registro nunca levar URLs nem cabeçalhos.

  Os testes do T011 passam.
- [X] T018 Implementar `P/src/portal_transparencia/api.py` (só o esqueleto) e `P/src/portal_transparencia/__main__.py`, adaptados do E3:
  - `criar_app(config, *, cliente=None, relogio=None)`, com os geradores automáticos de OpenAPI desligados (ADR 0001);
  - middleware de correlação ("de 1 a 64 caracteres em `[A-Za-z0-9._-]`", senão UUID v4, devolvido em toda resposta);
  - tratadores que convertem em `application/problem+json` com `correlacao_id`: `ErroDominio` (com `Retry-After` quando houver `retry_after`), erros de validação, rotas inexistentes, método não permitido e exceções inesperadas;
  - `GET /health` devolvendo `{"status": "ok", "chave_configurada": <bool>}` sem consultar a fonte;
  - o `__main__.py` sobe o uvicorn com `Configuracao.do_ambiente()`, sem falhar quando a chave está ausente.
- [X] T019 Escrever `P/tests/integration/conftest.py`: um cliente `TestClient` com relógio falso, chave `CANARIO` e `respx` montado na base `PORTAL`; um atalho `pedir(metodo, rota, modelo, **kw)` que já chama `validar_resposta`; e uma fábrica `app_com(**config)`. Escrever `P/tests/integration/test_api_base.py`:
  - `/health` responde 200, com `chave_configurada` `true` com a chave e `false` sem ela, e sem nenhuma rota `respx` chamada;
  - a correlação é devolvida quando válida e gerada quando ausente ou inválida;
  - rota inexistente → 404 `nao-encontrado`, e `POST /health` → problem+json;
  - caminho mal formado (`/v1/municipios/%ZZ/transferencias/2024-10`) → problem+json, e nunca texto puro;
  - `/openapi.json` e `/docs` → 404.

**Checkpoint**: fundação pronta; as histórias podem começar.

---

## Phase 3: User Story 1 - Transferências de um município num mês (Priority: P1) 🎯 MVP

**Goal**: `GET /v1/municipios/{codigo_ibge}/transferencias/{mes}` com total, totais por tipo e por tipo de favorecido, itens e procedência.

**Independent Test**: com a fonte simulada, pedir João Pessoa em 2024-10 e conferir total, tipos, itens e `meta`.

### Testes da US1

- [X] T020 [P] [US1] Escrever `P/tests/unit/test_mes_transferencias.py` para `montar_mes_transferencias(ibge, mes, itens, tipos)` em `dominio.py`:
  - **João Pessoa** (`transferencias-jp-202410.json`):
    - `total` `"115250049.80"`;
    - `por_tipo` com `{id: 1, nome: "Constitucionais e Royalties", total: "73910179.04"}` e `{id: 2, nome: "Legais, Voluntárias e Específicas", total: "41339870.76"}`, os dois `reconhecido: true`, e `itens` somando 164;
    - a soma de `por_tipo[].total` é exatamente o `total`, e a soma dos itens de cada tipo é o total do tipo (FR-002);
  - **`por_tipo`:** "os 2 tipos da fonte, sempre presentes, com zero quando não houver item";
  - **`por_tipo_favorecido`:** "como a fonte publica `tipoFavorecido`, ordem alfabética";
  - **`itens`:**
    - "em ordem de `tipo`, depois de `valor` decrescente e depois de `id`";
    - cada item só com `id, tipo, valor, orgao, tipo_favorecido, favorecido, funcao, programa, acao, modalidade`, sem `grupoDespesa` e `elementoDespesa`;
    - `descricao` da fonte vira `nome`;
  - **tipo desconhecido** (`transferencias-tipo-desconhecido.json`): uma entrada a mais em `por_tipo`, com `id: null`, o nome como publicado e `reconhecido: false`, somada ao total;
  - **valor negativo:** entra como `"-1234.56"`, e não como positivo;
  - **pessoa física** (`transferencias-pessoa-fisica.json`): `favorecido` é `null`, e nem o nome nem o código aparecem em nenhum campo (FR-028). Conta como pessoa física quando `tipoFavorecido`, sem acento e em minúsculas, contém "pessoa fisica", ou quando `favorecido.codigo` tem formato de CPF, mascarado com `*` ou com 11 dígitos;
  - **lista vazia:** `publicado: false`, `total` `"0.00"`, `por_tipo` com os 2 tipos zerados, `itens: []`;
  - **premissas:** sempre presentes, com ids estáveis: `cobertura` (o que o total cobre e não cobre, R4), `lista-vazia` (a ambiguidade, R5) e `defasagem`.
- [X] T021 [P] [US1] Escrever `P/tests/integration/test_api_transferencias.py`:
  - **João Pessoa, 2024-10:** a fonte simulada responde por `pagina`, com as páginas de `transferencias-jp-202410.json` mais `tipos-transferencia.json`. A resposta tem 200, o `total` e os tipos do T020, e 164 itens sem `id` repetido (FR-004). O `meta` traz a `fonte`, a `licenca`, `consultas` com uma entrada por página e nenhuma URL com o canário;
  - **outros municípios:** Serra da Saudade (2 páginas, 20 itens) e São Paulo (147 itens);
  - **mês vazio:** `lista-vazia.json` dá 200 com `publicado: false` (FR-003);
  - **entradas inválidas**, todas 400 `entrada-invalida` com `erros`, sem nenhuma chamada `respx` (FR-030): `9999999`, `25`, `abc`, mês `2024-13`, `2003-12`, `2027-01` e `202410`;
  - **cópia guardada:** a segunda chamada ao mesmo mês não consulta a fonte e mantém o `coletado_em`;
  - **tipos guardados:** o catálogo de tipos é consultado uma vez para dois meses diferentes;
  - **valor inválido:** `transferencias-valor-invalido.json` em qualquer página dá 502 `resposta-inesperada-da-fonte`, e nada é guardado.

### Implementação da US1

- [X] T022 [US1] Implementar `montar_mes_transferencias` e as premissas em `P/src/portal_transparencia/dominio.py`. Os testes do T020 passam.
- [X] T023 [US1] Implementar `P/src/portal_transparencia/servico.py` (sem importar FastAPI): `Servico(cliente, cache, relogio, config)` com `mes_transferencias(ibge, mes)`.
  - Valida as entradas e usa a cópia `transferencias:{ibge}:{AAAAMM}` (24 h) e a `tipos` (7 dias).
  - Aplica o prazo `prazo_s` com `asyncio.timeout`: esgotado durante a consulta, é `FonteLenta`.
  - Devolve `(MesTransferencias, Procedencia)`.
- [X] T024 [US1] Acrescentar a rota `GET /v1/municipios/{codigo_ibge}/transferencias/{mes}` a `P/src/portal_transparencia/api.py`, com o envelope `{dados, meta}`. Os testes do T021 passam.

**Checkpoint**: a US1 funciona sozinha (MVP).

---

## Phase 4: User Story 2 - Período como tarefa (Priority: P1)

**Goal**: `POST /v1/tarefas` e `GET /v1/tarefas/{id}`: um período vira tarefa, com progresso e série.

**Independent Test**: criar a tarefa de 6 meses com a fonte simulada, acompanhar até `concluida` e comparar cada mês com a rota da US1.

### Testes da US2

- [X] T025 [P] [US2] Escrever `P/tests/unit/test_tarefas.py` para `GerenciadorTarefas(config, relogio, executar_mes, mes_guardado)` com funções falsas:
  - **criação:** devolve uma `Tarefa` `na_fila` com `id` UUID 4, `meses_total` correto, `meses_obtidos` contando os meses já guardados, `criada_em` e as outras datas `null`;
  - **pedido igual:** o mesmo `(dados, ibge, inicio, fim)` com a tarefa `na_fila` ou `em_andamento` devolve a mesma tarefa e `criada = False` (FR-009a). Depois de `concluida`, cria outra;
  - **tudo guardado:** a tarefa nasce `concluida`, com o resultado (FR-010);
  - **máximo:** com `tarefas_max` tarefas ativas, a próxima levanta `ServicoNoLimite` com `retry_after` ≥ 1, e nada é criado;
  - **execução:**
    - um executor só, em ordem de chegada; dentro da tarefa, os meses em ordem cronológica;
    - `na_fila` → `em_andamento` (com `iniciada_em`) → `concluida` (com `concluida_em`, `expira_em` = `concluida_em` + validade e `resultado`);
    - `meses_obtidos` sobe a cada mês;
  - **falha de um mês** sem cópia → `falhou`, com o `erro` do mês (o `Problema` do erro de domínio) e `resultado: null`;
  - **prazo:** uma tarefa que passa de `prazo_tarefa_s` → `falhou` com `servico-no-limite`, sem consultar os meses restantes;
  - **validade:** depois de `expira_em`, `obter(id)` levanta `NaoEncontrado` com a explicação da validade.
- [X] T026 [P] [US2] Escrever `P/tests/integration/test_api_tarefas.py`:
  - **criação:** `POST /v1/tarefas` com `{"dados": "transferencias", "codigo_ibge": "2507507", "inicio": "2024-05", "fim": "2024-10"}` → 202 com `Location: /v1/tarefas/{id}` e o estado. O mesmo corpo de novo, ainda ativo, → 200 com o mesmo `id`;
  - **acompanhamento:** `GET /v1/tarefas/{id}`, repetido até `concluida` (atalho `esperar_tarefa`, com no máximo 200 voltas de `asyncio.sleep(0)` via relógio falso), não gera nenhuma chamada `respx` além das consultas dos meses;
  - **série:** 6 meses em ordem; cada mês é igual, em `dados`, ao `GET` do mês da US1 (FR-007), e tem o seu `meta`. O `total` é a soma exata dos meses, e `meses_desatualizados` é 0;
  - **meses vazios:** entram com `publicado: false`, sem lacuna;
  - **entradas inválidas** (400, sem tarefa criada e sem `respx`): `inicio` > `fim`, 121 meses (a mensagem cita 120), `dados: "x"`, campo a mais, IBGE inválido e mês futuro;
  - **desconhecida:** `GET /v1/tarefas/<uuid desconhecido>` → 404, e `GET /v1/tarefas/abc` → 400;
  - **máximo:** com `TAREFAS_MAX=1` e uma tarefa ativa, outra tarefa diferente → 503 `servico-no-limite` com `Retry-After`;
  - **meses já guardados:** só os meses que faltam são consultados. Com todos guardados, o `POST` devolve 202 já `concluida`.

### Implementação da US2

- [X] T027 [US2] Implementar `P/src/portal_transparencia/tarefas.py`: `Tarefa` e `GerenciadorTarefas`, com `asyncio.Queue`, um executor iniciado e parado pelo ciclo de vida da aplicação, um índice das ativas por `(dados, ibge, inicio, fim)`, a limpeza das expiradas a cada acesso e o prazo por tarefa. Os testes do T025 passam.
- [X] T028 [US2] Acrescentar a `P/src/portal_transparencia/servico.py` a `serie(dados, ibge, inicio, fim)`: cada mês passa por `mes_transferencias`, com a mesma cópia e a classe `tarefa` (usada pela US3), sem o prazo interativo. O resultado é a `Serie`, com `meses` (cada um com o seu `meta`), o `total` exato e `meses_desatualizados`. Acrescentar também `mes_guardado(dados, ibge, mes)`.
- [X] T029 [US2] Acrescentar `POST /v1/tarefas` e `GET /v1/tarefas/{id}` a `P/src/portal_transparencia/api.py`, com 202 ou 200, o cabeçalho `Location`, o envelope `{dados: Tarefa}`, a validação do corpo pelo `validar_pedido_tarefa` (não pelo Pydantic, para o `erros` sair no formato do contrato) e o executor no `lifespan`. Os testes do T026 passam.

**Checkpoint**: a US1 e a US2 respondem a pergunta inteira.

---

## Phase 5: User Story 3 - Fila e backoff (Priority: P2)

**Goal**: nunca passar do limite por minuto, dar prioridade ao pedido de um mês e tentar de novo com backoff.

**Independent Test**: com uma fonte simulada que conta as consultas por janela, disparar pedidos e uma tarefa ao mesmo tempo e conferir o limite, a prioridade e as novas tentativas.

### Testes da US3

- [X] T030 [P] [US3] Escrever `P/tests/unit/test_limitador.py` para `Limitador(config, relogio)`, com o relógio falso:
  - **janela:** com N = 10, 25 `aguardar("interativa", prazo)` simultâneos liberam 10 de imediato e os demais só quando a janela de 60 s abre. Em nenhum instante há mais de 10 consultas nos 60 s anteriores (SC-003);
  - **classes:**
    - a classe `tarefa` nunca passa de `floor(N × fracao_tarefas)` na janela;
    - a `interativa` pode usar a janela inteira;
    - com as duas esperando, a interativa sai primeiro;
  - **prazo:** um `aguardar` cujo prazo acaba na fila levanta `ServicoNoLimite`, com `retry_after` igual ao tempo até a próxima vaga (arredondado para cima, ≥ 1), e não consome vaga;
  - **cancelamento:** um pedido cancelado sai da fila sem consumir vaga;
  - **horário:** às 23h59m30s com limite 10 de dia e 20 de madrugada, a janela nunca passa de 10 até 0h, e passa a aceitar 20 depois. Às 5h59, de volta a 10, novas consultas só saem quando a janela tiver menos de 10;
  - **números:** `consultas_ultimo_minuto()` e a espera de cada `aguardar` são informadas ao observador.
- [X] T031 [P] [US3] Escrever `P/tests/unit/test_backoff.py` para `com_novas_tentativas(chamar, *, tentativas, prazo, relogio, aleatorio, limitador, classe, observador)`:
  - **tenta de novo** em `FonteIndisponivel` (`limite`, `5xx` e `conexao`) e em `FonteLenta` de consulta;
  - **não tenta de novo** em `RespostaInesperada`, `CredenciaisRecusadas` e `ServicoNaoConfigurado`;
  - **intervalo:** com `aleatorio` fixo, a espera da tentativa n é `aleatorio() × min(30, 1 × 2^n)`;
  - **`Retry-After`:** com `retry_after = 7`, espera pelo menos 7 s;
  - **máximo:** depois de `tentativas` novas tentativas, propaga o último erro;
  - **prazo:** se a próxima espera passar do prazo, desiste já, sem dormir, e propaga o último erro;
  - **limitador:** toda tentativa passa de novo pelo limitador, na mesma classe;
  - **números:** cada nova tentativa é informada com o `motivo`.
- [X] T032 [P] [US3] Escrever `P/tests/integration/test_api_fila.py`, com uma fonte simulada (`respx` com `side_effect`) que registra o instante (relógio falso) de cada consulta:
  - **limite (SC-003):** com `LIMITE_POR_MINUTO=20`, 5 meses diferentes pedidos ao mesmo tempo mais uma tarefa de 12 meses. Nenhuma janela de 60 s tem mais de 20 consultas, e todas as respostas estão certas;
  - **429 passageiro:** 429 seguido de 200 → 200, com 1 nova tentativa;
  - **429 permanente:** → 502 `fonte-indisponivel` depois de 2 novas tentativas, dentro do prazo;
  - **`Retry-After: 3`:** a nova consulta sai pelo menos 3 s (relógio falso) depois;
  - **401 e 400:** uma consulta só;
  - **fila cheia:** com o limite esgotado por uma tarefa, um pedido de um mês com `PRAZO_S=2` → 503 `servico-no-limite` com `Retry-After`, e nenhuma consulta é feita por ele depois do prazo (FR-018);
  - **prioridade (SC-003b):** durante uma tarefa de 60 meses (simulada com 1 página por mês), um pedido de um mês responde 200 dentro de `PRAZO_S`.

### Implementação da US3

- [X] T033 [US3] Implementar `P/src/portal_transparencia/limitador.py`: uma janela deslizante (`collections.deque` de instantes monotônicos), uma fila de espera por classe com `asyncio.Condition`, o limite do horário em `America/Sao_Paulo` e a reserva da classe interativa. Os testes do T030 passam.
- [X] T034 [US3] Implementar `P/src/portal_transparencia/backoff.py` com "full jitter", o `Retry-After`, o máximo de tentativas e o prazo. Os testes do T031 passam.
- [X] T035 [US3] Ligar o limitador e o backoff em `P/src/portal_transparencia/fonte_transparencia.py` e `P/src/portal_transparencia/servico.py`:
  - cada consulta à fonte, inclusive as páginas e os tipos, passa por `limitador.aguardar(classe, prazo)` → semáforo → pedido, envolvida pelo backoff;
  - a classe é `interativa` nos pedidos de um mês e `tarefa` nas séries, com `tentativas_interativo` ou `tentativas_tarefa`;
  - o prazo do pedido interativo cobre fila, páginas e novas tentativas; o da tarefa é o prazo da tarefa.

  Os testes do T032 passam.

**Checkpoint**: a fonte nunca recebe mais que o limite, e o pedido de um mês não espera a tarefa inteira.

---

## Phase 6: User Story 4 - Proteger a chave (Priority: P2)

**Goal**: a chave nunca aparece; a falta e a recusa da chave têm erros próprios.

**Independent Test**: com a chave canário, fazer pedidos de todos os tipos e procurar o canário em respostas, registros e métricas; subir sem chave e com a chave recusada.

### Testes da US4

- [X] T036 [P] [US4] Escrever `P/tests/integration/test_api_chave.py`:
  - **sem chave:** um mês → 503 `servico-nao-configurado`, sem `respx` chamado; `/health` com `chave_configurada: false`; `POST /v1/tarefas` → 503;
  - **chave recusada:** 401 (`erro-chave-errada-401.json`) → 502 `credenciais-recusadas`, com exatamente uma consulta e um `detail` sem o corpo da fonte. O mesmo vale para o 401 em ISO-8859-1 (`erro-sem-chave-401.txt`) e para o 403;
  - **cópia guardada:** cópia válida servida sem chave e com a chave recusada; cópia vencida servida com `desatualizado: true` nos dois casos (US4, cenário 4);
  - **eco da chave:** `erro-ecoando-chave-500.json` → 502, e o canário não aparece no corpo nem no registro;
  - **varredura (SC-004):** no fim do arquivo, um teste percorre todas as rotas (sucesso, vazio, erro de entrada, 401, 429, 500, tarefa concluída e falha) e procura o canário em cada corpo e cabeçalho de resposta, em todas as linhas de registro capturadas (`caplog`, todos os loggers, nível `DEBUG`) e no texto de `/metrics`. Não deve haver nenhuma ocorrência, nem de um trecho de 8 caracteres do canário.
- [X] T037 [US4] Acrescentar a `P/tests/integration/conftest.py` uma verificação autouse: depois de cada teste de integração, nenhum corpo ou cabeçalho devolvido pelo `TestClient` e nenhum registro capturado contém o canário. Corrigir em `P/src/portal_transparencia/` o que a varredura do T036 achar. Os testes do T036 passam.

**Checkpoint**: a chave é invisível fora do cabeçalho enviado à fonte.

---

## Phase 7: User Story 5 - Benefícios sociais (Priority: P2)

**Goal**: `GET /v1/municipios/{codigo_ibge}/beneficios/{mes}`, `GET /v1/programas` e tarefas com `dados: "beneficios"`.

**Independent Test**: com a fonte simulada, pedir os benefícios de João Pessoa em 2024-10 e conferir os 11 programas, os valores, a procedência e a ausência de dados de pessoas.

### Testes da US5

- [X] T038 [P] [US5] Escrever `P/tests/unit/test_beneficios.py`:
  - **catálogo:** `programas.CATALOGO` tem os 11 programas do R6, nesta ordem: `novo-bolsa-familia`, `bolsa-familia`, `auxilio-brasil`, `auxilio-emergencial`, `bpc`, `garantia-safra`, `seguro-defeso`, `peti`, `pe-de-meia`, `gas-do-povo` e `auxilio-reconstrucao`. As rotas são as do R6, por exemplo `garantia-safra` → `/safra-por-municipio`;
  - **`montar_mes_beneficios(ibge, mes, respostas)`:**
    - `novo-bolsa-familia` com `valor` `"53530147.00"` e `beneficiarios` 82155;
    - programa sem linha → `publicado: false`, `valor: null`, `beneficiarios: null` (FR-012);
    - `total` = "soma dos programas publicados";
    - `municipio` com `nome` e `uf` "do primeiro programa com dado. Sem nenhum, só o código";
    - duas linhas do mesmo programa (`beneficio-duas-linhas.json`) são somadas;
    - `beneficio-com-dados-pessoais.json` não deixa `cpf`, `nis` nem `nome` de pessoa em nenhum campo (FR-027);
    - um `valor` texto → `RespostaInesperada`;
    - as premissas sempre trazem `so-agregados`.
- [X] T039 [P] [US5] Escrever `P/tests/integration/test_api_beneficios.py`:
  - **João Pessoa, 2024-10:** as 11 rotas simuladas (4 com as fixtures reais, as demais com `lista-vazia.json`) → 200, com 11 programas em ordem, cada um com o seu `meta`, e o `meta` geral com 11 `consultas`;
  - **`/v1/programas`:** os 11, sem consultar a fonte;
  - **um programa falhando:** um 500 permanente → 502 `fonte-indisponivel` com a `parte` do programa, sem resposta parcial (FR-036);
  - **tarefa:** `POST /v1/tarefas` com `dados: "beneficios"` de 3 meses → série de 3 `MesBeneficios`, com o `total` exato;
  - **dados pessoais:** com `beneficio-com-dados-pessoais.json` numa das rotas, nenhuma resposta contém as chaves `cpf`, `nis` ou `nome`, nem os valores desses campos na fixture.

### Implementação da US5

- [X] T040 [P] [US5] Implementar `P/src/portal_transparencia/programas.py` com o catálogo do R6 (`id`, `nome`, `rota_fonte`) e `por_id`.
- [X] T041 [US5] Implementar `montar_mes_beneficios` e as premissas em `P/src/portal_transparencia/dominio.py`. Os testes do T038 passam.
- [X] T042 [US5] Acrescentar a `P/src/portal_transparencia/servico.py` o `mes_beneficios(ibge, mes, classe)`: as 11 consultas em paralelo, com a cópia `beneficio:{programa}:{ibge}:{AAAAMM}` (24 h), pelo limitador e pelo backoff. Estender `serie` para `beneficios`. Acrescentar as rotas `GET /v1/municipios/{codigo_ibge}/beneficios/{mes}` e `GET /v1/programas` a `P/src/portal_transparencia/api.py`. Os testes do T039 passam.

**Checkpoint**: a pergunta inclui os benefícios pagos às pessoas do município.

---

## Phase 8: User Story 6 - Falhas previsíveis (Priority: P2)

**Goal**: erros distintos, cópia vencida em falha e tarefas que nunca terminam com lacuna silenciosa.

**Independent Test**: simular a fonte fora, lenta, recusando, limitando e respondendo lixo, com e sem cópia, num mês e no meio de uma tarefa.

### Testes da US6

- [X] T043 [P] [US6] Escrever `P/tests/integration/test_api_falhas.py`:
  - **cópia válida:** servida sem consulta, com o `coletado_em` original;
  - **sem cópia:**
    - fonte fora (conexão recusada) → 502 `fonte-indisponivel` depois das novas tentativas, com o tempo total (relógio falso) ≤ `PRAZO_S`;
    - consulta que estoura o prazo → 504 `fonte-lenta`;
  - **cópia vencida:** depois de 25 h, com a fonte fora, volta a cópia com `meta.desatualizado: true` e o `coletado_em` original;
  - **lixo:** `transferencias-nao-lista.json` → 502 `resposta-inesperada-da-fonte`, sem valor parcial;
  - **falha na página 3 de 11:** o mês inteiro falha e nada é guardado;
  - **tarefa:**
    - um mês da tarefa sem cópia falhando até o fim → `falhou` com o `erro` daquele mês;
    - um mês com cópia vencida → `concluida`, com `meses_desatualizados: 1` e aquele mês com `meta.desatualizado: true`;
  - **consulta única:** 10 pedidos simultâneos pelo mesmo mês não guardado → uma sequência de páginas só, inclusive quando falha;
  - **sem vazamento:** nenhum `detail` contém o corpo da fonte.
- [X] T044 [US6] Ajustar `P/src/portal_transparencia/servico.py`, `P/src/portal_transparencia/cache.py` e `P/src/portal_transparencia/tarefas.py` até os testes do T043 passarem. Registre no `research.md`, em "Decisões da implementação", qualquer comportamento que tenha mudado.

**Checkpoint**: o consumidor sempre sabe o que aconteceu.

---

## Phase 9: User Story 7 - Operação (Priority: P3)

**Goal**: saúde, métricas da fila e do backoff, e registro com correlação.

**Independent Test**: fazer pedidos com acerto, falta, fila, novas tentativas e erros, e conferir `/metrics` e o registro.

### Testes da US7

- [X] T045 [P] [US7] Escrever `P/tests/integration/test_api_operacao.py`:
  - **saúde:** `/health` responde sem consultar a fonte;
  - **métricas:** depois de um acerto, uma falta, uma nova tentativa por 429, uma espera na fila, um erro de entrada e uma tarefa concluída, `/metrics` tem, com as contagens esperadas:
    - `transparencia_pedidos_total{rota,status}` e `transparencia_erros_total{tipo}`;
    - `transparencia_cache_total{recurso,resultado}`, com `acerto`, `falta` e `desatualizado`;
    - `transparencia_fonte_consultas_total{recurso,resultado}` e `transparencia_fonte_duracao_segundos{recurso}`;
    - `transparencia_fila_espera_segundos{classe}`;
    - `transparencia_novas_tentativas_total{motivo="limite"}`;
    - `transparencia_consultas_ultimo_minuto`;
    - `transparencia_tarefas{estado}` e `transparencia_tarefa_duracao_segundos`;
  - **rótulos:** nenhum rótulo leva código IBGE, mês ou id de tarefa (cardinalidade);
  - **registro:**
    - uma linha JSON por pedido com `correlacao_id`, rota, status e duração, sem IP e sem o canário;
    - um evento por tarefa concluída ou falha, com a duração, as consultas e a espera total na fila.

### Implementação da US7

- [X] T046 [P] [US7] Implementar `P/src/portal_transparencia/metricas.py`, adaptado do E3, com as métricas do R16 num `CollectorRegistry` próprio, e a rota `GET /metrics`.
- [X] T047 [US7] Implementar `P/src/portal_transparencia/registro.py`, adaptado do E3, e ligar os observadores de `fonte_transparencia`, `cache`, `limitador`, `backoff` e `tarefas` às métricas e ao registro em `P/src/portal_transparencia/api.py`. Os testes do T045 passam.

**Checkpoint**: a lição do experimento sai em números.

---

## Phase 10: Polish & Cross-Cutting Concerns (fechamento)

**Purpose**: execução real, medições, documentação e registro do experimento.

- [X] T048 Rodar a suíte inteira com a rede bloqueada e confirmar que passa (SC-008). Rodar também `validar_contrato()`, `uvx --from openapi-spec-validator openapi-spec-validator contracts/portal-transparencia/openapi.yaml` e `uv run python -m compileall -q P/src`. Por script, sem imprimir o valor, confirmar que a chave real não está em nenhum arquivo versionado nem novo.
- [X] T049 Execução real com a chave, seguindo os passos 2 a 6 do `quickstart.md`, com o registro gravado em `P/servico.log` (ignorado pelo git). Registrar em `specs/009-portal-transparencia/verificacao-real-AAAA-MM-DD.md` cada pedido, o status, o tempo e o número de consultas:
  - **SC-001 e SC-002:** 3 municípios de portes diferentes (João Pessoa, São Paulo e Serra da Saudade) e 3 meses, comparando o total com a soma feita direto na API (script com a chave lida do `.env`, sem imprimi-la) e, quando o captcha permitir, com o site do Portal;
  - **SC-003a:** uma tarefa real de 60 meses de João Pessoa, com o tempo total, as consultas, a espera na fila e nenhum 429;
  - **SC-003b:** um pedido de um mês durante essa tarefa, com o tempo;
  - **a resposta da fonte ao limite**, só se aparecer naturalmente (nunca provocar).
- [X] T050 Medir, no mesmo arquivo:
  - o p95 de 200 pedidos com o dado guardado, em transferências e em benefícios (SC-006, meta < 500 ms);
  - o passo 6 do quickstart com a fonte inexistente (SC-007, meta: prazo + 2 s);
  - a varredura do passo 7 do quickstart (SC-004);
  - o tempo do clone limpo à primeira resposta, com a chave já emitida (SC-009, meta < 5 min).
- [X] T051 [P] Criar `specs/009-portal-transparencia/RESULTS.md` a partir de `docs/templates/RESULTS.md`, com:
  - a resposta à pergunta do experimento, os critérios SC-001 a SC-009 com o resultado medido e as dificuldades;
  - **o custo da fila e do backoff:** a espera média e máxima, as consultas por minuto usadas e o tempo de uma tarefa de 60 meses com 120 por minuto;
  - **o que muda quando o trabalho vira tarefa:** os estados, a deduplicação e a perda no reinício;
  - o que a fonte ensinou: a página de 15 sem total, a lista vazia ambígua, o valor em texto brasileiro e em número, o 401 em ISO-8859-1 e o captcha na documentação;
  - as pendências ([parcial] e [não verificado]);
  - o checklist de conclusão da constituição.
- [X] T052 [P] Acrescentar a `docs/system-design.md`, em "Diário por experimento", a lição do E6: limite do lado do cliente com janela deslizante, prioridade, backoff com jitter e trabalho assíncrono com 202 e `Location`. Ligar cada conceito ao produto (ADR 0004). Acrescentar a `docs/adr/0001-convencoes-comuns-de-api.md` uma seção "Uso no E6", com:
  - os novos tipos de erro (`servico-nao-configurado`, `credenciais-recusadas` e `servico-no-limite` com `Retry-After`);
  - o padrão de tarefa (202, `Location`, 200 na deduplicação e 404 depois da validade);
  - o `/health` com `chave_configurada`.
- [X] T053 [P] Atualizar:
  - `docs/roteiro.md`: E6 concluído, com o link para o `RESULTS.md`;
  - `discovery/fichas/portal-transparencia.md`: a seção "Pendências para a ficha da fonte" do `research.md`, com "Última verificação" atualizada;
  - a entrada do Portal em `discovery/sources.json`, se a ficha mudar algum campo dela;
  - `.env.example` e a ficha com o nível da conta gov.br usado para a chave, se o usuário o tiver informado. Se não, deixar como pendência no `RESULTS.md`.
- [X] T054 Rodar o `/speckit-converge` até `Converged`. Depois:
  - fechar as sub-issues restantes e conferir que cada issue mãe está com todas as sub-issues fechadas;
  - entregar ao usuário o título e a descrição do PR único para a `develop`, com `Closes #<mãe>` de cada fase, **sem nenhuma atribuição ao Claude**;
  - fazer o push e abrir o PR só quando o usuário pedir.

---

## Phase 11: Convergence

Achados da primeira execução real (T049, 2026-12-14). Cada um derrubou um critério de sucesso contra a fonte real.

- [X] T055 Aceitar em `ler_valor_br` (`P/src/portal_transparencia/dominio.py`) o valor negativo com espaço depois do sinal, como `"- 3.110,00"`, visto em João Pessoa, 2022-06, página 2, item 1154903091. Criar `F/transferencias-negativo-com-espaco.json` (sintético, a partir do item real) e testes em `P/tests/unit/test_dominio.py` e `P/tests/unit/test_mes_transferencias.py` per FR-002, SC-003a (missing)
- [X] T056 Fazer o erro de composição de um mês (`RespostaInesperada` levantado por `montar_mes_transferencias` e `montar_mes_beneficios`) dizer o mês e o município, como as falhas de consulta já dizem (`da_parte`), em `P/src/portal_transparencia/servico.py`, com testes de unidade e de integração (tarefa que falha mostra o mês no `erro.detail`) per FR-031, US6 cenário de tarefa (partial)
- [X] T057 Ler as páginas de um mês de transferências em ondas de `consultas_paralelas` (padrão 4) em `P/src/portal_transparencia/fonte_transparencia.py`: cada onda pede as próximas N páginas em paralelo, todas pelo porteiro (limitador e backoff), e o mês acaba na primeira página com menos de 15 itens; as páginas além dela são descartadas e não entram em `meta.consultas`. Testes em `P/tests/unit/test_fonte_transparencia.py` (ordem dos itens, páginas a mais, falha numa página da onda) e atualização das contagens dos testes de integração. Registrar a mudança em "Decisões da implementação" do `research.md` per SC-003b, SC-002 (partial)
- [X] T058 Acrescentar às premissas das transferências e dos benefícios que o mês corrente e o anterior podem estar publicados só em parte (em 2026-12-14, o mês corrente já tinha 15 itens do 1º decêndio), em `P/src/portal_transparencia/dominio.py`, com teste per FR-003, R3 (partial)

## Phase 12: Convergence

- [X] T059 Atualizar as descrições de `contracts/portal-transparencia/openapi.yaml`: na rota de transferências, o custo de um mês (de 1 a 55 consultas vistas na execução real, com as páginas em ondas e até 3 páginas pedidas além do fim, que não entram em `meta.consultas`); e, na descrição geral e em `MesTransferencias.publicado`, que o mês corrente e o anterior podem vir com `publicado: true` e ainda incompletos (premissa `mes-parcial`). Validar o contrato depois per FR-037, FR-003 (partial)

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (fase 1):** sem dependências.
- **Fundação (fase 2):** depende do setup e bloqueia todas as histórias.
- **US1 (fase 3):** depende só da fundação.
- **US2 (fase 4):** depende da US1, porque a série reusa `mes_transferencias` (FR-007).
- **US3 (fase 5):** depende da US2, porque a prioridade só existe com tarefas.
- **US4 (fase 6):** depende da US3, porque a varredura cobre 429 e tarefas.
- **US5 (fase 7):** depende da US3, porque as 11 consultas passam pelo limitador, e da US2, por causa das tarefas de benefícios.
- **US6 (fase 8):** depende da US5, porque testa a falha nas rotas.
- **US7 (fase 9):** depende de todas as histórias anteriores.
- **Fechamento (fase 10):** depende de todas.

### Within Each User Story

- Primeiro os testes, falhando; depois os módulos puros (`dominio.py`, `limitador.py`, `backoff.py`, `tarefas.py`, `programas.py`), o serviço e, por último, a rota.
- Arquivos compartilhados (`dominio.py`, `servico.py` e `api.py`) não são editados em paralelo.

### Parallel Opportunities

- **Setup:** T003 e T004.
- **Fundação:**
  - os testes T005 a T011 são todos [P];
  - T012, T013 e T014 são [P] entre si;
  - T015 a T018 correm em sequência, por dependência de import.
- **Histórias:**
  - US1: T020 e T021;
  - US2: T025 e T026;
  - US3: T030, T031 e T032;
  - US5: T038, T039 e T040;
  - US7: T045 e T046.
- **Fechamento:** T051, T052 e T053.

## Parallel Example: User Story 3

```bash
Task: "T030 [US3] test_limitador.py — janela, classes, prazo, horário"
Task: "T031 [US3] test_backoff.py — jitter, Retry-After, prazo"
Task: "T032 [US3] test_api_fila.py — limite sob carga, prioridade"
```

## Parallel Example: Fundação

```bash
Task: "T007 test_config.py"
Task: "T008 test_chave.py"
Task: "T009 test_dominio.py"
Task: "T010 test_cache.py"
Task: "T011 test_fonte_transparencia.py"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Setup e fundação (T001–T019).
2. US1 (T020–T024): o total de um mês já sai com procedência.
3. **Parar e validar:** `uv run pytest` e um `curl` real em `/v1/municipios/2507507/transferencias/2024-10`.

### Incremental Delivery

Um `/speckit-implement` faz todas as fases em sequência, com um commit e uma sub-issue fechada por tarefa. Ele só para se algo falhar ou se houver decisão do usuário. Depois, o `/speckit-converge` roda até `Converged`, e o PR único é entregue.

### Timebox

São 4 sessões curtas. Se o prazo apertar, a US5 é a primeira a sair: fica registrada no `RESULTS.md` como não feita, e as sub-issues T038 a T042 continuam abertas.

## Board

Issues criadas em 2026-12-13, no projeto 6. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup e fundação (fases 1 e 2) | #115 | T001 #116, T002 #117, T003 #118, T004 #119, T005 #120, T006 #121, T007 #122, T008 #123, T009 #124, T010 #125, T011 #126, T012 #127, T013 #128, T014 #129, T015 #130, T016 #131, T017 #132, T018 #133, T019 #134 |
| US1 | #135 | T020 #136, T021 #137, T022 #138, T023 #139, T024 #140 |
| US2 | #141 | T025 #142, T026 #143, T027 #144, T028 #145, T029 #146 |
| US3 | #147 | T030 #148, T031 #149, T032 #150, T033 #151, T034 #152, T035 #153 |
| US4 | #154 | T036 #155, T037 #156 |
| US5 | #157 | T038 #158, T039 #159, T040 #160, T041 #161, T042 #162 |
| US6 | #163 | T043 #164, T044 #165 |
| US7 | #166 | T045 #167, T046 #168, T047 #169 |
| Fechamento (fase 10) | #170 | T048 #171, T049 #172, T050 #173, T051 #174, T052 #175, T053 #176, T054 #177 |
| Convergência (fase 11) | #170 | T055 #182, T056 #183, T057 #184, T058 #185 |
| Convergência (fase 12) | #170 | T059 #186 |
