# Data Model: E12 — Custo das peças sempre ligadas do produto

O experimento produz medidas, não um serviço. As entidades abaixo são o formato das saídas em `specs/013-pecas-sempre-ligadas/medidas/` (JSON e CSV) e das tabelas do Postgres de medição.

## Medida

Um valor medido, com o que é preciso para reproduzi-lo (FR-009).

| Campo | Tipo | Regra |
|---|---|---|
| `peca` | texto | `keycloak` ou `postgres` |
| `grandeza` | texto | `partida_s`, `memoria_repouso_mb`, `memoria_max_mb`, `logins_falhos`, `tamanho_tabela_mb`, `tamanho_indices_mb`, `tamanho_banco_mb`, `linhas`, `latencia_ms` |
| `valor` | número | não negativo |
| `estatistica` | texto | `unica`, `mediana`, `p50`, `p95`, `p99`, `max` |
| `repeticoes` | inteiro | ≥ 1; partida ≥ 3 (FR-001); latência ≥ 100 (SC-003) |
| `limite_memoria_mb` | inteiro ou vazio | obrigatório para o Keycloak (R4) |
| `configuracao` | objeto | versão da peça, modo, máquina local, parâmetros |
| `metodo` | texto | como foi medido, em uma frase |
| `medido_em` | data e hora UTC | |

## Rodada do Keycloak

Uma execução com um limite de memória (R4).

| Campo | Tipo | Regra |
|---|---|---|
| `limite_memoria_mb` | inteiro | 512, 768 ou 1.024 |
| `partidas_s` | lista de números | ≥ 3 itens; tempo até o primeiro token (R3) |
| `partiu` | booleano | falso se o processo morreu por memória ou não ficou pronto em 180 s |
| `memoria_repouso_mb` | número | depois de 5 min sem uso |
| `memoria_max_mb` | número | máximo das amostras de 1 s durante a carga |
| `logins` / `logins_falhos` | inteiros | da carga leve (R5) |
| `papeis_no_token` | lista | deve conter `admin` para a conta de teste admin (US1 cenário 4) |

Estados: `nao_iniciada` → `partindo` → `pronta` → `sob_carga` → `concluida`, ou `falhou` (com o motivo: memória, tempo, login).

## Base no Postgres

As tabelas do E9 (`transformacao/tabelas.py`) com tipos equivalentes (R7): `empresas`, `nomes_anteriores`, `documentos`, `resultados`, `motivos`, `premissas_aplicadas`, `verificacoes`, `arquivos`, e mais:

| Tabela | Campos | Regra |
|---|---|---|
| `series_anuais` | `ano` (chave), `selic_ano`, `ipca_ano`, `fonte`, `coletado_em` | Regras de cálculo do `cliente_e2.py` do E9 (R8) |

Índices: as chaves primárias do E9, mais `(codigo_cvm, ano)` em `motivos` e `premissas_aplicadas`.

Conferência (SC-004): para cada par (empresa, ano) da amostra, toda coluna de `resultados` e `documentos` é igual entre o DuckDB e o Postgres. Decimais são comparados como decimais, não como texto.

## Preço

| Campo | Tipo | Regra |
|---|---|---|
| `servico` | texto | `cloud_run`, `cloud_sql`, `compute_engine`, `armazenamento` |
| `item` | texto | ex.: vCPU-hora, GiB-hora, GB-mês de disco |
| `regiao` | texto | `southamerica-east1`; `us-central1` quando registrado também |
| `valor_usd` | número | por unidade |
| `fonte` | URL | página oficial ou calculadora |
| `consultado_em` | data | |
| `verificacao` | texto | `confirmado`, `parcial` ou `nao_verificado` |

## Peça dimensionada

| Campo | Tipo | Regra |
|---|---|---|
| `peca` | texto | `keycloak`, `postgres` |
| `opcao` | texto | ex.: `cloud_run_min_1`, `cloud_sql_menor`, `vm_pequena` |
| `cpu`, `memoria_gb`, `disco_gb` | números | a medida mais a folga |
| `folga` | texto | o porquê da folga (US3 cenário 1) |
| `custo_mensal_usd` | número | 730 horas por mês, soma dos itens de preço |
| `perde` | texto | o que a opção sacrifica (operação, disponibilidade), na alternativa |

## Créditos de avaliação

| Campo | Tipo | Regra |
|---|---|---|
| `valor_usd` | número | conferido na página oficial |
| `prazo_dias` | inteiro | idem |
| `restricoes` | texto | serviços excluídos, se a documentação disser |
| `meses_cobertos` | número | mínimo entre `valor_usd / custo_mensal_total` e `prazo_dias / 30` |
