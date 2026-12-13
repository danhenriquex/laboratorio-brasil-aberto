# Data Model: E3 — Proposições da Câmara dos Deputados

**Data**: 2026-12-13 | **Plano**: [plan.md](plan.md) | **Decisões**: [research.md](research.md)

Os nomes abaixo são os campos do contrato ([`contracts/proposicoes-camara/openapi.yaml`](../../contracts/proposicoes-camara/openapi.yaml)). Entre parênteses, o campo de origem na API da Câmara.

## Entradas

### Filtros da busca

| Campo | Regra | Origem |
|---|---|---|
| `tipo` | uma sigla do catálogo de tipos (abaixo), em maiúsculas | `siglaTipo` |
| `numero` | inteiro de 1 a 99999; só vale com outro filtro | `numero` |
| `ano` | inteiro de 1800 até o ano corrente em `America/Sao_Paulo` | `ano` |
| `palavra_chave` | texto de 1 a 100 caracteres, aparado | `keywords` |
| `autor` | texto de 1 a 100 caracteres, aparado | `autor` |
| `pagina` | inteiro ≥ 1, padrão 1 | — |
| `itens` | inteiro de 1 a 100, padrão 100 | — |

- Pelo menos um de `tipo`, `ano`, `palavra_chave` ou `autor` (FR-011).
- A chave de cópia guardada usa os filtros normalizados (aparados; `tipo` em maiúsculas; ordem fixa dos campos) e a **página da fonte**, nunca a página do consumidor (R5).

### Identificadores

| Recurso | Formato | Exemplo |
|---|---|---|
| Proposição | inteiro positivo, até 10 dígitos | `2256735` |
| Votação | texto `^\d{1,10}-\d{1,6}$` | `2196833-373` |

Fora do formato: `entrada-invalida`, sem consultar a fonte.

## Catálogo de tipos (fixo, R6)

| Sigla | Nome |
|---|---|
| `PL` | Projeto de Lei |
| `PLP` | Projeto de Lei Complementar |
| `PEC` | Proposta de Emenda à Constituição |
| `MPV` | Medida Provisória |
| `PDL` | Projeto de Decreto Legislativo |
| `PDC` | Projeto de Decreto Legislativo (sigla anterior a 2019) |
| `PLV` | Projeto de Lei de Conversão |

## Entidades de saída

### ProposicaoResumo (item da busca)

| Campo | Tipo | Origem |
|---|---|---|
| `id` | inteiro | `id` |
| `tipo` | sigla | `siglaTipo` |
| `numero` | inteiro | `numero` |
| `ano` | inteiro | `ano` |
| `identificacao` | texto `"{tipo} {numero}/{ano}"` | montado |
| `ementa` | texto | `ementa`, aparada |
| `data_apresentacao` | data e hora sem fuso | `dataApresentacao` |

### Proposicao

Todos os campos de `ProposicaoResumo`, mais:

| Campo | Tipo | Origem |
|---|---|---|
| `tipo_nome` | texto | `descricaoTipo` |
| `ementa_detalhada` | texto ou nulo | `ementaDetalhada`; vazio vira nulo |
| `autores` | lista de `Autor`, na ordem de assinatura | `/autores` |
| `situacao` | `Situacao` | `statusProposicao` |

### Situacao

| Campo | Tipo | Origem |
|---|---|---|
| `descricao` | texto ou nulo | `descricaoSituacao` |
| `orgao` | `Orgao` | `siglaOrgao` + `/orgaos/{id}` |
| `ultimo_andamento` | texto | `descricaoTramitacao` |
| `despacho` | texto ou nulo | `despacho` |
| `data_hora` | data e hora sem fuso | `dataHora` |
| `regime` | texto ou nulo | `regime` |
| `apreciacao` | texto ou nulo | `apreciacao` |

O serviço não interpreta a situação (FR-004). O apensamento só aparece se a fonte o disser em `descricao` ou `despacho` (R8).

### Orgao

| Campo | Tipo | Origem |
|---|---|---|
| `id` | inteiro | final de `uriOrgao` |
| `sigla` | texto | `sigla` |
| `nome` | texto | `nome` |

### Autor

| Campo | Tipo | Origem |
|---|---|---|
| `nome` | texto | `nome` |
| `tipo` | texto | `tipo`, como publicado |
| `deputado_id` | inteiro ou nulo | final de `uri` quando ela aponta para `/deputados/` |
| `proponente` | booleano | `proponente == 1` |

Sem partido nem UF: a fonte não os informa na autoria (R8).

### Andamento (tramitação)

| Campo | Tipo | Origem |
|---|---|---|
| `sequencia` | inteiro | `sequencia` |
| `data_hora` | data e hora sem fuso | `dataHora` |
| `orgao_sigla` | texto | `siglaOrgao` |
| `descricao` | texto | `descricaoTramitacao` |
| `situacao` | texto ou nulo | `descricaoSituacao` |
| `despacho` | texto ou nulo | `despacho` |

- Ordem: `(data_hora, sequencia)`.
- `sequencia` **não é única** na fonte (PEC 45/2019: 368 andamentos, 363 sequências). Andamentos com a mesma sequência entram todos, como publicados, e no empate vale a ordem da Câmara. Lacunas na numeração ficam como estão. (Corrigido na verificação real; a versão do plano tratava a repetição como `resposta-inesperada-da-fonte`.)

### VotacaoResumo (item da lista de votações)

| Campo | Tipo | Origem |
|---|---|---|
| `id` | texto | `id` |
| `data` | data | `data` |
| `data_hora_registro` | data e hora sem fuso ou nulo | `dataHoraRegistro` |
| `orgao_sigla` | texto | `siglaOrgao` |
| `descricao` | texto | `descricao` |
| `resultado` | `aprovada`, `rejeitada` ou `nao_informado` | `aprovacao` 1, 0 ou nulo |
| `objeto` | texto ou nulo | `proposicaoObjeto` (por exemplo, `REQ 2721/2021`) |

Ordem: `(data, data_hora_registro, id)`.

### Votacao (detalhe)

Todos os campos de `VotacaoResumo`, mais:

| Campo | Tipo | Regra |
|---|---|---|
| `orgao` | `Orgao` | `idOrgao` + `/orgaos/{id}` |
| `nominal` | booleano | `true` se há votos individuais |
| `total_votos` | inteiro ou nulo | número de votos individuais; nulo se não nominal |
| `resumo_por_partido` | lista de `ResumoPartido` ou nulo | nulo se não nominal |
| `orientacoes` | lista de `Orientacao` | pode ser vazia |

Invariante: a soma de todas as contagens de `resumo_por_partido` é igual a `total_votos` (FR-006, SC-003).

### ResumoPartido

| Campo | Tipo | Regra |
|---|---|---|
| `partido` | texto | `siglaPartido` registrado no voto |
| `votos` | objeto com `sim`, `nao`, `abstencao`, `obstrucao`, `artigo_17` e `outro` (inteiros ≥ 0) | contagem dos votos do partido |
| `total` | inteiro | soma de `votos` |
| `orientacao` | tipo de orientação ou nulo | só quando há orientação com `codTipoLideranca = P` e a mesma sigla (R7) |

Ordem: `partido` em ordem alfabética, sem diferenciar maiúsculas.

### Orientacao

| Campo | Tipo | Origem |
|---|---|---|
| `nome` | texto | `siglaPartidoBloco`, como publicado |
| `tipo` | `partido` ou `bloco_federacao_ou_lideranca` | `codTipoLideranca` `P` ou `B` |
| `orientacao` | `sim`, `nao`, `abstencao`, `obstrucao`, `liberado` ou `outro` | `orientacaoVoto` |
| `orientacao_fonte` | texto | `orientacaoVoto`, como publicado |

Um `codTipoLideranca` fora de `P` e `B` é `resposta-inesperada-da-fonte`.

### Voto (individual)

| Campo | Tipo | Origem |
|---|---|---|
| `deputado_id` | inteiro | `deputado_.id` |
| `nome` | texto | `deputado_.nome` |
| `partido` | texto | `deputado_.siglaPartido` |
| `uf` | texto de 2 letras | `deputado_.siglaUf` |
| `voto` | tipo de voto | `tipoVoto` |
| `voto_fonte` | texto | `tipoVoto`, como publicado |

- Ordem: `nome`, depois `deputado_id`.
- Descartados na leitura: `email`, `urlFoto`, `uri`, `uriPartido`, `idLegislatura` e `dataRegistroVoto` (FR-022).
- `deputado_id` repetido: `resposta-inesperada-da-fonte`.

### Vocabulário de tipos de voto e de orientação

| Valor da fonte | Normalizado |
|---|---|
| `Sim` | `sim` |
| `Não` | `nao` |
| `Abstenção` | `abstencao` |
| `Obstrução` | `obstrucao` |
| `Artigo 17` | `artigo_17` (só voto) |
| `Liberado` | `liberado` (só orientação) |
| qualquer outro | `outro`, com o texto em `voto_fonte` ou `orientacao_fonte` |

A comparação ignora maiúsculas e espaços nas pontas.

## Procedência e paginação

- **Meta:** o do E2, com `fonte` = "Câmara dos Deputados — Dados Abertos", `licenca` como em R11 e a lista `consultas` (R11).
- **Paginacao:** `{pagina, itens, total, paginas}`, da ADR 0001. `paginas = ceil(total / itens)`; com `total = 0`, `paginas = 0`.

## Cópia guardada: chaves e estados

| Recurso | Chave | Validade |
|---|---|---|
| página da busca | `busca:{filtros normalizados}:{página da fonte}` | 1 h |
| total da busca | `busca-total:{filtros normalizados}` | 1 h |
| proposição | `proposicao:{id}` | 1 h |
| autores | `autores:{id}` | 1 h |
| tramitação | `tramitacao:{id}` | 1 h |
| votações da proposição | `votacoes:{id}` | 1 h |
| votação, votos e orientações | `votacao:{id}`, `votos:{id}`, `orientacoes:{id}` | 24 h se `data` < hoje; senão 1 h |
| órgão | `orgao:{id}` | 24 h |

Estados de uma chave, como no E1 e no E2: **ausente** → (consulta) → **válida** → (vence) → **vencida**. Uma chave vencida é servida com `desatualizado = true` quando a nova consulta falha ou estoura o prazo, e é substituída quando a nova consulta funciona. Pedidos simultâneos pela mesma chave compartilham uma consulta, inclusive na falha.
