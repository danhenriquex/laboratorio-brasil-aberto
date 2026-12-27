# Research: S1 — Onde guardar os vetores

Fontes conferidas em 2026-12-26. O grau de verificação segue a Constituição III: **confirmado** (documentação oficial), **parcial** (indício de terceiros) ou **a conferir** (na implementação, contra a versão instalada).

## R1. Os vetores e quantos vizinhos pedir

- **Decisão:** os bancos recebem a matriz `trechos.npz` do Gemini Embedding 2 por dispositivo, guardada no R1 (`dados/vetores/google--gemini-embedding-2/<versão>/`): 1.910 vetores de 3.072 dimensões em float32. As perguntas usam o `perguntas.npz` do mesmo índice. Cada busca pede **100 vizinhos**.
- **Motivo:**
  - Os vetores já têm norma 1 (conferido em 2026-12-26), então o cosseno, o produto interno e a distância L2 ordenam igual.
  - Na busca exata, o 30º artigo distinto aparece na posição 46 da lista de dispositivos na mediana, 66 no p95 e 80 no pior caso. Com 100 vizinhos, a entrega do pequeno→grande enche os 30 artigos em todas as perguntas.
- **Alternativa rejeitada:** pedir todos os 1.910. Isso esconderia a perda do índice aproximado, que aparece justamente quando o banco só olha parte do grafo.

## R2. As versões e onde cada banco roda

- **Decisão:** os três rodam em contêiner, num `compose.yaml` do `rag-trilha`, com as portas presas a `127.0.0.1`, volumes locais e `docker compose down` no fim:
  - `pgvector/pgvector` (PostgreSQL com a extensão), na versão estável vigente da extensão;
  - `qdrant/qdrant`, na versão estável vigente;
  - `chromadb/chroma`, o servidor, na versão estável vigente.

  As versões e os digests das imagens são fixados na T001, a conferir no Docker Hub e nas notas de versão de cada projeto. Os clientes Python são `psycopg` 3 (binário), `qdrant-client` e `chromadb-client` (o cliente HTTP, sem o servidor nem os modelos embutidos).
- **Motivo:**
  - **Mesma régua para os três:** latência vista pelo cliente atravessando uma conexão local, e memória medida do mesmo jeito (`docker stats`).
  - **O ChromaDB dentro do processo** traria o servidor e as dependências dele (ONNX, modelos de embedding) para o `rag-trilha`. Ele mediria um caminho que o produto não usaria e mudaria a trava de import dos testes.
- **Alternativa rejeitada:** o ChromaDB embutido. Fica registrado como limitação: no processo, a latência seria menor, e isso não é medido.

## R3. pgvector: dimensões, `halfvec` e o `ef_search`

- **Fatos:**
  - O índice HNSW aceita até 2.000 dimensões no tipo `vector` e até 4.000 no `halfvec`, que existe desde a 0.7.0. **Parcial:** a [wiki do pgvector](https://github.com/pgvector/pgvector/wiki/Dimension-Migration), o [Supabase](https://supabase.com/docs/guides/ai/vector-indexes/hnsw-indexes) e o [Neon](https://neon.com/docs/extensions/pgvector.md) concordam. **A conferir:** o README da versão instalada.
  - O `hnsw.ef_search` vale 40 por padrão. **Parcial:** [Azure](https://learn.microsoft.com/en-us/azure/postgresql/extensions/how-to-optimize-performance-pgvector) e a cópia do README. Os padrões de construção são `m = 16` e `ef_construction = 64` (**a conferir**).
  - Desde a 0.8.0 há a varredura iterativa (`hnsw.iterative_scan`), desligada por padrão, que continua a varredura quando o filtro descarta candidatos. **Parcial:** [AWS](https://aws.amazon.com/blogs/database/supercharging-vector-search-performance-and-relevance-with-pgvector-0-8-0-on-amazon-aurora-postgresql) e [ParadeDB](https://www.paradedb.com/learn/postgresql/tuning-pgvector).
- **Decisão:**
  - **A coluna:** guarda o vetor em precisão cheia (`vector(3072)`).
  - **A busca exata:** é a consulta sem índice (`ORDER BY embedding <=> $1 LIMIT 100`).
  - **O índice aproximado:** é sobre a expressão `(embedding::halfvec(3072)) halfvec_cosine_ops`, com os padrões de construção e a consulta com o mesmo cast. A troca de precisão é medida à parte: a busca exata em `halfvec`, sem índice, contra a exata em `vector`.
  - **Conferido na T003:** na 1.0.0 o `hnsw.iterative_scan` padrão é `strict_order`, e o HNSW devolve as 100 linhas; só com `off` volta a devolver 40.
  - **A conferir na T004:** se o HNSW com `ef_search = 40` devolve menos de 100 linhas. Se devolver, isso é registrado como achado do padrão, com quantos vizinhos vieram e quantos artigos a entrega encheu. A variante "olhar mais candidatos" (FR-005) usa `ef_search = 100`.

## R4. Qdrant: o padrão pode nem montar o HNSW

- **Fatos** ([guia de ajuste](https://qdrant.tech/documentation/search-tuning/before-tuning-a-qdrant-collection/), [otimizador](https://qdrant.tech/documentation/guides/optimizer/)):
  - um segmento só ganha o grafo HNSW quando passa do `indexing_threshold`, em kilobytes; antes disso, a busca é exata;
  - o `full_scan_threshold` manda a busca para a varredura exata quando o segmento, ou o que o filtro deixa, é pequeno;
  - o `default_segment_number = 0` escolhe o número de segmentos pelo número de CPUs;
  - o padrão de `m` é 16, e o de `ef_construct` aparece como 100 ou 200 conforme a fonte. **A conferir.**
  - a busca aceita `exact: true` e `hnsw_ef`.
- **Conta:** 1.910 × 3.072 × 4 bytes ≈ 23.000 KB. Divididos pelos segmentos automáticos de uma máquina de 8 núcleos, cada segmento fica abaixo do limiar de indexação. **O padrão provavelmente busca de forma exata.**
- **Decisão:** três rodadas:
  - `exact: true`, a referência;
  - o padrão puro, registrando `indexed_vectors_count` (quantos vetores entraram no grafo);
  - o HNSW forçado (`indexing_threshold = 0` no otimizador e `full_scan_threshold` baixo), para medir o índice aproximado de fato, com os padrões de `m`, `ef_construct` e `hnsw_ef`.

  **Conferido na T003:** `indexing_threshold = 0` desliga a indexação. O forçado usa `indexing_threshold = 1` e `full_scan_threshold = 10`, o mínimo aceito (verificacao-real-2026-12-26.md).

  A distância é `Cosine`.
- **Por que importa para o estudo:** "padrão" num banco não quer dizer "índice aproximado". Saber quando o grafo é montado é parte de operar o banco.

## R5. ChromaDB: a distância padrão é L2, e o `ef_search` varia

- **Fatos** ([configuração de coleções](https://docs.trychroma.com/docs/collections/configure), [cookbook](https://cookbook.chromadb.dev/core/configuration/)):
  - a distância padrão é `l2`;
  - o `max_neighbors` padrão é 16, e o `ef_construction` 100;
  - o `ef_search` aparece como 100 ou 10 conforme a fonte e a versão. **A conferir** na versão instalada, pela configuração devolvida pela coleção.
  - não há busca exata exposta (**a conferir**). Os vetores novos ficam num buffer de força bruta até serem levados ao HNSW.
- **Decisão:**
  - **Distância:** a coleção é criada com `cosine`. Com vetores de norma 1, a `l2` padrão daria a mesma ordem, e isso fica registrado.
  - **Rodadas:** os parâmetros padrão e, como variante, `ef_search = 100` se o padrão for menor. **Conferido na T003:** o padrão já é 100, então não há variante.
  - **Referência:** a densa do R3 em memória (caso de borda "banco sem busca exata").
  - **Antes de medir:** a carga espera o buffer ser levado ao índice e registra como confirmou isso.

## R6. O que se mede e como

- **Vizinhos em comum:** para cada pergunta, a fração dos 30 e dos 100 primeiros dispositivos do banco que estão nos 30 e nos 100 da busca exata em NumPy (o `recall@k` do índice, como nos benchmarks de ANN). A rodada guarda a média e o valor por pergunta. Empates na exata são raros com float32; a comparação é por conjunto, não por ordem. **Conferido na T007:** não são raros. As sanções de texto quase igual empatam a 1 ULP do float32, e o NumPy e o pgvector arredondam diferente; por decisão de quem estuda, um vizinho que empata com a fronteira da exata (até 1e-6 de nota) conta como em comum, e a medida crua fica registrada ao lado (`vizinhos_em_comum_cru`).
- **Recall da trilha:** as métricas do R3 sobre a entrega do pequeno→grande, com o `comparar` contra a densa do R3.
- **Latência:**
  - **vista pelo cliente:** do envio da consulta à lista recebida, p50 e p95, depois de 5 consultas de aquecimento descartadas;
  - **dentro do banco**, quando ele informa: o `time` da resposta do Qdrant e o `Execution Time` do `EXPLAIN (ANALYZE)` no pgvector, numa amostra de perguntas. O ChromaDB não informa.
- **Carga:** o tempo de enviar os vetores, em lotes, e o de montar o índice. No Qdrant, é o tempo até o status voltar a `green` com os vetores indexados.
- **Espaço:**
  - **pgvector:** `pg_total_relation_size` da tabela e do índice;
  - **Qdrant e ChromaDB:** `du` do diretório de dados no volume, com o banco parado.
- **Memória em repouso:** `docker stats --no-stream` 10 s depois da carga, sem consultas.

## R7. O filtro e a junção

- **Atributo:** `alteracoes`, as leis que alteraram o dispositivo, que o corpus traz. Ele faz o papel do filtro por vigência, que o produto vai pedir e o corpus não tem.
- **Dois filtros**, escolhidos pela contagem no corpus antes de medir:
  - **amplo:** a lei que alterou mais dispositivos;
  - **seletivo:** uma lei que alterou cerca de 1% dos dispositivos (perto de 20). É o caso de borda "filtro que deixa poucos candidatos".
- **Medida:** para cada pergunta, os 30 vizinhos dentro do filtro, no banco e na busca exata em NumPy sobre o subconjunto. O resultado traz quantos vieram, se todos têm o atributo e os vizinhos em comum.
- **Como se escreve:**
  - **pgvector:** `WHERE alteracoes @> ARRAY[...]`, com e sem `hnsw.iterative_scan`;
  - **Qdrant:** filtro `must` sobre o payload, com o índice de payload criado;
  - **ChromaDB:** `where` sobre os metadados. Os metadados do ChromaDB não guardam lista, então a lei vira uma chave booleana por lei filtrada (**a conferir**).
- **A junção (FR-011):** no pgvector, uma consulta SQL que busca os vizinhos e junta uma tabela `fonte` (versão do corpus e data da cópia), como o produto faria com a procedência (Constituição II). Nos outros, a mesma informação exige uma segunda consulta ao Postgres, ou a cópia dela para dentro do payload, e o resultado diz isso.

## R8. Testes sem banco

- **Decisão:**
  - **A interface:** o acesso a cada banco fica atrás de um `Protocol` (`Banco`) com carregar, montar o índice, buscar e medir. Os testes usam um banco falso em NumPy, que implementa o protocolo e deixa simular um índice que perde vizinhos.
  - **Os adaptadores:** cada um importa o seu cliente (`psycopg`, `qdrant_client`, `chromadb`) só dentro da função que conecta. O texto da consulta e o filtro são funções puras, testadas sem o cliente.
  - **A trava do `conftest.py`:** passa a falhar também se `psycopg`, `qdrant_client` ou `chromadb` forem importados.
- **Motivo:** Constituição IV e SC-007. Os bancos reais só aparecem na verificação manual, com a data registrada.

## R9. Segredos

- **Decisão:** o PostgreSQL do contêiner usa `POSTGRES_HOST_AUTH_METHOD=trust`, com a porta presa a `127.0.0.1` e o banco descartável. O Qdrant e o ChromaDB rodam sem chave, também só em `127.0.0.1`. Não há senha a guardar.
- **Motivo:** a FR-014 aceita gerar no contêiner; sem segredo, nada pode vazar. No produto, a autenticação é outra história, registrada na seção de operação do `RESULTS.md`.

## R10. O corpus sintético (opcional, FR-005)

- **Decisão:** 20.000 vetores aleatórios (normal padrão, normalizados) de 3.072 dimensões, cerca de 245 MB em float32, gerados com semente fixa. Medem só carga, índice, espaço, memória e latência, com busca exata e HNSW em cada banco. 50.000 só se couber na memória da máquina (8 GB).
- **Motivo:** mostrar a partir de que tamanho o índice aproximado passa a valer. O recall com vetores aleatórios não diz nada sobre o CTB e não é medido.

## R11. Custo

Nenhum. Os vetores das perguntas e do corpus já estão guardados, e os bancos rodam na máquina. Nada é lançado no `orcamento.json`.
