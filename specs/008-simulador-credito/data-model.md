# Data Model: E5 — Simulador de crédito (SAC e Price)

**Data**: 2026-12-13 | **Plano**: [plan.md](plan.md) | **Decisões**: [research.md](research.md)

Os nomes abaixo são os do contrato (`contracts/simulador-credito/openapi.yaml`), em `snake_case`. Dinheiro e taxas são **texto decimal** (R3, R12): dinheiro com 2 casas (`"1234.50"`), taxas em percentual com 6 casas (`"1.000000"`). Na entrada, dinheiro e taxas também são aceitos como número JSON, lidos pelo texto.

## Entradas

### PedidoSimulacao (corpo de `POST /v1/simulacoes`)

| Campo | Tipo | Regra |
|---|---|---|
| `valor` | dinheiro | obrigatório; de `100.00` a `100000000.00`; no máximo 2 casas. É o valor **desejado** (o que o tomador quer receber) |
| `prazo_meses` | inteiro | obrigatório; de 1 a 600; meses de amortização, sem contar a carência |
| `sistema` | `sac` \| `price` | obrigatório (na comparação, ausente) |
| `data_contratacao` | data `AAAA-MM-DD` | opcional, padrão hoje em `America/Sao_Paulo`; de `2000-01-01` até hoje + 1 ano |
| `taxa` | Taxa | obrigatório; uma das três formas (abaixo) |
| `tomador` | `pessoa_fisica` \| `pessoa_juridica` | opcional, padrão `pessoa_fisica`; define as alíquotas de IOF e restringe as modalidades |
| `iof` | Iof | opcional; sem ele, não há IOF |
| `seguro` | Seguro | opcional; sem ele, seguro zero |
| `tarifas` | lista de Tarifa | opcional; até 10 |
| `carencia` | Carencia | opcional |
| `pagamentos_extras` | lista de PagamentoExtra | opcional; até 120; no máximo um por mês |

**Validação (FR-029):** todas as regras são verificadas **antes** do cálculo e antes de qualquer consulta ao E2. A resposta `entrada-invalida` lista **todos** os campos recusados (`erros: [{campo, mensagem}]`), não só o primeiro.

### Taxa (exatamente uma forma; FR-020)

| Forma | Campos | Regra |
|---|---|---|
| `informada` | `valor` (taxa em %), `periodo` (`mensal` \| `anual`) | `valor` ≥ 0, até 6 casas; a taxa mensal resultante ≤ 30% |
| `selic` | `spread` (p.p. ao ano, opcional, padrão `0`) | a taxa anual resultante ≥ 0 e a mensal ≤ 30% |
| `media_mercado` | `modalidade` (id do catálogo), `spread` (p.p. ao ano, opcional, padrão `0`) | a modalidade existe e é do mesmo tipo de tomador; a taxa resultante ≥ 0 e a mensal ≤ 30% |

Mais de uma forma, ou nenhuma, é `entrada-invalida`. O spread pode ser negativo.

### Iof

| Campo | Tipo | Regra |
|---|---|---|
| `forma_pagamento` | `a_vista` \| `incorporado` | obrigatório quando não isento |
| `isento` | booleano | padrão `false`; `true` registra a isenção como **declarada** (FR-012) |

Com `isento: false`, a `data_contratacao` precisa cair num período da tabela de alíquotas (R8). Pessoa jurídica entre 2025-05-23 e 2025-07-15 é recusada com o motivo.

### Seguro

| Campo | Tipo | Regra |
|---|---|---|
| `tipo` | `fixo` \| `percentual_saldo` | obrigatório |
| `valor` | dinheiro (fixo) ou taxa em % ao mês (percentual) | fixo: de `0.01` a `100000.00`; percentual: de `0.000001` a `5.000000` |

O seguro é pago com cada parcela (inclusive na carência) e não entra no valor financiado nem na base do IOF.

### Tarifa

| Campo | Tipo | Regra |
|---|---|---|
| `nome` | texto | de 1 a 60 caracteres, aparado; nomes repetidos são aceitos |
| `valor` | dinheiro | de `0.01` a `1000000.00` |
| `forma_pagamento` | `a_vista` \| `incorporada` | obrigatório |

### Carencia

| Campo | Tipo | Regra |
|---|---|---|
| `meses` | inteiro | de 1 a 60; menor que `prazo_meses` |
| `juros` | `pagos` \| `incorporados` | obrigatório |

### PagamentoExtra

| Campo | Tipo | Regra |
|---|---|---|
| `mes` | inteiro | número da parcela depois da qual o pagamento é feito; entre a 1ª e a última parcela de amortização (`carencia + 1` a `carencia + prazo_meses − 1`) |
| `valor` | dinheiro | ≥ `0.01` |
| `efeito` | `reduzir_prazo` \| `reduzir_parcela` | obrigatório |

Dois pagamentos no mesmo `mes` são `entrada-invalida` (R13). Um pagamento maior que o saldo quita a operação e encerra a tabela; o excedente não é usado (FR-027).

## Saídas

### Simulacao (`dados` de `POST /v1/simulacoes`)

| Campo | Descrição |
|---|---|
| `sistema` | `sac` \| `price` |
| `taxa` | TaxaUsada |
| `valor_desejado` | o `valor` do pedido |
| `valor_financiado` | desejado + tarifas incorporadas + IOF incorporado (R8) |
| `valor_liberado` | desejado − tarifas à vista − IOF à vista; é o `FC_0` do CET |
| `iof` | IofCalculado ou `null` |
| `tarifas` | lista com `nome`, `valor` e `forma_pagamento`, como informadas |
| `parcelas` | lista de Parcela, em ordem |
| `prazo_final_meses` | número de parcelas de fato (menor que o informado quando um pagamento extra reduz o prazo ou quita) |
| `totais` | Totais |
| `cet` | Cet |
| `economia_juros` | dinheiro ou `null`; só com pagamentos extras: juros da simulação sem extras − juros desta (FR-028) |

### Parcela

| Campo | Descrição |
|---|---|
| `numero` | de 1 em diante, contando a carência |
| `vencimento` | data `AAAA-MM-DD` (R5) |
| `carencia` | booleano |
| `juros` | juros do mês; na carência com juros incorporados, é o valor somado ao saldo, e `juros_pagos` é zero |
| `juros_pagos` | a parte dos juros paga nesta parcela |
| `amortizacao` | redução do saldo pela parcela (sem o pagamento extra) |
| `seguro` | seguro do mês |
| `valor` | `juros_pagos + amortizacao + seguro` |
| `pagamento_extra` | dinheiro ou `null`; o valor efetivamente usado depois desta parcela |
| `saldo` | saldo devedor depois da parcela e do pagamento extra |

### Totais

`valor_pago` (soma de `valor` das parcelas + pagamentos extras + tarifas à vista + IOF à vista), `juros` (soma de `juros_pagos`), `juros_incorporados` (soma dos juros da carência somados ao saldo), `amortizacao` (soma de `amortizacao` + pagamentos extras), `seguro`, `tarifas`, `iof`, `pagamentos_extras`.

**Invariantes (FR-005, SC-004; verificados em todo teste):**

- `amortizacao total = valor_financiado + juros_incorporados`;
- o `saldo` da última parcela é `0.00`;
- cada total é exatamente a soma da sua coluna;
- no Price, `juros_pagos + amortizacao` é igual em todas as parcelas de um trecho, exceto a última do trecho; no SAC, `amortizacao` é igual em todas as parcelas de um trecho, exceto a última (FR-004; trecho em R4).

### TaxaUsada

| Campo | Descrição |
|---|---|
| `forma` | `informada` \| `selic` \| `media_mercado` |
| `mensal` | taxa mensal usada, em % com 6 casas (exibição; o cálculo usa 34 dígitos, R3) |
| `anual` | taxa anual equivalente, em % com 6 casas |
| `referencia` | ReferenciaTaxa ou `null` |
| `spread` | p.p. ao ano ou `null` |

### ReferenciaTaxa

`tipo` (`selic` \| `media_mercado`), `modalidade` (id e nome, ou `null`), `serie` (código SGS, texto), `nome_serie`, `valor` (% a.a., como publicado), `data_referencia` (`AAAA-MM-DD`; nas taxas médias, o dia 1º do mês de referência), e a procedência no `meta` da resposta.

### IofCalculado

`isento` (booleano), `isencao_declarada` (booleano), `forma_pagamento`, `aliquota_diaria` (%), `aliquota_adicional` (%), `diario` (dinheiro), `adicional` (dinheiro), `total` (dinheiro), `norma` (texto: dispositivos do Decreto 6.306/2007 e a redação aplicada) e `vigencia` (`{inicio, fim}` do período usado).

### Cet

`anual` (% com 2 casas, `HALF_EVEN`, ou `null`), `mensal_equivalente` (% com 6 casas, ou `null`), `motivo` (texto, só quando `null`; FR-018), `norma` ("Resolução CMN nº 4.881/2020, art. 4º").

### Comparacao (`dados` de `POST /v1/simulacoes/comparacao`)

`sac` e `price`, cada um um **ResumoSistema** (`primeira_parcela`, `ultima_parcela`, `maior_parcela`, `valor_pago`, `juros`, `cet_anual`, `prazo_final_meses`), e `diferencas` (`valor_pago` e `juros`, sempre `price − sac`). Cada resumo é tirado da mesma simulação que `POST /v1/simulacoes` daria com o mesmo pedido (FR-010). A resposta não diz qual é "melhor" (FR-034).

### Catálogos (`GET /v1/modalidades`, `GET /v1/iof/aliquotas`)

- **Modalidade:** `id`, `nome`, `tomador`, `serie` (código SGS), `unidade` (`% a.a.`), `verificacao` (`confirmado`), `url_documentacao`. Mais a entrada fixa da Selic (série 432). Fonte: R11.
- **AliquotaIof:** `tomador`, `inicio`, `fim` (ou `null`), `diaria`, `adicional`, `teto_dias` (365), `norma`, `verificacao` (`confirmado` \| `parcial`), e os períodos **não oferecidos** com o motivo. Fonte: R8.

Os catálogos não consultam o E2. O `meta` deles traz `verificado_em` (2026-12-13), como o `MetaCatalogo` do E2.

## Meta

Toda resposta de simulação ou comparação traz (FR-032, FR-033):

| Campo | Descrição |
|---|---|
| `calculado_em` | UTC, ISO 8601 com milissegundos e `Z` |
| `versao_regras` | data da versão das regras de cálculo, por exemplo `"2026-12-13"` |
| `premissas` | lista de `{id, texto}`: arredondamento, conversão de taxa, vencimento, juros mensais, IOF (cálculo, incorporado, carência, pagamentos extras), CET (norma, dias corridos, mensal derivado), taxa de referência (o que ela é, sem indexador), isenção declarada |
| `aviso` | texto fixo: é uma simulação; os valores reais dependem da instituição e do contrato; o serviço não recomenda crédito nem compara ofertas reais |
| `taxa_referencia` | só com Selic ou taxa média: `fonte`, `url_fonte`, `url_documentacao`, `licenca`, `coletado_em`, `desatualizado`, `consultas` (as consultas ao E2, cada uma com `url`, `coletado_em` e `desatualizado`) |

## Cópia guardada das taxas de referência

| Chave | Conteúdo | Validade |
|---|---|---|
| `selic` | a meta Selic, a data de referência e a procedência do E2 | `SIMULADOR_CREDITO_VALIDADE_S` (1 h) |
| `serie:{codigo}` | a última observação (ordenada por data) e a procedência do E2 | 1 h |

Estados: `acerto` (dentro da validade), `falta` (consultou o E2) e `desatualizado` (o E2 falhou e a cópia vencida foi usada). Pedidos simultâneos pela mesma chave compartilham uma consulta, inclusive na falha (R7).
