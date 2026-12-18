# Diagramas da arquitetura do produto

Visão derivada das ADRs 0004 a 0014 e de [`arquitetura-produto.md`](arquitetura-produto.md), que são a fonte de verdade. Quando uma ADR mudar, o diagrama muda no mesmo commit. Situação em 2026-12-18, para o 1º corte (pergunta 6, módulos `empresas`, `economia`, `contas`, `assistente` e `plataforma`).

## 1. Contexto (C4, nível 1)

Quem usa o produto e com o que ele conversa.

```mermaid
flowchart TB
    anonimo["Pessoa sem login<br/>lê indicadores e séries"]
    usuario["Usuário com login<br/>papel usuario: lista de acompanhadas e chat"]
    admin["Administrador<br/>papel admin: dispara e acompanha cargas"]
    externo["Cliente MCP externo<br/>agente, IDE, Claude Desktop"]

    produto(["Produto Brasil Aberto<br/>ingere dados públicos uma vez<br/>e responde com fonte e data"])

    fontes["Fontes públicas<br/>CVM, BCB SGS e Focus, IBGE,<br/>Transparência, Câmara, normas.leg.br"]
    llm["Provedor de LLM<br/>escolhido por medição no laboratório"]
    langfuse["Langfuse gerenciado<br/>rastreamento das chamadas ao LLM"]

    anonimo -->|"HTTPS"| produto
    usuario -->|"HTTPS, login OIDC"| produto
    admin -->|"HTTPS, login OIDC"| produto
    externo -->|"MCP sobre HTTP, OAuth"| produto
    produto -->|"ingestão agendada, com limite por fonte"| fontes
    produto -->|"LiteLLM"| llm
    produto -->|"OpenTelemetry"| langfuse
```

## 2. Contêineres (C4, nível 2)

As peças que rodam, onde rodam e quais ficam sempre ligadas. Região `southamerica-east1` (ADR 0010).

```mermaid
flowchart LR
    navegador["Navegador"]
    externo["Cliente MCP externo"]

    subgraph gcp["GCP, São Paulo"]
        spa["SPA React + Vite<br/>Firebase Hosting<br/>arquivos estáticos"]
        subgraph run["Cloud Run"]
            api["API Python, monólito modular<br/>empresas · economia · contas ·<br/>assistente · plataforma<br/>+ servidor MCP<br/>escala a zero"]
            keycloak["Keycloak 26<br/>768 MiB, 1 instância<br/>sempre ligado"]
            jobs["Jobs de ingestão<br/>mesma imagem da API<br/>Dagster como biblioteca"]
        end
        scheduler["Cloud Scheduler<br/>um gatilho por frequência"]
        subgraph sql["Cloud SQL Postgres 18, db-g1-small, sempre ligado"]
            bdproduto[("banco produto<br/>schema por módulo<br/>pgvector, histórico do Dagster")]
            bdkeycloak[("banco keycloak")]
        end
        gcs[("Cloud Storage<br/>arquivos brutos, todas as versões<br/>dumps para religar")]
        segredos["Secret Manager"]
        obs["Cloud Logging, Trace<br/>e Monitoring"]
    end

    fontes["Fontes públicas"]
    llm["Provedor de LLM"]
    langfuse["Langfuse gerenciado"]

    navegador --> spa
    navegador -->|"JSON, token JWT"| api
    navegador -->|"login PKCE"| keycloak
    externo -->|"MCP, OAuth"| api
    api -->|"valida JWT pelo JWKS"| keycloak
    api --> bdproduto
    keycloak --> bdkeycloak
    scheduler -->|"dispara"| jobs
    api -->|"disparo manual do admin"| jobs
    jobs -->|"limitador, ETag"| fontes
    jobs --> gcs
    jobs --> bdproduto
    api -->|"LiteLLM"| llm
    api -.->|"OpenTelemetry"| langfuse
    api -.-> obs
    jobs -.-> obs
    segredos -.-> api
    segredos -.-> jobs
    segredos -.-> keycloak
```

Linhas tracejadas: configuração e telemetria. Sempre ligados: só o Keycloak e o Cloud SQL, cerca de US$ 57 por mês com o resto (E12). A pilha efêmera do Terraform (Cloud SQL, Cloud Run, Scheduler) é destruída depois dos créditos; o Cloud Storage fica (ADR 0014).

## 3. Fluxo de ingestão (ADR 0011 e 0013)

Uma carga da CVM, do disparo à publicação.

```mermaid
sequenceDiagram
    autonumber
    participant S as Cloud Scheduler
    participant J as Job de ingestão (Dagster)
    participant PG as Postgres
    participant F as CVM
    participant G as Cloud Storage
    participant M as Cloud Monitoring

    S->>J: dispara (diário)
    J->>PG: pg_try_advisory_lock(cvm)
    alt lock ocupado
        J-->>M: registra "já em andamento" e termina
    else lock obtido
        J->>F: GET do zip com If-None-Match (limitador do adaptador)
        alt 304, nada mudou
            J->>PG: atualiza conferido_em
        else 200, versão nova
            J->>G: grava o zip bruto (bronze, nova versão)
            J->>J: transforma em pandas (silver, em memória)
            J->>J: asset checks (verificações do E9)
            alt verificação falhou
                J-->>M: alerta, nada é publicado
            else verificações passaram
                J->>PG: troca atômica no schema empresas (gold)<br/>com fonte, conferido_em, versao_fonte e id da execução
            end
        end
        J->>M: idade do dado por fonte (SLO de frescor)
        J->>PG: libera o lock
    end
```

## 4. Fluxo de leitura: pergunta 6 (ADR 0009)

Uma pessoa sem login pergunta como uma empresa se saiu, comparada com a Selic e o IPCA.

```mermaid
sequenceDiagram
    autonumber
    participant N as Navegador
    participant A as API (rota HTTP)
    participant E as módulo empresas
    participant EC as módulo economia (api.py)
    participant PG as Postgres

    N->>A: GET indicadores da empresa, período
    A->>E: indicadores(codigo, inicio, fim)
    E->>PG: schema empresas (papel do módulo)
    PG-->>E: resultados, motivos, premissas
    E->>EC: series_anuais(inicio, fim), chamada de função
    EC->>PG: schema economia (papel do módulo)
    PG-->>EC: Selic e IPCA anuais
    EC-->>E: DTO com fonte e conferido_em
    E-->>A: indicadores + séries, cada valor com procedência
    A-->>N: JSON (p95 local de 3 a 5 ms, E12)
```

Nenhuma chamada sai para a fonte durante a leitura, e `empresas` não lê o schema de `economia`: o banco recusa (papel por módulo) e o import-linter barra o import.

## 5. Fluxo do chat (ADR 0012)

Um usuário com login pergunta ao chat.

```mermaid
sequenceDiagram
    autonumber
    participant N as Navegador
    participant AS as módulo assistente
    participant P as plataforma
    participant MCP as servidor MCP (em memória)
    participant MOD as api.py dos módulos
    participant L as LiteLLM → provedor
    participant LF as Langfuse

    N->>AS: pergunta, com token JWT
    AS->>P: valida o token, papel usuario
    AS->>AS: confere a cota diária e o orçamento
    AS->>AS: guardrails de entrada (dados pessoais, injeção)
    AS->>L: roteador: qual caminho e qual ferramenta
    AS->>MCP: chama a ferramenta (cliente MCP)
    MCP->>MOD: indicadores, séries, dispositivo de norma, simulação
    MOD-->>MCP: dados com fonte e conferido_em
    MCP-->>AS: resultado da ferramenta
    AS->>L: redige a resposta só com o que as ferramentas trouxeram
    AS->>AS: guardrails de saída (sem conselho de investimento,<br/>norma e vigência, "não encontrei")
    AS-->>N: resposta com fontes e datas
    AS-->>LF: trace da conversa, tokens e custo
```

Clientes MCP externos chegam ao mesmo servidor MCP por HTTP, com OAuth pelo Keycloak, e veem as mesmas ferramentas.
