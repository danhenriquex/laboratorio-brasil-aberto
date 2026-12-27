# Verificação real do S1 (2026-12-26)

Sem custo: só contêineres locais em `127.0.0.1` e os vetores do R1 já gravados em disco. Cada banco subiu sozinho e, no fim, foi desligado com `docker compose -f bancos/compose.yaml --profile <banco> down -v`. O diretório dele em `dados/bancos/` foi apagado, e o `docker ps` vazio confirmou que nada ficou ligado (SC-008).

## T003 · Padrões na versão instalada

### pgvector (imagem `pgvector/pgvector:1.0.0-pg18`)

- **Versão:** PostgreSQL 18.7 e extensão `vector` 1.0.0, lida em `pg_extension.extversion`.
- **Limite de dimensões do HNSW**, pela mensagem do próprio banco ao criar o índice:

  | tipo | aceita | recusa | mensagem |
  |---|---|---|---|
  | `vector` | 2000 | 2001 | "vector column cannot have more than 2000 dimensions for hnsw index" |
  | `halfvec` | 4000 | 4001 | "halfvec column cannot have more than 4000 dimensions for hnsw index" |

  O índice planejado, `(embedding::halfvec(3072)) halfvec_cosine_ops` sobre a coluna `vector(3072)`, é criado sem erro. **Confirma a hipótese:** 3.072 dimensões só cabem no HNSW como `halfvec`.
- **Parâmetros de busca**, lidos em `pg_settings` depois de `load 'vector'`. Os `hnsw.*` só aparecem depois que a biblioteca é carregada na sessão.

  | parâmetro | padrão |
  |---|---|
  | `hnsw.ef_search` | 40 |
  | `hnsw.iterative_scan` | **`strict_order`** |
  | `hnsw.max_scan_tuples` | 20000 |
  | `hnsw.scan_mem_multiplier` | 1 |

- **Parâmetros de construção:** `m` = 16 e `ef_construction` = 64.
  - Fonte: a página 0 (metadados) de um índice criado sem parâmetros, lida com `pageinspect`. O `reloptions` vinha vazio.
  - Os bytes depois do cabeçalho são `53a953a9 01000000 000c0000 1000 4000`: número mágico, versão 1, 3072 dimensões, `m` 16 e `ef_construction` 64.
- **Quantas linhas o HNSW devolve com `LIMIT 100`:**
  - Teste com 1910 vetores aleatórios de 3072 dimensões, consulta na forma `ORDER BY e::halfvec(3072) <=> ... LIMIT 100`.
  - O EXPLAIN mostra que a consulta usa o índice (`Index Scan using i`).

  | `hnsw.iterative_scan` | linhas devolvidas |
  |---|---|
  | `strict_order` (padrão na 1.0.0) | 100 |
  | `relaxed_order` | 100 |
  | `off` | **40** |

  **O achado possível do plano não acontece no padrão.** O teto de 40 linhas (o `ef_search`) só aparece se a varredura iterativa estiver desligada, o que era o padrão nas versões 0.8.x. Na 1.0.0 o banco continua procurando até encher o `LIMIT`. Para o estudo, a mesma consulta devolve 40 ou 100 linhas conforme a versão da extensão.

### Qdrant (imagem `qdrant/qdrant:v1.21.0`, commit 59dc45d)

- **Versão:** 1.21.0, lida em `GET /`.
- **Coleção criada só com `size` 3072 e `Cosine`.** Valores lidos de `GET /collections/t`:

  | bloco | parâmetro | padrão |
  |---|---|---|
  | `hnsw_config` | `m` | 16 |
  | | `ef_construct` | 100 |
  | | `full_scan_threshold` | 10000 (KB) |
  | | `on_disk` | false |
  | `optimizer_config` | `default_segment_number` | 0 (automático) |
  | | `indexing_threshold` | 10000 (KB) |
  | coleção | `segments_count` | 4, com `nproc` 8 no contêiner |

  O `hnsw_ef` de busca não aparece na configuração da coleção.
- **Carga dos 1910 vetores reais do R1:** 4,5 s, em lotes de 100 por REST.
  - **No padrão:** `indexed_vectors_count = 0` durante 18 s de espera, com o otimizador `ok` e o status `green`. **O padrão não monta o grafo:** cada segmento tem uns 5,9 MB, abaixo dos 10000 KB, e a busca é exata. Confirma a conta da research R4.
  - Com `limit` 100, a busca devolveu 100 pontos, tanto no padrão quanto com `exact: true`.
- **Como forçar o grafo (corrige a research R4):**

  | `indexing_threshold` | `indexed_vectors_count` |
  |---|---|
  | 0 | 0 |
  | 1 | 1910 |
  | 10 | 1910 |

  - **Com 0 a indexação fica desligada.** O plano previa 0 para forçar o grafo; o HNSW forçado usa **1**.
  - O `full_scan_threshold` aceita no mínimo 10. Com 1, o banco recusa: "value 1 invalid, must be 10 or larger". O HNSW forçado usa 10.
  - Numa pergunta de teste, o HNSW forçado devolveu os mesmos 100 vizinhos da busca exata. A medida de verdade, com as 69 perguntas, é da T008 e da T010.

### ChromaDB (imagem `chromadb/chroma:1.5.9`)

- **Versão, com três números diferentes:**
  - o cliente `chromadb-client` é 1.5.9;
  - `GET /api/v2/version` responde "1.0.0", que parece a versão da API;
  - `chroma --version` dentro do contêiner responde "chroma 1.4.4".

  O que vale como identidade da rodada é a imagem com o digest fixado no `compose.yaml`.
- **Coleção criada sem parâmetros.** Configuração devolvida por `collection.configuration`:

  | parâmetro | padrão |
  |---|---|
  | `space` | `l2` |
  | `ef_construction` | 100 |
  | `ef_search` | 100 |
  | `max_neighbors` | 16 |
  | `resize_factor` | 1.2 |
  | `sync_threshold` | 1000 |
  | `spann` | null |

  Com `{"hnsw": {"space": "cosine"}}` muda só o `space`.
  - **O `ef_search` padrão é 100.** A variante opcional "mais candidatos" (`ef_search = 100`, research R5) é igual ao padrão e não precisa de rodada própria no ChromaDB.
- **Busca exata:** nem a configuração nem a consulta oferecem esse parâmetro. Confirma o caso de borda "banco sem busca exata", e a referência do ChromaDB é a densa em memória.
- **Carga e consulta, olhada uma vez** para conferir se o plano se sustenta, sem ajustar nada:
  - os 1910 vetores reais entram em 2,4 s, em lotes de 200, e `count()` dá 1910;
  - as 69 perguntas devolveram 100 vizinhos cada (menor devolução 100);
  - 6588 dos 6900 vizinhos (95,5%) coincidem com os 100 da busca exata em NumPy.

  É a sobreposição dos 100 vizinhos, não o recall. A medida da rodada é da T010.

### Notas do compose

- O healthcheck com `bash -c ':> /dev/tcp/127.0.0.1/<porta>'` funciona no Qdrant e no ChromaDB, que têm `bash`. No pgvector o healthcheck é o `pg_isready`.
- A primeira subida do Qdrant, logo depois de abrir o Docker Desktop, falhou ao baixar a imagem ("pull access denied"). Os digests obtidos pela tag batem com os fixados, e a segunda tentativa funcionou: foi uma falha passageira.

## O que muda no plano

Nenhum padrão invalida o plano: os três bancos devolvem 100 vizinhos. Três ajustes:

1. **pgvector:** o achado "o padrão devolve só 40" não acontece na 1.0.0. A rodada `s1-pgvector-hnsw` registra os 100 vizinhos e o `hnsw.iterative_scan` em vigor. A variante `ef_search = 100` continua valendo, porque muda quantos candidatos o grafo olha.
2. **Qdrant:** o HNSW forçado usa `indexing_threshold = 1` e `full_scan_threshold = 10`, não 0.
3. **ChromaDB:** não há rodada `ef100`, porque o padrão já é 100.

## T007 · A régua no banco (pgvector exato em `vector`)

`indexar s1-pgvector-exato` e `rodar s1-pgvector-exato --so-busca`, comparados com a densa do R3 (`2026-12-24-195147-r2-pequeno-grande`). Rodada: `2026-12-27-021219-s1-pgvector-exato`.

- **Carga** (`bancos/cargas/s1-pgvector-exato.json`):
  - PostgreSQL 18.7 e pgvector 1.0.0, cliente psycopg 3.3.11;
  - 1910 vetores enviados e 1910 no banco, em 3,1 s por `COPY`;
  - 26,8 MB de tabela (`pg_total_relation_size`), sem índice.
- **Recall: reproduzido.**
  - 0,754 com 2.000 caracteres e 0,939 com 4.000;
  - 59 empates nas 59 perguntas, p = 1,000;
  - sanções 39/39 e demais essenciais 112/112, como na densa.
- **Vizinhos em comum, primeira rodada (sem tolerância): 0,998 nos 30 e 0,997 nos 100, não 1,000.** Em 11 casos, de 9 perguntas, a lista do banco trocou vizinhos na fronteira:
  - **as notas:** sempre grupos de sanções de texto quase igual (por exemplo `art231_dpg13` e `art230_dpg7`), cujas notas no NumPy diferem em 6e-8. É 1 ULP do float32 perto de 0,7;
  - **o arredondamento:** o NumPy e o pgvector somam o produto em ordens diferentes. Onde o NumPy vê 0,70249444 contra 0,70249438, o pgvector vê empate e desempata pela ordem;
  - **o efeito:** as listas entregues de 7 perguntas mudaram, sem tocar em nenhum essencial.
- **A decisão de quem estuda (2026-12-26): a tolerância de empate.**
  - **A regra:** um vizinho do banco fora dos n primeiros da exata conta como em comum quando a nota dele, no NumPy, está a até `1e-6` da nota da n-ésima posição da exata.
  - **Por quê:** a medida passa a contar o que o índice perde, e não o arredondamento.
  - **Quando foi fixada:** antes de medir qualquer índice aproximado. A medida crua fica ao lado, em `vizinhos_em_comum_cru`.
  - **Implementação:** `TOLERANCIA_EMPATE` em `src/rag_trilha/banco/medidas.py`. A rodada da primeira tentativa foi apagada.
- **Vizinhos em comum, com a tolerância: 1,000 nos 30 e 1,000 nos 100** (SC-002).
  - Todas as 69 perguntas deram 1,000.
  - Sem a tolerância, o pior caso é 0,933 nos 30 e 0,960 nos 100.
- **Vizinhos devolvidos:** 100 em todas as perguntas.
- **Latência vista pelo cliente:** p50 25,6 ms e p95 26,6 ms, contra 1,5 ms da exata em NumPy no R3. É a primeira leitura; a US2 mede com calma.
- **Memória em repouso:** 150 MB na primeira carga e 62 MB na segunda, com o banco recém-ligado nas duas. A leitura única do `docker stats` varia; fica para a US2 decidir como medir, com mais de uma leitura.
- **Desligado:** `down -v`, o diretório `dados/bancos/pgvector` apagado e o `docker ps` vazio.
