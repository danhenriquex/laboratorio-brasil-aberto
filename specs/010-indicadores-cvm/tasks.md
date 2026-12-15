---
description: "Lista de tarefas do E9 — Indicadores de empresas abertas (CVM)"
---

# Tasks: E9 — Indicadores de empresas abertas (CVM)

**Input**: Documentos de design em `specs/010-indicadores-cvm/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/indicadores-cvm/openapi.yaml](../../contracts/indicadores-cvm/openapi.yaml), [quickstart.md](quickstart.md), [sondagem-2026-12-15/](sondagem-2026-12-15/README.md)

**Tests**: incluídos. A constituição (princípio IV) e o FR-032 exigem testes sem rede, o FR-029 pede a conformidade com o contrato, e o SC-003 e o SC-004 pedem casos de referência e paridade. Em cada história:

1. escreva os testes primeiro e confirme que falham;
2. implemente;
3. rode a suíte inteira.

Todo teste de integração valida o corpo da resposta contra o `openapi.yaml`.

**Referência de comportamento**: o código do E6 (`experiments/python/portal-transparencia/`) é a referência executável de problem+json, correlação, relógio, registro, métricas, configuração e validação de contrato. As peças são **copiadas e adaptadas**, nunca importadas. Base, carga, transformações e cliente do E2 são novos.

**Organization**: tarefas agrupadas por história de usuário.

- **Board (projeto 6):** cada fase tem uma issue mãe, e cada tarefa é uma sub-issue nativa dela. A tabela "Board" no fim deste arquivo traz os números.
- **Commits:** um por tarefa, com `Refs #<sub-issue>` na mensagem. Logo depois do commit, feche a sub-issue com `gh issue close <n>`. A issue mãe vai para "In progress" quando a fase começa.
- **PRs:** um PR por história, aberto só quando o usuário aprovar, com `Closes #<mãe>`. As primeiras fases podem ir juntas se já estiverem prontas. Commits de uma história incompleta ficam numa branch própria (`010-indicadores-cvm-usN`), fora do PR aberto.
- **Sem atribuição:** nenhum commit, PR, issue ou comentário leva atribuição ao Claude (`CLAUDE.md`).

**Dados pessoais:** nenhuma tarefa versiona, grava na base ou registra colunas do responsável pela empresa (`RESP`, `*_RESP`, telefone, e-mail, endereço) do cadastro da CVM, nem lê o arquivo `parecer` do DFP (R11).

**Sem juízo de valor:** nenhuma resposta, mensagem ou documento do serviço classifica empresas ou recomenda investimentos (FR-017, Constituição VIII).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode rodar em paralelo (arquivos diferentes, sem dependência pendente)
- **[Story]**: história de usuário da spec (US1 a US7)

## Path Conventions

- **Projeto:** `experiments/python/indicadores-cvm/`, chamado de **`P/`** abaixo.
- **Código:** `P/src/indicadores_cvm/<módulo>.py`. Os testes ficam em `P/tests/unit/`, `P/tests/paridade/` e `P/tests/integration/`.
- **Projeto dbt:** `P/transformacao_dbt/`, chamado de **`DBT/`** abaixo.
- **Fixtures:** `contracts/indicadores-cvm/fixtures-cvm/`, chamado de **`F/`** abaixo.
- **Comandos:**
  - testes: `(cd experiments/python/indicadores-cvm && uv run pytest)`;
  - serviço: `uv run indicadores-cvm` (`--base-exemplo` para subir com as fixtures).
- **Bases nos testes:** `CVM = "https://dados.cvm.gov.br/dados/CIA_ABERTA"` e `E2 = "http://127.0.0.1:8002"`.
- **Arquivos reais da sondagem** (para gerar as fixtures): não versionados. O script de fixtures recebe a pasta por argumento e baixa o que faltar.

### Empresas das fixtures (DFP 2023 e 2024)

| Código | Empresa | Caso |
|---|---|---|
| 009512 | Petrobras | geral, consolidada, não controladores |
| 005410 | WEG | geral, consolidada |
| 022470 | Magazine Luiza | geral, consolidada, não controladores zero, busca por nome |
| 001023 | Banco do Brasil | instituição financeira |
| 016659 | Porto Seguro | holding de seguros com o plano geral |
| 027839 | CPX Distribuidora | linhas idênticas repetidas |
| 024805 | Vivara | escala `UNIDADE` |
| 025496 | Jalles Machado | exercício terminado em março |
| 020478 | PDG Realty | patrimônio líquido negativo |
| 024066 | TCP Terminal de Contêineres de Paranaguá | só individual |
| 015539 | Neoenergia | versão 2 do documento |
| 020524 | (nome do índice) | comparativo de 2024 diferente do `ÚLTIMO` de 2023 (reapresentação) |

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: board, ficha da fonte, projeto `uv`, fixtures e README.

- [X] T001 Puxar as issues do E9, criadas logo depois do `/speckit-tasks` (tabela "Board"). Atribuir a issue mãe de "Setup e fundação" ao usuário e preencher no projeto 6 Status "In progress" e Start date do dia, com `gh project item-edit` (ids de `gh project field-list 6 --owner danhenriquex --format json`). Se algum passo falhar, pare e avise o usuário.
- [X] T002 [P] Escrever `discovery/fichas/cvm-dados-abertos.md` a partir de `discovery/fichas/_TEMPLATE.md`, com o que a sondagem de 2026-12-15 confirmou (endereços, formato, encoding ISO-8859-1, separador `;`, versões, escalas, licença ODbL, periodicidade semanal e diária, dados pessoais no cadastro e no parecer) e as pendências: anos antes de 2021 **[parcial]**, prazo de entrega da DFP **[não verificado]**, API prevista no plano de dados abertos **[não verificado]**. Atualizar a entrada `cvm-dados-abertos` de `discovery/sources.json` (`verification`, `notes`, `docs_url` para a página do conjunto DFP) e conferir que o JSON continua válido (R15).
- [X] T003 Criar o projeto `uv` em `P/`, espelhando o `pyproject.toml` do E6:
  - nome `indicadores-cvm` e `requires-python = ">=3.11"`;
  - dependências `fastapi`, `uvicorn`, `httpx` e `prometheus-client` (mínimos do E6), `duckdb>=2`, `pandas>=3`, `dbt-core>=1.12,<2` e `dbt-duckdb>=1.12,<2`;
  - grupo `dev` com `pytest`, `respx`, `jsonschema`, `pyyaml` e `openapi-spec-validator`;
  - script `indicadores-cvm = "indicadores_cvm.__main__:main"`;
  - build com `hatchling` e pacote `src/indicadores_cvm`;
  - pytest com o marcador `dbt` registrado (os testes marcados rodam por padrão);
  - `P/.gitignore` com `dados/`, `*.duckdb`, `*.log`, `DBT/target/`, `DBT/logs/`.
  
  Rodar `uv sync` e `uv run dbt --version` para confirmar a instalação.
- [X] T004 Escrever `F/gerar_fixtures.py` (executável com `uv run --project P python F/gerar_fixtures.py <pasta-dos-arquivos-reais>`), que baixa para a pasta, se faltarem, `dfp_cia_aberta_2023.zip`, `dfp_cia_aberta_2024.zip` e `cad_cia_aberta.csv`, e grava em `F/`:
  - `dfp_cia_aberta_2023.zip` e `dfp_cia_aberta_2024.zip`: **só as 12 empresas** da tabela acima, só os 7 membros do R5 (índice, BPA, BPP e DRE, `_con` e `_ind`), com o mesmo cabeçalho, ISO-8859-1, `;` e CRLF dos originais, linhas na ordem original;
  - `cad_cia_aberta.csv`: as linhas dessas empresas, com **todas as 47 colunas** (para testar a lista permitida), mas com os valores das colunas de pessoa substituídos por marcadores sintéticos fixos (`RESPONSAVEL-SINTETICO`, `responsavel@exemplo.invalid`, `0000-0000`), para que nenhum dado pessoal real seja versionado;
  - **sintéticos**, derivados do recorte de 2024: `dfp_2024_conta_repetida_valores_diferentes.zip` (a WEG com duas linhas 3.01 `ÚLTIMO` de valores diferentes), `dfp_2024_moeda_dolar.zip` (a Vivara com `MOEDA=DOLAR`), `dfp_2024_corrompido.zip` (os primeiros 1000 bytes do recorte), `dfp_2024_sem_demonstracoes.zip` (a Neoenergia só no índice);
  - `README.md` com a origem (URL, `last-modified` e SHA-256 de cada original e de cada recorte), a data, o motivo de cada empresa, a nota da licença ODbL e o nome da empresa 020524.
  
  Rodar o script e versionar o resultado. Conferir com `grep` que nenhum valor real das colunas de pessoa do cadastro original está em `F/`.
- [X] T005 [P] Criar `P/README.md`: o que o serviço faz, como rodar (`uv run pytest`, `uv run indicadores-cvm --base-exemplo`, a carga real), a configuração `INDICADORES_*` (do `contracts/indicadores-cvm/README.md`), as duas formas de transformar, a relação com o E2 e o aviso da Constituição VIII.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: configuração, entradas, erros, catálogo, leitura dos arquivos da CVM, aplicação com problem+json, correlação e validação de contrato.

**⚠️ CRITICAL**: nenhuma história começa antes desta fase terminar.

### Testes da fundação (escrever primeiro)

- [X] T006 [P] Criar `P/tests/conftest.py`, adaptado do E6:
  - **rede:** o bloqueio de rede externa (autouse), que recusa conexão e resolução fora de `127.0.0.1`, `::1` e `localhost`;
  - **fixtures:** a raiz do repositório (subindo até achar `contracts/indicadores-cvm`), `caminho_fixture(nome)` e `ler_fixture(nome)` lendo de `F/`;
  - **relógio falso:** o `RelogioFalso` do E6 (inicial `2026-12-15T15:00:00.123Z`), com `hoje_sp()`;
  - **pastas:** `pasta_dados(tmp_path)`, uma pasta `INDICADORES_DADOS` vazia por teste;
  - as constantes `CVM` e `E2`.
- [X] T007 [P] Copiar `P/tests/contrato.py` do E6, apontando para `contracts/indicadores-cvm/openapi.yaml`. Criar `P/tests/unit/test_contrato.py` com quatro casos:
  - o contrato é válido;
  - um `ResultadoAno` com `valores.roe` (campo que não existe) é recusado;
  - uma `Empresa` com um campo `email` a mais é recusada (Constituição VII);
  - um `Problema` do tipo `urn:brasil-aberto:problema:carga-em-andamento` com status 409 é aceito.
- [X] T008 [P] Escrever `P/tests/unit/test_config.py`:
  - os padrões do R14: `pandas`, `./dados`, `https://dados.cvm.gov.br/dados/CIA_ABERTA`, `http://127.0.0.1:8002`, `120`, `5`, `86400`, `20`, `127.0.0.1` e `8009`;
  - a leitura de cada `INDICADORES_*`, com as URLs sem barra final;
  - a recusa, com mensagem que cita a variável e o motivo: `TRANSFORMACAO=spark`; `abc`, `0`, `-1`, `NaN`, `inf` nos prazos e na validade; `0`, `21` e `1.5` no intervalo máximo; `ftp://x` nas URLs; `abc` e `99999` na porta. Todo valor não finito é recusado (ADR 0001).
- [X] T009 [P] Escrever `P/tests/unit/test_entradas.py` com as regras do data-model, citadas literalmente:
  - `codigo_cvm`: "1 a 6 dígitos; normalizado com zeros à esquerda para 6 (`9512` → `009512`)"; recusa `abc`, `1234567`, `-1` e vazio;
  - `inicio`, `fim`: "inteiros de 2010 até o ano corrente; `inicio ≤ fim`; `fim − inicio + 1 ≤ INDICADORES_INTERVALO_MAX_ANOS` (20). Sem `inicio`: `fim − 4`. Sem `fim`: o último ano carregado" (com o relógio falso em 2026: `2027` e `2009` recusados; `2005..2024` recusado com o limite no detalhe);
  - `busca`: "2 a 100 caracteres"; `cnpj`: "14 dígitos, com ou sem `.`, `/` e `-`" (`47.960.950/0001-21` → `47960950000121`); `busca` e `cnpj` juntos, ou nenhum, são recusados;
  - `pagina ≥ 1`; `itens` "de 1 a 100, padrão 20";
  - `anos` da carga: "lista de 1 a 20 anos distintos, de 2010 até o ano corrente"; repetidos são recusados;
  - toda recusa traz `erros` com o campo e a mensagem.
- [X] T010 [P] Escrever `P/tests/unit/test_catalogo.py`:
  - 13 valores-base e 6 indicadores, com os ids do contrato, as contas do R7 (por exemplo `divida_bruta` = `BPP 2.01.04 + 2.02.01`) e as fórmulas e condições de vazio do R9;
  - as unidades: `%` para `margem_liquida`, `roe`, `crescimento_receita` e `crescimento_lucro`; `razao` para `divida_liquida_sobre_pl` e `liquidez_corrente`;
  - as premissas com ids estáveis: `consolidada-quando-existe`, `versao-mais-recente`, `comparativo-do-mesmo-documento`, `formato-financeiro`, `arredondamento-na-resposta`, `ano-possivelmente-incompleto` e `sem-juizo-de-valor`;
  - os motivos do catálogo são exatamente o enum `Motivo` do contrato;
  - nenhum texto do catálogo contém as palavras proibidas do FR-017 (lista em `P/tests/palavras_proibidas.py`: "bom", "boa", "ruim", "atrativ", "recomend", "compr", "vend", "barat", "car[ao]", "excelente", "fraco", "forte", "acima do esperado", "abaixo do esperado").
- [X] T011 [P] Escrever `P/tests/unit/test_fonte_cvm.py` (com `respx` sobre `CVM`):
  - **download:** grava o zip em `dados/arquivos/dfp_cia_aberta_2024.zip` por um nome temporário renomeado no fim; devolve `etag`, `last-modified` (como instante UTC), SHA-256 e `coletado_em`;
  - **tamanho diferente do `content-length`** e **zip corrompido** (`dfp_2024_corrompido.zip`): `RespostaInesperada`, sem arquivo final gravado;
  - **404:** `AnoNaoPublicado`, sem nova tentativa;
  - **5xx e falha de conexão:** três tentativas, com esperas de 2 e 4 s pelo sono falso, e então `FonteIndisponivel`;
  - **prazo:** `FonteLenta`;
  - **extração:** só os 7 membros vão para `dados/brutos/2024/{sha256}/`; o `parecer` e os outros não são extraídos;
  - **cadastro:** `baixar_cadastro()` grava `dados/arquivos/cad_cia_aberta.csv`.

### Implementação da fundação

- [X] T012 [P] Implementar `P/src/indicadores_cvm/config.py` (`Configuracao` a partir de `INDICADORES_*`, adaptado do E6). Os testes do T008 passam.
- [X] T013 [P] Implementar `P/src/indicadores_cvm/erros.py` (`EntradaInvalida` com `erros`, `NaoEncontrado`, `AnoNaoCarregado` com `anos`, `CargaEmAndamento` com o id, `FonteIndisponivel`, `FonteLenta`, `RespostaInesperada`, `AnoNaoPublicado`) e `P/src/indicadores_cvm/entradas.py`. Os testes do T009 passam.
- [X] T014 [P] Implementar `P/src/indicadores_cvm/catalogo.py`: a fonte única dos valores, indicadores, premissas e motivos, usada pelas duas transformações (nomes de coluna), pelas respostas e pelo `/v1/indicadores`. Os testes do T010 passam.
- [X] T015 Implementar `P/src/indicadores_cvm/fonte_cvm.py`: `baixar_ano(ano)`, `baixar_cadastro()` e `extrair(zip, ano, sha256)`, com httpx em fluxo, prazo, novas tentativas e validação do zip (R5). Os testes do T011 passam.
- [X] T016 Implementar `P/src/indicadores_cvm/api.py` (fábrica `criar_app(config, servico, relogio)`) com problem+json para os erros do T013, correlação (`X-Correlation-Id` recebido ou gerado), 404 para rota inexistente, `GET /health` (`{"status": "ok", "base_carregada": false}` por enquanto) e `P/src/indicadores_cvm/registro.py` (JSON por linha, evento `pedido`), copiados e adaptados do E6. Criar `P/src/indicadores_cvm/__main__.py` (uvicorn com a configuração). Teste em `P/tests/integration/test_api_base.py`: `/health`, correlação ecoada e gerada, 404 de rota em problem+json, tudo validado contra o contrato.

**Checkpoint**: a fundação passa; nenhuma rota de dados ainda.

---

## Phase 3: User Story 1 - Indicadores anuais de uma empresa (Priority: P1) 🎯 MVP

**Goal**: `GET /v1/empresas/{codigo_cvm}/indicadores` e `GET /v1/indicadores`, a partir de uma base construída pela forma `pandas` com as fixtures.

**Independent Test**: construir a base com as fixtures de 2023 e 2024, pedir os indicadores de cada empresa e conferir os valores contra o cálculo à mão, as fórmulas, os motivos, a versão e a procedência.

### Testes da US1

- [X] T017 [P] [US1] Escrever `P/tests/unit/test_transformacao_pandas.py` para `transformar(brutos_por_ano, cadastro, destino)` em `transformacao/pandas_.py`, lendo as tabelas finais do arquivo DuckDB produzido. Os valores esperados são escritos à mão a partir das linhas das fixtures, com a conta no comentário (SC-003), nunca gerados pelo código:
  - **Petrobras 2024** (consolidada, `MIL`): `receita_liquida` `490829000000.00`, `lucro_liquido` `37009000000.00`, `lucro_controladores` `36606000000.00`, `patrimonio_liquido` `367514000000.00`, `patrimonio_controladores` `366006000000.00` (2.03 − 2.03.09), `divida_bruta` `373467000000.00` (68783000 + 304684000 mil), `caixa` `46651000000.00`; `margem_liquida` = 37009000 / 490829000; `roe` com o patrimônio dos controladores médio entre o `PENÚLTIMO` e o `ÚLTIMO` do mesmo documento; `divida_liquida_sobre_pl` e `liquidez_corrente` pelas fórmulas do R9;
  - **WEG** e **Magazine Luiza 2024**: os valores-base do T017 conferidos com a sondagem (WEG receita `37986941000.00`; Magalu receita `38038068000.00`, não controladores 0, então os dois patrimônios são iguais);
  - **Banco do Brasil**: `formato` `instituicao_financeira`; só `ativo_total`, `lucro_liquido` e `lucro_controladores` preenchidos; todos os outros valores e indicadores nulos com `nao-se-aplica-ao-formato` em `motivos`;
  - **Porto Seguro**: `formato` `geral` (plano geral, apesar do setor);
  - **CPX**: as linhas repetidas contam uma vez (receita 2024 `2391950000.00`);
  - **Vivara**: escala `UNIDADE`, valores sem multiplicar, `escala_original` `UNIDADE`;
  - **Jalles Machado**: ano 2024 com `data_fim_exercicio` `2024-03-31`;
  - **PDG Realty**: `roe` e `divida_liquida_sobre_pl` nulos com `denominador-zero-ou-negativo`;
  - **TCP**: `demonstracao` `individual`; `lucro_controladores` = `lucro_liquido` e `patrimonio_controladores` = `patrimonio_liquido`;
  - **Neoenergia**: `versao` 2 em `documentos`;
  - **020524**: o crescimento da receita de 2024 usa o `PENÚLTIMO` do documento de 2024, e não o `ÚLTIMO` de 2023 (os dois diferem);
  - **sintéticos:** `conta_repetida_valores_diferentes` → `fora_do_padrao` com `conta-repetida-com-valores-diferentes` e nenhuma linha em `resultados`; `moeda_dolar` → `moeda-diferente-do-real`; `sem_demonstracoes` → `sem-demonstracoes`;
  - **invariantes:** toda coluna nula de `resultados` tem uma linha em `motivos`; nenhuma coluna de `empresas` vem das colunas de pessoa do cadastro (procurar `RESPONSAVEL-SINTETICO` e `exemplo.invalid` em todas as tabelas); `nomes_anteriores` traz os `DENOM_CIA` distintos de cada empresa; `arquivos` tem um por ano.
- [X] T018 [P] [US1] Escrever `P/tests/unit/test_respostas.py` para `respostas.py`:
  - **arredondamento:** razão `0.0754` → `"7.54"` em `%`; `0.075449999` → `"7.54"`; `0.075450000` → `"7.55"` (meio para cima, a partir de `Decimal(repr(x))`); razão `1.765` → `"1.77"`; negativo `-0.12345` → `"-12.35"`;
  - **dinheiro:** `Decimal("490829000000")` → `"490829000000.00"`;
  - **situações:** item `entregue` com `valores` e `indicadores` completos (cada um com `motivo` e `premissas`); `nao_entregue` (ano na base, empresa sem documento); `nao_carregado`; `fora_do_padrao` com o `motivo` e `valores: {}`;
  - **possivelmente incompleto (R12):** com o relógio em `2026-12-15`, 2026 é `true` e 2025 é `false`; com o relógio em `2026-05-31`, 2025 é `true`;
  - **premissas** da resposta = as do catálogo;
  - **procedência:** `meta.coletado_em` é a coleta mais antiga entre os anos usados, e `meta.arquivos` lista os anos usados.
- [X] T019 [P] [US1] Escrever `P/tests/integration/test_api_indicadores.py`, com a base de fixtures construída uma vez por sessão (fixture `base_fixtures` no `conftest.py`, pela forma `pandas`):
  - Petrobras `inicio=2023&fim=2024`: 200, dois itens em ordem, valores do T017, `documento` com `versao`, `data_entrega`, `demonstracao` e `link`, `meta` completo;
  - `9512` e `009512` dão a mesma resposta;
  - `inicio=2020&fim=2024`: 2020 a 2022 `nao_carregado`, 2023 e 2024 com dados;
  - `inicio=2015&fim=2016`: 404 `ano-nao-carregado` com `anos: [2015, 2016]`;
  - sem `inicio` nem `fim`: de 2020 a 2024 (último carregado − 4);
  - empresa inexistente `999999`: 404 `nao-encontrado`;
  - entradas inválidas (T009) dão 400 sem abrir a base;
  - `GET /v1/indicadores`: o catálogo, sem abrir a base (base ausente também responde 200);
  - `/health` com a base: `base_carregada: true`;
  - nenhuma resposta contém as palavras do `palavras_proibidas.py`.

### Implementação da US1

- [X] T020 [US1] Criar `P/src/indicadores_cvm/transformacao/__init__.py` com a interface comum `transformar(brutos: dict[int, Path], cadastro: Path, destino: Path) -> list[Verificacao]` e a escolha da forma por configuração, e implementar `P/src/indicadores_cvm/transformacao/pandas_.py`: leitura dos 7 CSVs com `encoding="latin1"`, `sep=";"`, tudo como texto; o cadastro com `usecols` da lista permitida do R11; escolha do documento (maior `DT_REFER`, depois maior `VERSAO`), da demonstração, do formato (R8), das contas (R7), da escala e das repetições; indicadores em `float` na ordem das fórmulas do R9; escrita das tabelas finais do data-model no `destino` com os tipos exatos (`DECIMAL(38,2)`, `DOUBLE`, `VARCHAR(6)`). Por enquanto devolve lista vazia de verificações (US2). Os testes do T017 passam.
- [X] T021 [US1] Implementar a leitura em `P/src/indicadores_cvm/base.py`: `Base.abrir(caminho)` só leitura, `resultados(codigo, inicio, fim)`, `documentos(...)`, `empresa(codigo)`, `anos_carregados()` e `arquivos(anos)`, com SQL parametrizado. Uma base ausente responde `anos_carregados() == []`.
- [X] T022 [US1] Implementar `P/src/indicadores_cvm/respostas.py` e `servico.py` (`Servico(base, config, relogio)` com `indicadores(codigo, inicio, fim)` e `catalogo()`, sem importar FastAPI). Os testes do T018 passam.
- [X] T023 [US1] Acrescentar a `api.py` as rotas `GET /v1/empresas/{codigo_cvm}/indicadores` e `GET /v1/indicadores`, e o `/health` com `base_carregada`. Acrescentar ao `conftest.py` a fixture de sessão `base_fixtures`. Os testes do T019 passam.

**Checkpoint**: a US1 funciona sozinha com a base de fixtures (MVP).

---

## Phase 4: User Story 2 - Carregar e atualizar os anos da CVM (Priority: P1)

**Goal**: `POST /v1/cargas`, `GET /v1/cargas/{id}` e `GET /v1/base`: carga em segundo plano, verificações nos dados e troca atômica da base.

**Independent Test**: com a CVM simulada servindo as fixtures, carregar 2023 e 2024, consultar o estado, carregar de novo (inalterada), carregar uma versão nova de 2024 e conferir a troca; simular uma falha e conferir que a base anterior continua.

### Testes da US2

- [X] T024 [P] [US2] Escrever `P/tests/unit/test_verificacoes.py` para `transformacao/verificacoes.py`, sobre a base de fixtures e sobre bases adulteradas por SQL:
  - erros (abortam a troca): `resultados_unicos` (empresa e ano únicos), `documentos_unicos`, `motivo_para_cada_nulo`, `empresas_sem_colunas_de_pessoa`;
  - avisos (só registram): `contas_obrigatorias_geral` (receita, lucro, patrimônio e ativo presentes no formato geral), `roe_plausivel` (`|roe| ≤ 10`), `liquidez_plausivel` (`≤ 100`), `margem_plausivel` (`|margem| ≤ 10`);
  - cada verificação devolve `{teste, severidade, falhas}`; a base de fixtures tem 0 falhas de erro e a contagem exata de avisos, escrita no teste.
- [X] T025 [P] [US2] Escrever `P/tests/unit/test_cargas.py` para `cargas.py` e a troca em `base.py`, com a fonte e a transformação reais sobre as fixtures (respx na `CVM`):
  - estados `na_fila → baixando → transformando → verificando → concluida`, com o tempo de cada etapa;
  - `por_ano` com `atualizado`, o SHA-256 e a `data_arquivo`;
  - uma segunda carga com os mesmos zips termina `inalterada`, sem transformar (contar as chamadas da transformação) e em menos de 10 s (SC-005);
  - uma versão nova de 2024 (zip com a receita da WEG mudada) troca a base: só esse valor muda;
  - um ano com 404 fica `nao_publicado`, e a carga dos outros anos segue;
  - **falhas que preservam a base:** zip corrompido, verificação de erro com falha (base adulterada pela transformação simulada) e exceção na transformação: estado `falhou` com o `erro.tipo` certo, e `Base` continua apontando para o arquivo anterior;
  - **troca:** um pedido em curso na base antiga termina nela; o arquivo antigo só é fechado depois; ficam as duas últimas bases no disco;
  - **uma por vez:** uma carga com os mesmos anos devolve a carga em curso; com outros anos, `CargaEmAndamento`;
  - `possivelmente_incompleto` em `arquivos` para o ano corrente (relógio falso).
- [X] T026 [P] [US2] Escrever `P/tests/integration/test_api_cargas.py`:
  - `POST /v1/cargas {"anos": [2023, 2024]}`: 202 com `Location` e a carga; `GET` no `Location` até `concluida`;
  - o mesmo `POST` durante a carga: 200 com a mesma carga; outro conjunto de anos: 409 `carga-em-andamento` com `Location`;
  - entradas inválidas: 400 (`[]`, `[2009]`, `[2024, 2024]`, 21 anos, `anos` ausente);
  - `GET /v1/cargas/<uuid desconhecido>`: 404; id mal formado: 400;
  - `GET /v1/base`: base vazia com `anos: []`; depois da carga, os anos, o SHA-256, a data do arquivo, `transformacao: pandas`, as verificações e a `ultima_carga`;
  - **consulta durante a carga** (transformação simulada lenta): `GET /v1/empresas/9512/indicadores` responde com a base anterior até a troca.

### Implementação da US2

- [X] T027 [US2] Implementar `P/src/indicadores_cvm/transformacao/verificacoes.py` (as verificações como SQL sobre a base nova, usadas pela forma `pandas`) e ligá-las ao fim de `pandas_.py`, gravando a tabela `verificacoes`. Os testes do T024 passam.
- [X] T028 [US2] Acrescentar a `base.py` a troca atômica (ponteiro `dados/base/atual` com `os.replace`, contador de pedidos por base, fechamento da anterior quando o contador zera, limpeza das mais velhas) e implementar `P/src/indicadores_cvm/cargas.py` (`GerenciadorCargas` com uma carga por vez, estados e etapas do data-model, download e extração pela `fonte_cvm`, reconstrução da base inteira num arquivo novo com todos os anos já carregados mais os novos, verificações, troca; o trabalho pesado em `asyncio.to_thread`; últimas 20 cargas em memória). Os testes do T025 passam.
- [X] T029 [US2] Acrescentar a `servico.py` e `api.py` as rotas `POST /v1/cargas`, `GET /v1/cargas/{id}` e `GET /v1/base`, e a opção `--base-exemplo` em `__main__.py` (carrega as fixtures sem rede numa pasta temporária, pela mesma carga, com a fonte apontando para os arquivos locais). Registrar o evento `carga` no `registro.py`. Os testes do T026 passam.

**Checkpoint**: a base é carregada e atualizada pelo próprio serviço.

---

## Phase 5: User Story 3 - Comparar com a Selic e o IPCA (Priority: P2)

**Goal**: `comparar=true` traz a Selic e o IPCA de cada ano fechado e o crescimento real, pelo serviço do E2.

**Independent Test**: com o E2 simulado, pedir os indicadores com a comparação e conferir a Selic, o IPCA, o crescimento real calculado à mão e o comportamento com o E2 fora.

### Testes da US3

- [X] T030 [P] [US3] Acrescentar a série SGS **4390** ("Taxa de juros - Selic acumulada no mês", % a.m., mensal) ao catálogo do E2 em `experiments/python/series-bcb/src/series_bcb/catalogo.py`, com a fixture real de 2024 em `contracts/series-bcb/fixtures-bcb/` (12 observações, de `0.97` a `0.93`) e o teste correspondente no E2; atualizar a lista de códigos nas descrições de `contracts/series-bcb/openapi.yaml`. Rodar a suíte do E2 inteira (R10).
- [X] T031 [P] [US3] Escrever `P/tests/unit/test_cliente_e2.py` (respx sobre `E2`, respostas no formato do contrato do E2):
  - `series_do_intervalo(2020, 2025)` faz **duas** consultas (`/v1/series/4390/observacoes` e `/v1/series/13522/observacoes`, com `inicio` e `fim`), repassando o `X-Correlation-Id`;
  - Selic de 2024 composta das 12 observações reais: `10.888126...`% (`∏(1 + x/100) − 1`); IPCA de 2024 = observação de dezembro da 13522, `4.83`;
  - ano com menos de 12 observações da 4390 ou sem dezembro da 13522: `ano-nao-fechado`;
  - cópia por 24 h (segunda chamada sem consulta); duas chamadas simultâneas, uma consulta;
  - E2 com 502, conexão recusada ou prazo: com cópia vencida, a cópia com `desatualizado: true`; sem cópia, `e2-indisponivel`;
  - resposta fora do contrato do E2: `e2-indisponivel` (registrado), nunca um valor adivinhado.
- [X] T032 [P] [US3] Escrever `P/tests/integration/test_api_comparacao.py`:
  - Magazine Luiza `inicio=2023&fim=2024&comparar=true`: 2024 com `selic_ano` `"10.89"`, `ipca_ano` `"4.83"` e `crescimento_real_receita` = `(1 + crescimento_receita) / 1.0483 − 1`, calculado à mão no teste a partir das linhas da fixture; `meta` do E2 com as duas séries;
  - um ano com crescimento nominal nulo (base negativa): `crescimento_real_*` nulo;
  - o ano corrente (fixture de ano corrente montada no teste): `comparacao: null` com `ano-nao-fechado`;
  - sem `comparar`: `comparacao: null` com `nao-pedida`, e nenhuma consulta ao E2;
  - E2 fora: 200, indicadores completos, `comparacao: null` com `e2-indisponivel` (SC-008);
  - nenhuma resposta contém as palavras do `palavras_proibidas.py` (FR-017).

### Implementação da US3

- [X] T033 [US3] Implementar `P/src/indicadores_cvm/cliente_e2.py` (httpx assíncrono, prazo, cópia com validade e consulta única por chave, como o cache do E6). Os testes do T031 passam.
- [X] T034 [US3] Acrescentar a comparação a `servico.py` e `respostas.py` e o parâmetro `comparar` à rota. Os testes do T032 passam.

**Checkpoint**: a pergunta-guia é respondida num pedido (SC-001).

---

## Phase 6: User Story 4 - Encontrar a empresa (Priority: P2)

**Goal**: `GET /v1/empresas` (busca por nome ou CNPJ, paginada) e `GET /v1/empresas/{codigo_cvm}`.

**Independent Test**: com a base de fixtures, procurar por parte do nome (com e sem acento e maiúsculas) e por CNPJ com e sem pontuação.

- [X] T035 [P] [US4] Escrever `P/tests/integration/test_api_empresas.py`:
  - `busca=magazine`, `busca=MAGAZINE` e `busca=magazíne`: a Magazine Luiza;
  - `busca=petro`: a Petrobras; `busca=xyzxyz`: lista vazia, 200;
  - um nome anterior (um `DENOM_CIA` antigo de uma empresa das fixtures, escolhido no T004 e citado no README de `F/`) encontra a empresa, com o nome atual na resposta;
  - `cnpj=47.960.950/0001-21` e `cnpj=47960950000121`: a mesma empresa;
  - paginação: `itens=2` com `paginacao {pagina, itens, total, paginas}` corretos; `pagina` além do fim: lista vazia;
  - `busca` e `cnpj` juntos, nenhum dos dois, `busca=a`: 400;
  - `GET /v1/empresas/20478`: a PDG Realty com `nomes_anteriores`, `situacao`, `setor` e `anos: [2023, 2024]`; `999999`: 404;
  - nenhuma resposta tem campos do responsável (o contrato recusa campos a mais).
- [X] T036 [US4] Implementar as consultas de busca em `base.py` (pela coluna `busca`, com o termo sem acentos e em minúsculas, e `LIMIT`/`OFFSET`), os casos de uso em `servico.py` e as rotas em `api.py`. Os testes do T035 passam.

**Checkpoint**: o consumidor acha a empresa pelo nome.

---

## Phase 7: User Story 5 - Comparar as duas formas de transformar (Priority: P2)

**Goal**: a forma `dbt` produz a mesma base que a `pandas`, e as medições respondem à segunda pergunta do experimento.

**Independent Test**: carregar as fixtures com as duas formas e comparar todas as tabelas finais, bit a bit.

### Testes da US5

- [X] T037 [P] [US5] Escrever `P/tests/paridade/test_paridade.py` (marcado `dbt`): constrói a base das fixtures com cada forma e compara as tabelas `empresas`, `nomes_anteriores`, `documentos`, `resultados`, `motivos`, `premissas_aplicadas`, `arquivos` e `verificacoes`, ordenadas pela chave, com igualdade exata (os `DOUBLE` comparados por `struct.pack("<d", x)`, os `DECIMAL` como `Decimal`, os nulos como nulos). Em caso de diferença, a mensagem mostra a tabela, a chave, a coluna e os dois valores (SC-004). Também compara os sintéticos (`conta_repetida_valores_diferentes`, `moeda_dolar`, `sem_demonstracoes`).
- [X] T038 [P] [US5] Escrever `P/tests/unit/test_transformacao_dbt.py` (marcado `dbt`):
  - o `dbt build` roda em subprocesso, com `DBT_SEND_ANONYMOUS_USAGE_STATS=false`, `--project-dir DBT/`, `--profiles-dir DBT/` e os caminhos dos CSVs e da base por `--vars`;
  - as verificações vêm do `target/run_results.json` (teste, severidade `error`/`warn` → `erro`/`aviso`, falhas) e são gravadas na tabela `verificacoes` com os mesmos nomes do T024;
  - um modelo quebrado (projeto dbt copiado para `tmp_path` com um SQL inválido) faz a transformação falhar com `transformacao-falhou` e o fim do log do dbt no detalhe, sem deixar arquivo de base;
  - o serviço consegue abrir a base só leitura logo depois do subprocesso (a lição do R4).

### Implementação da US5

- [X] T039 [US5] Criar o projeto dbt em `DBT/`:
  - `dbt_project.yml` e `profiles.yml` (DuckDB, `path` pela variável `destino`, 4 threads);
  - `models/staging/`: `stg_documentos`, `stg_contas` (os 6 CSVs de demonstração, com a origem `con`/`ind`) e `stg_cadastro` (só as colunas permitidas), com `read_csv(..., encoding='latin-1', delim=';', header=true, all_varchar=true)` sobre os caminhos das variáveis;
  - `models/intermediate/`: escolha do documento, da demonstração e do formato, escala, repetições;
  - `models/marts/`: as tabelas finais do data-model, com os mesmos nomes, colunas, tipos e ordem das operações dos indicadores do R9;
  - `models/marts/schema.yml` com os testes genéricos e `tests/` com os singulares, com os nomes e severidades do T024.
- [X] T040 [US5] Implementar `P/src/indicadores_cvm/transformacao/dbt_.py` (subprocesso com o executável `dbt` do ambiente, leitura do `run_results.json`, gravação de `verificacoes`) e ligar `INDICADORES_TRANSFORMACAO=dbt`. Os testes do T037 e do T038 passam, e a suíte de integração passa também com `INDICADORES_TRANSFORMACAO=dbt` (parametrizar a fixture `base_fixtures` pelas duas formas).
- [X] T041 [US5] Escrever `P/scripts/medir_transformacoes.py` (R16): `--anos 2023-2024` ou `2010-2025`, `--repeticoes N`, `--dados <pasta>`; baixa os anos que faltarem, constrói a base com cada forma, mede o tempo por etapa e a memória máxima (`resource.getrusage`, `RUSAGE_SELF` para o pandas e `RUSAGE_CHILDREN` para o dbt), compara as duas bases como o T037 e grava um JSON com os resultados e as linhas de código das regras (SQL e YAML em `DBT/`; Python em `pandas_.py` e `verificacoes.py`, sem comentários nem linhas vazias). Testar com as fixtures em `P/tests/unit/test_medir.py` (uma repetição, JSON com as chaves esperadas).
- [X] T042 [US5] Acrescentar o indicador novo **margem bruta** (`DRE 3.03 / DRE 3.01`, `%`, vazio com receita ausente ou ≤ 0; conferir antes, nas fixtures, que 3.03 é "Resultado Bruto" no plano geral) às duas formas, ao `catalogo.py`, às respostas e ao contrato (`ResultadoAno.indicadores`), com o valor esperado à mão para a WEG 2024 no T017 e na paridade. Anotar em `specs/010-indicadores-cvm/medicoes-transformacoes.md` o tempo gasto e os arquivos tocados em cada forma (US5 cenário 3).

**Checkpoint**: as duas formas são intercambiáveis e medidas.

---

## Phase 8: User Story 6 - Comportamento previsível quando algo falha (Priority: P2)

**Goal**: cada falha tem o tipo de erro ou o aviso certo, sem número adivinhado.

**Independent Test**: com fixtures fora do padrão e com a CVM e o E2 simulados falhando, conferir o erro ou o aviso de cada caso.

- [X] T043 [P] [US6] Escrever `P/tests/integration/test_api_falhas.py`, parametrizado pelas duas formas:
  - `fora_do_padrao` na resposta para os três sintéticos, com o `motivo` e `valores: {}`;
  - a escala `MIL` convertida sem perda (um valor com 10 casas decimais na fixture sintética, `123.4560000000` mil → `"123456.00"`);
  - carga com a CVM fora (conexão recusada em todas as tentativas): `falhou` com `fonte-indisponivel`, e as consultas seguem na base anterior;
  - carga com a CVM lenta: `falhou` com `fonte-lenta`;
  - E2 lento com `comparar=true`: indicadores dentro do prazo do E2 mais uma margem, comparação nula;
  - a mensagem de nenhum erro contém caminho de arquivo, SQL ou corpo bruto da CVM (FR-026).
- [X] T044 [US6] Corrigir o que o T043 encontrar em `servico.py`, `respostas.py`, `cargas.py` e nas duas transformações. Registrar em "Decisões da implementação" do `research.md` qualquer decisão nova. Os testes do T043 passam.

**Checkpoint**: falhas previsíveis em todas as rotas.

---

## Phase 9: User Story 7 - Saber se o serviço está saudável e como está sendo usado (Priority: P3)

**Goal**: métricas `indicadores_cvm_*`, registro por pedido e por carga, correlação.

**Independent Test**: fazer pedidos e uma carga, consultar `/metrics` e o registro.

- [X] T045 [P] [US7] Escrever `P/tests/integration/test_api_operacao.py`:
  - depois de pedidos com acerto, um 404 e um 400, `/metrics` traz `indicadores_cvm_pedidos_total` por rota (modelo da rota) e status, e `indicadores_cvm_pedido_segundos`;
  - depois de uma carga concluída e de uma inalterada, `indicadores_cvm_cargas_total{resultado,transformacao}`, `indicadores_cvm_carga_etapa_segundos` com as 4 etapas, `indicadores_cvm_anos_carregados` = 2 e `indicadores_cvm_verificacao_falhas{teste}`;
  - com `comparar=true`, `indicadores_cvm_e2_consultas_total` e `indicadores_cvm_e2_copia_total`;
  - o registro (caplog) tem um evento `pedido` por pedido, com o `correlacao_id`, a rota, o status e a duração, sem IP; e um evento `carga` com as etapas, a forma e as verificações;
  - o `X-Correlation-Id` recebido vai ao E2.
- [X] T046 [US7] Implementar `P/src/indicadores_cvm/metricas.py` (registro próprio, como o E6) e a rota `GET /metrics`; ligar as métricas na API, nas cargas e no cliente do E2. Os testes do T045 passam.

**Checkpoint**: todas as histórias funcionam.

---

## Phase 10: Polish & Cross-Cutting Concerns (fechamento)

**Purpose**: execução real, medições, documentação e registro do experimento.

- [X] T047 Rodar a suíte inteira com a rede bloqueada e confirmar que passa (SC-009), três vezes seguidas, sem falhas intermitentes. Rodar `validar_contrato()`, `uvx --from openapi-spec-validator openapi-spec-validator contracts/indicadores-cvm/openapi.yaml` e `uv run python -m compileall -q P/src`. Conferir com `grep` que nenhum valor real das colunas de pessoa do cadastro está em arquivo versionado ou novo.
- [X] T048 Execução real, seguindo os passos 2, 4 e 5 do `quickstart.md`, com o registro em `P/servico.log` (ignorado). Registrar em `specs/010-indicadores-cvm/verificacao-real-AAAA-MM-DD.md` cada pedido e cada carga, com status, tempo e etapas:
  - carga real de 2010 a 2025 com a forma `pandas`, e depois com a `dbt` (SC-005);
  - **SC-002:** receita, lucro e patrimônio de 5 empresas não financeiras de setores diferentes, 3 anos cada, contra o documento entregue à CVM (`documento.link`). Se o documento não puder ser lido por script, pedir ao usuário para conferir os valores na página da CVM e anotar quem conferiu;
  - **SC-001:** um pedido com `comparar=true` de 2015 a 2025, com o E2 no ar e a série 4390 no catálogo;
  - **SC-008:** o mesmo pedido com o E2 desligado.
- [X] T049 Medir, no mesmo arquivo:
  - `scripts/medir_transformacoes.py --anos 2010-2025 --repeticoes 3` (tempo por etapa, memória máxima, linhas de código, paridade da carga real: SC-004 e US5);
  - o p95 de 200 pedidos de indicadores de uma empresa em 10 anos, sem o E2 (SC-006, meta < 500 ms);
  - a carga inalterada (SC-005, meta < 10 s);
  - o tempo do clone limpo à primeira resposta com `--base-exemplo` (SC-010, meta < 5 min).
- [X] T050 [P] Criar `specs/010-indicadores-cvm/RESULTS.md` a partir de `docs/templates/RESULTS.md`, com:
  - a resposta às duas perguntas do experimento e os critérios SC-001 a SC-010 com o resultado medido;
  - **a comparação das duas formas:** tempo, memória, código, testes nos dados contra testes de código (o que cada um pegou), esforço do indicador novo, e a conclusão de qual forma o produto deve usar e por quê, sem declarar vencedor antes das medições;
  - o que a fonte ensinou: versões que somem, reapresentação pelo comparativo, linhas repetidas, escalas misturadas, plano de contas dos bancos, dados pessoais no cadastro;
  - as pendências ([parcial] e [não verificado]) e os próximos passos (dbt v2, indicadores de bancos, ITR);
  - o checklist de conclusão da constituição.
- [X] T051 [P] Registrar as decisões:
  - nova ADR em `docs/adr/0005-transformacao-de-dados-no-produto.md` (modelo `0000-template.md`) com a conclusão da comparação, como insumo da fase de arquitetura (ADR 0004);
  - `docs/system-design.md`, em "Diário por experimento": a lição do E9 (ETL com carga em segundo plano, troca atômica da base, arquivo como fonte, testes nos dados, transformação declarativa contra imperativa), ligada ao produto;
  - `docs/adr/0001-convencoes-comuns-de-api.md`, seção "Uso no E9": `ano-nao-carregado` e `carga-em-andamento` (409 com `Location`), a carga como trabalho assíncrono (202), o `meta.arquivos` no lugar de `consultas`, indicadores como texto com 2 casas.
- [X] T052 [P] Atualizar:
  - `docs/roteiro.md`: E9 concluído, com o link para o `RESULTS.md`; a pergunta 6 ("Como esta empresa aberta se saiu nos últimos anos, comparada com a Selic e a inflação?") na lista de perguntas; a ideia em aberto do dbt com DuckDB marcada como respondida pelo E9;
  - `discovery/fichas/cvm-dados-abertos.md` e a entrada em `discovery/sources.json` com o que a execução real mostrou, e "Última verificação" atualizada.
- [X] T053 Rodar o `/speckit-converge` até `Converged`. Depois:
  - fechar as sub-issues restantes e conferir que cada issue mãe está com todas as sub-issues fechadas;
  - entregar ao usuário o título e a descrição do PR do fechamento para a `develop`, com `Closes #<mãe>`, **sem nenhuma atribuição ao Claude**;
  - fazer o push e abrir o PR só quando o usuário pedir.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (fase 1):** sem dependências. O T004 depende do T003 (o script roda no ambiente do projeto).
- **Fundação (fase 2):** depende do setup e bloqueia todas as histórias.
- **US1 (fase 3):** depende só da fundação.
- **US2 (fase 4):** depende da US1 (a carga chama a transformação e troca a base que a US1 lê).
- **US3 (fase 5):** depende da US1. O T030 (E2) não depende de nada do E9 e pode ser feito a qualquer momento.
- **US4 (fase 6):** depende da US1.
- **US5 (fase 7):** depende da US2 (as verificações e a carga) e da US4 (a paridade cobre todas as tabelas).
- **US6 (fase 8):** depende da US5 (os testes são parametrizados pelas duas formas) e da US3.
- **US7 (fase 9):** depende de todas as histórias anteriores.
- **Fechamento (fase 10):** depende de todas.

### Within Each User Story

- Primeiro os testes, falhando; depois as peças puras (`transformacao/`, `respostas.py`, `catalogo.py`), a base, o serviço e, por último, a rota.
- Arquivos compartilhados (`servico.py`, `respostas.py`, `base.py` e `api.py`) não são editados em paralelo.

### Parallel Opportunities

- **Setup:** T002 e T005.
- **Fundação:** os testes T006 a T011 são todos [P]; T012, T013 e T014 são [P] entre si; T015 e T016 em sequência.
- **Histórias:**
  - US1: T017, T018 e T019;
  - US2: T024, T025 e T026;
  - US3: T030, T031 e T032;
  - US5: T037 e T038;
  - depois da US1, a US3 e a US4 podem andar em paralelo (arquivos de teste diferentes; as implementações tocam `servico.py` e `api.py` em sequência).
- **Fechamento:** T050, T051 e T052.

## Parallel Example: User Story 1

```bash
Task: "T017 [US1] test_transformacao_pandas.py — regras R7 a R9 com valores à mão"
Task: "T018 [US1] test_respostas.py — arredondamento, situações, ano incompleto"
Task: "T019 [US1] test_api_indicadores.py — rota com a base de fixtures"
```

## Parallel Example: Fundação

```bash
Task: "T008 test_config.py"
Task: "T009 test_entradas.py"
Task: "T010 test_catalogo.py"
Task: "T011 test_fonte_cvm.py"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Setup e fundação (T001–T016).
2. US1 (T017–T023): os indicadores de uma empresa saem da base de fixtures, com fórmula, motivo e procedência.
3. **Parar e validar:** `uv run pytest` e, com a US2, `uv run indicadores-cvm --base-exemplo` e um `curl` em `/v1/empresas/9512/indicadores`.

### Incremental Delivery

Um `/speckit-implement` faz as fases em sequência, com um commit e uma sub-issue fechada por tarefa. Ele para ao fim de cada história para o usuário aprovar o PR dela, se algo falhar ou se houver decisão do usuário. Depois, o `/speckit-converge` roda até `Converged`, e o PR do fechamento é entregue.

### Timebox

São 5 sessões curtas. Se o prazo apertar, a US4 (busca) é a primeira a sair: fica registrada no `RESULTS.md` como não feita, e as sub-issues T035 e T036 continuam abertas. A US5 não sai: é a segunda pergunta do experimento (decisão 1 da spec).

## Board

Issues criadas em 2026-12-15, no projeto 6. Cada issue mãe tem as tarefas da fase como sub-issues.

| Fase | Issue mãe | Sub-issues |
|---|---|---|
| Setup e fundação (fases 1 e 2) | #188 | T001 #189, T002 #190, T003 #191, T004 #192, T005 #193, T006 #194, T007 #195, T008 #196, T009 #197, T010 #198, T011 #199, T012 #200, T013 #201, T014 #202, T015 #203, T016 #204 |
| US1 | #205 | T017 #206, T018 #207, T019 #208, T020 #209, T021 #210, T022 #211, T023 #212 |
| US2 | #213 | T024 #214, T025 #215, T026 #216, T027 #217, T028 #218, T029 #219 |
| US3 | #220 | T030 #221, T031 #222, T032 #223, T033 #224, T034 #225 |
| US4 | #226 | T035 #227, T036 #228 |
| US5 | #229 | T037 #230, T038 #231, T039 #232, T040 #233, T041 #234, T042 #235 |
| US6 | #236 | T043 #237, T044 #238 |
| US7 | #239 | T045 #240, T046 #241 |
| Fechamento (fase 10) | #242 | T047 #243, T048 #244, T049 #245, T050 #246, T051 #247, T052 #248, T053 #249, T054 #258, T055 #259, T056 #260 |

## Phase 11: Convergence

- [X] T054 Adicionar a métrica `indicadores_cvm_erros_total{tipo}` em `experiments/python/indicadores-cvm/src/indicadores_cvm/metricas.py`, contada no tratamento de `ErroDominio` e de erro interno em `api.py`, com teste em `tests/integration/test_api_operacao.py`, per FR-030 (partial)
- [X] T055 Documentar a tabela `construcao` (`transformacao`, `carregada_em`; uma linha, gravada na troca e lida por `/v1/base`) em `specs/010-indicadores-cvm/data-model.md`, per plan: data model (partial)
- [X] T056 Corrigir o passo 6 de `specs/010-indicadores-cvm/quickstart.md`: o script compara todas as tabelas e lista as diferenças, sem parar na primeira, per plan: quickstart (contradicts)
