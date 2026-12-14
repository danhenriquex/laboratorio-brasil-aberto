# Research: E6 — Portal da Transparência: recursos federais por município

**Data**: 2026-12-13 | **Plano**: [plan.md](plan.md)

A sondagem real foi feita em 2026-12-13, entre 22:22 e 22:26 UTC, com a chave do desenvolvedor: 63 chamadas à API de dados do Portal da Transparência, nenhuma recusada. As respostas, os cabeçalhos e os resumos estão em [sondagem-2026-12-13/](sondagem-2026-12-13/README.md), sem a chave, e servem de base para as fixtures. A ficha da fonte é [`discovery/fichas/portal-transparencia.md`](../../discovery/fichas/portal-transparencia.md).

Graus de verificação: **[confirmado]** por resposta real ou pela especificação oficial; **[parcial]** quando o texto oficial foi lido por intermediário (a página da API está atrás de um captcha); **[inferido]** dos dados; **[não verificado]**.

## R1. Linguagem e pilha

- **Decisão:** Python ≥ 3.11 com FastAPI, uvicorn, httpx assíncrono e prometheus-client, a mesma pilha do E1 ao E3. A fila, o limitador e as tarefas usam só `asyncio`.
- **Razão:** o roteiro põe o E6 em Python, e a ADR 0004 confirma o ecossistema Python. Repetir a pilha isola a lição do E6, que é chave, limite, fila e backoff.
- **Alternativas:**
  - uma biblioteca de limite de taxa ou de nova tentativa (por exemplo, `aiolimiter` ou `tenacity`): esconderia exatamente o que o experimento quer medir. As duas peças cabem em poucas dezenas de linhas;
  - um broker (Celery com RabbitMQ ou Redis): descartado pelo princípio X e pela ADR 0004. As tarefas vivem no processo.

## R2. Projeto separado e código comum

- **Decisão:** projeto `uv` próprio em `experiments/python/portal-transparencia/`, com contrato em `contracts/portal-transparencia/`. Cache, problem+json, correlação, registro, métricas e o validador de contrato são **copiados e adaptados do E3**. Não há biblioteca comum.
- **Razão:** a ADR 0004 tirou o peso da biblioteca comum. O código que vai durar será escrito no produto, e no laboratório a cópia continua aceitável. A decisão estava marcada para este plano, e a resposta é não extrair.
- **Alternativa:** extrair a biblioteca agora exigiria mexer em três experimentos fechados para um código que não vai para o produto.

## R3. Endereços e comportamento da fonte [confirmado]

| Uso | Rota (base `https://api.portaldatransparencia.gov.br/api-de-dados`) | Parâmetros |
|---|---|---|
| Transferências de um município num mês | `/despesas/transferencias` | `mesAno` (AAAAMM), `codigoIbge`, `pagina` |
| Tipos de transferência | `/despesas/tipo-transferencia` | nenhum |
| Benefícios por município | uma rota por programa (R6) | `mesAno`, `codigoIbge`, `pagina` |

- **Chave:** cabeçalho `chave-api-dados`. A URL nunca leva a chave.
- **Página:** 15 itens, fixo. Não há total, então o mês acaba na primeira página com menos de 15 itens, ou vazia. Nenhum `id` se repetiu entre páginas.
- **Lista vazia ambígua:** um mês sem dados, um mês futuro e um código IBGE inexistente respondem todos 200 com `[]`.
- **Erros:**
  - mês mal formado: 400 `{"Erro na API": "..."}`;
  - sem chave: 401, em ISO-8859-1;
  - chave inválida: 401.
- **Sem cabeçalhos de limite;** a CloudFront guarda as respostas por 2 h.
- **Tempo:** de 128 a 385 ms por consulta.
- **Tamanho de um mês (2024-10):** João Pessoa, 11 páginas; São Paulo, 10; Serra da Saudade, 2. Um mês de transferências custa de 1 a cerca de 12 consultas.

## R4. O que o total do mês cobre

- **Decisão:** o total do mês é a soma de **todos os itens que a rota de transferências atribui ao município** naquele mês, agrupados pelos 2 tipos da fonte. Isso inclui:
  - **"Constitucionais e Royalties":** FPM, FUNDEB e a complementação da União, royalties, ITR e CIDE;
  - **"Legais, Voluntárias e Específicas":** fundo a fundo da saúde, PDDE e outras.

  Os favorecidos podem ser a prefeitura, fundos municipais, entidades sem fins lucrativos e empresas privadas sediadas no município. Os itens trazem o tipo do favorecido, e a resposta mostra os totais por tipo de favorecido além dos totais por tipo de transferência.
- **Razão:** é o que a fonte publica para o município. Filtrar só a prefeitura esconderia o FUNDEB pago a fundos e o fundo a fundo da saúde, que também são recursos federais no município. As premissas da resposta dizem o que entra e o que não entra: tributos próprios, transferências estaduais e benefícios pagos a pessoas, que estão na US5.
- **Transferências constitucionais:** a dúvida da spec está resolvida **[confirmado]**. O FPM e o FUNDEB estão na rota.
- **Alternativa:** um total só da prefeitura (`Administração Pública Municipal`) foi descartado como total principal, mas os totais por tipo de favorecido permitem chegar a ele.

## R5. Valores, datas e o mês

- **Valores:** as transferências chegam como texto no formato brasileiro (`"1.547.928,64"`) e são convertidas para `Decimal`. Os benefícios chegam como número JSON e são lidos pelo texto original (`parse_float=Decimal`), nunca por `float`. Na saída, dinheiro é texto com 2 casas (`"1547928.64"`), a convenção do E5 na ADR 0001. Um valor fora desses formatos é `resposta-inesperada-da-fonte`. Valores negativos (estornos) não apareceram na sondagem; o formato `"-1.234,56"` é aceito **[inferido]**.
- **Mês:** o contrato usa `AAAA-MM`, traduzido para `AAAAMM` na fonte. Aceito de `2004-01` (o Portal existe desde 2004) **[parcial]** até o mês corrente em `America/Sao_Paulo`. Um mês fora disso é `entrada-invalida`.
- **Mês sem dados:** a fonte não distingue "não houve" de "ainda não publicado" nem de "município desconhecido" (R3). O serviço devolve total zero, lista vazia e `publicado: false`, e as premissas explicam a ambiguidade. Assim a US1, cenário 5, fica no comportamento do cenário 2, como a spec previa para esse caso.
- **Código IBGE:** 7 dígitos, com os 2 primeiros num código de UF válido (11 a 53). Um código de UF (2 dígitos) ou do país é `entrada-invalida`. O dígito verificador não é conferido: há municípios com exceções conhecidas.

## R6. Catálogo de programas sociais (US5)

- **Decisão:** catálogo fixo das 11 rotas agregadas por município, sem as de beneficiário e sem as marcadas como obsoletas na especificação:

| `id` do serviço | Rota | Observado em 2026-12-13 |
|---|---|---|
| `novo-bolsa-familia` | `/novo-bolsa-familia-por-municipio` | João Pessoa, 2024-10: R$ 53.530.147,00, 82.155 beneficiários |
| `bolsa-familia` | `/bolsa-familia-por-municipio` | 2021-10 com dado; 2024-10 vazio |
| `auxilio-brasil` | `/auxilio-brasil-por-municipio` | 2022-10 com dado |
| `auxilio-emergencial` | `/auxilio-emergencial-por-municipio` | 2020-08 com dado |
| `bpc` | `/bpc-por-municipio` | 2024-10 com dado |
| `garantia-safra` | `/safra-por-municipio` | João Pessoa, 2024-10: vazio |
| `seguro-defeso` | `/seguro-defeso-por-municipio` | 2024-10 com dado |
| `peti` | `/peti-por-municipio` | João Pessoa, 2024-10: vazio |
| `pe-de-meia` | `/pe-de-meia-por-municipio` | 2024-10 com dado |
| `gas-do-povo` | `/gas-do-povo-por-municipio` | João Pessoa, 2025-11: vazio |
| `auxilio-reconstrucao` | `/auxilio-reconstrucao-por-municipio` | Porto Alegre, 2024-06 com dado |

- **Consulta:** uma por programa e mês, só a página 1. A página 2 veio vazia, e a resposta é uma linha por município. Se a página 1 trouxer mais de uma linha, os valores são somados por programa, e o fato é registrado **[inferido]**.
- **Programa sem dado no mês:** vem com `publicado: false`, sem valor (FR-012). O serviço **não** guarda a vigência de cada programa para pular consultas: a vigência não está documentada, e um palpite errado esconderia dado publicado. O custo é de 11 consultas por mês.
- **Dados pessoais:** só valor e quantidade de beneficiários (FR-027). As rotas por CPF, NIS e de beneficiário nunca são chamadas.

## R7. O limitador de consultas à fonte (US3)

- **Decisão:** um **limitador por janela deslizante de 60 s** no processo inteiro. Ele guarda os instantes (relógio monotônico) das consultas dos últimos 60 s, e uma consulta só sai se houver menos de N nessa janela. Isso garante "no máximo N em **qualquer** janela de um minuto" (SC-003), o que um balde de fichas com rajada não garante.
- **Padrão: N = 120 por minuto** (`TRANSPARENCIA_LIMITE_POR_MINUTO`), igual de dia e de madrugada (`TRANSPARENCIA_LIMITE_MADRUGADA_POR_MINUTO`, aplicado da 0h às 5h59 em `America/Sao_Paulo`).
  - **Razão:** 120 fica abaixo dos 180 das "APIs restritas", que não se sabe quais são, e muito abaixo dos 400 do horário comum [parcial]. Exceder suspende a chave, então a margem é deliberada. Ela também deixa folga para outros usos da mesma chave.
  - **Quanto custa:** um período de 60 meses de transferências com cerca de 11 consultas por mês leva cerca de 6 min; somando os benefícios (11 por mês), cerca de 11 min. Esses números entram no `RESULTS.md` (SC-003a).
  - **Configuração:** quem quiser pode subir o limite da madrugada para, por exemplo, 300.
- **Consultas simultâneas:** no máximo 4 em andamento (`TRANSPARENCIA_CONSULTAS_PARALELAS`), como no E3.
- **Prioridade (FR-009d, SC-003b):** duas classes, **interativa** (o pedido de um mês) e **tarefa**.
  - A tarefa só pode usar até 75% da janela (`TRANSPARENCIA_FRACAO_TAREFAS`, padrão 0.75), ou seja, 90 por minuto com N = 120. Os 25% restantes ficam reservados para os pedidos interativos, que também podem usar a fatia das tarefas.
  - Entre os que esperam, o interativo passa na frente.
  - Assim, um pedido de um mês nunca espera uma tarefa inteira; no pior caso, espera a reserva abrir.
- **A espera conta no prazo:** o pedido interativo espera na fila dentro do seu prazo de 10 s. Se o prazo acabar antes da vez, recebe `servico-no-limite` e a consulta não é feita (FR-018). Um pedido cancelado sai da fila sem gastar cota.
- **Alternativas:**
  - um balde de fichas: permite rajadas acima de N num minuto;
  - um intervalo fixo entre consultas (60/N s): mais simples, mas desperdiça a capacidade quando há poucos pedidos e deixa o interativo esperar sem necessidade;
  - um limitador por classe, sem divisão da mesma janela: a soma poderia passar de N.

## R8. Novas tentativas com backoff (US3)

- **Tentam de novo:**
  - 429;
  - 500, 502, 503 e 504;
  - erro de conexão ou de TLS;
  - tempo esgotado da consulta.
- **Não tentam de novo:**
  - 400, porque o serviço valida antes, e então vira `resposta-inesperada-da-fonte`;
  - 401 e 403, que viram `credenciais-recusadas`;
  - 404 e outros 4xx;
  - JSON inválido.
- **Intervalo:** backoff exponencial com **variação total** ("full jitter"): espera aleatória entre 0 e `min(30 s, 1 s × 2^tentativa)`. Se a fonte mandar `Retry-After`, a espera é de pelo menos esse valor (FR-016). Cada nova tentativa passa de novo pelo limitador (R7), porque também gasta cota.
- **Máximo:** 2 novas tentativas no pedido interativo (`TRANSPARENCIA_TENTATIVAS_INTERATIVO`) e 4 nas tarefas (`TRANSPARENCIA_TENTATIVAS_TAREFA`), sempre dentro do prazo. Se a espera passar do prazo, o serviço desiste já, sem esperar à toa.
- **A resposta ao limite excedido não foi observada** [não verificado], porque provocá-la arriscaria a chave. O plano assume 429. Um 403 com corpo de limite seria tratado como credencial recusada e sem nova tentativa, o lado mais seguro. A verificação real confere isso só se acontecer naturalmente.
- **Mudança em relação ao E1 a E5:** até o E5, nenhum serviço tentava de novo. A Constituição V pede "sem tentativas agressivas", e aqui a nova tentativa é limitada, espaçada, aleatória e paga a cota como qualquer consulta.

## R9. Tarefas de período (US2, decisão 2)

- **Rotas:** `POST /v1/tarefas` cria a tarefa, com corpo `{dados: "transferencias" | "beneficios", codigo_ibge, inicio, fim}`, e responde **202** com o estado e o cabeçalho `Location: /v1/tarefas/{id}`. `GET /v1/tarefas/{id}` devolve o estado e, quando a tarefa termina, o resultado ou o erro.
- **Estados:** `na_fila` → `em_andamento` → `concluida` ou `falhou`. Não há outros estados nem cancelamento (fora do escopo).
- **Progresso:** `meses_total` e `meses_obtidos`, mais as datas `criada_em`, `iniciada_em`, `concluida_em` e `expira_em`.
- **Execução:** um único executor no processo pega as tarefas na ordem de chegada. Dentro de uma tarefa, os meses são consultados em ordem cronológica, e as páginas de cada mês em sequência. O gargalo é o limitador (R7), e não a concorrência. Cada mês obtido vai para a mesma cópia guardada dos pedidos de um mês, então um pedido de um mês já guardado por uma tarefa não consulta a fonte.
- **Já guardado:** ao criar a tarefa, os meses com cópia válida são contados como obtidos. Se todos estiverem guardados, a tarefa nasce `concluida` (FR-010).
- **Pedido igual:** a mesma combinação (dados, município, início, fim) com uma tarefa `na_fila` ou `em_andamento` devolve essa tarefa (FR-009a), com **200** em vez de 202.
- **Falha de um mês:** esgotadas as novas tentativas sem cópia, a tarefa termina `falhou`, com o erro padronizado daquele mês. Com cópia vencida, o mês entra marcado como desatualizado e a tarefa continua (FR-036).
- **Limites** (FR-009b):

| Limite | Padrão | Variável |
|---|---|---|
| tarefas na fila ou em andamento | 20 | `TRANSPARENCIA_TAREFAS_MAX` |
| prazo de uma tarefa | 30 min | `TRANSPARENCIA_PRAZO_TAREFA_S` |
| validade do resultado | 1 h depois de concluída | `TRANSPARENCIA_VALIDADE_TAREFA_S` |
| tamanho do período | 120 meses | `TRANSPARENCIA_PERIODO_MAX_MESES` |

  Além do máximo de tarefas, a resposta é `servico-no-limite` (503) com `Retry-After`, e nada é criado. Uma tarefa que passa do prazo termina `falhou` com `servico-no-limite`.
- **Identificador:** UUID 4 em texto, sem significado.
- **Memória:** as tarefas vivem num dicionário. As concluídas são removidas quando o resultado expira. Um reinício perde tudo, e o contrato documenta isso (FR-009c).
- **Alternativas:**
  - executores paralelos: não aceleram, porque o limitador manda;
  - resultado em arquivo: persistência sem necessidade (princípio X).

## R10. A chave (US4, Constituição IX)

- **Leitura:** variável `TRANSPARENCIA_API_KEY`, o nome que o `.env.example` da raiz já reserva. O serviço lê só o ambiente. Para usar o `.env` da raiz, o quickstart usa `uv run --env-file ../../../.env`. O serviço não lê arquivos.
- **Guarda:** a chave fica num tipo próprio, cuja representação em texto é `"***"`. Ela só sai desse tipo no momento de montar o cabeçalho da consulta. Ela nunca entra em:
  - URLs;
  - o `meta`;
  - registros;
  - mensagens de erro;
  - métricas.
- **Teste de vazamento (SC-004):** a suíte usa uma chave "canário" e, ao fim de cada teste de integração, procura o valor em todas as respostas, nos registros capturados e no texto de `/metrics`. Um teste unitário também confere que a representação da configuração não mostra a chave.
- **Sem chave:** a partida não falha, porque a cópia guardada e a saúde continuam úteis. Os pedidos que precisam da fonte recebem `servico-nao-configurado` (503), sem consultar a fonte, e `/health` informa `chave_configurada: false`.
- **Chave recusada (401 ou 403):** `credenciais-recusadas` (502), sem nova tentativa. A cópia vencida é servida se houver (FR-034 vale para qualquer falha da fonte). O corpo da fonte nunca é repassado.
- **Fixtures:** as respostas gravadas não contêm a chave (conferido na sondagem). Os testes usam o canário, nunca a chave real.

## R11. Cópia guardada, prazo e consulta única por chave

- **Validade:** **24 h** (`TRANSPARENCIA_VALIDADE_S`) para um mês de transferências e para um mês de benefícios de um município. O mês corrente e o anterior podem crescer durante o mês (R3), e 24 h equilibram isso com a cota. Os tipos de transferência valem 7 dias.
- **Granularidade:** a cópia é **por município e mês inteiro**, com todas as páginas juntas. Um mês só é guardado quando todas as páginas chegaram; a falha de uma página falha o mês inteiro (FR-036). Nos benefícios, a cópia é por município, mês e programa.
- **Prazo do pedido interativo:** **10 s** (`TRANSPARENCIA_PRAZO_S`), como no E1 e no E2. Ele inclui a espera na fila, as páginas e as novas tentativas. Um mês de 12 páginas leva cerca de 2,4 s sem fila.
- **Consulta única por chave, cópia vencida e `shield`:** como no E3. Pedidos simultâneos pelo mesmo mês, interativos ou de tarefa, compartilham a mesma consulta, e com ela a cota.

## R12. Procedência

- **Decisão:** o `meta` do E3: `fonte`, `url_fonte`, `url_documentacao`, `licenca`, `coletado_em`, `desatualizado` e `consultas`. Num mês, `consultas` tem uma entrada por página. Na série de uma tarefa, cada mês leva o seu `meta`, e o `meta` geral traz a coleta mais antiga e `desatualizado` se algum mês estiver.
- **Valores:**
  - `fonte`: "Portal da Transparência do Governo Federal (CGU)";
  - `url_documentacao`: o Swagger;
  - `licenca`: "Decreto nº 8.777/2016 (Política de Dados Abertos do Poder Executivo federal)" [confirmado] especificação;
  - as URLs consultadas não contêm a chave.
- **Identificador da fonte:** cada item de transferência leva o `id` do Portal.

## R13. Mapa de erros

| Situação | Erro do serviço |
|---|---|
| Código IBGE fora do formato ou de UF; mês mal formado, antes de 2004-01 ou depois do mês corrente; `inicio` depois de `fim`; período acima do máximo; `dados` fora de `transferencias`/`beneficios`; campo desconhecido no corpo da tarefa | `entrada-invalida` (400), antes da fila e da fonte |
| Tarefa desconhecida ou expirada | `nao-encontrado` (404) |
| Sem chave configurada | `servico-nao-configurado` (503) |
| 401 ou 403 da fonte | `credenciais-recusadas` (502) |
| Prazo esgotado esperando a vez na fila; máximo de tarefas atingido; tarefa além do prazo | `servico-no-limite` (503, com `Retry-After`) |
| Conexão recusada, DNS, TLS, 5xx ou 429, depois das novas tentativas | `fonte-indisponivel` (502) |
| Prazo esgotado durante uma consulta | `fonte-lenta` (504) |
| 400 ou outro 4xx da fonte, JSON inválido, lista esperada que não é lista, valor fora do formato, campo obrigatório ausente | `resposta-inesperada-da-fonte` (502) |

Com cópia vencida disponível, toda falha da fonte devolve a cópia marcada (FR-034). Isso não vale para `entrada-invalida`, `servico-nao-configurado` sem cópia nem `nao-encontrado`. O corpo da fonte e a chave nunca são repassados (FR-031).

## R14. Rotas do serviço

| Rota | Uso | História |
|---|---|---|
| `GET /v1/municipios/{codigo_ibge}/transferencias/{mes}` | um mês de transferências | US1 |
| `GET /v1/municipios/{codigo_ibge}/beneficios/{mes}` | um mês de benefícios | US5 |
| `POST /v1/tarefas` | cria a tarefa de um período | US2, US5 |
| `GET /v1/tarefas/{id}` | estado, progresso e resultado | US2, US5 |
| `GET /v1/programas` | catálogo de programas sociais | US5 |
| `GET /health`, `GET /metrics` | operação | US7 |

`{mes}` é `AAAA-MM`. Porta **8006** (E1 8000, E2 8002, E3 8003, E5 8005).

## R15. Configuração

| Variável | Padrão | Uso |
|---|---|---|
| `TRANSPARENCIA_HOST` | `127.0.0.1` | endereço de escuta |
| `TRANSPARENCIA_PORTA` | `8006` | porta |
| `TRANSPARENCIA_URL` | `https://api.portaldatransparencia.gov.br/api-de-dados` | base da fonte |
| `TRANSPARENCIA_API_KEY` | (nenhum) | chave da fonte; nunca versionada |
| `TRANSPARENCIA_PRAZO_S` | `10` | prazo do pedido interativo |
| `TRANSPARENCIA_VALIDADE_S` | `86400` | validade da cópia de um mês |
| `TRANSPARENCIA_LIMITE_POR_MINUTO` | `120` | limite próprio, de 6h a 23h59 |
| `TRANSPARENCIA_LIMITE_MADRUGADA_POR_MINUTO` | `120` | limite próprio, de 0h a 5h59 |
| `TRANSPARENCIA_FRACAO_TAREFAS` | `0.75` | fatia da janela que as tarefas podem usar |
| `TRANSPARENCIA_CONSULTAS_PARALELAS` | `4` | consultas simultâneas |
| `TRANSPARENCIA_TENTATIVAS_INTERATIVO` | `2` | novas tentativas no pedido de um mês |
| `TRANSPARENCIA_TENTATIVAS_TAREFA` | `4` | novas tentativas por consulta de uma tarefa |
| `TRANSPARENCIA_TAREFAS_MAX` | `20` | tarefas na fila ou em andamento |
| `TRANSPARENCIA_PRAZO_TAREFA_S` | `1800` | prazo de uma tarefa |
| `TRANSPARENCIA_VALIDADE_TAREFA_S` | `3600` | validade do resultado de uma tarefa |
| `TRANSPARENCIA_PERIODO_MAX_MESES` | `120` | tamanho máximo do período |

Valores fora das faixas, ou não finitos, impedem a partida, com a variável e o motivo, a regra da ADR 0001. Os limites de requisição só aceitam até 400, o limite publicado [parcial], para evitar uma configuração que suspenderia a chave.

## R16. Métricas e registro

- `transparencia_pedidos_total{rota,status}` e `transparencia_erros_total{tipo}`;
- `transparencia_cache_total{recurso,resultado}`, com `recurso` em `transferencias`, `beneficio` e `tipos`;
- `transparencia_fonte_consultas_total{recurso,resultado}` e `transparencia_fonte_duracao_segundos{recurso}`;
- `transparencia_fila_espera_segundos{classe}`, com `classe` em `interativa` e `tarefa`;
- `transparencia_novas_tentativas_total{motivo}`, com `motivo` em `limite`, `5xx`, `conexao` e `tempo`;
- `transparencia_consultas_ultimo_minuto`, o medidor da janela do limitador;
- `transparencia_tarefas{estado}` (medidor) e `transparencia_tarefa_duracao_segundos` (histograma).

O registro tem uma linha JSON por pedido, sem IP e sem a chave, e um evento por tarefa concluída ou falha, com a duração, as consultas e a espera.

## Decisões da implementação

Registradas durante o `/speckit-implement`, em 2026-12-13 e 2026-12-14.

- **`meta.consultas` (R12):** lista só as páginas do mês. A consulta ao catálogo de tipos, que tem cópia própria de 7 dias, não entra, porque não é dado do mês.
- **Limitador (R7):** a fila de cada classe não usa `asyncio.Condition`. Quem espera dorme, pelo relógio do serviço, até a próxima mudança que pode liberá-lo: uma consulta sai da janela ou o limite muda às 0h ou às 6h. O relógio é o mesmo que os testes simulam, e é isso que permite testar minutos de fila em milissegundos. A tarefa só sai quando nenhuma interativa espera. O `Retry-After` de `servico-no-limite` é uma estimativa: o tempo até haver vaga para quem está na frente e para o próprio pedido.
- **Prazo do pedido (R11):** são dois controles juntos.
  - O limite em relógio monotônico (`agora + PRAZO_S`) vai até o limitador e o backoff. Os dois desistem já quando a espera passaria do prazo, sem dormir à toa.
  - Um `asyncio.timeout(PRAZO_S)` corta a consulta que não responde. Quando um dos dois estoura, o pedido devolve a cópia vencida, se houver, ou 504 `fonte-lenta`.
- **Tarefa sem chave (R10):** `POST /v1/tarefas` responde 503 `servico-nao-configurado` sem criar a tarefa. A exceção é quando todos os meses do período já estão guardados: aí a tarefa é criada e já nasce concluída, porque não precisa da fonte.
- **Benefícios (R6, FR-027):** das linhas da fonte ficam só `valor`, `quantidadeBeneficiados`, `tipo` e `municipio`, antes mesmo de guardar a cópia, de modo que nenhum dado de pessoa fica na memória. Quando o prazo estoura, o mês é montado com a cópia de cada programa: as válidas saem como estão, e só as vencidas saem com `desatualizado: true`. Se faltar a cópia de algum programa, o pedido falha.
- **Falhas previsíveis (US6):** nenhum comportamento mudou. Os testes do T043 passaram sem ajuste no código, porque a cópia com consulta única (fundação), o backoff e o prazo (US3) já cobriam os casos. Para garantir que os testes pegam regressões, a cópia vencida em falha e a consulta única foram desligadas de propósito, uma de cada vez: os testes falharam nos dois casos.

- **Páginas em ondas paralelas (muda o R9, achado da execução real de 2026-12-14):** o R9 lia as páginas de um mês em sequência. Contra a fonte real, São Paulo em 2023-12 tem 770 itens (52 páginas), e, a cerca de 0,3 s por página, o pedido passou do prazo de 10 s e recebeu 504. Agora as páginas saem em ondas que crescem: a página 1 sozinha, depois 2, depois 4 (`consultas_paralelas`), e daí em diante de 4 em 4. Todas passam pelo limitador e pelo backoff.
  - **Custo:** como a fonte não informa o total, as páginas pedidas depois do fim do mês são descartadas: não entram nos itens nem em `meta.consultas`, e uma falha nelas é ignorada. O mês vazio ou de 1 página continua com 1 consulta. O de 2 páginas faz 3, o de 11 páginas (João Pessoa em 2024-10) faz exatamente 11, e o de 52 páginas faz 55.
  - **Ganho:** um mês de 52 páginas passa de cerca de 16 s para cerca de 4 s. A concorrência é limitada pelo semáforo de `consultas_paralelas`, e o teto por minuto continua garantido pela janela do limitador.
- **Valor negativo com espaço (achado da execução real):** a fonte também escreve o negativo como `"- 3.110,00"` (João Pessoa, 2022-06, página 2, item 1154903091). Nenhum dos 1.400 itens da sondagem tinha esse formato. A leitura aceita só um espaço entre o sinal e o número. A tarefa de 60 meses tinha falhado nesse item.
- **Erro de composição com a parte:** um item fora do formato descoberto ao compor o mês (e não ao consultar) passa a citar o município e o mês (`transferências de 2507507 em 2022-06`, ou `programa bpc de 2507507 em 2024-10`), como as falhas de consulta já faziam. Na primeira execução real, o erro da tarefa não dizia qual mês tinha falhado.

## Pendências para a ficha da fonte

No fechamento, a ficha ganha:
- a resposta real ao limite excedido, se aparecer;
- o início da série de transferências;
- a lista das "APIs restritas", se o desenvolvedor a ler na página;
- o nível de conta gov.br usado no cadastro da chave.
