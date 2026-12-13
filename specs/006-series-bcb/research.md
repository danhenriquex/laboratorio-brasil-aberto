# Research: E2 — Séries do Banco Central e expectativas de mercado

**Data**: 2026-12-05 | **Plano**: [plan.md](plan.md)

As chamadas reais foram feitas em 2026-12-05, entre 12:21 e 12:26 UTC: 10 ao SGS e 8 ao serviço de expectativas. As respostas brutas estão em [sondagem-2026-12-05/](sondagem-2026-12-05/) e servem de base para as fixtures. Graus de verificação: **[confirmado]**, **[inferido]** dos dados oficiais e **[não verificado]**.

## R1. Linguagem e pilha

- **Decisão:** Python ≥ 3.11 com FastAPI, uvicorn, httpx assíncrono e prometheus-client, a mesma pilha do E1.
- **Razão:** o roteiro põe o E2 em Python, e Python é a linguagem principal do laboratório. A pilha do E1 já cumpriu a ADR 0001 e foi medida. Repeti-la isola a lição do E2, que é a fonte, e não o framework.
- **Alternativas:** Java, descartado pelo usuário para este experimento ("não perder tempo fazendo pra duas linguagens"); um cliente síncrono (requests), descartado porque o E2 consulta várias coisas em paralelo (blocos e duas séries).

## R2. Projeto separado e código copiado do E1

- **Decisão:** projeto `uv` próprio em `experiments/python/series-bcb/`, com contrato em `contracts/series-bcb/`. Cache, problem+json, correlação, registro e métricas são **copiados e adaptados** do E1, e não importados.
- **Razão:**
  - outro ciclo de dados (validade de 1 h contra 24 h) e outra fonte, que é uma das razões da Constituição X para separar;
  - a Constituição VI diz que os serviços compartilham contrato, não código;
  - uma biblioteca comum com dois usuários é abstração prematura. Ela passa a valer a pena no terceiro serviço Python, que deve ser o E3. A duplicação fica registrada no `RESULTS.md` como candidata.
- **Alternativas:**
  - rota nova no serviço de localidades: mistura ciclos de dados e fontes;
  - pacote comum agora: custo de empacotamento sem um segundo uso provado.

## R3. Séries do catálogo

| Código | Série | Unidade | Periodicidade | Início | Verificação |
|---|---|---|---|---|---|
| 432 | Taxa de juros: meta Selic definida pelo Copom | % a.a. | diária (todos os dias corridos) | 1999-03-05 | [confirmado] ficha `bcb-sgs`; a década 2010–2019 trouxe 3.652 observações, uma por dia corrido |
| 433 | IPCA: variação mensal | % no mês | mensal (dia 1º) | 1980-01-01 | código, periodicidade e início [confirmado] por resposta real; nome e unidade [não verificado] |
| 13522 | IPCA acumulado em 12 meses | % em 12 meses | mensal (dia 1º) | 1980-12-01 | resposta [confirmado]; ser o acumulado da 433 [inferido], pois compor 12 meses da 433 dá o mesmo valor com diferença de no máximo 0,04 (arredondamento); nome e unidade [não verificado] |

- **Decisão:** o catálogo tem essas três séries. A pergunta "inflação em 12 meses" usa a **13522**, a série publicada, e não um cálculo sobre a 433 (FR-007).
- **Pendência:** a página oficial de metadados do SGS (`www3.bcb.gov.br/sgspub/...`) respondeu 403 ao acesso automatizado. O nome oficial e a unidade da 433 e da 13522 ficam **não verificados** até alguém conferir no navegador. Isso vira tarefa, e o contrato não afirma o que não foi conferido. A 433 e a 13522 também não têm página no portal de dados abertos, então a licença delas é a **ODbL por inferência**, pelo padrão de todas as séries do SGS no catálogo, e não confirmada.
- **Documentação de cada série no catálogo:** a página de metadados do SGS de cada código, que é a documentação oficial, mesmo bloqueando robôs. Para a 432, vale também a página do conjunto no portal.

## R4. Limites do SGS, prazo e período máximo

**Comportamento observado [confirmado]:**

- A documentação oficial diz que "a diferença entre dataFinal e dataInicial não deve ser superior a 10 anos". Na prática, a regra só vale para **séries diárias**: a 433 e a 13522, que são mensais, devolveram 200 para 15 anos.
- Série diária com mais de 10 anos → **406**, corpo `{"error", "message", "syntax"}`. Sem filtro de data → o mesmo 406.
- Um período sem observações (no futuro) → **404**, corpo `{"erro": {"statusCode": 404, "detail": "...SGSNegocioException: Value(s) not found"}}`. **Não** vem lista vazia.
- 01/01/2010 a 31/12/2019 na 432 (9 anos e 364 dias) → 200, com 3.652 observações.

**Decisões:**

- O serviço sempre envia `dataInicial` e `dataFinal`, nunca maiores que um bloco (R5), então nunca provoca o 406. Se o 406 aparecer, é "resposta inesperada da fonte" e fica registrado.
- O 404 com `Value(s) not found` vira **lista vazia** daquele bloco, que é o que a spec pede para um período sem dados. Um 404 com outro corpo é "resposta inesperada da fonte".
- **Prazo de 10 s por pedido**, e não por consulta: todas as consultas de um pedido (blocos ou séries) correm dentro de um único prazo, para cumprir SC-006 (prazo + 2 s).
- **Período máximo de 30 anos por pedido** (`SERIES_BCB_PERIODO_MAX_ANOS`). Cobre os 25 anos de SC-003 e limita um pedido a 4 blocos.

**Alternativas:**

- Prazo por consulta: com 4 blocos, um pedido poderia levar 40 s.
- Repassar o 404 da fonte: contraria a spec ("período no futuro: lista vazia, sem erro").

## R5. Blocos de calendário alinhados

- **Decisão:** cada série é consultada e guardada em **blocos de uma década**, de AAA0-01-01 a AAA9-12-31. O fim de cada consulta é cortado no dia de hoje (em `America/Sao_Paulo`), e blocos que começam depois de hoje não são consultados. A chave da cópia guardada é `sgs:{codigo}:{ano inicial do bloco}`. Um pedido:
  1. lista os blocos que cruzam o período;
  2. obtém todos em paralelo, cada um com consulta única por chave e cópia vencida em caso de falha;
  3. junta as observações em ordem e recorta `inicio ≤ data ≤ fim`.
- **Razão:**
  - um bloco tem no máximo 9 anos e 364 dias, abaixo do limite das séries diárias (confirmado acima);
  - blocos fixos fazem pedidos diferentes reaproveitarem a mesma cópia. O padrão "últimos 12 meses" muda todo dia, mas cai quase sempre no mesmo bloco;
  - blocos não se sobrepõem, então a junção não tem repetição nem lacuna por construção, e SC-003 se testa com fixtures de blocos;
  - a mesma regra serve às séries mensais, que não têm limite na fonte, para não haver dois caminhos de código.
- **Procedência de um período montado:** o `meta` informa a coleta **mais antiga** entre os blocos usados, `desatualizado = true` se qualquer bloco veio de cópia vencida e, na extensão `consultas`, a URL e a coleta de cada bloco (R9).
- **Alternativas:**
  - janelas de 10 anos contadas a partir do início pedido: emendas variáveis e quase nenhum reaproveitamento;
  - blocos de 5 anos: o dobro de consultas sem ganho, já que a década cabe no limite.

## R6. Valores exatos como número JSON

- **Decisão:**
  - **Leitura:** o valor do SGS (texto, ex. `"0.82"`) é validado com `^-?\d+(\.\d+)?$` e lido como `Decimal`. Os números das expectativas são lidos do JSON com `parse_float=Decimal` (chegam com 4 casas, ex. `5.1715`).
  - **Escrita:** uma resposta JSON própria converte cada `Decimal` em número na saída, só depois de verificar que a ida e volta é exata (`Decimal(repr(float(v))) == v`). Se não for exata, o pedido falha com "resposta inesperada da fonte" e o caso fica registrado.
- **Razão:**
  - FR-006 pede número, sem arredondamento;
  - a representação mais curta do `float` devolve exatamente o mesmo decimal para até 15 dígitos significativos, e os valores do BCB têm no máximo 6. A verificação torna a garantia explícita, em vez de presumida;
  - zeros à direita (`4.0000`) não mudam o valor numérico, e o JSON não distingue `4.0000` de `4.0`. O contrato documenta isso.
- **Alternativas:**
  - `simplejson` com `use_decimal`: uma dependência a mais para o mesmo resultado;
  - devolver texto: contraria FR-006 e empurra a conversão para cada consumidor.

## R7. Indicadores atuais

- **Decisão:** `GET /v1/indicadores/atuais` consulta `ultimos/1` da 432 e da 13522 **em paralelo**, dentro do prazo do pedido, cada uma com a sua cópia guardada (`sgs:{codigo}:ultimo`). Se uma falhar sem cópia, o pedido falha com o erro dessa série, e o `detail` diz qual (FR-013). Cópia vencida de uma série com a outra fresca: resposta normal, com `desatualizado` no `meta` e na consulta daquela série.
- **Razão:** `ultimos/N` não exige filtro de data, porque a regra vale só para `/dados` (ficha `bcb-sgs` e sondagem do E0), e traz exatamente a observação mais recente, com a sua data. É uma consulta pequena por série.
- **Alternativa:** derivar da série dos últimos 12 meses. Funciona, mas é mais pesado e acopla a pergunta principal aos blocos.

## R8. Expectativas de mercado (pesquisa Focus, OData)

**Fonte [confirmado]:**

- Endpoint: `https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/` (OData v4), com acesso declarado como anônimo.
- Conjunto no portal: `https://dadosabertos.bcb.gov.br/dataset/expectativas-mercado`, licença ODbL.
- Documentação: `.../Expectativas/versao/v1/documentacao`.
- Publicação semanal ("todo primeiro dia útil da semana"), com estatísticas calculadas por dia. Em 2026-12-05, a data mais recente era 2026-11-27, e havia uma linha por dia útil anterior.

**Entidade usada:** `ExpectativasMercadoAnuais`.

- Campos: `Indicador`, `IndicadorDetalhe`, `Data` (texto `AAAA-MM-DD`, data do cálculo), `DataReferencia` (texto, o ano), `Media`, `Mediana`, `DesvioPadrao`, `Minimo`, `Maximo` (decimais como número JSON), `numeroRespondentes` e `baseCalculo`.
- Valores de `Indicador`: `IPCA` e `Selic`.

**Consulta, testada em 2026-12-05:**

```text
ExpectativasMercadoAnuais?$filter=(Indicador eq 'IPCA' or Indicador eq 'Selic') and baseCalculo eq 0
  &$orderby=Data desc&$top=40&$select=Indicador,Data,DataReferencia,Mediana,numeroRespondentes&$format=json
```

Devolveu 200 com 40 linhas, 10 por data (5 anos de referência × 2 indicadores) em 4 datas.

**Decisões:**

- O serviço pega a `Data` mais recente da resposta e, dela, as linhas do ano corrente e do seguinte (o ano de hoje em `America/Sao_Paulo`). Um par indicador × ano ausente nessa data vai para a lista `ausentes`, sem estimativa (US5, cenário 4). Uma consulta, uma chave de cópia (`expectativas:anuais`).
- **`baseCalculo = 0`**: expectativas informadas nos últimos 30 dias. A documentação a define assim, e ela tem mais respondentes (147 contra o recorte de 4 dias úteis). O recorte vem escrito na resposta e no contrato (caso de borda "mais de uma linha").
- **Erros da fonte [confirmado]:** um filtro malformado ou uma entidade inexistente devolvem **400**, sem `Content-Type`, com o JSON embrulhado em `/* */`. O serviço nunca envia consulta malformada, então qualquer 4xx dessa fonte é "resposta inesperada da fonte"; o corpo não é repassado (FR-013). Um envelope sem `value` também é.
- **Não verificado:** se a "Selic" anual é a taxa esperada para o fim do ano ou a média do ano. A documentação diz só "ano para qual a estatística é esperada". O contrato descreve o valor com as palavras da fonte e não afirma mais que isso. Fica na ficha nova como não verificado.
- **Não usados:** `ExpectativasMercadoSelic`, por reunião do Copom, que é mais granular do que a pergunta pede; os conjuntos Top5; e as instituições, cujo recurso está desativado pela fonte.
- **Detalhes de forma:**
  - `$top` conta linhas, não datas, daí o 40 para garantir a data mais recente completa;
  - o `@odata.context` aponta para um host interno do BCB, então o serviço não o usa nem o repassa;
  - a documentação não informa limite de `$top` nem de taxa.
- **Ficha:** `discovery/fichas/bcb-expectativas.md` é a primeira tarefa da história 5, com estes dados e os graus de verificação. A ficha não mostrou impedimento (sem autenticação, licença aberta, resposta estável em 8 chamadas), então a história segue.

## R9. Procedência em respostas montadas de várias consultas

- **Decisão:** o `meta` mantém os campos da ADR 0001 (`fonte`, `url_fonte`, `url_documentacao`, `coletado_em`, `desatualizado`) e ganha a extensão `consultas`, uma lista com `url_fonte`, `coletado_em` e `desatualizado` de cada consulta usada.
  - Quando há uma só consulta, `url_fonte` é a URL dela.
  - Quando há várias (blocos ou as duas séries dos indicadores atuais), `url_fonte` é a base da fonte, `coletado_em` é a coleta **mais antiga** e `desatualizado` é verdadeiro se qualquer uma for.
  - Nos indicadores atuais, cada indicador também leva a sua data de referência e o código da série.
- **Razão:** o consumidor que só lê os campos da ADR continua com uma procedência verdadeira e conservadora. Quem precisa do detalhe tem cada URL. A ADR não fecha propriedades adicionais.
- **Alternativa:** um `meta` por item, que muda a forma `{dados, meta}` da ADR.

## R10. Mapa de erros

| Situação | Erro do serviço |
|---|---|
| Data inválida, período invertido, período acima do limite, código mal formado (`^\d{1,5}$`) | `entrada-invalida` (400), antes de consultar a fonte |
| Código fora do catálogo; indicador de expectativa fora de `selic` e `ipca` | `nao-encontrado` (404) |
| Conexão recusada, DNS, TLS, 5xx da fonte | `fonte-indisponivel` (502) |
| Prazo do pedido estourado | `fonte-lenta` (504) |
| 406 do SGS, 404 com outro corpo, 4xx do OData, JSON inválido, campo ausente, valor não numérico, data fora do formato, ida e volta de número inexata | `resposta-inesperada-da-fonte` (502) |
| Falha numa série específica | o `detail` cita o código e o nome da série (FR-013) |

Em toda falha da fonte com cópia vencida disponível, o serviço devolve a cópia com `desatualizado = true`, em vez do erro (FR-016).

## R11. Verificação do contrato sem suíte de caixa-preta

- **Decisão:** sem projeto de verificação separado. Os testes de integração passam cada resposta (sucesso e erro) por um validador que carrega o `openapi.yaml` e valida o corpo contra o schema da rota e do status, com `jsonschema`. O próprio contrato é validado com `openapi-spec-validator`.
- **Razão:** a suíte separada do E1 existia para comparar quatro implementações (ADR 0001). Com uma implementação, validar no próprio teste dá a mesma garantia de FR-019 sem um segundo projeto (Constituição X). Se o serviço ganhar uma segunda implementação, a suíte nasce então.
- **Alternativa:** reaproveitar a suíte de localidades. Ela é específica do contrato de localidades.

## R12. Configuração

| Variável | Padrão | Uso |
|---|---|---|
| `SERIES_BCB_HOST` | `127.0.0.1` | endereço de escuta |
| `SERIES_BCB_PORTA` | `8002` | porta; não conflita com o E1, que usa 8000 |
| `SERIES_BCB_SGS_URL` | `https://api.bcb.gov.br/dados/serie` | base do SGS |
| `SERIES_BCB_EXPECTATIVAS_URL` | `https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata` | base do OData |
| `SERIES_BCB_PRAZO_FONTE_S` | `10` | prazo por pedido |
| `SERIES_BCB_VALIDADE_S` | `3600` | validade da cópia |
| `SERIES_BCB_PERIODO_MAX_ANOS` | `30` | período máximo por pedido |

Números não finitos (`inf`, `NaN`) são recusados explicitamente, a regra que saiu do E4, do E7 e do E8 (ADR 0001).

## R13. "Hoje" e o período padrão

- **Decisão:**
  - "Hoje" é a data em `America/Sao_Paulo`, o fuso em que o BCB publica.
  - O período padrão vai do **dia 1º do mesmo mês do ano anterior** até hoje. Em 2026-12-05, isso dá de 2025-12-01 a 2026-12-05.
  - Uma observação mensal (dia 1º) entra se `inicio ≤ data ≤ fim`.
- **Razão:** com "12 meses para trás a partir de hoje" (2025-12-05), uma série mensal perderia o mês de dezembro de 2025, que tem data 01/12. Começar no dia 1º faz o padrão trazer os 12 meses de referência mais recentes que existam. O relógio é injetável nos testes, como no E1.

## R14. Métricas e registro

- **Decisão:**
  - `series_bcb_pedidos_total{rota,status}`;
  - `series_bcb_erros_total{tipo}`;
  - `series_bcb_cache_total{fonte,resultado}`, com `resultado` em `acerto`, `falta` e `desatualizado`, como no E1;
  - `series_bcb_fonte_duracao_segundos{fonte}`, com `fonte` em `sgs` e `expectativas`.

  O rótulo `rota` usa o modelo da rota (ADR 0001). O registro tem uma linha JSON por pedido, sem IP, e um evento a mais quando a fonte devolve algo que o serviço nunca deveria provocar (406 e 4xx do OData).
- **Razão:** os mesmos nomes do E1, com o prefixo do serviço, e o rótulo `fonte` porque agora são duas.

## Decisões da implementação (US3, T031)

Registradas durante o `/speckit-implement` em 2026-12-13. Complementam R4, R5, R6 e R10 sem mudar o contrato.

- **R4, prazo do pedido e cópia vencida:** cada chave de um pedido (bloco, série ou expectativas) é obtida dentro de um limite único (`asyncio.timeout_at`). Quando o limite estoura, a chave que tem cópia vencida é servida como desatualizada, e só as demais viram `fonte-lenta`. A consulta compartilhada continua em segundo plano (protegida por `shield`) e, se terminar, renova a cópia para o próximo pedido.
- **R4, rede de segurança:** o `httpx` dos clientes usa `timeout` igual ao prazo do pedido. Ele não é o prazo do pedido; serve para que uma consulta compartilhada que ninguém mais espera não fique pendurada para sempre e prenda a chave.
- **R5, período inteiro no futuro:** nenhuma consulta é feita, mas o contrato exige ao menos uma `consulta` no `meta`. Ela informa a URL que o período corresponderia na fonte e o momento da resposta como `coletado_em`, com `desatualizado = false`.
- **R6, ida e volta na leitura:** a verificação `Decimal(repr(float(v))) == v` acontece já na leitura do SGS (e das expectativas), além da saída. Assim um valor inexato nunca entra na cópia guardada, e o erro cita a série (FR-013).
- **R10, várias séries com falha:** quando mais de uma chave falha no mesmo pedido, o erro tem o tipo da primeira falha e o `detail` junta as mensagens de todas, para que a falha de uma série não esconda as outras.
- **R8, codificação da consulta OData:** a consulta é montada com `urllib.parse.quote`, com os espaços como `%20` e `(),'` literais, em vez do `httpx.QueryParams` previsto no T038. O `QueryParams` codifica espaços como `+`, a forma de formulário, que um servidor OData não é obrigado a ler como espaço. A forma com `%20` foi confirmada contra o Olinda em 2026-12-13 (200, com as medianas idênticas às da consulta direta).
