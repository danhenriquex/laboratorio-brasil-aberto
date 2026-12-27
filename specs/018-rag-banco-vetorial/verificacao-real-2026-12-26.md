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

## T010 · pgvector aproximado: `halfvec` e HNSW

Cada configuração rodou duas vezes, com medidas iguais nas duas (SC-003). As comparações abaixo são contra a exata em `vector` (`2026-12-27-021219-s1-pgvector-exato`) e contra a densa do R3; as duas referências dão o mesmo resultado.

### Exata em `halfvec` (`2026-12-27-021657` e `-021700-s1-pgvector-exato-halfvec`)

- **Recall:** 0,754 e 0,939, com 59 empates (p = 1,000) e 39/39 sanções. **A troca para 16 bits não custou nada** neste conjunto.
- **Vizinhos em comum:** 1,000 e 1,000. Os crus ficam iguais aos da exata em `vector`: 0,998 e 0,997.
- **Ficha:**
  - espaço igual (26,8 MB), porque a tabela guarda `vector`; o cast para `halfvec` é feito na consulta;
  - latência p50 de 34 ms, contra 25,6 ms em `vector`, porque o cast custa em cada linha varrida.

### Achado: com 1.910 linhas, o planejador não usa o HNSW

- **O que aconteceu:** a primeira rodada da `s1-pgvector-hnsw` (`2026-12-27-021720` e `-021724`) deu vizinhos em comum de 1,000, com os crus em 0,910 e 0,970, e latência p50 de 34 ms, a mesma da varredura. O `EXPLAIN (ANALYZE)` mostrou `Limit → Sort (top-N heapsort) → Seq Scan on trechos`: o planejador achou a varredura mais barata e ignorou o índice. Essas duas rodadas mediram uma busca exata sem o desempate pela ordem.
- **O 0,910 cru:** as 68 trocas nos 30 são todas de vetores **idênticos**. São 1.573 vetores distintos em 1.910, e 371 dispositivos estão em grupos de texto repetido, como as sanções iguais. Sem o desempate, o banco pega outro gêmeo, e a tolerância de empate conta isso, com razão, como não perda.
- **A decisão de quem estuda (2026-12-26):**
  - a `s1-pgvector-hnsw` força o índice com `SET enable_seqscan = off` na sessão;
  - o adaptador confere pelo `EXPLAIN`, na carga e na primeira consulta, que o plano passa pelo `trechos_hnsw`, e recusa se não passar;
  - a carga registra `forca_indice` e o plano visto;
  - as duas rodadas de antes ficam como o registro do achado, e se distinguem das novas por não terem `forca_indice` na carga.
- **Para o estudo:** como no Qdrant, "padrão" não quer dizer "aproximado". Num banco pequeno, o pgvector padrão busca de forma exata.

### HNSW forçado (`2026-12-27-021909` e `-021911-s1-pgvector-hnsw`)

**A carga:**
- o plano é `Index Scan using trechos_hnsw on trechos`;
- os parâmetros são `m` 16, `ef_construction` 64, `ef_search` 40 e `iterative_scan` `strict_order`;
- o índice é montado em 1,9 s;
- o espaço sobe para 39,9 MB: são 13,1 MB de índice sobre os 26,8 MB da tabela.

**As medidas:**

| medida | exata em `vector` | HNSW forçado |
|---|---|---|
| vizinhos em comum, 30 / 100 | 1,000 / 1,000 | **0,988 / 0,979** (crus 0,889 / 0,939) |
| vizinhos devolvidos | 100 | 100 em todas as perguntas |
| recall com 2.000 caracteres | 0,754 | **0,743** |
| recall com 4.000 caracteres | 0,939 | **0,928** |
| sanções / demais essenciais nos 30 | 39/39 / 112/112 | 39/39 / 110/112 |
| latência p50 / p95 | 25,6 / 26,6 ms (varredura) | **6,5 / 7,9 ms** |
| artigos entregues | 30 em todas | 30 em todas |

- **O pareado contra a exata:** ganhou 0, perdeu 1 e empatou 58 (p = 1,000), com intervalo de −0,011 [−0,034; +0,000].
- **A única pergunta que perdeu é a cc-10** (1,000 → 0,333). **Não foi a aproximação, foi o desempate:**
  - os vizinhos em comum dela dão 1,000 com tolerância e 0,600 crus;
  - o HNSW trouxe um gêmeo idêntico, de outro artigo, do dispositivo essencial do art. 252;
  - a exata só entregava o art. 252 porque o desempate pela ordem escolheu aquele gêmeo.
- **Onde estão as perdas reais** (vizinhos em comum menores que 1 com tolerância):
  - em 10 das 69 perguntas;
  - concentradas nas **fora do escopo** (média 0,933 nos 30; pior fora-06, com 0,700), que não têm essenciais e não entram no recall;
  - nas demais, a média fica entre 0,993 e 1,000.
- **As listas de artigos mudaram em 60 perguntas** (até 13 artigos trocados em par-02), quase sempre entre artigos cujas sanções têm texto idêntico.

### A hipótese, parte do pgvector

- **"Perde quase nada: ≥ 99% dos 30 iguais e recall com 2.000 a até 0,01 de 0,754": refutada por pouco.**
  - Os vizinhos em comum ficam em 98,8%. O recall cai 0,011, por uma pergunta, e essa queda vem do empate, não da aproximação.
  - As perdas da aproximação ficam nas perguntas fora do escopo, onde as notas são mais planas.
- **"`halfvec` perde ≤ 0,005": confirmada.** Não perdeu nada.
- **"Nenhum banco é mais rápido que a exata em NumPy (1,5 ms)": confirmada até aqui.**
  - O HNSW leva 6,5 ms e a varredura do pgvector 25 a 34 ms.
  - O índice ganha da varredura dentro do banco, mas ainda perde do NumPy em memória.

**Desligado:** `down -v`, o diretório `dados/bancos/pgvector` apagado e o `docker ps` vazio.

## T011 · Qdrant: exato, padrão e HNSW forçado

Cada configuração rodou duas vezes sobre a mesma carga, com medidas iguais nas duas (SC-003).

### O espaço: blocos ocupados, não tamanho aparente (correção no meio da tarefa)

- **O problema:** a primeira carga registrou 587 MB para o exato e o padrão, e 474 MB para o HNSW.
  - O `du` mostrou 64 MB ocupados e 452 MB aparentes: o Qdrant pré-aloca arquivos **esparsos** de 32 MB, como o WAL (`wal/open-1`, `open-2`) e o `payload_storage/page_0.dat` de cada segmento.
  - O adaptador também somava a coleção de controle `carga`.
- **A correção:**
  - `tamanho_do_diretorio` passa a contar os blocos alocados (`st_blocks × 512`), como o `du`, com um teste de arquivo esparso;
  - o Qdrant mede só `collections/trechos`.
- **O que foi refeito:** as 6 rodadas da primeira tentativa foram apagadas e as cargas e rodadas refeitas. Os números abaixo são da segunda.

### Resultados

| configuração | rodadas | vetores no grafo | vizinhos em comum 30 / 100 (crus) | recall 2.000 / 4.000 | latência p50 / p95 | espaço | memória em repouso |
|---|---|---|---|---|---|---|---|
| `s1-qdrant-exato` | `022259`, `022301` | 0 | 1,000 / 1,000 (0,912 / 0,965) | 0,754 / 0,939 | 6,7 / 8,2 ms | 66,1 MB | 471 MB |
| `s1-qdrant-padrao` | `022323`, `022324` | **0** | 1,000 / 1,000 (0,906 / 0,967) | 0,754 / 0,939 | 6,6 / 8,4 ms | 66,1 MB | 483 MB |
| `s1-qdrant-hnsw` | `022349`, `022350` | 1.910 | **0,997 / 0,999** (0,903 / 0,961) | **0,743 / 0,928** | 5,8 / 6,8 ms | 60,9 MB | 495 MB |

- **Os pareados contra a exata do pgvector:**
  - o exato e o padrão empatam nas 59 perguntas (p = 1,000);
  - o HNSW perde uma, a **cc-10**, e empata 58 (p = 1,000; −0,011 [−0,034; +0,000]).
- **O padrão é exato:** confirma a research R4 e a T003. Com 1.910 vetores em 4 segmentos, nenhum passa do `indexing_threshold` de 10.000 KB, e o grafo não é montado (0 no grafo). O padrão do Qdrant, nesse tamanho, é a busca exata, como o do pgvector (T010).
- **O exato do Qdrant leva 6,7 ms**, contra 25,6 ms da varredura do pgvector. Os dois varrem os 1.910 vetores, mas o Qdrant guarda float32 contíguo e responde por REST com JSON, enquanto o pgvector lê as tuplas e manda o vetor da pergunta como texto. A US2 separa o tempo de dentro do banco.
- **O HNSW forçado:**
  - perde menos que o do pgvector: 0,997 contra 0,988 nos 30, e 0,999 contra 0,979 nos 100;
  - só 5 das 69 perguntas têm perda real nos 30, a pior com 0,99 (caso concreto).

  Diferenças de construção que explicam a vantagem: `ef_construct` 100 contra 64, e uma busca que, pelo padrão do Qdrant, olha ao menos `ef_construct` candidatos, contra o `ef_search` 40 do pgvector.
- **A cc-10 de novo, pelo desempate.** Os vizinhos em comum dela dão 1,000. A perda é a mesma do pgvector HNSW: um gêmeo idêntico de outro artigo no lugar do dispositivo do art. 252.
  - O recall dela depende de qual gêmeo cada banco escolhe.
  - Na primeira montagem do grafo (a tentativa apagada), o HNSW tinha dado 0,754 e 0,939. Na segunda, 0,743 e 0,928.
  - **O grafo do Qdrant não é determinístico entre montagens** (indexação paralela). Dentro de uma montagem, as duas rodadas são idênticas.
- **As listas de artigos mudam em 48 a 51 perguntas** contra a exata do pgvector, mesmo no exato do Qdrant. É sempre o desempate entre gêmeos, porque o Qdrant não desempata pela ordem.
- **Memória em repouso:** 470 a 495 MB, contra 62 a 78 MB do pgvector.
- **Desligado:** `down -v`, o diretório `dados/bancos/qdrant` apagado e o `docker ps` vazio.

## T012 · ChromaDB (HNSW padrão em cosseno)

Rodadas `2026-12-27-022515` e `-022517-s1-chroma-hnsw`, sobre a mesma carga e com medidas iguais nas duas (SC-003). Sem busca exata própria, a referência é a densa em NumPy: a do R3 e a exata do pgvector, que dão o mesmo.

**A carga:**
- servidor "1.0.0", imagem 1.5.9;
- parâmetros efetivos lidos da coleção: `ef_construction` 100, `ef_search` 100, `max_neighbors` 16, `resize_factor` 1,2 e `sync_threshold` 1000;
- confirmada por `count()` = 1.910, porque o 1.x não expõe o estado do HNSW;
- espaço de 26,5 MB, em blocos ocupados;
- memória em repouso de 155 MB.

**As medidas:**

| medida | exata (pgvector `vector`) | ChromaDB HNSW |
|---|---|---|
| vizinhos em comum, 30 / 100 (crus) | 1,000 / 1,000 | **0,998 / 0,993** (0,988 / 0,970) |
| vizinhos devolvidos | 100 | 100 em todas |
| recall com 2.000 caracteres | 0,754 | **0,709** (ganhou 0, perdeu 3, p = 0,250; −0,045 [−0,102; +0,000]) |
| recall com 4.000 caracteres | 0,939 | **0,911** (perdeu 2, p = 0,500) |
| recall@30 | 1,000 | 0,966 (perdeu 2, p = 0,500) |
| sanções / demais essenciais nos 30 | 39/39 / 112/112 | 39/39 / 108/112 |
| latência p50 / p95 | 25,6 / 26,6 ms | 7,1 / 8,8 ms |

**De onde vêm as perdas:**
- **As notas:** as do ChromaDB (1 − distância) diferem das do NumPy em até 2,5e-6. Nas 69 listas não há inversão de ordem maior que 1e-6.
- **As três perguntas que perderam recall com 2.000 caracteres** são par-07 (1,0 → 0), cc-10 (0,667 → 0) e vs-03 (1,0 → 0). Todas têm **vizinhos em comum de 1,000 nos 30**. É de novo o desempate entre gêmeos idênticos: o ChromaDB devolve outro dispositivo de texto igual, de outro artigo, no lugar do essencial. A aproximação do HNSW não tirou nenhum essencial dos 30.
- **A perda real da aproximação** é pequena e fica nos 100: 0,993, com o vs-03 em 0,97 nos 100.

**O que isso mostra para o S1:**
- **Em três bancos, a mesma causa.** O recall da trilha cai por qual gêmeo idêntico cada banco devolve, e não pelo índice aproximado:
  - cc-10 no pgvector HNSW e no Qdrant HNSW;
  - cc-10, par-07 e vs-03 no ChromaDB.

  O NumPy e a exata do pgvector desempatam pela ordem do dispositivo e por acaso acertam esses três casos.
- **A pergunta para a US3:** o que fazer com os 371 dispositivos de texto repetido. As opções são desempatar no cliente, pela nota arredondada e pela ordem, pedindo um pouco mais que 100; ou guardar um vetor por texto distinto, com a lista de dispositivos.

**Desligado:** `down -v`, o diretório `dados/bancos/chroma` apagado e o `docker ps` vazio.

## T015 · Carga, latência, filtro e junção (US2)

As três configurações HNSW foram recarregadas com `indexar --refazer`, agora com as `alteracoes` (as leis lidas das anotações do corpus) e, no pgvector, com a tabela `fonte`. Um banco por vez: carga, `rodar --so-busca`, `filtro` (os dois filtros) e `juncao`, e depois `down -v`. Custo zero.

**Os filtros**, escolhidos pela contagem sobre os 1.910 dispositivos antes de medir:
- **amplo:** `lei-14071` (Lei nº 14.071/2020), que alterou 120 dispositivos;
- **seletivo:** `lei-13614` (Lei nº 13.614/2018), que alterou 15. É a contagem mais perto de 1% (19,1); empatou com a Lei nº 9.602/1998 e ficou a mais recente.

**A carga e a latência** (a exata em NumPy leva 1,5 ms):

| medida | pgvector HNSW (`halfvec`) | Qdrant HNSW | ChromaDB HNSW |
|---|---|---|---|
| carga / índice | 2,9 s / 1,8 s | 4,1 s / 1,5 s | 2,5 s / — |
| espaço | 39,9 MB | 69,4 MB | 26,5 MB |
| memória em repouso | 165 MB | 452 MB | 140 MB |
| latência no cliente, p50 / p95 | 6,0 / 7,3 ms | 5,7 / 7,7 ms | 7,2 / 9,1 ms |
| latência dentro do banco, p50 / p95 | 3,2 / 3,8 ms (`EXPLAIN ANALYZE`) | 2,1 / 2,5 ms (`time`) | não informa |
| vizinhos em comum, 30 / 100 | 0,988 / 0,979 | 0,998 / 1,000 | 0,997 / 0,989 |
| recall com 2.000 / 4.000 caracteres | 0,743 / 0,928 | 0,754 / 0,939 | 0,743 / 0,928 |

- **O cliente custa metade:** dentro do banco, a consulta leva de 2 a 3 ms; o resto dos 6 ms é a ida e a volta pela rede local e a conversão no cliente. Os três ficam de 4 a 5 vezes acima da exata em NumPy, que roda no processo.
- **O grafo muda a cada montagem:** o Qdrant deu agora 0,754 (0,743 na T011) e o ChromaDB 0,743 (0,709 na T012). A diferença está, de novo, em qual gêmeo idêntico cada montagem devolve.
- **A memória em repouso varia entre leituras:** pgvector 165 MB, contra 78 MB na T010.

**O filtro** (os 30 vizinhos dentro do filtro, contra a exata em NumPy no mesmo subconjunto, com a tolerância de empate):

| banco | variante | amplo: vieram (menor) · em comum · p50 | seletivo: vieram (menor) · em comum · p50 |
|---|---|---|---|
| pgvector | `strict_order` (o padrão da 1.0) | 30,0 (30) · 0,989 · 6,5 ms | 14,97 de 15 (14) · 0,998 · 9,3 ms |
| pgvector | `off` | **4,0 (0)** · 0,134 · 3,5 ms | **0,06 (0)** · 0,004 · 3,5 ms |
| Qdrant | padrão, com índice de payload | 30,0 (30) · 1,000 · 4,2 ms | 15,0 (15) · 1,000 · 4,0 ms |
| ChromaDB | `where` numa chave booleana | 30,0 (30) · 1,000 · 13,6 ms | 15,0 (15) · 1,000 · 13,5 ms |

Todos devolveram só dispositivos com a lei.
- **pgvector sem a varredura iterativa:** o HNSW acha os `ef_search` (40) mais próximos e só depois aplica o `WHERE`. Com 120 de 1.910 dispositivos, sobram 4 em média; com 15, quase nenhum. A varredura iterativa (`strict_order`, padrão desde a 1.0) resolve, ao preço de mais tempo quanto mais seletivo o filtro (9,3 ms no seletivo). Mesmo com ela, o par-08 recebeu 14 dos 15 dispositivos da 13.614: um deles não foi alcançado pelo grafo.
- **Qdrant:** o mais rápido e exato nos dois filtros. O índice de payload deixa o Qdrant planejar a busca filtrada: varrer os candidatos ou seguir o grafo com as ligações extras do filtro. A resposta não diz qual dos dois caminhos ele tomou.
- **ChromaDB:** exato nos dois, mas a consulta filtrada leva o dobro da sem filtro (13,5 contra 7,2 ms). As leis viraram uma chave booleana por lei (`altera_<lei>`), porque os metadados não guardam lista: o que o research R7 deixou "a conferir" funciona.

**A junção (FR-011):**
- **pgvector:** uma consulta SQL devolve os vizinhos com a norma, a versão do corpus e a data da cópia. Os vizinhos ficam numa subconsulta, para o HNSW continuar no plano (conferido pelo `EXPLAIN`). Nas 69 perguntas, os 30 vizinhos são os mesmos da busca sozinha. Em 63 também na mesma ordem; nas outras 6, a ordem do índice troca vizinhos cuja nota difere em até 2e-5, e a junção reordena pela nota. Latência p50 de 4,3 ms com a fonte e 4,2 ms sem: a junção não custa nada.
- **Qdrant e ChromaDB:** não juntam. A fonte pede uma segunda consulta ao Postgres do produto, pelos ids dos vizinhos, ou a cópia dela no payload de cada vetor, que precisa ser refeita a cada versão nova do corpus.

**O que isso mostra para o S1:**
- **O filtro é onde os bancos mais diferem.** No pgvector, a varredura iterativa tem de estar ligada; desligada, o filtro seletivo não devolve nada e não avisa. No Qdrant e no ChromaDB, o filtro acerta sem ajuste.
- **A junção é a vantagem própria do pgvector:** a procedência (Constituição II) vem na mesma consulta, sem custo medível.

**Desligados:** cada banco com `down -v`, o diretório `dados/bancos/<banco>` apagado, e o `docker ps` vazio depois de cada um.

## T016 · Opcional: o HNSW com 100 candidatos

Cada configuração rodou duas vezes. Para separar o efeito do número de candidatos do acaso da montagem do grafo, o padrão foi montado de novo no mesmo contêiner e também rodou duas vezes. O ChromaDB ficou de fora, como a tarefa prevê: o `ef_search` padrão dele já é 100.

| configuração | vizinhos em comum, 30 / 100 | recall com 2.000 / 4.000 | no banco, p50 | no cliente, p50 / p95 |
|---|---|---|---|---|
| exata em NumPy (densa do R3) | 1 / 1 | 0,754 / 0,939 | — | 1,5 ms |
| pgvector HNSW, `ef_search` 40 (padrão) | 0,992 / 0,987 | 0,743 / 0,928 | 3,2 ms | 5,9 / 7,1–7,5 ms |
| pgvector HNSW, `ef_search` 100 | **0,999 / 0,991** | **0,754 / 0,939** | 3,3 ms | 6,0–6,3 / 7,1–9,7 ms |
| Qdrant HNSW, `hnsw_ef` padrão | 0,998 / 1,000 | 0,754 / 0,939 | 2,1 ms | 5,7–5,8 / 7,2–7,8 ms |
| Qdrant HNSW, `hnsw_ef` 100 | 0,998 / 1,000 | 0,754 / 0,939 | 2,1 ms | 5,7–5,8 / 6,8–7,4 ms |

As duas rodadas de cada configuração deram o mesmo recall e os mesmos vizinhos em comum. A latência variou no máximo 0,3 ms no p50.

- **pgvector:** com 100 candidatos, o recall volta ao da exata. A diferença é uma pergunta só: a cc-10 ganha o essencial (caso concreto 0,590 → 0,641 com 2.000 caracteres; p = 1,0). É o desempate entre gêmeos idênticos da T010. Com mais candidatos, o gêmeo que a exata escolhe entra na lista. O tempo dentro do banco sobe 0,1 ms, menos que a variação entre rodadas.
- **O grafo do pgvector também muda entre montagens:** os vizinhos em comum do padrão foram 0,988 / 0,979 na T010 e na T015, e agora 0,992 / 0,987. O recall da trilha ficou em 0,743 nas três montagens.
- **Qdrant:** nenhuma diferença. A explicação provável, não conferida no código, é que o Qdrant busca com um feixe de pelo menos `limit` candidatos. Com `limit` 100, o padrão já vale 100.

**O que isso mostra para o S1:** no pgvector, o `ef_search` 100 devolve a régua sem custo medível de tempo, e é o ajuste a levar para o produto se ele usar o HNSW. No Qdrant e no ChromaDB, o padrão já basta.

**Desligados:** `down -v` em cada banco, os diretórios `dados/bancos/<banco>` apagados e o `docker ps` vazio.

## T017 · Opcional: o corpus sintético (research R10)

Os vetores foram gerados pelo comando `sintetico <configuração> --n <n>`: normal padrão, norma 1, 3.072 dimensões, semente 18. Cada medida usou 50 perguntas aleatórias de outra sequência da mesma semente, depois de 5 consultas de aquecimento. Ao lado, a busca exata em NumPy no mesmo tamanho, ordenando tudo como a densa do R3 (1,5 ms com 1.910 vetores). O recall não é medido. Custo zero. A máquina tem 8 GB, e o Docker usa 4 GB.

| banco e índice | n | carga + índice | espaço | memória em repouso | cliente, p50 / p95 | dentro do banco, p50 | NumPy exata, p50 |
|---|---|---|---|---|---|---|---|
| pgvector exato (`vector`) | 20.000 | 29 s + 0 s | 279 MB | 168 MB | 387 / 494 ms | 377 ms | 16,4 ms |
| pgvector HNSW (`halfvec`) | 20.000 | 30 s + **298 s** | 443 MB | 177 MB | 34,8 / 44,8 ms | 16,9 ms | 17,4 ms |
| Qdrant exato (`exact`) | 20.000 | 36 s + 47 s | 329 MB | 411 MB | 39,8 / 42,7 ms | 33,6 ms | 17,3 ms |
| Qdrant HNSW | 20.000 | 56 s + 47 s | 355 MB | 429 MB | **14,5 / 17,4 ms** | **8,3 ms** | 17,5 ms |
| ChromaDB HNSW | 20.000 | 125 s | 272 MB | 343 MB | 18,5 / 23,3 ms | não informa | 17,2 ms |
| Qdrant HNSW | 50.000 | 133 s + 82 s | 718 MB | 450 MB | **20,7 / 39,7 ms** | 9,8 ms | 49,6 ms |
| ChromaDB HNSW | 50.000 | 432 s | 922 MB | 1.017 MB | **20,8 / 31,4 ms** | não informa | 51,9 ms |

Todas as medidas devolveram os 100 vizinhos pedidos.

- **Onde o índice aproximado passa a valer:**
  - **Com 1.910 vetores**, nenhum banco chega perto da exata em NumPy no processo (1,5 ms contra 6 a 7 ms no cliente).
  - **Com 20.000**, o HNSW do Qdrant já é mais rápido que ela: 14,5 contra 17,5 ms. O do ChromaDB empata.
  - **Com 50.000**, o HNSW do Qdrant e o do ChromaDB levam um terço do tempo da exata (cerca de 21 ms contra 50 ms). O tempo deles quase não cresce, e o da exata cresce na proporção dos vetores.
- **A busca exata dentro do banco é a pior escolha:**
  - **pgvector em `vector`:** 387 ms com 20.000, 23 vezes a exata em NumPy;
  - **Qdrant:** 40 ms.
- **O índice do pgvector é o mais caro de montar:** 298 s com 20.000 vetores, contra 47 s no Qdrant. O Postgres avisou `hnsw graph no longer fits into maintenance_work_mem after 9752 tuples`. Com o padrão de 64 MB, metade do grafo foi montada fora da memória. O aviso fica nos `parametros.avisos` da carga. No produto, o `maintenance_work_mem` teria de subir durante a montagem; o efeito disso não foi medido. Dentro do banco, a busca dele (16,9 ms) empata com a exata em NumPy. No cliente, ela leva o dobro (34,8 ms): é a conversão de 100 vetores de texto pela rede.
- **O Qdrant passa a montar o grafo sozinho:** com 20.000 vetores, até a configuração exata, que usa os padrões, montou o grafo (20.000 vetores no grafo). Com 1.910, os segmentos ficavam abaixo do `indexing_threshold` padrão de 10.000 KB, e ele não montava. A busca exata segue exata, porque a consulta pede `exact`.
- **O ChromaDB monta o índice durante a carga:** 432 s para 50.000 vetores, e 1 GB de memória em repouso.
- **Correção no caminho:** o prazo de 30 s por comando, que a sessão do pgvector aplica, derrubava o `CREATE INDEX` do sintético. Agora ele fica desligado durante a carga e volta para as consultas.

**Ficaram de fora:** o pgvector com 50.000 (exato e HNSW) e o Qdrant exato com 50.000. A medida do Qdrant exato foi interrompida durante a montagem do grafo, porque a máquina esquentou. Só o índice do pgvector levaria uns 15 minutos de CPU cheia. A tendência já aparece com os outros.

**Desligados:** `down -v` em cada banco, os diretórios `dados/bancos/<banco>` apagados e o `docker ps` vazio.

## T022 · Sem rede, sem cliente e nada ligado (SC-007 e SC-008), em 2026-12-27

- **SC-007:** `uv run pytest` deu 534 testes passando, sem falha de sessão. O `conftest.py` bloqueia a rede externa e só deixa conexões com `127.0.0.1`. Ele também falha a sessão se `psycopg`, `qdrant_client` ou `chromadb` forem importados (além de `litellm`, `sentence_transformers` e `torch`). Nenhum teste sobe contêiner: os bancos entram pelo banco falso em NumPy.
- **SC-008:** com o Docker ligado só para conferir, o `docker ps -a`, o `docker volume ls` e o `docker network ls` não mostraram nada do experimento (`rag-trilha-s1`), e `dados/bancos/` está vazia. O que aparece é do ambiente local do produto (contêineres `brasil-aberto-*` parados e os volumes deles, de 2026-12-20 ou antes), fora do S1 e não mexido. O Docker foi desligado de novo depois da conferência.
