# Data Model: E2 — Séries do Banco Central e expectativas de mercado

**Data**: 2026-12-05 | **Spec**: [spec.md](spec.md) | **Contrato**: [contracts/series-bcb/openapi.yaml](../../contracts/series-bcb/openapi.yaml)

Entidades expostas pelo serviço e a origem de cada campo nas fontes (R3 e R8). Códigos saem como texto (ADR 0001), valores como número exato (R6) e datas como `AAAA-MM-DD`.

## Entidades expostas

### Serie (catálogo)

| Campo | Tipo | Regra | Origem |
|---|---|---|---|
| `codigo` | texto | `^\d{1,5}$` (`432`, `433`, `13522`) | catálogo fixo (R3) |
| `nome` | texto | não vazio | catálogo fixo; nome oficial da 433 e da 13522 não verificado (R3) |
| `unidade` | texto | não vazio (`% a.a.`, `% no mês`, `% em 12 meses`) | catálogo fixo |
| `periodicidade` | texto | `diaria` ou `mensal` | catálogo fixo, confirmado pelas respostas |
| `inicio` | data | primeira observação conhecida | sondagem de 2026-12-05 (R3) |
| `url_documentacao` | texto (URL) | oficial | página de metadados do SGS (e a do conjunto, para a 432) |
| `verificacao` | texto | `confirmado` ou `nao-verificado` | grau de verificação do nome e da unidade (Constituição III) |

Catálogo, na ordem em que aparece na resposta:

1. `432`: meta Selic, diária;
2. `433`: IPCA mensal;
3. `13522`: IPCA em 12 meses.

### Observacao

| Campo | Tipo | Regra | Origem no SGS |
|---|---|---|---|
| `data` | data | `AAAA-MM-DD`; nas mensais é sempre o dia 1º | `data` (`dd/MM/aaaa`), convertido sem trocar dia e mês |
| `valor` | número | exato como publicado (R6) | `valor` (texto, `^-?\d+(\.\d+)?$`) |

As observações saem em ordem cronológica crescente, sem repetição de data. Dias sem observação não aparecem (FR-007).

### SerieObservada (resposta de `/v1/series/{codigo}/observacoes`)

| Campo | Tipo | Regra |
|---|---|---|
| `serie` | Serie resumida (`codigo`, `nome`, `unidade`, `periodicidade`) | obrigatório |
| `inicio` | data | o início efetivamente usado (o pedido ou o padrão, R13) |
| `fim` | data | o fim efetivamente usado |
| `observacoes` | lista de Observacao | pode ser vazia |

### IndicadorAtual

| Campo | Tipo | Regra | Origem |
|---|---|---|---|
| `serie` | Serie resumida | obrigatório | catálogo |
| `data_referencia` | data | a data da observação mais recente | `ultimos/1` |
| `valor` | número | exato | `ultimos/1` |

### IndicadoresAtuais (resposta de `/v1/indicadores/atuais`)

| Campo | Tipo | Regra |
|---|---|---|
| `selic_meta` | IndicadorAtual | série 432 |
| `ipca_12_meses` | IndicadorAtual | série 13522 |

### Expectativa

| Campo | Tipo | Regra | Origem em `ExpectativasMercadoAnuais` |
|---|---|---|---|
| `indicador` | texto | `selic` ou `ipca` | `Indicador` (`Selic`, `IPCA`) |
| `ano_referencia` | texto | `^\d{4}$` | `DataReferencia` |
| `mediana` | número | exato (R6) | `Mediana` |
| `numero_respondentes` | inteiro ou nulo | ≥ 0 | `numeroRespondentes` |

### ExpectativasRecentes (resposta de `/v1/expectativas` e `/v1/expectativas/{indicador}`)

| Campo | Tipo | Regra |
|---|---|---|
| `data_pesquisa` | data | a `Data` mais recente na resposta da fonte |
| `base_calculo` | texto | fixo: `expectativas informadas nos 30 dias anteriores à data da pesquisa` (`baseCalculo = 0`, R8) |
| `expectativas` | lista de Expectativa | ordem: indicador (`selic`, `ipca`), depois ano |
| `ausentes` | lista de `{indicador, ano_referencia}` | pares pedidos sem linha na data mais recente; pode ser vazia |

Os anos pedidos são o ano corrente e o seguinte, em `America/Sao_Paulo` (R13). Com `{indicador}`, só esse indicador aparece.

### Procedencia (`meta`)

| Campo | Tipo | Regra |
|---|---|---|
| `fonte` | texto | `Banco Central do Brasil — SGS` ou `Banco Central do Brasil — Expectativas de Mercado (Focus)` |
| `url_fonte` | texto (URL) | a URL consultada; com várias consultas, a base da fonte (R9) |
| `url_documentacao` | texto (URL) | documentação oficial da fonte |
| `licenca` | texto | `ODbL` (FR-010; na 433 e na 13522, por inferência, R3) |
| `coletado_em` | data e hora | ISO 8601 UTC com milissegundos e `Z`; com várias consultas, a mais antiga |
| `desatualizado` | booleano | verdadeiro se qualquer consulta usada veio de cópia vencida |
| `consultas` | lista de `{url_fonte, coletado_em, desatualizado}` | uma por consulta usada (bloco, série ou expectativas); sempre presente, com pelo menos 1 item |

O catálogo (`/v1/series` e `/v1/series/{codigo}`) não consulta a fonte. O `meta` dele tem `fonte`, `url_documentacao`, `licenca` e `verificado_em` (a data em que o catálogo foi conferido, `2026-12-05`), sem `coletado_em`.

### Problema (erro)

Igual à ADR 0001: `type`, `title`, `status`, `detail` e `correlacao_id`. Quando a falha é de uma série, o `detail` cita o código e o nome dela (R10).

## Validação de entrada

| Parâmetro | Regra | Erro |
|---|---|---|
| `codigo` (caminho) | `^\d{1,5}$` | `entrada-invalida` |
| `codigo` fora do catálogo | — | `nao-encontrado` |
| `inicio`, `fim` | data válida `AAAA-MM-DD` (31/02 é inválida) | `entrada-invalida` |
| período | `inicio ≤ fim` | `entrada-invalida` |
| período | `fim − inicio ≤ SERIES_BCB_PERIODO_MAX_ANOS` anos | `entrada-invalida`, com o limite no `detail` |
| só `inicio` | `fim` = hoje | — |
| só `fim` | `inicio` = dia 1º do mesmo mês do ano anterior a `fim` | — |
| nenhum | período padrão (R13) | — |
| `indicador` (caminho) | `selic` ou `ipca` | `nao-encontrado` |
| parâmetro desconhecido na *query* | ignorado | — |

Toda validação acontece antes de qualquer consulta à fonte (FR-012).

## Blocos (interno)

| Campo | Regra |
|---|---|
| `serie` | código do catálogo |
| `ano_inicial` | múltiplo de 10 (1990, 2000, …) |
| intervalo consultado | de `ano_inicial-01-01` até o menor entre `ano_inicial+9-12-31` e hoje |
| chave da cópia | `sgs:{codigo}:{ano_inicial}` |

Um pedido usa os blocos de `década(inicio)` a `década(min(fim, hoje))`. Um período inteiro no futuro não usa bloco nenhum e devolve lista vazia sem consultar a fonte. O 404 `Value(s) not found` da fonte vira bloco vazio (R4).

## Estados da cópia guardada

```text
ausente ──consulta ok──▶ válida ──validade expira──▶ vencida
   │                      ▲                            │
   │                      └────────consulta ok─────────┤
   └──consulta falha──▶ erro (nada guardado)           └──consulta falha──▶ servida como desatualizada
```

- **válida:** servida sem consultar a fonte (`resultado=acerto`).
- **vencida:** um novo pedido consulta a fonte. Se der certo, substitui a cópia. Se falhar, serve a cópia vencida com `desatualizado = true` (`resultado=desatualizado`).
- **consulta única por chave:** pedidos simultâneos pela mesma chave compartilham a mesma consulta e o mesmo resultado, inclusive o erro (FR-017).
- **chaves:**
  - `sgs:{codigo}:{ano_inicial}` (blocos);
  - `sgs:{codigo}:ultimo` (indicadores atuais);
  - `expectativas:anuais`.
