# Trilha de estudo de system design

Roteiro das conversas de estudo que acompanham a fase de arquitetura do produto. O laboratório tem dois trilhos que andam juntos:

- **Desenvolvimento:** experimentos pelo fluxo do Spec Kit (`docs/roteiro.md`).
- **Estudo:** os conceitos desta trilha, discutidos com casos do laboratório (este arquivo). As lições fechadas vão para `docs/system-design.md`.

Para retomar qualquer um dos dois numa sessão nova, veja "Como retomar" no fim.

## Como estudamos

O objetivo é pensar como arquiteto: perguntar o que precisa ser verdade, o que acontece quando cada parte falha e qual troca se está aceitando. Cada tema segue quatro passos:

1. **Conceito:** explicado sem pressa, um por vez.
2. **Caso do laboratório:** onde o conceito já apareceu, em escala pequena, nos experimentos.
3. **Pergunta aberta:** quem estuda responde antes de ouvir a visão do Claude. O raciocínio vale mais que a resposta certa.
4. **Registro:** a conclusão vira texto em `docs/system-design.md` (seção do conceito ou "Diário"). Uma decisão do produto vira ADR em `docs/adr/` só quando estiver madura.

Quando um tema pedir código para ficar claro, ele vira um mini-experimento pelo fluxo normal (spec, tarefas, `RESULTS.md`). Por exemplo: três instâncias locais do E10 divergindo de versão e um lock no Postgres para resolver.

Situação de cada tema: **estudado** (visto no curso, ainda não discutido aqui), **em discussão**, **discutido** (registrado em `system-design.md`) ou **pendente**.

## Mapa dos temas

Ordem combinada: primeiro o que já foi estudado, agora na prática; depois o resto da seção 2; então as seções 3 a 6, sempre perguntando "como isso fica no produto no GCP?".

### 2. Fundamentos de sistemas distribuídos

| Tema | Situação | Onde já apareceu no laboratório | Para discutir na prática |
|---|---|---|---|
| Tempo e relógios | estudado | `conferido_em` gravado em UTC saiu com o dia seguinte (E10); validade de 24 h da cópia depende do relógio da máquina | Relógio de parede contra monotônico, fuso e data local, quem decide o que é "agora" |
| Coordenação e ordenação de eventos | estudado | Single flight do E10 (vale num processo); a cota do E6 é uma só para todas as instâncias | Lease, lock, eleição de líder; ZooKeeper, etcd (Raft) no Kubernetes, lock no Postgres |
| Consistência | discutido | Instâncias com versões diferentes da compilação (E10) | Forte contra eventual; o que é aceitável para texto legal e o que não seria para saldo |
| CAP e PACELC | **em discussão** | O E10 serve a cópia velha quando a fonte cai (escolhe A) | Sem partição: a validade de 24 h troca consistência por latência |
| Tipos de falha | pendente | IBGE travado (falha de tempo); IBGE com 200 e `[]`, compilação com erro de digitação (resposta errada) | Parada, omissão, tempo e resposta errada: o que cada serviço detecta |
| Disponibilidade e tolerância a falhas | pendente | Cópia marcada `desatualizado` (E1, E10); o E2 segue com a Focus quando o SGS cai | SLO, "quantos noves" do produto |
| Retry, backoff e idempotência | pendente | E6: jitter e Retry-After; E1: prazo total sem nova tentativa | `POST /v1/tarefas` repetido cria duas tarefas? Chave de idempotência |
| Partições de rede | pendente | Uma fonte fora e outra no ar (E2) | Partição entre o Cloud Run e o Cloud SQL |
| Processos e threads; concorrência e paralelismo | pendente | Threads virtuais (E4), goroutines (E7), tokio (E8), asyncio; polars com 8 threads (E11) | GIL, concorrência por instância do Cloud Run, I/O-bound contra CPU-bound |
| CPU e memória | pendente | Pico de 1.263 MB da polars (E11); JVM com 252 MB (E4) | Limite de memória por contêiner, OOM kill |
| Observabilidade | pendente | `/metrics` em todos os serviços; registros com id de correlação | O que falta: traces (OpenTelemetry, Cloud Trace) |

### 3. Comunicação

| Tema | Situação | Onde já apareceu no laboratório | Para discutir na prática |
|---|---|---|---|
| Protocolos de rede | pendente | `OPTIONS *` e pedidos crus (E7); TLS com rustls (E8); o Planalto encerrando a conexão (E10) | DNS, TCP, TLS e HTTP num pedido |
| Síncrono e assíncrono | pendente | E5 → E2 síncrono; E6 e E9 com 202 + Location | Quando a ingestão vira fila (Pub/Sub) |
| Padrões de comunicação | pendente | Pedido-resposta e consulta periódica da tarefa (E6, E9) | Pub/sub, fila, fila de mensagens que falharam |
| REST, GraphQL e RPC | pendente | Tudo REST com OpenAPI (ADR 0001) | No monólito modular, módulos conversam por chamada de função |
| Serialização | pendente | `problem+json`; valor exato contra float (E2, E5); CSV e zip da CVM (E9) | JSON, Protobuf e Parquet |

### 4. Armazenamento e dados

| Tema | Situação | Onde já apareceu no laboratório | Para discutir na prática |
|---|---|---|---|
| Bloco, arquivo e objeto | pendente | Troca atômica do E9 com `os.replace` | GCS não tem rename atômico; Cloud Run não tem disco persistente |
| SQL, NoSQL e NewSQL | pendente | DuckDB, analítico e embutido (E9) | Cloud SQL (Postgres), Firestore, Spanner |
| ACID e BASE | pendente | Troca atômica e verificações antes de publicar (E9) | Transação no Postgres; consistência eventual entre instâncias |
| Índices e otimização de consulta | pendente | Dicionário em memória dos 2.453 dispositivos (E10) | `EXPLAIN` no Postgres |
| Índice espacial (quadtree, R-tree) | pendente | Ainda não | Malhas do IBGE no PostGIS ("municípios a 50 km") |
| Replicação síncrona e assíncrona | pendente | Ainda não | Alta disponibilidade do Cloud SQL contra réplica de leitura |
| Particionamento, sharding e hashing consistente | pendente | Carga do E9 por ano | Partição por ano no Postgres; estimar se sharding seria necessário |

### 5. Segurança

| Tema | Situação | Onde já apareceu no laboratório | Para discutir na prática |
|---|---|---|---|
| Triade CIA e ameaças | pendente | Chave canário procurada em respostas e registros (E6); só domínios gov.br nas orientações, contra SSRF (E10) | Modelo de ameaças do produto |
| Autenticação e autorização | pendente | Só a chave da fonte (E6) | Usuários do produto: Identity Platform, IAM |
| Comunicação segura e criptografia | pendente | TLS para as fontes | Secret Manager, criptografia em repouso, TLS mútuo |

### 6. Trade-offs e padrões

| Tema | Situação | Onde já apareceu no laboratório | Para discutir na prática |
|---|---|---|---|
| Escolha de tecnologia | pendente | ADR 0005 (dbt contra pandas); quatro linguagens (E1, E4, E7, E8); polars (E11) | Critério combinado antes de medir |
| Cache, fila, réplica ou shard | pendente | Cache (E1, E10), fila (E6), carga separada da leitura (E9) | Quando cada um entra no produto |
| Padrões de escala e disponibilidade | pendente | Bulkhead nas duas classes do E6; CQRS no E9 | Circuit breaker, bulkhead, CQRS |

### 7. Fechamento

Preparação para entrevista de system design e próximos passos, depois das seções anteriores.

### 8. IA aplicada: RAG

Trilha própria, com passos medidos pelo Spec Kit, explicada e registrada em [`trilha-rag.md`](trilha-rag.md). Anda em paralelo com as seções acima: cada passo tem a hipótese de quem estuda antes da medição.

| Passo | Tema | Situação |
|---|---|---|
| R0 | Conjunto de avaliação e métricas (recall@k, MRR, nDCG, fidelidade, abstenção) | feito em 2026-12-23 ([RESULTS](../specs/014-rag-conjunto-avaliacao/RESULTS.md)): recall@30 de 0,474 no ponto de partida |
| R1 | Embeddings abertos e comerciais | feito em 2026-12-24 ([RESULTS](../specs/015-rag-embeddings/RESULTS.md)): recall@30 de 0,474 a 0,753; Gemini Embedding 2 escolhido |
| R2 | Divisão do texto | feito em 2026-12-24 ([RESULTS](../specs/016-rag-divisao/RESULTS.md)): com 4.000 caracteres, recall de 0,797 (dispositivo) a 0,945 (artigo); pequeno→grande escolhido |
| R3 | Busca densa, esparsa e híbrida (RRF) | feito em 2026-12-26 ([RESULTS](../specs/017-rag-busca-hibrida/RESULTS.md)): com 2.000 caracteres, densa 0,754, esparsa 0,483 e híbrida 0,633; a densa escolhida |
| S1 | Onde guardar os vetores: pgvector, ChromaDB e Qdrant | feito em 2026-12-27 ([RESULTS](../specs/018-rag-banco-vetorial/RESULTS.md)): com busca exata, os três reproduzem 0,754; o HNSW perde só no desempate entre textos idênticos; o pgvector escolhido (`halfvec`, `ef_search` 100) |
| R4 | Reranker | feito em 2026-12-27 ([RESULTS](../specs/019-rag-reranker/RESULTS.md)): lendo o artigo, a Voyage leva o recall com 2.000 caracteres de 0,754 a 0,842 sem perder nenhuma pergunta (p = 0,004); ler o dispositivo nunca ganha; o ColBERT fica abaixo da densa; a Voyage escolhida, com a Cohere como segunda opção |
| R5 | Transformar a pergunta (reescrita, múltiplas consultas, HyDE) | feito em 2026-12-28 ([RESULTS](../specs/020-rag-transformar-pergunta/RESULTS.md)): nenhuma técnica passa do acaso, com ou sem reranker (a melhor, a reescrita com a Voyage lendo o texto transformado, 0,852 contra 0,842); sem reranker, as múltiplas consultas pioram a densa (0,694); escolha: sem transformação |
| R6 | Contexto no trecho (pai e filho, *contextual retrieval*) | não será medido (trilha encurtada em 2026-12-27): o pai e filho já veio no R2, e os essenciais já estão nos 30 |
| R7 | Gate de abstenção | feito em 2026-12-28 ([RESULTS](../specs/021-rag-gate-abstencao/RESULTS.md)), no escopo enxuto, só sobre as notas guardadas do R4: a maior nota da Voyage separa as fora do escopo (AUC 0,998); com o limiar escolhido deixando uma de fora, recusa 9 de 10 fora do escopo e 2 de 59 sem motivo; escolha: o gate vai para o produto, com limiar de 0,627. Próximo: a nota para o produto (ADR 0012) |
| R8 | RAG agêntico | adiado para depois de o chat existir |
| R9 e S2 | GraphRAG e onde guardar o grafo: Neo4j e Postgres | adiado para depois de o chat existir |

## Discussão em andamento

**CAP e PACELC (E10), aberta em 2026-12-18.** Continua o caso da consistência (fechado em 2026-12-18, registrado em `system-design.md`, seção 7). As três instâncias do E10 passam a ler a compilação de um Postgres compartilhado (Cloud SQL), escrita por um job agendado.

1. Uma instância perde a conexão com o Cloud SQL, mas continua recebendo pedidos. Ela deve responder com a cópia que tem em memória (marcada `desatualizado`) ou devolver erro? Em CAP, isso é escolher A ou C. O E10 de hoje já faz essa escolha quando a fonte cai: qual?
2. Sem partição nenhuma, a validade de 24 h (ou de 1 min, lendo do Postgres) troca o quê pelo quê? É o "E" do PACELC: else, latência ou consistência.
3. O Cloud SQL com alta disponibilidade replica de forma síncrona para outra zona; a réplica de leitura, de forma assíncrona. Onde cada uma fica no PACELC, e qual você usaria para o texto legal e qual para o saldo?

Resposta de quem estuda: ainda não dada.

## Como retomar

Numa sessão nova, diga ao Claude uma destas frases:

- **"Vamos retomar os estudos."** Ele lê este arquivo, segue a "Discussão em andamento" e, se ela estiver fechada, propõe o próximo tema pendente da ordem combinada.
- **"Vamos retomar o desenvolvimento."** Ele lê `docs/roteiro.md` e o board e segue o fluxo do Spec Kit.
- **"Vamos retomar a trilha de RAG."** Ele lê [`trilha-rag.md`](trilha-rag.md) e segue a discussão em andamento de lá.
- **"Vamos retomar a arquitetura."** Ele lê `docs/arquitetura-produto.md` e segue o próximo item pendente da checklist.

Ao fechar uma discussão: atualizar a situação do tema na tabela, registrar a lição em `docs/system-design.md`, trocar a "Discussão em andamento" pela próxima e, quando fizer sentido, atualizar o painel (`docs/painel/index.html`).
