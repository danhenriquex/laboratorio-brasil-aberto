# Data Model: E6 — Portal da Transparência: recursos federais por município

**Data**: 2026-12-13 | **Plano**: [plan.md](plan.md) | **Decisões**: [research.md](research.md)

Os nomes abaixo são os campos do contrato ([`contracts/portal-transparencia/openapi.yaml`](../../contracts/portal-transparencia/openapi.yaml)). Entre parênteses, o campo de origem na API do Portal. Dinheiro sai como texto com 2 casas (`"1547928.64"`), e mês como `AAAA-MM`.

## Entradas

| Campo | Regra | Origem |
|---|---|---|
| `codigo_ibge` | 7 dígitos; os 2 primeiros são um código de UF válido (11–17, 21–29, 31–33, 35, 41–43, 50–53) | `codigoIbge` |
| `mes` | `AAAA-MM`, de `2004-01` até o mês corrente em `America/Sao_Paulo` | `mesAno` (AAAAMM) |
| Corpo de `POST /v1/tarefas` | `{dados, codigo_ibge, inicio, fim}`, sem outros campos | — |
| `dados` | `transferencias` ou `beneficios` | — |
| `inicio`, `fim` | meses válidos; `inicio` ≤ `fim`; até `TRANSPARENCIA_PERIODO_MAX_MESES` meses, contando os dois | — |
| `id` da tarefa | UUID 4 em texto | — |

Fora dessas regras: `entrada-invalida`, com um item por campo recusado, antes da fila e da fonte.

## Entidades de saída

### MesTransferencias (US1)

| Campo | Tipo | Regra |
|---|---|---|
| `municipio` | `{codigo_ibge}` | o código pedido. As transferências não trazem nome, e os benefícios trazem `nome` e `uf` |
| `mes` | `AAAA-MM` | |
| `publicado` | booleano | `false` quando a fonte devolveu lista vazia (R5) |
| `total` | dinheiro | soma exata de `por_tipo[].total` |
| `por_tipo` | lista de `TotalPorTipo` | os 2 tipos da fonte, sempre presentes, com zero quando não houver item |
| `por_tipo_favorecido` | lista de `{tipo_favorecido, total}` | como a fonte publica `tipoFavorecido`, ordem alfabética |
| `itens` | lista de `ItemTransferencia` | em ordem de `tipo`, depois de `valor` decrescente e depois de `id` |
| `premissas` | lista de `{id, texto}` | o que o total cobre e não cobre (R4), e a ambiguidade da lista vazia (R5) |

### TotalPorTipo

| Campo | Tipo | Origem |
|---|---|---|
| `id` | inteiro, 1 ou 2 | catálogo `/despesas/tipo-transferencia` |
| `nome` | texto | `tipoTransferencia` |
| `reconhecido` | booleano | `false` se o nome não estiver no catálogo (caso de borda: tipo novo) |
| `total` | dinheiro | soma dos itens do tipo |
| `itens` | inteiro | quantos itens |

### ItemTransferencia

| Campo | Tipo | Origem |
|---|---|---|
| `id` | inteiro | `id` |
| `tipo` | texto | `tipoTransferencia` |
| `valor` | dinheiro | `valor` (texto `"1.234,56"`) |
| `orgao` | `{codigo, nome}` | `orgao` |
| `tipo_favorecido` | texto | `tipoFavorecido` |
| `favorecido` | `{codigo, nome}` ou `null` | `favorecido`; **`null` quando `tipo_favorecido` indica pessoa física** (FR-028) |
| `funcao`, `programa`, `acao` | `{codigo, nome}` | `funcao`, `programa`, `acao` |
| `modalidade` | `{codigo, nome}` | `modalidadeAplicacaoDespesa` |

`grupoDespesa` e `elementoDespesa` são descartados: na sondagem, a maioria vinha "MU", "Múltiplo".

### MesBeneficios (US5)

| Campo | Tipo | Regra |
|---|---|---|
| `municipio` | `{codigo_ibge, nome, uf}` | do primeiro programa com dado. Sem nenhum, só o código |
| `mes` | `AAAA-MM` | |
| `programas` | lista de `BeneficioPrograma` | um por programa do catálogo, na ordem do catálogo |
| `total` | dinheiro | soma dos programas publicados |
| `premissas` | lista | só números agregados; sem dado de pessoa |

### BeneficioPrograma

| Campo | Tipo | Origem |
|---|---|---|
| `programa` | `{id, nome}` | catálogo (R6); `nome` de `tipo.descricaoDetalhada` |
| `publicado` | booleano | `false` com lista vazia |
| `valor` | dinheiro ou `null` | `valor`, lido como `Decimal`; `null` se não publicado |
| `beneficiarios` | inteiro ou `null` | `quantidadeBeneficiados` |
| `meta` | `Meta` | procedência da consulta deste programa |

### Programa (catálogo, `GET /v1/programas`)

`{id, nome, rota_fonte}`. São os 11 programas do R6, em ordem fixa.

### Tarefa (US2)

| Campo | Tipo | Regra |
|---|---|---|
| `id` | UUID | |
| `dados` | `transferencias` ou `beneficios` | |
| `codigo_ibge`, `inicio`, `fim` | | como pedido |
| `estado` | `na_fila`, `em_andamento`, `concluida`, `falhou` | ver transições |
| `meses_total` | inteiro | meses do período |
| `meses_obtidos` | inteiro | de 0 a `meses_total`; conta também os meses que já estavam guardados |
| `criada_em`, `iniciada_em`, `concluida_em`, `expira_em` | instantes UTC ou `null` | `expira_em` = `concluida_em` + validade do resultado |
| `resultado` | `Serie` ou `null` | só em `concluida` |
| `erro` | `Problem` ou `null` | só em `falhou` |

**Transições:**

```text
(criação) ──► na_fila ──► em_andamento ──► concluida
    │                         │
    │                         └──► falhou   (um mês falhou sem cópia; ou prazo da tarefa)
    └──► concluida            (todos os meses já guardados, FR-010)
```

- Pedido igual a uma tarefa `na_fila` ou `em_andamento`: devolve essa tarefa (FR-009a).
- Depois de `expira_em`, a tarefa some e o `GET` dá `nao-encontrado`.
- Um reinício do processo perde todas as tarefas (FR-009c).

### Serie (resultado de uma tarefa)

| Campo | Tipo | Regra |
|---|---|---|
| `dados` | `transferencias` ou `beneficios` | |
| `codigo_ibge`, `inicio`, `fim` | | |
| `meses` | lista de `MesTransferencias` ou `MesBeneficios` | um por mês, em ordem, sem lacunas; cada um com o seu `meta` |
| `total` | dinheiro | soma exata dos totais dos meses |
| `meses_desatualizados` | inteiro | quantos meses vieram de cópia vencida |

## Envelope e procedência

- Respostas de dados: `{dados, meta}`, como no E1 ao E3. Para tarefas: `{dados: Tarefa}`, e cada mês do resultado tem o seu `meta`.
- **Meta:** `fonte`, `url_fonte`, `url_documentacao`, `licenca`, `coletado_em`, `desatualizado` e `consultas` (`[{url_fonte, coletado_em, desatualizado}]`, uma por página ou programa). As URLs **nunca** contêm a chave (R12).
- **Problem** (`application/problem+json`): `type`, `title`, `status`, `detail`, `instance` e `correlacao_id`; `erros` em `entrada-invalida`; e, em `servico-no-limite`, o cabeçalho `Retry-After`.

## Estado em memória (não exposto)

| Estrutura | Chave | Validade |
|---|---|---|
| Cópia de transferências | `transferencias:{ibge}:{AAAAMM}` | 24 h |
| Cópia de benefício | `beneficio:{programa}:{ibge}:{AAAAMM}` | 24 h |
| Catálogo de tipos | `tipos` | 7 dias |
| Janela do limitador | instantes das consultas dos últimos 60 s | deslizante |
| Fila de espera | duas classes (`interativa`, `tarefa`) | até o prazo do pedido |
| Tarefas | `id`; índice `(dados, ibge, inicio, fim)` só para as ativas | até `expira_em` |
