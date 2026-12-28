# rag-trilha — R0 a R4 e S1 da trilha de RAG

O conjunto de avaliação e o medidor da [trilha de RAG](../../../docs/trilha-rag.md). As specs são a [014](../../../specs/014-rag-conjunto-avaliacao/spec.md) (conjunto e medidor) a [015](../../../specs/015-rag-embeddings/spec.md) (embeddings) e a [016](../../../specs/016-rag-divisao/spec.md) (divisão do texto), a [017](../../../specs/017-rag-busca-hibrida/spec.md) (busca), a [018](../../../specs/018-rag-banco-vetorial/spec.md) (banco de vetores) e a [019](../../../specs/019-rag-reranker/spec.md) (reranker).

- **O conjunto** (`conjunto/perguntas.yaml`): perguntas sobre o CTB com relevância em três níveis por dispositivo e o comportamento esperado, conferidas contra a versão do corpus do E10 e aprovadas por quem estuda.
- **O medidor**: roda uma configuração (`configuracoes/*.yaml`) sobre o conjunto, grava a rodada em `rodadas/` e compara rodadas pergunta a pergunta.
- **O orçamento** (`orcamento.json`): US$ 0,50 por rodada, US$ 0,10 por indexação comercial e US$ 2,00 no total, travados no código.

## Comandos

Rode em `experiments/python/rag-trilha/`, com `uv run rag-trilha <comando>`.

| Comando | O que faz |
|---|---|
| `corpus` | Obtém a cópia da versão do corpus (a do E10 ou por UUID) e confere o SHA-256 |
| `conferir` | Valida o conjunto contra o schema e o corpus |
| `revisar` | Gera `conjunto/revisao.md` |
| `aprovar <id>... --por <nome>` | Marca perguntas como conferidas |
| `indexar <configuracao> [--refazer]` | Vetoriza o corpus e as perguntas com o formato da configuração e grava o índice do modelo, com o estado e as medidas. Um índice completo não é refeito sem `--refazer` |
| `rodar <configuracao> [--so-busca]` | Roda a busca sobre o índice guardado (sem vetorizar nada) e, sem `--so-busca`, a resposta e o juiz. Recusa índice ausente, incompleto ou de outro formato |
| `reranquear <configuracao> [--estimar] [--ate N] [--refazer]` | R4: dá a nota do reranker a cada candidato de cada pergunta e grava `notas/<configuração>.json`, a cada pergunta e retomável. Nos comerciais, estima o custo antes e recusa, sem chamar, o que passar do teto ou do orçamento; `--estimar` só estima. No R5, com o bloco `transformacao`, os candidatos vêm da busca transformada e o reranker lê a pergunta original ou o texto transformado (`reranker.pergunta`; nas múltiplas, cada versão, e o artigo fica com a maior nota); com `reranker.reaproveitar`, os pares (pergunta original, artigo) já pagos nessas notas vêm sem chamada, e só os novos entram na estimativa |
| `transformar <configuracao> [--estimar] [--ate N] [--refazer] [--vetorizar]` | R5: transforma uma vez as perguntas com essenciais (reescrita, múltiplas consultas ou HyDE) e grava `transformacoes/<técnica>-<prompt>-<modelo>.json` a cada pergunta, retomável; depois vetoriza os textos com o embedding da configuração (`dados/vetores/<modelo>/transformacoes/`). Estima o pior caso antes e recusa, sem chamar, o que passar do teto ou do orçamento; `--estimar` só estima. Erro passageiro tenta de novo com espera de 2 s e 8 s; o gasto, completo ou não, vai para o orçamento. `--vetorizar` refaz só os vetores |
| `gate <configuracao>` | R7: o gate de abstenção pela maior nota do reranker, sobre as notas guardadas (sem chamada e sem gasto). Confere as notas, escolhe o limiar de cada pergunta pelo Youden nas outras (deixando uma de fora) e grava `rodadas/<data>-<configuração>/gate.json`, no contrato [`gate.schema.json`](../../../specs/021-rag-gate-abstencao/contracts/gate.schema.json), e `gate.md` |
| `posicao <rodada>... --perguntas a,b` | R4: a posição de cada essencial na rodada e, nas com reranker, na densa |
| `comparar <a> <b>` | Compara a busca de duas rodadas, pergunta a pergunta (recall, MRR e nDCG@10 por tipo), com o teste do sinal, o intervalo por bootstrap e as sanções (a resposta se compara pelo `rodada.json`) |
| `tabela <rodada>... [--saida arquivo.md]` | Tabela lado a lado: uma linha por rodada com a divisão, o tipo de busca (densa, esparsa com a unidade, híbrida com a unidade da esparsa e o k), a busca por tipo de pergunta, as sanções, o recall com 2.000 e 4.000 caracteres, o texto entregue nos 30, a citação exata, o tamanho médio do trecho e as medidas e o custo do índice da divisão (`indices/<modelo>.json` por dispositivo, `indices/<modelo>--<divisão>.json` nas outras; a entrega por artigo usa o por dispositivo), e o tempo de busca (p50). A esparsa mostra traço no modelo, no custo e na pergunta, e o tempo e o tamanho do índice esparso (`indices/esparso--<nome>.json`); a híbrida mostra as medidas do índice denso. Rodada sem esses campos, como as do R1, mostra traço, e a do R1 e do R2 aparece como densa. No S1, a coluna banco mostra o nome, o índice e a precisão (`memória` na densa em NumPy), e entram os vizinhos em comum com a exata nos 30 e nos 100 e a busca dentro do banco (p50). Na rodada pelo banco, o tamanho do índice é o espaço no banco, lido da carga atual em `bancos/cargas/`. No R4, entram o reranker (modelo e candidatos), a leitura, o MRR, o tempo do reranker (p50) e o custo dele por mil perguntas |
| `resumo [--referencias referencias.yaml] [--saida arquivo.json]` | Grava o JSON da trilha para o site (padrão: `docs/dados/trilha-rag.json`, na raiz do repositório), no contrato `specs/017-rag-busca-hibrida/contracts/trilha.schema.json`. Lê de `referencias.yaml` os passos, a hipótese de cada um com o veredito e as rodadas de referência com o papel (ponto de partida, escolhido ou comparada). De cada rodada: a configuração resumida, as medidas no total e por tipo, o tempo de busca (p50) e o custo do índice. No S1, a configuração traz o `banco` (nome, índice, precisão e parâmetros efetivos; `null` na densa em NumPy), e a rodada traz os `vizinhos_em_comum` e o tempo dentro do banco (`no_banco_p50_ms`). No R4, a configuração traz o `reranker` (modelo, fornecedor, arquitetura, leitura e candidatos; `null` sem reranker), e a rodada traz `reranker_p50_ms` e `reranker_mil_perguntas_usd`. Os passos aceitam `R` e `S` no id. Também traz o gasto do `orcamento.json`. Campo que a rodada antiga não mede sai `null`. Não leva texto de pergunta nem data de geração: o JSON só muda quando as rodadas ou as referências mudam. No R0, o tempo de busca inclui vetorizar a pergunta na máquina (cerca de 200 ms); do R1 em diante, as perguntas vêm vetorizadas do `indexar` |
| `pagina [--entrada trilha.json] [--saida arquivo.html]` | Gera a página de leitura da trilha a partir do JSON do `resumo` (padrão: `docs/dados/trilha-rag.json` → `docs/painel/trilha-rag.html`, na raiz do repositório). Para cada passo: a pergunta, o que ficou, as rodadas em barras (recall@30 no R0 e no R1; recall com 2.000 caracteres do R2 em diante), a escolhida contra o ponto de partida por tipo de pergunta, a hipótese item a item com o veredito e o link do `RESULTS.md`. Todo número sai do JSON, e o texto dele passa por escape. Rode depois do `resumo`, a cada passo fechado |
| `amostra <rodada>` / `concordancia <rodada>` | Amostra para quem estuda e o acordo com o juiz |
| `orcamento` | Gasto acumulado, teto e lançamentos |

## Configurações

| Configuração | O que é |
|---|---|
| `r0-ponto-de-partida` | BGE-M3 denso, busca exata, 10 trechos para o redator, prompt `r0-v1` |
| `r0-v2` | A mesma, com o redator e o juiz da `r0-v2`, depois do julgamento da amostra |
| `prova-da-trava` | A `r0-v2` com teto mínimo: a rodada fica `incompleta` antes da primeira chamada, sem gasto |
| `r1-bge-m3` | R1: a busca do `r0-ponto-de-partida` pelo índice guardado, a referência dos outros modelos |
| `r1-e5-large` | R1: multilingual-e5-large, com `query: ` na pergunta e `passage: ` no trecho |
| `r1-arctic-l-v2` | R1: Snowflake Arctic Embed L v2.0, com `query: ` só na pergunta |
| `r1-openai-3-large` | R1: OpenAI text-embedding-3-large pelo OpenRouter (US$ 0,13 por milhão de tokens) |
| `r1-gemini-2` | R1: Google Gemini Embedding 2 pelo OpenRouter (US$ 0,20 por milhão) |
| `r1-voyage-4-large` | R1: Voyage 4 large pelo OpenRouter (US$ 0,12 por milhão) |
| `r1-prova-da-trava` | A `r1-openai-3-large` com teto de US$ 0,00001: o índice fica `incompleto` antes do primeiro lote, sem gasto |
| `r2-artigo` | R2: o Gemini do `r1-gemini-2` com um trecho por artigo |
| `r2-tamanho-fixo` | R2: o mesmo, com janelas de 110 palavras e 22 de sobreposição |
| `r2-semantica` | R2 (opcional): o mesmo, com 364 trechos cortados pelo assunto |
| `r2-pequeno-grande` | R2 (opcional): busca no índice por dispositivo e entrega o artigo |
| `r3-esparsa-dispositivo` | R3: BM25 sobre o dispositivo, entregando o artigo |
| `r3-esparsa-artigo` | R3: BM25 sobre o artigo inteiro |
| `r3-hibrida` | R3: RRF (k = 60) da densa do pequeno→grande com a esparsa no artigo |
| `r3-hibrida-outra` | R3, opcional: a híbrida com a esparsa no dispositivo |
| `r3-hibrida-k10` e `r3-hibrida-k100` | R3, opcional: a híbrida com k = 10 e k = 100, para ver o efeito do k |
| `r4-bge-artigo` e `r4-bge-dispositivo` | R4: o pequeno→grande com os 30 primeiros reordenados pelo `bge-reranker-v2-m3`, na máquina, lendo o artigo ou o dispositivo |
| `r4-cohere-artigo` e `r4-cohere-dispositivo` | R4: o mesmo com o `cohere/rerank-5-pro` pelo OpenRouter (US$ 0,05 por milhão de tokens) |
| `r4-voyage-artigo` e `r4-voyage-dispositivo` | R4: o mesmo com o `mongodb/rerank-3` (Voyage) pelo OpenRouter; o artigo é o escolhido |
| `r4-colbert-artigo` | R4, opcional: o ColBERT do `BAAI/bge-m3` (late interaction), na máquina |
| `r4-voyage-artigo-50` | R4, opcional: a Voyage lendo o artigo sobre os 50 primeiros |
| `r5-reescrita`, `r5-multiplas` e `r5-hyde` | R5: o pequeno→grande com a pergunta transformada pelo `google/gemini-3.5-flash-lite` (prompts `r5-v1`), sem reranker; as múltiplas fundem a original e as três versões pela RRF (k 60) |
| `r5-<técnica>-original` | R5: o mesmo com a Voyage lendo a pergunta original, reaproveitando as notas do `r4-voyage-artigo` |
| `r5-<técnica>-transformada` | R5: o mesmo com a Voyage lendo o texto transformado; nas múltiplas, cada versão, com a maior nota para o artigo |
| `r7-gate-voyage` | R7: o gate pela maior nota do `r4-voyage-artigo`, com o limiar pelo Youden deixando uma de fora (10.000 reamostragens, semente 14) |

A versão do prompt (`prompt.versao`) escolhe as instruções do redator e do juiz; as anteriores continuam no código, para reproduzir as rodadas gravadas.

## O índice e o formato (R1)

`indexar` grava em `<dados>/vetores/<modelo com / trocado por -->/<versão do corpus>/` os vetores dos trechos (`trechos.npz`), os das perguntas (`perguntas.npz`) e o `indice.json`, que é copiado para `indices/<modelo>.json` e versionado. O `indice.json` traz o estado (`completo` ou `incompleto`, com o motivo), a dimensão, o tamanho dos vetores, o tempo, a latência de vetorizar uma pergunta (p50 e p95), e, no modelo local, o pico de memória, o tamanho do modelo em disco e quantos trechos passaram do limite de tokens. Schema: [`indice.schema.json`](../../../specs/015-rag-embeddings/contracts/indice.schema.json).

O formato diz como o modelo quer a pergunta e o trecho; só `{texto}` é trocado. Sem o bloco, o texto vai puro:

```yaml
embedding:
  modelo: intfloat/multilingual-e5-large
  formato:
    pergunta: "query: {texto}"
    trecho: "passage: {texto}"
```

Mudar o formato pede `indexar --refazer`; a rodada recusa um índice feito com outro formato.

Com `fornecedor: openrouter`, a configuração precisa de `preco.entrada_por_milhao` e `teto_por_indexacao_usd`:

```yaml
embedding:
  modelo: google/gemini-embedding-2
  fornecedor: openrouter
  preco: {entrada_por_milhao: 0.20}
  teto_por_indexacao_usd: 0.10
```

`indexar` chama o OpenRouter em lotes de 64. Antes de cada lote, confere o pior caso (caracteres ÷ 3 × preço) contra o teto da indexação e contra o orçamento total. O custo vem do `usage.cost` do provedor, ou dos tokens quando ele falta. Completa ou não, a indexação lança o gasto no `orcamento.json` como `indexacao:<modelo>:<data>`. O texto repetido no corpus é vetorizado uma vez só.

## A divisão do texto (R2)

O bloco `trecho` da configuração diz como o corpus vira trechos. Sem ele, ou com `trecho: dispositivo`, vale um trecho por dispositivo, como no R0 e no R1:

```yaml
trecho:
  divisao: artigo                                   # um trecho por artigo, a partir do caput
# ou
trecho: {divisao: tamanho_fixo, palavras: 110, sobreposicao: 22}   # janelas de palavras, sem olhar a estrutura
```

Duas variantes opcionais:
- `{divisao: semantica, trechos: 364}` junta dispositivos vizinhos e corta nas 363 fronteiras de menor semelhança entre os vetores vizinhos do índice por dispositivo do mesmo modelo, que precisa existir. O corte não custa nada; a indexação dos trechos novos, sim.
- `{divisao: dispositivo, entrega: artigo}` busca no índice por dispositivo e entrega o artigo de cada achado, na ordem do primeiro achado. Não indexa nada.

Cada trecho sabe quais dispositivos cobre, e as métricas contam os dispositivos: um trecho entre os k primeiros conta todos os que cobre, cada um na primeira posição em que aparece.

O índice de uma divisão que não é por dispositivo fica em `<dados>/vetores/<modelo>/<versão>/divisoes/<nome>/`, com a cópia em `indices/<modelo>--<nome>.json`. O nome leva os parâmetros (`tamanho_fixo-110-22`): mudar um parâmetro faz outro índice, sem apagar o anterior. Os vetores das perguntas são copiados do índice por dispositivo do mesmo modelo e formato, quando ele existe; o `indice.json` registra de onde vieram (`perguntas_reaproveitadas`) e o tamanho dos trechos. No comercial, o lançamento no orçamento é `indexacao:<modelo>:<divisão>:<data>`. Schema: [`indice.schema.json`](../../../specs/016-rag-divisao/contracts/indice.schema.json).

**Contexto igualado (US2 do R2).** O recall@30 favorece trechos grandes: 30 artigos entregam 5 vezes mais texto que 30 dispositivos. Por isso a rodada também mede o recall com o mesmo volume de texto entregue:
- com 2.000, 4.000 e 8.000 caracteres, os trechos entram na ordem da busca enquanto cabem, e o primeiro que não cabe encerra a entrega. A busca ordena todos os trechos para isso, sem mudar os 30 primeiros;
- `entregue_30_chars` é o texto dos 30 primeiros;
- `citacao_exata` é a fração dos essenciais achados nos 30 cujo primeiro trecho é só ele, inteiro.
- `achados_em_parte` conta os essenciais achados nos 30 e quantos deles nenhum dos 30 cobre inteiro: só um pedaço chegou, como no corte por tamanho fixo.

O `comparar` mostra o recall com 2.000 e com 4.000 caracteres ao lado do recall@30, com o teste do sinal e o bootstrap nos três. O de 2.000 sai primeiro: é a medida principal do R3.

## A busca (R3)

O campo `busca` da configuração diz como os trechos são ordenados. Sem ele, ou com `busca: densa_exata`, vale a busca densa do R0 ao R2, que é o mesmo que `{tipo: densa}`:

```yaml
busca: {tipo: esparsa, preparo: portugues, k1: 1.2, b: 0.75}            # BM25 na unidade do bloco trecho
# ou
busca: {tipo: hibrida, k_rrf: 60, esparsa: {divisao: artigo, preparo: portugues, k1: 1.2, b: 0.75}}
```

- A esparsa não usa o bloco `embedding`; a densa e a híbrida usam.
- Sem os parâmetros, valem os do plano do R3: `preparo: portugues`, `k1: 1.2`, `b: 0.75` e `k_rrf: 60`. Eles foram fixados antes de medir e não são ajustados no conjunto.
- Recusas: tipo desconhecido, `preparo` diferente de `portugues`, `k1` menor ou igual a 0, `b` fora de 0 a 1, `k_rrf` menor ou igual a 0 e a híbrida sem o bloco `esparsa`.

**A esparsa (US1 do R3).** É o BM25 de Okapi, em NumPy, sobre listas invertidas (`src/rag_trilha/esparsa.py`):
- **preparo `portugues`:** o da configuração `portuguese` da busca textual do Postgres. O texto vai para minúsculas e é separado em palavras por `\w+`; saem as palavras vazias da lista do Postgres (`src/rag_trilha/dados/portugues.stop`, 203 palavras, com a fonte no cabeçalho); cada palavra vira o radical do `snowballstemmer`. Os números ficam, para achar "art. 305";
- **nota:** IDF do Lucene, `ln(1 + (N − df + 0,5) / (df + 0,5))`, com `k1` e `b`. Todos os trechos são ordenados; o empate, e os de nota zero no fim, vão pela ordem no corpus;
- **unidade:** a divisão do bloco `trecho`. Com `{divisao: dispositivo, entrega: artigo}`, entrega o artigo do primeiro dispositivo achado, como o pequeno→grande do R2.

`indexar` monta o índice esparso local, sem modelo e sem lançamento no orçamento, em `<dados>/esparso/<versão>/<nome>/`, com a cópia em `indices/esparso--<nome>.json`. O nome junta a divisão, o preparo e os parâmetros (`artigo--portugues-k1-1.2-b-0.75`). Como no R1, o índice só vale para os mesmos ids e textos dos trechos. Schema: [`indice-esparso.schema.json`](../../../specs/017-rag-busca-hibrida/contracts/indice-esparso.schema.json).

A rodada com a esparsa só roda com `--so-busca`, lê o texto da pergunta e registra `indice.busca`, `indice.esparsa` e `perguntas_sem_termo` (as perguntas sem nenhuma palavra do corpus depois do preparo). A latência da busca fica no `latencia_busca_ms`, como sempre.

**A híbrida (US2 do R3).** Junta a densa e uma esparsa pela posição (RRF, `src/rag_trilha/fusao.py`):
- cada busca vira a lista de artigos na ordem do primeiro achado, por isso a densa precisa de `trecho: {divisao: dispositivo, entrega: artigo}`;
- a nota de um artigo é a soma de `1 / (k_rrf + posição)` nas duas listas; da esparsa entram só os artigos com nota maior que zero; o empate vai pela ordem no corpus;
- a unidade da esparsa vem do bloco `busca.esparsa` (`divisao: artigo` ou `dispositivo`).

`indexar` com a híbrida só monta o índice esparso, e recusa se o índice denso por dispositivo do mesmo modelo não existe. A rodada lê os dois índices, sem vetorizar nada, e registra no `indice` a densa, a `esparsa` e o `k_rrf`.

## O banco de vetores (S1)

A [spec 018](../../../specs/018-rag-banco-vetorial/spec.md) troca só onde os vetores ficam. Com o bloco `banco`, a densa pergunta os vizinhos a um banco em contêiner, em vez de ordenar em NumPy:

```yaml
busca:
  tipo: densa
  banco:
    nome: pgvector        # pgvector | qdrant | chroma
    indice: hnsw          # exato | hnsw | padrao (só Qdrant: o que o banco decidir)
    precisao: halfvec     # vector | halfvec, só no pgvector; os outros guardam float32
    parametros: {}        # vazio = os padrões da versão instalada; ou ef_search (pgvector, chroma) / hnsw_ef (qdrant)
    vizinhos: 100
```

- **Os bancos** sobem um de cada vez, só em `127.0.0.1`, pelo `bancos/compose.yaml` (imagens fixadas por versão e digest; os dados em `dados/bancos/<banco>/`, fora do Git):

  ```sh
  docker compose -f bancos/compose.yaml --profile pgvector up -d --wait   # 127.0.0.1:5433
  docker compose -f bancos/compose.yaml --profile qdrant up -d --wait     # 127.0.0.1:6333
  docker compose -f bancos/compose.yaml --profile chroma up -d --wait     # 127.0.0.1:8000
  docker compose -f bancos/compose.yaml --profile <banco> down -v         # sempre, no fim
  rm -rf dados/bancos/<banco>                                             # o down -v não apaga a pasta montada
  ```

  O `--wait` espera o banco ficar saudável antes de voltar; sem ele, o `indexar` logo em seguida pode pegar o banco subindo. O volume é uma pasta do projeto, e não um volume do Docker: o `down -v` desliga o contêiner, mas a pasta com os dados (e a carga) fica até ser apagada.

- **Recusas da configuração:**
  - banco, índice ou precisão desconhecidos, e parâmetro que o banco não tem;
  - parâmetro de busca num índice `exato`;
  - `halfvec` ou `vector` fora do pgvector, e `hnsw` em `vector` no pgvector, porque o HNSW do pgvector vai até 2.000 dimensões em `vector` e 4.000 em `halfvec`;
  - `padrao` fora do Qdrant, e `exato` no ChromaDB, que não tem busca exata;
  - o bloco `banco` na esparsa ou na híbrida.

  Os padrões de cada versão estão conferidos em [`verificacao-real-2026-12-26.md`](../../../specs/018-rag-banco-vetorial/verificacao-real-2026-12-26.md).
- **`indexar`** com banco:
  - envia os vetores do índice denso guardado, com o artigo, a ordem e as leis que alteraram cada dispositivo (`alteracoes`, lidas das anotações do corpus). Não vetoriza nada e não toca o orçamento, e recusa se o índice denso não existe;
  - grava `bancos/cargas/<configuração>.json`, no contrato [`carga.schema.json`](../../../specs/018-rag-banco-vetorial/contracts/carga.schema.json): versão, imagem, parâmetros efetivos lidos do banco, vetores, tempos, espaço, memória em repouso e os `metadados` enviados. No pgvector, a carga cria também a tabela `fonte` (norma, versão do corpus e data da cópia), que cada trecho aponta;
  - uma carga já feita não é refeita sem `--refazer`.
- **`rodar --so-busca`** com banco:
  - recusa o banco desligado (diz como subir), o banco sem carga e o banco com a carga de outra configuração;
  - descarta 5 consultas de aquecimento e mede a latência vista pelo cliente;
  - entrega e mede como o R3, e compara os vizinhos do banco com os da busca exata em NumPy;
  - registra no `indice` o `banco`, os `vizinhos_em_comum` nos 30 e nos 100 (por conjunto, e o que não veio conta como perdido) e os `vizinhos_devolvidos` (menor e mediana). Cada linha do `perguntas.jsonl` traz os dois por pergunta;
  - quando o banco informa o tempo da consulta (o `Execution Time` do `EXPLAIN (ANALYZE)` no pgvector, o `time` da resposta REST no Qdrant), grava `latencia_no_banco_ms` (p50 e p95), numa segunda consulta fora do cronômetro. O ChromaDB não informa.
- **`filtro <configuração> [--lei <lei>]`** (US2): a busca pelo banco só entre os dispositivos que uma lei alterou, o papel que o filtro por vigência vai ter no produto.
  - sem `--lei`, roda os dois filtros escolhidos pela contagem antes de medir: o **amplo** (a lei que alterou mais dispositivos) e o **seletivo** (a contagem mais perto de 1% dos dispositivos; no empate, a lei mais recente);
  - para cada pergunta, compara os 30 do banco com a busca exata em NumPy no mesmo subconjunto: quantos vieram, se todos têm a lei e os vizinhos em comum (com a mesma tolerância de empate da rodada);
  - no HNSW do pgvector, mede com a varredura iterativa (`strict_order`) e sem ela (`off`), cada uma como uma variante;
  - grava `bancos/filtros/<configuração>--<lei>.json` com o texto da consulta em cada banco; recusa a carga feita antes do filtro (sem `alteracoes`): `rode indexar <configuração> --refazer`.
- **`juncao <configuração>`** (US2): no pgvector, os vizinhos com a fonte numa consulta SQL só (os vizinhos numa subconsulta, para o índice continuar no plano), conferidos contra a busca sozinha, com a latência das duas; nos outros, grava o que seria preciso fazer fora do banco. O registro vai para `bancos/filtros/<configuração>--juncao.json`.
- **`sintetico <configuração> --n 20000`** (opcional, research R10): o mesmo banco e o mesmo índice da configuração com vetores aleatórios (normal padrão, norma 1, semente 18) no lugar do CTB. Mede a carga, o índice, o espaço, a memória em repouso e a latência de 50 perguntas aleatórias no cliente, dentro do banco e na busca exata em NumPy no mesmo tamanho; não mede recall. Grava `bancos/sinteticos/<configuração>--<n>.json`. A carga fica no banco com o nome `<configuração>--sintetico-<n>`, e a rodada do conjunto recusa até um `indexar --refazer`.
- **Nos testes**, os bancos entram por uma fábrica (`main(..., fabrica_banco=...)`) e o teste usa um banco falso em NumPy (`tests/banco_falso.py`). A trava do `conftest.py` falha a sessão se `psycopg`, `qdrant_client` ou `chromadb` forem importados.

## O reranker (R4)

O bloco `reranker` da configuração ([data-model](../../../specs/019-rag-reranker/data-model.md)) diz o modelo, o fornecedor (`local` ou `openrouter`), a arquitetura (`colbert`; sem a chave, cross-encoder), a leitura (`artigo` ou `dispositivo`), os candidatos e o limite de tokens; os comerciais pedem também o preço por milhão e o teto. Modelos Qwen são recusados.

- **`reranquear`** dá as notas uma vez só e grava `notas/<configuração>.json`, no contrato [`notas.schema.json`](../../../specs/019-rag-reranker/contracts/notas.schema.json):
  - os candidatos são os primeiros artigos da densa exata, na ordem do pequeno→grande. Lendo o dispositivo, cada dispositivo achado é um par, e o artigo fica com a nota do melhor deles;
  - grava a cada pergunta; um erro ou um `--ate` deixa as notas `incompletas`, e o próximo `reranquear` retoma de onde parou;
  - nos comerciais, estima pelo pior caso (3 caracteres por token, com a pergunta contada em cada par), recusa o que passar do teto da configuração ou do que resta no orçamento, tenta de novo 3 vezes nos 429 e 5xx e lança o gasto no `orcamento.json`.
- **`rodar --so-busca`** com reranker lê só as notas guardadas, sem chamar o modelo, e reordena os candidatos de forma estável (empate mantém a ordem da densa); do 31º em diante, a ordem é a da densa. Recusa notas incompletas ou de outra versão do corpus ou do conjunto. A rodada traz o bloco `reranker` e, em cada linha, a `ordem_densa`.
- **Os adaptadores** importam `torch`, `sentence_transformers` e `transformers` só ao carregar, com 4 threads e lotes de 8. O ColBERT codifica cada artigo uma vez só. Nos testes, o reranker entra por uma fábrica (`main(..., fabrica_reranker=...)`), e o OpenRouter é simulado com `respx`.

## A transformação da pergunta (R5)

O bloco `transformacao` da configuração ([data-model](../../../specs/020-rag-transformar-pergunta/data-model.md)) diz a técnica (`reescrita`, `multiplas` ou `hyde`), o prompt, o modelo, as versões, o `k_rrf` das múltiplas, o raciocínio (`effort: minimal`, porque o provedor não deixa desligar), o preço e o teto. Modelos Qwen são recusados.

- **`transformar`** chama o modelo uma vez por pergunta com essenciais e grava `transformacoes/<técnica>-<prompt>-<modelo>.json`, no contrato [`transformacoes.schema.json`](../../../specs/020-rag-transformar-pergunta/contracts/transformacoes.schema.json):
  - grava a cada pergunta e retoma de onde parou; o Markdown da resposta é tirado no código, e um formato errado tenta de novo uma vez e cai para a pergunta original;
  - estima o pior caso (`max_tokens` inteiro na saída), recusa sem chamar o que passar do teto ou do que resta no orçamento, tenta de novo com espera de 2 s e 8 s nos erros passageiros e lança o gasto mesmo na falha;
  - depois vetoriza os textos com o embedding da configuração, em `dados/vetores/<modelo>/transformacoes/`, com o sha256 guardado. As três formas de uma técnica dividem o mesmo arquivo.
- **`rodar --so-busca`** busca com o vetor do texto transformado no lugar do da pergunta (nas múltiplas, a RRF da original e das versões) e grava o bloco `transformacao` na rodada, com o tempo e o custo por mil perguntas de cada etapa. Recusa transformações incompletas ou vetores que não batem com o sha256.
- **`reranquear`** com transformação tira os candidatos da busca transformada e lê a pergunta original ou o texto transformado (`reranker.pergunta`). Com `reranker.reaproveitar`, os pares (pergunta original, artigo) já pagos nessas notas vêm sem chamada, só com o mesmo reranker e versão; o custo deles entra na rodada pelo que custaram na origem.

## O gate de abstenção (R7)

O bloco `gate` da configuração ([data-model](../../../specs/021-rag-gate-abstencao/data-model.md)) aponta as notas guardadas e fixa a regra: a maior nota (`nota: maior`) e o limiar pelo Youden deixando uma de fora (`limiar: youden-loo`), com as reamostragens e a semente. Outra regra é recusada.

- **`gate`** lê o conjunto aprovado e as notas, e recusa notas ausentes, incompletas, de outra versão ou sem alguma pergunta. Não chama nenhum modelo, nunca revela a chave e não lança gasto.
- **A rodada** traz, por pergunta, a maior nota, o artigo, o limiar da LOO e a decisão; a AUC com o intervalo do bootstrap estratificado; as recusas certas (fora do escopo) e sem motivo (as que pedem resposta), com o intervalo do bootstrap e o de Wilson; e o limiar escolhido com todas as perguntas, só como registro do valor que iria para o produto.
- **No resumo,** o passo com `gate: <rodada>` no `referencias.yaml` ganha o bloco `gate`, e a página mostra as recusas e a AUC.

## Variáveis

Lidas do ambiente e do `.env` da raiz do laboratório.

| Variável | Padrão | Uso |
|---|---|---|
| `OPENROUTER_API_KEY` | — | Para `rodar` sem `--so-busca`, `indexar` comercial e `reranquear` comercial |
| `RAG_TRILHA_DIR_DADOS` | `dados` | Cópia do corpus, vetores e modelo (fora do Git) |
| `RAG_TRILHA_DIR_E10` | `../normas-transito/dados` | Onde procurar a cópia do corpus do E10 |
| `RAG_TRILHA_PRAZO_MODELO_S` | `60` | Prazo de cada chamada a modelo |

## Testes

`uv run pytest`, com a rede bloqueada.

## Notas do ambiente

- **Python 3.13:** o PyTorch 2.16 tem roda para o 3.13 no macOS arm64 (conferido em 2026-12-23).
- **Raciocínio conta no `max_tokens`:** com 1500, o DeepSeek gastou tudo raciocinando e devolveu texto vazio (cc-10) ou cortado (cc-07). O redator usa 4000; a resposta vazia diz o motivo e lança no orçamento o que o provedor cobrou, e a cortada fica marcada em `truncada`.
- **LiteLLM sem rede no import:** por padrão, o LiteLLM baixa a tabela de preços ao ser importado, e sem resposta o import fica parado. O `rag-trilha` liga `LITELLM_LOCAL_MODEL_COST_MAP=True` antes de importá-lo e usa a tabela que vem no pacote.
