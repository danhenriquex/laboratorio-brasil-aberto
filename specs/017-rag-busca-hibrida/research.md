# Research: R3 — Busca densa, esparsa e híbrida

Conferido em 2026-12-24, sobre o corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`: 1.910 dispositivos com texto em 364 artigos, 38.104 palavras e 4.373 palavras distintas (minúsculas, sem preparo).

Fatos do corpus e do conjunto que pesam nas decisões:
- "penalidade" está em 201 dispositivos e "multa" em 209; "Penalidade - multa." aparece 75 vezes igual;
- "calçada" está em 17 dispositivos e "passeio" em 5: a pergunta que diz "calçada" e o essencial que diz "passeio" é o caso em que a busca por palavras não acha;
- 17 das 69 perguntas citam um número de artigo ("art. 305", "inciso V do art. 40");
- as palavras mais frequentes são "de", "e", "a", "do" e "o", em mais da metade dos dispositivos.

## R1. As buscas medidas

- **Decisão:**

  | Configuração | Busca | Unidade da busca | Entrega | Índice novo? | Papel |
  |---|---|---|---|---|---|
  | `r2-pequeno-grande` | densa (Gemini Embedding 2, exata, cosseno) | dispositivo | artigo | não: o do R1 | referência, sem mudança |
  | `r3-esparsa-dispositivo` | esparsa BM25 | dispositivo | artigo, na ordem do primeiro achado | sim, local | a esparsa na unidade da densa |
  | `r3-esparsa-artigo` | esparsa BM25 | artigo | artigo | sim, local | a esparsa sem texto repetido |
  | `r3-hibrida` | RRF da densa com a melhor esparsa | dispositivo e a unidade da melhor esparsa | artigo | não | a pergunta principal |
  | `r3-hibrida-outra` (opcional) | RRF da densa com a outra esparsa | | artigo | não | a unidade da esparsa muda a fusão? |
  | `r3-hibrida-k10`, `r3-hibrida-k100` (opcionais) | a `r3-hibrida` com k = 10 e k = 100 | | artigo | não | sensibilidade ao k |

- **Motivo:**
  - A referência é a rodada do R2, sem configuração nova: a régua já foi provada lá (SC-002).
  - Todas entregam o artigo, a divisão escolhida no R2. Assim, o que muda entre as rodadas é só a ordem dos artigos.
  - A esparsa é medida nas duas unidades porque a unidade responde a um item da hipótese: no dispositivo, as 75 "Penalidade - multa." têm a mesma nota e empatam pela ordem; no artigo, a palavra "multa" pesa junto com o resto do artigo.
- **Como a unidade é escrita:** pela divisão do R2, com o bloco `trecho` da configuração. A esparsa sobre o dispositivo usa `{divisao: dispositivo, entrega: artigo}`; a esparsa sobre o artigo usa `{divisao: artigo}`. O código de entrega e de métricas do R2 serve sem mudança.

## R2. O BM25, implementado à mão em NumPy

- **Decisão:** BM25 de Okapi, com os parâmetros padrão do Lucene e do Elasticsearch:
  - `k1 = 1,2` (quanto a repetição de uma palavra no trecho satura) e `b = 0,75` (quanto o tamanho do trecho pesa);
  - IDF do Lucene, `ln(1 + (N − df + 0,5) / (df + 0,5))`, que nunca fica negativo;
  - nota do trecho = soma, sobre as palavras da pergunta, de `idf × tf × (k1 + 1) / (tf + k1 × (1 − b + b × tamanho / tamanho médio))`;
  - uma palavra repetida na pergunta conta uma vez para cada repetição, como no Lucene;
  - o índice guarda, para cada palavra, a lista de trechos em que aparece e quantas vezes (listas invertidas), em arrays do NumPy;
  - todos os trechos são ordenados, como no R2, para o orçamento de contexto; os de nota zero vão para o fim, na ordem do corpus.
- **Motivo:**
  - são cerca de 40 linhas, sem dependência nova para a nota, e o cálculo fica à vista para quem estuda;
  - com 4.373 palavras e 1.910 trechos, a consulta leva menos de 1 ms;
  - `k1` e `b` não são ajustados no conjunto: ajustar com as mesmas 59 perguntas que medem seria medir com a régua torta.
- **Alternativas descartadas:**
  - `rank_bm25`: sem manutenção desde 2022 e mais lenta;
  - `bm25s`: rápida, mas puxa o `scipy` e esconde a conta;
  - o `tsvector` do Postgres: é o S1. O `ts_rank` do Postgres nem é BM25: ele não usa IDF. Essa diferença vai para o S1 (ver R9).

## R3. O preparo do texto

- **Decisão:** um preparo só, chamado `portugues`, igual para o corpus e para a pergunta:
  1. minúsculas;
  2. palavras pela expressão `\w+` do Python, que mantém letras com acento e números: "art. 165-A" vira "art", "165" e "a";
  3. fora as palavras vazias da lista portuguesa do Snowball ("de", "a", "o", "que"…);
  4. cada palavra reduzida ao radical pelo Snowball português, para o plural e o singular, e as flexões do verbo, virarem a mesma palavra;
  5. os números ficam como estão.
- **Motivo:**
  - É o que faz a configuração `portuguese` da busca textual do Postgres: a mesma lista e o mesmo radical do Snowball. O resultado do R3 vale para o `tsvector` que o S1 vai medir.
  - Os acentos ficam, também como no Postgres. O conjunto foi escrito com acento, e o radical do Snowball espera o acento.
  - Sem tirar as palavras vazias, "de" e "a" dominariam a soma, mesmo com o IDF baixo.
  - Os números ficam porque 17 perguntas citam artigo. Como "art" está em 441 dispositivos, o que acha o artigo é o número, e o número é raro.
- **Dependência nova:** `snowballstemmer` (licença BSD-3, Python puro, sem dependências), que traz o radical português. A lista de palavras vazias do Snowball não vem no pacote: ela é copiada para `src/rag_trilha/dados/portugues.stop`, com a fonte e a data no cabeçalho **[a conferir na implementação: versão do pacote e da lista]**.
- **Alternativas descartadas:** o RSLP do NLTK, que puxa o NLTK inteiro; tirar os acentos, que o Postgres não faz por padrão e que mudaria o radical; e preparos alternativos como opcional, porque com 59 perguntas escolher o preparo pelo resultado seria ajustar na régua.

## R4. A fusão pela posição (RRF)

- **Decisão:**
  - cada busca vira primeiro a lista de artigos entregues, na ordem do primeiro achado (a entrega do R2);
  - a nota de um artigo é a soma de `1 / (k + posição)` nas duas listas, com a posição contada a partir de 1 e `k = 60`;
  - entram as listas inteiras: na densa, todos os 364 artigos; na esparsa, só os artigos com nota maior que zero, porque a posição de um artigo sem nenhuma palavra da pergunta não diz nada;
  - o empate vai para a ordem do artigo no corpus.
- **Motivo:**
  - `k = 60` é o valor do artigo original (Cormack, Clarke e Büttcher, 2009), o padrão do Elasticsearch, do OpenSearch e do Qdrant. Não é ajustado no conjunto; a sensibilidade a 10 e 100 é opcional e só mostra o efeito;
  - fundir sobre o artigo deixa a densa no dispositivo e a esparsa no artigo, sem converter notas: a RRF só usa posições;
  - com as listas inteiras, não há um corte arbitrário de quantas posições entram. Um artigo na posição 300 soma 1/360, quase nada.
- **Alternativas descartadas:** a soma ponderada das notas normalizadas, que pede escolher um peso e uma normalização, e o peso escolhido no conjunto seria ajuste na régua; a fusão sobre o dispositivo, que não existe na esparsa sobre o artigo.

## R5. A rodada sem modelo

- **Decisão:**
  - a esparsa não usa o bloco `embedding` da configuração, que fica fora dela; a rodada não lê vetor nenhum;
  - a híbrida lê o índice denso do R1, como o pequeno→grande, e o índice esparso;
  - as duas só rodam com `--so-busca`, como as divisões do R2.
- **O que a rodada registra a mais:**
  - `indice.busca`: `densa`, `esparsa` ou `hibrida`;
  - na esparsa, o nome do índice esparso e quantas perguntas ficaram sem nenhuma palavra do corpus depois do preparo;
  - na híbrida, as duas buscas, a unidade de cada uma e o `k` da RRF;
  - o tempo da busca de cada pergunta, do texto ou do vetor da pergunta até a lista de artigos, no `latencia_busca_ms` (p50 e p95), que a rodada já grava desde o R0. Na T004 se viu que ele existia; o campo novo que este plano previa seria redundante.
- **O tempo da densa:** o vetor da pergunta já está guardado, então a rodada só mede a busca. O tempo de vetorizar a pergunta pelo OpenRouter, 629 ms no p50 do R1, entra na tabela ao lado, porque é parte do custo real de cada consulta da densa e da híbrida.

## R6. O índice esparso

- **Decisão:**
  - o comando `indexar` monta o índice esparso, local e sem custo, quando a configuração tem `busca: {tipo: esparsa, …}`;
  - fica em `dados/esparso/<versao>/<nome>/`, com `indice.npz` (as listas invertidas e o tamanho de cada trecho) e `indice.json`;
  - o nome junta a divisão, o preparo e os parâmetros: `dispositivo--portugues-k1-1.2-b-0.75`; mudar qualquer um faz outro índice (FR-005);
  - o `indice.json` é copiado para `indices/esparso--<nome>.json`;
  - a validade é a do R1: os ids e os resumos (SHA-256) dos textos dos trechos têm de bater com os da divisão gerada agora; senão, a rodada recusa o índice.
- **O que o `indice.json` registra:** a divisão, o preparo, a versão do `snowballstemmer`, `k1`, `b`, o número de trechos, o número de palavras distintas depois do preparo, o tamanho médio do trecho em palavras, os bytes do `indice.npz` e o tempo de montagem.
- **Motivo:** o índice custa menos de um segundo para montar, mas guardar mantém o fluxo do R1 e do R2 (indexar, depois rodar) e deixa o tamanho medido para o S1.

## R7. A comparação com 2.000 caracteres

- **Decisão:**
  - o `comparar` passa a fazer o teste do sinal e o bootstrap com 2.000 e com 4.000 caracteres, nessa ordem; o de 2.000 é o principal (spec, Assumptions);
  - a tabela ganha o recall com 2.000 caracteres, a busca, a unidade e o tempo de busca;
  - as rodadas do R2 continuam comparáveis: elas já registram o recall com 2.000.
- **Motivo:** o de 4.000 parte de 0,939 e só tem 0,061 de espaço.

## R8. O número do artigo na pergunta

- **Decisão:** o `RESULTS.md` traz, para as 17 perguntas que citam um artigo, se o artigo citado entra nos entregues com 2.000 caracteres em cada busca. A conta sai das rodadas guardadas, que registram os dispositivos de cada artigo devolvido, sem campo novo na rodada.
- **Motivo:** é o caso de borda da spec e o lugar em que a esparsa deveria brilhar. Com a densa, a literal já está em 1,000 com 4.000 caracteres, então a diferença, se houver, aparece com 2.000.

## R9. O que o R3 deixa para o S1

- O BM25 daqui não é o `ts_rank` do Postgres, que pesa a frequência e a proximidade, mas não a raridade da palavra no corpus (IDF). Para ter BM25 no Postgres, há extensões como a `pg_search` (ParadeDB) **[a conferir no S1]**. O Qdrant guarda vetores esparsos com o IDF calculado por ele. O S1 confere se cada banco reproduz a ordem do BM25 daqui.

## R10. Custo

- **Nenhum.** O índice esparso é montado local. A densa e a híbrida leem os vetores guardados no R1, das perguntas e do corpus. O R3 não abre lançamento no `orcamento.json`.
- O teto de US$ 0,05 da spec (FR-010) só valeria se algo pedisse uma chamada, e o plano não pede nenhuma.
