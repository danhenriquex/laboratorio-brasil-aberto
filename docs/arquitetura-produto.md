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
| Front do 1º corte: web, celular (React Native com Expo) ou os dois; e a parte agêntica (chat) entra em qual | **decidido (2026-12-18):** [ADR 0010](adr/0010-hospedagem-e-execucao-do-produto.md), item 8 | Web primeiro, em React com Vite e TypeScript, como SPA estática, com o chat (só com login, ADR 0012); Expo depois do 1º corte, reaproveitando o cliente da API gerado do OpenAPI. Next.js volta se SEO das páginas públicas ou BFF no login passarem a importar |

### 2. Requisitos não funcionais

Decididos em 2026-12-18. Cada um com o porquê e o conceito de system design por trás.

| Item | Situação | Decisão e porquê | Conceito para estudar |
|---|---|---|---|
| Latência alvo | **decidido** | p95 abaixo de 300 ms na leitura da pergunta 6, medido no servidor. A leitura vem do que foi ingerido, sem fonte externa no caminho (o E10 servia em 2,7 ms da memória). O disparo da ingestão responde 202 em menos de 1 s; a carga não tem meta de latência | Percentis e latência de cauda; no PACELC, servir do guardado é escolher L |
| Disponibilidade (SLO) | **decidido** | 99,5% ao mês na leitura pública (cerca de 3 h 40 min de orçamento de erro); 99% no login e na área do usuário (cerca de 7 h 18 min). Produto de consulta, sem transação. 99,9% pediria Cloud SQL em alta disponibilidade, fora dos créditos. Login separado porque o Keycloak é operado por nós (ADR 0007) | SLI, SLO e orçamento de erro (SRE) |
| Frescor máximo por fonte | **decidido** | CVM (DFP): até 7 dias. Selic e IPCA: até 24 h depois da divulgação. Ingestão diária com pedido condicional (E9). Dado além do limite sai marcado `desatualizado`. Frequências das fontes: não verificado nas fichas | SLO de frescor, *bounded staleness*, validação de cache por ETag |
| Teto de custo mensal no GCP | **decidido (2026-12-18)** | Créditos de avaliação: US$ 300 por 90 dias (confirmado no E12); o desenho custa cerca de US$ 57 por mês. Depois dos créditos, ambiente efêmero: desligar e religar com Terraform, guardando zips e dumps no bucket ([ADR 0010](adr/0010-hospedagem-e-execucao-do-produto.md)) | Custo como requisito não funcional (FinOps) |
| Retenção de versões | **decidido** | Guardar todas as versões: zips brutos no armazenamento de objetos e a versão do documento em cada linha do Postgres; a leitura usa a mais recente. A CVM apaga as versões antigas (E9), e a versão guardada dá auditoria | Dados imutáveis, modelagem bitemporal |

### 3. Estimativas

Estimativa de guardanapo (*back-of-the-envelope*): ordem de grandeza para achar a peça que domina, com premissas explícitas e medição do que ficou incerto.

| Item | Situação | Estimativa e porquê | Conceito para estudar |
|---|---|---|---|
| Volume da CVM (zips brutos) | **estimado (2026-12-18)** | `HEAD` nos zips: 8,9 MB (2010) a 13,4 MB (2024); 16 anos, cerca de 180 MB. Com todas as versões e os dois anos recentes regravados toda semana (2024 e 2025 mudaram em 13/12/2026), cerca de 1,3 GB por ano | Change data capture (guardar só o que mudou) contra a cópia inteira |
| Tamanho da base no Postgres | **medido (E12, 2026-12-18)** | 8,1 MB e 44.449 linhas com índices; banco do produto com 16 MB e do Keycloak com 14,3 MB. A suposição (1 milhão de linhas) errou por cerca de 50 vezes: uma linha por empresa e ano, não por conta. p95 da pergunta 6: 4,7 ms local | Estimar o formato do dado guardado, não o da fonte |
| Pedidos por dia | **decidido (2026-12-18)** | 1.000 consultas por dia, pico de 10 vezes a média: menos de 1 pedido por segundo. A escala não é o gargalo; custo e disponibilidade decidem | Pedidos por segundo médio e de pico |
| Custo mensal | **medido (E12, 2026-12-18)** | De US$ 30 a US$ 97 por mês em São Paulo, conforme a combinação; todas cabem nos créditos, menos a com SLA no banco (US$ 133). A cobrança do Cloud Run muda o Keycloak de US$ 56 para US$ 16. Ver [RESULTS do E12](../specs/013-pecas-sempre-ligadas/RESULTS.md) | Serverless contra capacidade provisionada |
| Memória e partida do Keycloak | **medido (E12, 2026-12-18)** | 768 MiB é o menor limite que funciona (pico 551 MB); 512 MiB morre por falta de memória. Partida a frio de 6 a 7 s | JVM em contêiner: heap como fração do limite |
| Cota de cada fonte contra a demanda | **decidido (2026-12-18)** | Fora do 1º corte: só a Transparência tem cota de chave, tratada pela [ADR 0013](adr/0013-limitador-de-saida-e-trabalho-pendente-do-produto.md) (limitador no adaptador, uma carga por fonte) | Limitador local contra distribuído |

### 4. Modelo por fonte

Decidido em 2026-12-18. **Conceito para estudar:** buscar na hora (*read-through cache*, *lazy loading*) contra ingerir antes (*eager loading*, ETL agendado). Os critérios são volume, cota da fonte, frequência de mudança, necessidade de cruzar com outra fonte e se o produto pode parar quando a fonte cai. Ingerir é escolher L no PACELC, trocando consistência por frescor com limite (bloco 2).

| Fonte | Modelo | Frequência | Por quê | Situação |
|---|---|---|---|---|
| CVM (1º corte) | Ingestão agendada | Diária, com pedido condicional | Só existe como arquivo; o `If-None-Match` devolve 304 barato quase todo dia (E9). Frescor de 7 dias | **decidido** |
| BCB SGS: Selic e IPCA (1º corte) | Ingestão agendada | Diária | Pequeno e precisa ser cruzado com a CVM: a chamada ao E2 do E9 vira uma chamada à interface do módulo `economia`, no mesmo processo (ADR 0008) | **decidido** |
| BCB Focus | Ingestão agendada | Semanal (publicação às segundas: não verificado) | Muda uma vez por semana e é pequeno. Fora do 1º corte | **decidido** |
| IBGE (localidades) | Ingestão agendada | Mensal | Quase estático (5.570 municípios); tabela de referência para a Transparência | **decidido** |
| Portal da Transparência | Ingestão agendada, obrigatória | Mensal, com *backfill* aos poucos | A cota decide: um mês de São Paulo consome metade da cota de um minuto (E6) | **decidido** |
| Câmara (proposições) | Na hora, com cópia guardada | Validade curta | Volume grande e pergunta sobre um projeto específico; ingerir tudo seria caro sem demanda. Revisitar quando entrar no produto | **decidido** |
| Normas (normas.leg.br) | Cópia por versão | Metadados diários; texto só quando o UUID muda | A versão da fonte é a chave do cache (E10) | **decidido** |

Consequências: quase tudo é ingestão agendada, o que reforça o módulo de ingestão como peça central (ADR 0004) e antecipa a ADR de orquestração (de 6 a 7 jobs com frequências diferentes e dependências, como a Transparência depender do IBGE). A carga histórica da Transparência é um *backfill* com limite de taxa, seguido de carga incremental.

### 5. ADRs do produto

| Decisão | Opções em jogo | Vem do laboratório | Situação |
|---|---|---|---|
| Plataforma de hospedagem | GCP (ADR 0004), Oracle Always Free, VPS barata, ou combinação (Postgres gerenciado gratuito, Vercel para o front, Modal para lotes e modelos). Limites gratuitos são hipóteses até conferidos na página oficial | Créditos de avaliação do GCP; custo depois deles | **decidido (2026-12-18):** [ADR 0010](adr/0010-hospedagem-e-execucao-do-produto.md), GCP em São Paulo; depois dos créditos, desligar e religar com Terraform |
| Portabilidade | Núcleo com interfaces padrão (contêiner, Postgres, OIDC, OpenTelemetry, Terraform); o específico do GCP na borda. Supabase e Vercel descartados para o backend | Contrato como fronteira (ADR 0001, 0003) | **decidido (2026-12-18):** [ADR 0006](adr/0006-portabilidade-do-produto.md) |
| Fronteira dos módulos | Por fonte ou por domínio | ADR 0003, E5 → E2, E10 | **decidido (2026-12-18):** [ADR 0008](adr/0008-fronteira-dos-modulos-do-produto.md), por domínio, com a fonte como adaptador e schema por módulo |
| Como os módulos conversam | Interface pública de cada módulo; E5 → E2 vira chamada de função | Pendência da ADR 0004 | **decidido (2026-12-18):** [ADR 0009](adr/0009-comunicacao-entre-modulos-do-produto.md), síncrono por `api.py` com DTOs; eventos só com reação real (*outbox*); import-linter e papel do Postgres por módulo |
| Armazenamento | Cloud SQL (Postgres) para servir; Parquet no GCS para bruto e histórico | E9, E11, E12 | **decidido (2026-12-18)**, consequência das ADRs [0010](adr/0010-hospedagem-e-execucao-do-produto.md) e [0011](adr/0011-orquestracao-e-pipeline-de-dados-do-produto.md): Cloud SQL para servir; bruto no GCS como o arquivo original, com todas as versões. Sem Parquet no 1º corte (base de 8,1 MB; a camada silver vive na memória da transformação); volta se a silver precisar ser consultada ou reprocessada sem a fonte |
| Orquestração da ingestão | Dagster ou Cloud Scheduler + Cloud Run Jobs; critério fixado antes de medir | Roteiro, E6, E9, E12 | **decidido (2026-12-18):** [ADR 0011](adr/0011-orquestracao-e-pipeline-de-dados-do-produto.md), lote em Python, Dagster como biblioteca sem daemon, disparado pelo Cloud Scheduler; sem Kafka nem Spark; prova no experimento de Dagster |
| Parte agêntica: MCP, RAG e chat | Onde mora, como o agente chega aos dados, onde ficam os vetores, provedor, quem usa, guardrails | Quadro de arquitetura do usuário, E5, E10 | **decidido (2026-12-18):** [ADR 0012](adr/0012-parte-agentica-do-produto.md), módulo `assistente`; MCP como fronteira das ferramentas, com o chat como cliente em memória; `pgvector` e busca textual no Postgres; LiteLLM como biblioteca e Langfuse gerenciado; chat só com login e cota |
| Execução e cache | Cloud Run; cache por instância ou leitura do Postgres | Discussão de consistência, E12 | **decidido (2026-12-18):** [ADR 0010](adr/0010-hospedagem-e-execucao-do-produto.md), Cloud SQL g1-small, Keycloak no Cloud Run (instância única, cobrança por pedido), API escalando a zero e sem cache em memória; cerca de US$ 57 por mês |
| Limitador de saída e fila durável | Tabela no Postgres ou Cloud Tasks | E6 | **decidido (2026-12-18):** [ADR 0013](adr/0013-limitador-de-saida-e-trabalho-pendente-do-produto.md), limitador do E6 no adaptador, uma carga por fonte com lock consultivo do Postgres, partições do Dagster como fila durável; sem Cloud Tasks |
| Procedência no esquema | Fonte, `conferido_em` e versão em toda tabela servida | Constituição, E9, E10 | **decidido (2026-12-18)**, consequência da Constituição e da [ADR 0011](adr/0011-orquestracao-e-pipeline-de-dados-do-produto.md): toda tabela servida leva `fonte`, `conferido_em`, `versao_fonte` (ETag, UUID da compilação ou id do documento CVM) e o id da execução do Dagster que a carregou (linhagem de dados) |
| Segredos e autenticação | Secret Manager; OIDC com Keycloak em todos os ambientes | E6 | **decidido (2026-12-18):** [ADR 0007](adr/0007-autenticacao-e-autorizacao-do-produto.md). Onde roda e quanto custa: medido no E12 e decidido na [ADR 0010](adr/0010-hospedagem-e-execucao-do-produto.md) (Cloud Run, instância única, 768 MiB) |
| Observabilidade | Logs estruturados, métricas, traces (OpenTelemetry) | `/metrics`, id de correlação | **decidido (2026-12-18):** [ADR 0014](adr/0014-observabilidade-e-entrega-do-produto.md), OpenTelemetry com Cloud Logging, Trace e Monitoring; SLO de frescor; alertas por consumo do orçamento de erro e de billing; sem Prometheus nem Grafana no produto |
| CI/CD e infraestrutura como código | Terraform ou não; ambientes | — | **decidido (2026-12-18):** [ADR 0014](adr/0014-observabilidade-e-entrega-do-produto.md), GitHub Actions com Workload Identity Federation; Terraform em pilha permanente e efêmera; Alembic expandir e contrair; divisão de tráfego; um ambiente na nuvem |

### 6. Pendência de rota

| Item | Situação | Notas |
|---|---|---|
| Ingestão agendada, MCP e RAG: experimentar aqui antes ou nascer no produto | **decidido (2026-12-18)** | Experimentar aqui antes: a ingestão pelo experimento de Dagster ([ADR 0011](adr/0011-orquestracao-e-pipeline-de-dados-do-produto.md)); MCP, RAG (R0 a R9) e comparação de modelos pelos experimentos da [ADR 0012](adr/0012-parte-agentica-do-produto.md) |

### 7. Diagramas

| Item | Situação |
|---|---|
| Contexto e contêineres (C4) | **feito (2026-12-18):** [arquitetura-diagramas.md](arquitetura-diagramas.md), seções 1 e 2 |
| Fluxo de ingestão | **feito (2026-12-18):** [arquitetura-diagramas.md](arquitetura-diagramas.md), seção 3 |
| Fluxo de leitura | **feito (2026-12-18):** [arquitetura-diagramas.md](arquitetura-diagramas.md), seções 4 (pergunta 6) e 5 (chat) |

## Fechamento da fase

**Concluída em 2026-12-18.** Os blocos 1 a 7 foram decididos, e o repositório do produto foi criado: [`danhenriquex/brasil-aberto`](https://github.com/danhenriquex/brasil-aberto) (privado por enquanto). Ele nasceu com as ADRs do produto renumeradas a partir de 0001 (a 0004 daqui virou a 0001 de lá, só com a parte do produto; a 0001 virou a 0002; a 0005, a 0003; e a 0006 a 0014, as 0004 a 0012), com os blocos 1 a 4 em `docs/requisitos.md` e com os diagramas. O código começa lá pelo Spec Kit com o preset enxuto, pela pergunta 6 de ponta a ponta.

Texto original do critério:

Quando os blocos 1 a 5 estiverem decididos: criar o repositório do produto (nome e visibilidade confirmados antes), levar as ADRs do produto como a numeração inicial de lá e começar pelo primeiro módulo de ponta a ponta.
