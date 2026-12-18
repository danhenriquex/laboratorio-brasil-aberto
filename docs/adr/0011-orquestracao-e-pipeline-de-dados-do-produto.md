# ADR 0011: Pipeline de dados em lote com Dagster como biblioteca, disparado pelo Cloud Scheduler

- **Status:** aceita (2026-12-18); a execução sem daemon ainda será provada no laboratório
- **Data:** 2026-12-18
- **Experimento de origem:** nenhum ainda. Vem da fase de arquitetura do produto (`docs/arquitetura-produto.md`, bloco 5) e se apoia no E6 (cota e backfill), no E9 (zips, verificações e troca atômica), no E11 (ADR 0005), no E12 (custo das peças sempre ligadas) e na [ADR 0010](0010-hospedagem-e-execucao-do-produto.md).

## Contexto
O modelo por fonte (bloco 4) pôs quase tudo em ingestão agendada: CVM e SGS diários, Focus semanal, IBGE e Transparência mensais, esta com carga histórica aos poucos. Há dependências (a Transparência usa o código IBGE) e a carga só pode ser publicada depois de verificada (E9). O E12 mostrou que o custo do produto vem das peças sempre ligadas, e a ADR 0010 já tem duas.

Critérios fixados antes de comparar: custo de algo sempre ligado; dependências entre jobs; verificar antes de publicar; backfill com limite de taxa; visibilidade das execuções e da linhagem; portabilidade (ADR 0006) e valor de mercado.

## Decisão
1. **Pipeline em lote, em Python.** Um adaptador por fonte (httpx, pedido condicional com ETag) → zip ou resposta bruta guardada no armazenamento de objetos com todas as versões (bronze) → transformação em pandas (ADR 0005, silver) → verificações → troca atômica nas tabelas servidas do Postgres (gold).
2. **Dagster como biblioteca, sem daemon nem webserver ligados.** Cada etapa é um ativo (*software-defined asset*), e as verificações do E9 viram *asset checks* que impedem a publicação. O grafo de ativos resolve as dependências dentro de cada execução. O histórico das execuções fica no Postgres do produto (schema próprio, `plataforma`), e a interface do Dagster é aberta localmente, sob demanda, apontando para ele.
3. **Gatilho: Cloud Scheduler → Cloud Run Job**, um por frequência, executando a materialização dos ativos pela linha de comando. O Scheduler fica na borda (ADR 0006): trocá-lo por cron ou por outro agendador não muda o pipeline.
4. **Backfill com limite de taxa** (Transparência): partições mensais do Dagster, N partições por execução, respeitando a cota (E6), até alcançar o presente; depois, só incremental.
5. **Sem Kafka e sem Spark.** O dado chega em lote, uma vez por dia, em arquivos de cerca de 10 MB, com um consumidor; a base servida tem 8,1 MB (E12). Eventos entre módulos seguem a ADR 0009 (*outbox* no Postgres, só com reação real).

## Prova no laboratório
O experimento anotado no roteiro, "ingestão agendada com Dagster e Postgres", passa a ser a prova desta decisão antes do produto: CVM e SGS como ativos, as verificações do E9 como *asset checks*, execução pela linha de comando sem daemon, e a interface lendo o histórico no Postgres. Fica a conferir na documentação oficial (não verificado): que a execução sem daemon grava o histórico e aparece na interface, o custo do Cloud Scheduler e o preço do Dagster+ gerenciado.

## Gatilhos de revisão
- **Precisar de sensores ou de disparo por evento** (rodar quando um arquivo novo aparece, e não por horário): ligar o daemon (cobrança por instância ou VM, cerca de US$ 20 a 56 por mês, estimativa pelos preços do E12) ou avaliar o Dagster+.
- **Dado que precisa chegar continuamente** (atraso aceitável de segundos ou minutos), ou **eventos de uso em volume com mais de um consumidor** (por exemplo, o custo por função do chat): avaliar Kafka.
- **Arquivos que não cabem na memória ou cargas lentas demais para o frescor:** avaliar polars (E11) antes de Spark.

## Consequências
- **Positivas:** nenhuma peça sempre ligada a mais; ativos, verificações e linhagem do Dagster sem o custo do daemon; o pipeline roda igual no ambiente local, o que é a prova de portabilidade da ADR 0006.
- **Negativas:** sem interface sempre disponível (abre-se quando preciso); dependências entre execuções de frequências diferentes ficam por horário (a Transparência mensal roda depois do IBGE mensal); falha de execução precisa de alerta próprio (observabilidade, a decidir).

## Conceito para estudar
- **Agendador contra orquestrador:** o agendador sabe quando; o orquestrador sabe o que depende do quê, o estado de cada execução e o que refazer.
- **Orquestração orientada a ativos** (Dagster) contra **orientada a tarefas** (Airflow): declarar os dados que devem existir, e deixar a ordem sair do grafo.
- **Plano de controle contra plano de dados:** o daemon e a interface são controle; o trabalho em si é o job. Separados, o controle pode ser desligado sem parar o dado.
- **Lote contra fluxo** (*batch* contra *streaming*): decide o atraso aceitável. Com SLO de frescor de 24 h e 7 dias, lote com folga.
- **Arquitetura medalhão** (bronze, silver, gold): bruto imutável, transformado, servido.
