# ADR 0013: Limitador de saída no adaptador, uma carga por fonte e partições do Dagster como fila durável

- **Status:** aceita (2026-12-18)
- **Data:** 2026-12-18
- **Experimento de origem:** E6 ([RESULTS](../../specs/009-portal-transparencia/RESULTS.md)), que construiu o limitador do lado do cliente, as duas classes na mesma cota, o backoff e as tarefas em memória. Se apoia nas ADRs [0006](0006-portabilidade-do-produto.md), [0007](0007-autenticacao-e-autorizacao-do-produto.md) e [0011](0011-orquestracao-e-pipeline-de-dados-do-produto.md).

## Contexto
No E6, pedidos interativos e tarefas longas dividiam a cota da Transparência, e as tarefas viviam na memória: um reinício as perdia, e o RESULTS registrou que no produto a fila precisaria de armazenamento durável.

No produto, o bloco 4 e a ADR 0011 mudaram o desenho: a Transparência é ingerida por backfill agendado em partições mensais, e o usuário lê do Postgres. Nenhum pedido de usuário chega a uma fonte com cota. A classe interativa desaparece, e o trabalho pendente passa a ser as partições que faltam carregar.

## Decisão
1. **Limitador dentro do processo, no adaptador de cada fonte** (o "porteiro" do E6): janela deslizante, limite abaixo do da fonte, backoff com variação aleatória só em falha passageira, respeito ao `Retry-After`.
2. **Uma carga por fonte de cada vez**, o que torna o limitador local suficiente: o Cloud Run Job roda com paralelismo 1, e um lock consultivo do Postgres por fonte (`pg_try_advisory_lock`) impede que um disparo manual rode junto com o agendado. Quem não obtém o lock termina e registra "já em andamento".
3. **A fila durável é o estado das partições no Dagster**, gravado no Postgres (ADR 0011): carregada, faltando ou falhou. Um reinício não perde nada; a próxima execução retoma o que falta. Sem Cloud Tasks e sem tabela de fila própria.
4. **Disparo manual do admin** (ADR 0007) por uma porta `Disparador`: adaptador do Cloud Run Jobs em produção, subprocesso no ambiente local (ADR 0006).
5. **Retry em duas camadas:** o backoff do adaptador para cada consulta; a política de retry do Dagster para a execução inteira.

## Gatilhos de revisão
- **Uma fonte com cota consultada na hora por várias instâncias da API** (hoje só a Câmara é consultada na hora, sem cota de chave conhecida, a conferir na ficha): limitador distribuído, como um balde de fichas numa linha do Postgres com `SELECT … FOR UPDATE`, antes de Redis.
- **Tarefas assíncronas pedidas pelo usuário** (como o `POST /v1/tarefas` do E6): tabela de fila no Postgres com `FOR UPDATE SKIP LOCKED`, antes de Cloud Tasks.
- **A mesma chave da Transparência em mais de um ambiente:** os ambientes disputam a cota. Uma chave por ambiente, se a fonte permitir (não verificado).

## Consequências
- **Positivas:** nenhuma peça nova; o limitador do E6 é reaproveitado como está; a durabilidade vem de graça do registro de execuções do Dagster; o disparo manual não pode estourar a cota.
- **Negativas:** o lock por fonte serializa as cargas da mesma fonte, então um backfill longo atrasa a carga incremental do mês até terminar (aceitável com frescor mensal); o desenho depende de a cota ser usada por um processo só, o que o gatilho acima vigia.

## Conceito para estudar
- **Limitador local contra distribuído:** o local é exato e barato, mas só vale com um processo por cota; o distribuído exige estado compartilhado e uma ida ao banco por consulta. Decide quantos processos dividem a mesma cota.
- **Janela deslizante contra balde de fichas** (*token bucket*): "no máximo N em qualquer minuto" contra rajadas até o tamanho do balde.
- **Postgres como fila** (`SKIP LOCKED`): cada trabalhador trava uma linha e os outros pulam para a próxima; padrão de mercado para volume moderado, sem broker.
- **Lease e lock consultivo:** a exclusão mútua do tema de consistência, resolvendo "só uma carga por fonte".
