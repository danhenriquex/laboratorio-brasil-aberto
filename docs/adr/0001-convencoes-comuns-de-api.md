# ADR 0001: Convenções comuns de API entre serviços

- **Status:** aceita no E1 (2026-11-26) e confirmada no E4 (2026-11-27) e no E7 (2026-11-28)
- **Data:** 2026-11-14 (proposta), 2026-11-26 (aceita), 2026-11-27 e 2026-11-28 (confirmada)
- **Experimentos de origem:** E1, serviço de localidades em Python (`specs/002-servico-localidades/`), E4, o mesmo serviço em Java (`specs/003-localidades-java/`), e E7, o mesmo serviço em Go (`specs/004-localidades-go/`).

## Contexto
Os serviços do laboratório serão escritos em Python e Java e consumidos por clientes diferentes (outros serviços e, mais tarde, um agente de IA). Sem convenções comuns, cada serviço responderia de um jeito, e o consumidor teria de tratar cada caso.

O E1 pôs a proposta à prova num serviço real e fechou os pontos que ela deixava em aberto. As decisões detalhadas estão no `research.md` do E1, de R7 a R12.

## Decisão
1. **Contrato primeiro:** cada serviço mantém um OpenAPI 3.1 **escrito à mão** em `contracts/<servico>/openapi.yaml`. Implementações em linguagens diferentes cumprem o mesmo contrato e passam pela mesma suíte de verificação de caixa-preta, que fala com o serviço só pela rede. Geradores automáticos de OpenAPI do framework ficam desligados, para não existirem dois contratos.
2. **Erros:** `application/problem+json` (RFC 9457), com `type`, `title`, `status`, `detail` e a extensão `correlacao_id`. Os tipos são URNs estáveis, `urn:brasil-aberto:problema:<tipo>`:

   | Tipo | Status |
   |---|---|
   | `entrada-invalida` | 400 |
   | `nao-encontrado` | 404 |
   | `fonte-indisponivel` | 502 |
   | `fonte-lenta` | 504 |
   | `resposta-inesperada-da-fonte` | 502 |
   | `erro-interno` | 500 |

   O `detail` explica o problema sem rastro de execução, endereço interno nem corpo da fonte. Rotas inexistentes também respondem com um problema.
3. **Procedência:** toda resposta com dados tem a forma `{dados, meta}`, e as listas paginadas também levam `paginacao`. O `meta` traz:
   - `fonte`;
   - `url_fonte`, a URL efetivamente consultada;
   - `url_documentacao`;
   - `coletado_em`: ISO 8601 em UTC, com milissegundos e `Z`, sempre da consulta original à fonte, mesmo quando a resposta sai da cópia guardada;
   - `desatualizado`: `true` quando uma cópia vencida foi servida porque a fonte falhou.

   O identificador do registro é o campo `codigo` de cada item, e não um campo do `meta`. A `vigencia` entra no `meta` só nos serviços de normas.
4. **Identificadores:** códigos oficiais (IBGE e, depois, CNPJ) saem como **texto de tamanho fixo**, e nunca como número. Evitam perda de zeros à esquerda e facilitam o cruzamento entre fontes.
5. **Versionamento:** prefixo `/v1/` no caminho. Mudanças que quebram o contrato exigem nova versão.
6. **Paginação:**
   - parâmetros `pagina` (≥ 1, padrão 1) e `itens` (padrão 100), com o máximo definido por serviço e documentado no contrato (500 no E1);
   - a resposta traz `paginacao: {pagina, itens, total, paginas}`;
   - uma página além do fim devolve lista vazia, sem erro.
7. **Observabilidade:**
   - `/health` responde sem depender da fonte;
   - `/metrics` usa o formato do Prometheus. As métricas são prefixadas pelo nome do serviço e levam o rótulo `rota` com o **modelo** da rota (`/v1/municipios/{codigo}`), e não o caminho real;
   - o `X-Correlation-Id` é aceito se tiver de 1 a 64 caracteres em `[A-Za-z0-9._-]`; caso contrário, o serviço gera um UUID v4. Ele volta em toda resposta e no corpo dos erros;
   - o registro é uma linha JSON por pedido, sem IP.
8. **Configuração:** variáveis de ambiente com prefixo do serviço (por exemplo, `LOCALIDADES_*`), com os mesmos nomes em todas as implementações. Isso permite que a suíte de verificação suba qualquer uma delas com o mesmo perfil.

## Alternativas consideradas
- **Code-first em todos os serviços:** mais rápido, mas o contrato acompanha a implementação e a comparação entre linguagens perde rigor.
- **Formato de erro próprio:** mais simples agora, mas exige código específico em cada cliente.
- **Códigos como número, como o IBGE entrega:** mais simples hoje, mas cada consumidor teria de normalizar depois.
- **Schemathesis ou Pact no lugar da suíte própria:** não exercitam a fonte fora do ar nem a cópia vencida, que fazem parte do contrato.

## Consequências
- Mais trabalho no início de cada serviço. A fundação do E1 levou 20 das 47 tarefas, metade delas para a verificação. Em troca, consumidores simples e uma comparação justa entre linguagens.
- Cada serviço precisa de um "falso" controlável da sua fonte para a suíte de caixa-preta.
## Confirmação no E4 (Java, 2026-11-27)

As convenções funcionaram numa segunda linguagem **sem mudar o contrato**. A mesma suíte de caixa-preta passou contra as duas implementações (53 cenários), e, contra o IBGE real, os corpos das respostas foram idênticos nos 7 pedidos comparados. Os pontos que esta ADR mandava revisitar:

- **Ordenação sem acento:** o Java não tem `casefold`. `Normalizer` NFKD, remoção de `\p{Mn}` e `toLowerCase(Locale.ROOT)` deram a mesma ordem para os 645 municípios de SP e o mesmo resultado em 4 buscas. Um cenário de paridade na suíte passou a garantir isso.
- **Formato do `coletado_em`:** `Instant.toString()` omite os milissegundos quando são zero e quebraria o padrão `\.\d{3}Z`. É preciso um formatador explícito. O schema do contrato pegaria a diferença.
- **Nomes de métricas:** o Micrometer acrescenta o sufixo da unidade a um `Timer` (`_seconds`). Para manter `localidades_fonte_duracao_segundos`, use um `DistributionSummary` sem unidade. **Regra para os próximos serviços:** o contrato nomeia a métrica, e cada implementação escolhe o tipo que não altera o nome.
- **Erros:** o `ProblemDetail` do Spring implementa a RFC 9457 nativamente e cumpriu o formato sem código próprio. A propriedade extra `instance`, que o Spring pode incluir, é aceita porque o schema `Problema` não fecha propriedades adicionais.
- **Configuração:** o *relaxed binding* do Spring trata cada `_` da variável de ambiente como separador de nível. Variáveis como `LOCALIDADES_PRAZO_FONTE_S` precisam de mapeamento explícito (`${LOCALIDADES_PRAZO_FONTE_S:10}`) para manter os nomes comuns.
- **Ergonomia de cumprir um contrato escrito à mão:** nas duas linguagens o contrato passou praticamente sem retrabalho. O custo maior foi a infraestrutura de verificação, feita uma vez e reaproveitada. A comparação completa está em `specs/003-localidades-java/RESULTS.md`.

## Confirmação no E7 (Go, 2026-11-28)

As convenções funcionaram numa terceira linguagem, de novo **sem mudar o contrato**. A suíte de caixa-preta, que já tinha 82 cenários depois das convergências do E4, passou inteira contra o E7. Contra o IBGE real, os corpos das três implementações foram idênticos nos 8 pedidos comparados. O que o E7 acrescentou:

- **Ordenação sem acento:** o `cases.Fold()` do `golang.org/x/text` é um *casefold* de verdade, como o do Python. Com NFKD e a remoção das marcas, deu a mesma ordem dos 645 municípios de SP sem ajuste.
- **Formato do `coletado_em`:** a mesma armadilha do Java, com outro nome. O `time.RFC3339Nano` corta os zeros à direita, e foi preciso um *layout* fixo com milissegundos (`2006-01-02T15:04:05.000Z07:00`).
- **Nomes de métricas:** o `client_golang` não acrescenta sufixo de unidade, e o nome do contrato saiu direto. A regra do E4 se confirma: o contrato nomeia a métrica, e cada implementação escolhe o tipo que não altera o nome.
- **Erros:** sem suporte nativo à RFC 9457 na biblioteca padrão, o `problem+json` foi montado à mão, como no E1, num adaptador único. **Novo achado:** o formato único de erro depende também da camada abaixo do framework. O `net/http` recusa um caminho com escape inválido antes de qualquer handler, com 400 em texto puro, e foi preciso sanear a linha do pedido num `net.Listener` próprio. No E4, o Tomcat tinha feito o mesmo. **Regra para os próximos serviços:** a suíte de caixa-preta deve sempre ter cenários de entrada mal formada (caminho, *query*, método, `Accept`), porque é ali que cada pilha HTTP foge do contrato do seu jeito.
- **Configuração:** a leitura das variáveis `LOCALIDADES_*` foi escrita à mão, com as mesmas mensagens do E1. O `strconv.ParseFloat` aceita `NaN` e `Inf`, que precisaram ser recusados explicitamente (a mesma lacuna da T049 do E4).
- **Comparação completa:** `specs/004-localidades-go/RESULTS.md`.

## Confirmação no E8 (Rust, 2026-11-28)

As convenções funcionaram numa quarta linguagem, de novo **sem mudar o contrato**. Os 82 cenários da suíte de caixa-preta passaram contra o E8, e, contra o IBGE real, os corpos das quatro implementações foram idênticos nos mesmos 8 pedidos. O que o E8 acrescentou:

- **Ordenação sem acento:** NFKD com `unicode-normalization`, remoção das marcas combinantes e *casefold* com `caseless` deram a mesma ordem dos 645 municípios de SP, sem ajuste.
- **Formato do `coletado_em`:** formatado à mão, com milissegundos fixos e o sufixo `Z`, para não depender da representação padrão do `time`.
- **Nomes de métricas:** o `prometheus` 0.14.0 não acrescenta sufixo de unidade, e o `TextEncoder` escreve só o formato texto, sem negociar pelo `Accept`. A regra do E4 se confirma pela terceira vez.
- **Erros:** o `problem+json` sai de um único `IntoResponse`, e o operador `?` propaga o erro até ele. A correlação no corpo do erro exigiu levar o estado do pedido num `task_local`, porque o `IntoResponse` não recebe o pedido.
- **Entrada mal formada:** a regra do E7 se confirmou como a mais útil das convenções. A pilha do Rust (hyper e axum) não decide nada antes da aplicação, ao contrário do Tomcat e do `net/http`, mas cada extrator do axum tem a sua resposta de erro pronta, fora do contrato. A rejeição do `Path` e a leitura da *query* crua resolveram. Os cenários de entrada mal formada da suíte foram o que garantiu isso.
- **Configuração:** o `parse::<f64>()` aceita `inf` e `NaN`, a mesma lacuna da T049 do E4, agora na terceira linguagem seguida. Fica como regra: **toda leitura de número de configuração precisa recusar valores não finitos explicitamente**.
- **Cliente que desiste:** registrado com 499 e sem contar como erro, como no E7. Em Rust, isso exigiu uma guarda com `Drop`, porque o futuro do pedido é descartado inteiro.
- **Comparação completa:** `specs/005-localidades-rust/RESULTS.md`.

## Uso no E2 (Python, séries do Banco Central, 2026-12-13)

O E2 é o primeiro serviço com **outra fonte e outro contrato** (`contracts/series-bcb/openapi.yaml`). As convenções valeram sem mudança, e o E2 acrescentou quatro extensões compatíveis:

- **`consultas` no `meta`:** uma resposta montada a partir de várias consultas (blocos de década de uma série, ou duas séries nos indicadores atuais) mantém os campos da ADR e ganha a lista `consultas`, com `url_fonte`, `coletado_em` e `desatualizado` de cada uma. Com uma consulta, `url_fonte` é a URL dela; com várias, é a base da fonte, `coletado_em` é a coleta **mais antiga** e `desatualizado` é verdadeiro se qualquer uma for. Quem lê só os campos da ADR continua com uma procedência verdadeira e conservadora (`specs/006-series-bcb/research.md`, R9).
- **`MetaCatalogo`:** dados que não vêm de consulta (o catálogo fixo de séries) levam `fonte`, `url_documentacao`, `licenca` e `verificado_em` (a data em que o catálogo foi conferido), sem `coletado_em`, em vez de inventar uma coleta.
- **Números exatos como `number`:** valores publicados como texto decimal são lidos como `Decimal` e saem como número JSON só depois de verificar a ida e volta (`Decimal(repr(float(v))) == v`). Um valor inexato vira `resposta-inesperada-da-fonte`. Zeros à direita não são preservados, e o contrato diz isso (R6).
- **Contrato verificado nos próprios testes:** com uma implementação só, não há suíte de caixa-preta. Cada resposta dos testes de integração (sucesso e erro) é validada contra o `openapi.yaml` com `jsonschema`, e o contrato é validado com `openapi-spec-validator` (R11). Se o serviço ganhar uma segunda implementação, a suíte separada nasce então.

A regra do E7 sobre entrada mal formada continuou útil: os testes do E2 cobrem caminhos com escape inválido (`/v1/series/%ZZ`) e parâmetros lidos crus da *query*, para que todo erro saia em `problem+json`. Resultado completo: `specs/006-series-bcb/RESULTS.md`.

## Uso no E3 (Python, proposições da Câmara, 2026-12-13)

O E3 é o primeiro serviço sobre uma fonte **paginada, com identificadores próprios e dados que mudam durante o dia** (`contracts/proposicoes-camara/openapi.yaml`). As convenções valeram sem mudança, inclusive a extensão `consultas` do E2. Três práticas novas, compatíveis com a ADR:

- **Paginação traduzida sobre a da fonte:** o consumidor escolhe `pagina` e `itens` (1 a 100), e a resposta traz `paginacao {pagina, itens, total, paginas}`, como a ADR prevê. Por baixo, cada página do consumidor vira até 2 páginas de 100 da fonte, e a cópia guardada é **por página da fonte**, não por página do consumidor, para que páginas vizinhas reaproveitem a mesma consulta. Quando a fonte informa total 0 além do fim, o serviço faz uma consulta extra de 1 item para obter o total real (`specs/007-proposicoes-camara/research.md`, R5). Cada página da fonte usada entra em `meta.consultas`.
- **Recursos endereçados pelo identificador da fonte quando a identificação usual não é única:** "PEC 45/2019" corresponde a dois registros na Câmara. A busca devolve as candidatas, e as demais rotas usam o `id` da fonte (`/v1/proposicoes/{id}`, `/v1/votacoes/{id}`), sem que o serviço escolha por conta própria (R4).
- **Validade da cópia por recurso:** a ADR não fixa a validade, e o E3 a varia pelo dado. Votação encerrada (data anterior a hoje) vale 24 h, e o resto 1 h. A validade pode depender do próprio dado obtido (R10). O `meta` continua dizendo a coleta e se a cópia está desatualizada, então a variação não muda o contrato.

Resultado completo: `specs/007-proposicoes-camara/RESULTS.md`.

## Uso no E5 (Java, simulador de crédito, 2026-12-13)

O E5 é o primeiro serviço do laboratório que **calcula em vez de repassar** (`contracts/simulador-credito/openapi.yaml`). As convenções valeram sem mudança: `{dados, meta}`, problem+json com `correlacao_id`, `X-Correlation-Id`, `/health` e `/metrics`. Quatro práticas novas, compatíveis com a ADR:

- **A primeira rota POST, sem estado.** `POST /v1/simulacoes` e `POST /v1/simulacoes/comparacao` recebem um pedido em JSON e devolvem o cálculo, sem guardar nada. O POST vem do tamanho e da estrutura da entrada (tarifas, carência e até 120 pagamentos extras), não de uma escrita. A mesma entrada dá a mesma resposta, a menos de `meta.calculado_em` e da taxa de referência do dia. O `meta` do cálculo traz `calculado_em`, `versao_regras`, `premissas` (id e texto) e `aviso`, no lugar da procedência de uma fonte.
- **Dinheiro e taxas como texto com casas fixas.** Dinheiro sai como `"338.70"` (2 casas), taxas em percentual como `"1.990000"` (6 casas) e o CET como `"28.36"`. A entrada aceita texto ou número JSON, sempre lido pelo texto. É o contraste com o E2, que publica números JSON exatos (o valor da fonte, sem transformação). No E5 o número é produzido pelo serviço, com arredondamento documentado (meio para cima nos centavos), e o texto deixa as casas explícitas para quem consome sem `BigDecimal`.
- **`erros` com todos os campos na entrada inválida.** O 400 `entrada-invalida` ganha a extensão `erros: [{campo, mensagem}]`, com **todos** os campos recusados de uma vez, na ordem do pedido e com o caminho do campo (`tarifas[0].valor`, `pagamentos_extras[1].mes`). O `detail` continua resumindo. A validação termina antes de qualquer consulta a outro serviço.
- **Procedência repassada de outro serviço do laboratório.** Quando a taxa vem da Selic ou de uma taxa média, `meta.taxa_referencia` repete a procedência dada pelo E2: fonte, `url_fonte` do SGS, licença, `coletado_em` da coleta original no Banco Central e `desatualizado`. Em `consultas`, ela acrescenta a URL do E2 consultada, a hora da consulta e se o E5 usou a própria cópia vencida. `desatualizado` é verdadeiro se o E2 **ou** o E5 serviram cópia vencida. Assim, a data que importa (a da coleta no Banco Central) atravessa os dois serviços sem se perder.

Resultado completo: `specs/008-simulador-credito/RESULTS.md`.

## Uso no E6 (Python, Portal da Transparência, 2026-12-14)

O E6 é o primeiro serviço com **chave de API, limite de requisições da fonte e trabalho que não cabe num pedido** (`contracts/portal-transparencia/openapi.yaml`). As convenções valeram sem mudança, inclusive `consultas` no `meta` (uma por página da fonte, ou uma por programa nos benefícios) e `erros` na entrada inválida. Três práticas novas, compatíveis com a ADR:

- **Três tipos de erro novos, todos sobre a capacidade do serviço, e não sobre o pedido:**
  - `servico-nao-configurado` (503): falta a chave da fonte. O serviço sobe mesmo assim, porque a cópia guardada e a saúde continuam úteis, e não consulta a fonte;
  - `credenciais-recusadas` (502): a fonte recusou a chave (401 ou 403). É distinto de `fonte-indisponivel`, porque tentar de novo não resolve, e nunca repete o corpo da fonte;
  - `servico-no-limite` (503, com `Retry-After`): o pedido não sairia da fila de consultas dentro do prazo, ou a fila de tarefas está cheia. O cliente sabe quando voltar, e o serviço não gasta uma vaga do limite com quem já desistiu.
- **Trabalho assíncrono com tarefa:** um período de até 120 meses não cabe num pedido, porque o limite da fonte o faz durar minutos. `POST /v1/tarefas` responde **202** com `Location: /v1/tarefas/{id}` e o estado (`na_fila`, `em_andamento`, `concluida`, `falhou`). O mesmo pedido, enquanto a tarefa está ativa, responde **200** com a mesma tarefa (deduplicação), e um pedido com todos os meses já guardados nasce concluído. `GET /v1/tarefas/{id}` só lê o estado, sem consultar a fonte. Depois da validade do resultado, ou de um reinício (as tarefas vivem na memória), a resposta é **404** com a explicação. O resultado é uma série de meses, cada um com o seu `meta`, e conta quantos meses vieram de cópia vencida (`meses_desatualizados`).
- **`/health` com `chave_configurada`:** a saúde diz se a chave existe, como booleano, sem mostrar nada dela. A chave fica num tipo próprio, cuja representação em texto é `***`. Ela só sai desse tipo no cabeçalho enviado à fonte, e a suíte procura uma chave canário, até em trechos de 8 caracteres, em toda resposta, cabeçalho e registro dos testes de integração.

Resultado completo: `specs/009-portal-transparencia/RESULTS.md`.

## Uso no E9 (Python, indicadores da CVM, 2026-12-15)

O E9 serve uma base construída a partir de arquivos, e não consulta a fonte a cada pedido (`contracts/indicadores-cvm/openapi.yaml`). As convenções valeram sem mudança, com quatro práticas novas, compatíveis com a ADR:

- **Dois tipos de erro novos:**
  - `ano-nao-carregado` (404): nenhum dos anos pedidos está na base, ou a base está vazia. A mensagem lista os anos e aponta `POST /v1/cargas`, e o corpo traz `anos`;
  - `carga-em-andamento` (409, com `Location: /v1/cargas/{id}`): já há uma carga com outros anos. O cliente sabe onde acompanhar a que está em curso.
- **A carga como trabalho assíncrono:** `POST /v1/cargas` responde **202** com `Location`, como as tarefas do E6, e **200** com a mesma carga quando os anos são os da carga em curso. As falhas da fonte (`fonte-indisponivel`, `fonte-lenta`, `ano-nao-publicado`) e da transformação viram o estado `falhou` da carga, com uma mensagem fixa, e não um erro HTTP do pedido de leitura.
- **`meta.arquivos` no lugar de `consultas`:** a procedência é a lista dos arquivos da CVM que formaram a resposta, com URL, data do arquivo e data da coleta. Cada ano traz ainda a versão, a data de entrega e o link do documento entregue. A comparação com o E2 carrega o `meta` do E2 dentro dela.
- **Indicadores como texto com 2 casas:** percentuais e razões saem como texto com casas fixas, arredondados só na resposta (meio para cima), como dinheiro e taxas no E5. Os valores-base em reais saem como texto com 2 casas. Um indicador vazio vem com `valor: null` e `motivo`.

Resultado completo: `specs/010-indicadores-cvm/RESULTS.md`.
