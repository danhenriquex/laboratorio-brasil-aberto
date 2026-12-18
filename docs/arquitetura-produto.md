# Fase de arquitetura do produto

Acompanhamento da fase de arquitetura prevista na [ADR 0004](adr/0004-laboratorio-e-produto-em-repositorios-separados.md): requisitos não funcionais, estimativas, diagramas e as ADRs do produto. A fase acontece neste repositório (decidido em 2026-12-18), porque se apoia nas medições do laboratório e também é estudo. Quando as ADRs do produto estiverem aceitas, nasce o repositório do produto, com essas ADRs e o primeiro módulo de ponta a ponta. Nenhum código de produto é escrito antes disso.

Situação de cada item: **pendente**, **em discussão** ou **decidido** (com o link para onde ficou registrado).

## Já decidido

- Monólito modular em Python, no GCP, em repositório próprio ([ADR 0004](adr/0004-laboratorio-e-produto-em-repositorios-separados.md)).
- Dados ingeridos uma vez e servidos do que foi guardado, com a fonte; direção: Postgres e Parquet (ADR 0004).
- Transformação em Python (pandas), com verificações nos dados como consultas antes de publicar ([ADR 0005](adr/0005-transformacao-de-dados-no-produto.md)).
- Convenções de API ([ADR 0001](adr/0001-convencoes-comuns-de-api.md)).
- Do laboratório passa conhecimento, não código: fichas, contratos, fixtures, casos de referência e ADRs de padrão.

## Checklist

Na ordem de dependência: cada bloco dá critério ao seguinte.

### 1. Escopo do primeiro corte

| Item | Situação | Notas |
|---|---|---|
| Quais das 6 perguntas do roteiro o produto responde primeiro | **decidido (2026-12-18)** | A pergunta 6: desempenho de uma empresa aberta comparado com a Selic e a inflação. Exercita o modelo inteiro: ingestão de arquivos (CVM), transformação com verificações (ADR 0005), Postgres, procedência e dependência entre módulos (empresas usa economia) |
| Primeiro módulo de ponta a ponta | **decidido (2026-12-18)** | Empresas (CVM), com o mínimo de economia (Selic e IPCA do BCB) de que ele depende |
| Quem usa: público anônimo ou com login | **decidido (2026-12-18):** [ADR 0007](adr/0007-autenticacao-e-autorizacao-do-produto.md) | Leitura pública sem login; login para a lista de empresas acompanhadas (papel `usuario`) e para a administração da ingestão (papel `admin`) |

### 2. Requisitos não funcionais

| Item | Situação | Notas |
|---|---|---|
| Latência alvo (p95) | pendente | |
| Disponibilidade (SLO) | pendente | Tema "Disponibilidade" da trilha |
| Frescor máximo aceitável por fonte | pendente | Tema "Consistência" (discutido) e "CAP e PACELC" |
| Teto de custo mensal no GCP | **em discussão** | Conta nova com os créditos de avaliação do GCP. Valor e prazo dos créditos: não verificado na documentação oficial. Restrição: o desenho precisa caber nos créditos e ter um plano para quando acabarem |
| Retenção de versões antigas | pendente | Versões antigas da CVM somem da fonte (E9) |

### 3. Estimativas

| Item | Situação | Notas |
|---|---|---|
| Volume por fonte e tamanho do armazenamento | pendente | CVM 16 anos (E9), Transparência por município e mês (E6), CTB (E10), séries do BCB (E2) |
| Pedidos por dia | pendente | |
| Cota de cada fonte contra a demanda | pendente | Transparência: limite da chave (E6) |

### 4. Modelo por fonte

| Fonte | Ingerir antes ou consultar na hora | Frescor | Situação |
|---|---|---|---|
| IBGE (localidades) | | | pendente |
| BCB (SGS e Focus) | | | pendente |
| Câmara (proposições) | | | pendente |
| Portal da Transparência | | | pendente |
| CVM | só ingestão (arquivos) | | pendente |
| Normas (normas.leg.br) | cópia por versão (E10) | | pendente |

### 5. ADRs do produto

| Decisão | Opções em jogo | Vem do laboratório | Situação |
|---|---|---|---|
| Plataforma de hospedagem | GCP (ADR 0004), Oracle Always Free, VPS barata, ou combinação (Postgres gerenciado gratuito, Vercel para o front, Modal para lotes e modelos). Limites gratuitos são hipóteses até conferidos na página oficial | Créditos de avaliação do GCP; custo depois deles | pendente (revisaria a ADR 0004) |
| Portabilidade | Núcleo com interfaces padrão (contêiner, Postgres, OIDC, OpenTelemetry, Terraform); o específico do GCP na borda. Supabase e Vercel descartados para o backend | Contrato como fronteira (ADR 0001, 0003) | **decidido (2026-12-18):** [ADR 0006](adr/0006-portabilidade-do-produto.md) |
| Fronteira dos módulos | Por fonte ou por domínio | ADR 0003, E5 → E2 | pendente |
| Como os módulos conversam | Interface pública de cada módulo; E5 → E2 vira chamada de função | Pendência da ADR 0004 | pendente |
| Armazenamento | Cloud SQL (Postgres) para servir; Parquet no GCS para bruto e histórico | E9, E11 | pendente |
| Orquestração da ingestão | Dagster ou Cloud Scheduler + Cloud Run Jobs; critério fixado antes de medir | Roteiro | pendente |
| Execução e cache | Cloud Run; cache por instância ou leitura do Postgres | Discussão de consistência | pendente |
| Limitador de saída e fila durável | Tabela no Postgres ou Cloud Tasks | E6 | pendente |
| Procedência no esquema | Fonte, `conferido_em` e versão em toda tabela servida | Constituição, E10 | pendente |
| Segredos e autenticação | Secret Manager; OIDC com Keycloak em todos os ambientes | E6 | **decidido (2026-12-18):** [ADR 0007](adr/0007-autenticacao-e-autorizacao-do-produto.md). Falta medir onde o Keycloak roda em produção e quanto custa |
| Observabilidade | Logs estruturados, métricas, traces (OpenTelemetry) | `/metrics`, id de correlação | pendente |
| CI/CD e infraestrutura como código | Terraform ou não; ambientes | — | pendente |

### 6. Pendência de rota

| Item | Situação | Notas |
|---|---|---|
| Ingestão agendada, MCP e RAG: experimentar aqui antes ou nascer no produto | pendente | Deixado para esta fase pela ADR 0004 |

### 7. Diagramas

| Item | Situação |
|---|---|
| Contexto e contêineres (C4) | pendente |
| Fluxo de ingestão | pendente |
| Fluxo de leitura | pendente |

## Fechamento da fase

Quando os blocos 1 a 5 estiverem decididos: criar o repositório do produto (nome e visibilidade confirmados antes), levar as ADRs do produto como a numeração inicial de lá e começar pelo primeiro módulo de ponta a ponta.
