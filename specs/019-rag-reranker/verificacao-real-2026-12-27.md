# Verificação real do R4 (2026-12-27)

Na máquina do R0 (Apple M1, 8 GB, CPU), em `experiments/python/rag-trilha`, com `sentence-transformers` 6.3.0, `transformers` 5.27.1 e `torch` 2.16.0.

## T002 · O modelo aberto e o endpoint

### `BAAI/bge-reranker-v2-m3`, sem custo

- **Download:** do Hugging Face para `dados/modelos/` (fora do Git), revisão `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e` (o nome da pasta em `snapshots/`). Carregar o modelo levou 63 s.
- **O `CrossEncoder` carrega o modelo** com `max_length=1024` e põe o texto certo na frente no exemplo do cartão: `["what is panda?", "hi"]` com 0,0003 e o texto sobre o panda-gigante com 0,995.
  - A ordem bate com o cartão. O valor exato do cartão, que usa o `FlagReranker`, não foi conferido, porque o `FlagEmbedding` não está instalado; a ordem é o que o R4 usa.
  - Com uma saída só, o `CrossEncoder` aplica a sigmoide. A ordem é a mesma das notas cruas.
- **Os candidatos**, montados pela densa exata como a rodada monta:
  - 69 perguntas; 275 artigos distintos aparecem nos 30 primeiros de alguma delas;
  - **leitura do dispositivo:** 47,1 pares por pergunta em média (de 33 a 80; 3.249 no total), contando os dispositivos achados até o 30º artigo entrar.
    - O primeiro script contou também os dispositivos dos artigos já listados que vinham depois do 30º artigo, e deu 47,9. O teste da leitura (T003) pegou a diferença, e a regra ficou a da research R2.
- **Os cortes em 1.024 tokens**, contando a pergunta e o texto juntos:
  - leitura do artigo: **19 de 2.070 pares** (0,9%);
  - leitura do dispositivo: nenhum.
- **O tempo**, com 4 threads, lotes de 8 pares, o modelo já carregado, nas 3 primeiras perguntas:

  | Leitura | Pares | Tempo por pergunta | Projeção para as 69 |
  |---|---|---|---|
  | artigo | 30 | 16,9 a 19,2 s (média 17,9 s) | **20,6 min** |
  | dispositivo | 33 a 61 | 2,3 a 10,4 s (média 5,2 s) | 6,0 min |

  A leitura do artigo passa dos 15 minutos do plano e vai rodar em partes, com `--ate` e pausas. Por pergunta, o reranker aberto leva de 8 a 28 vezes o embedding da pergunta (≈ 630 ms).

### Os comerciais, com aprovação

Aprovadas por quem estuda em 2026-12-27. Uma chamada a cada modelo pelo `POST /api/v1/rerank` do OpenRouter, com a chave do `.env` (lida pela `Configuracao`, sem aparecer na saída): a pergunta cc-10 (132 caracteres) e os 3 primeiros artigos da densa para ela (art. 252, 210 e 218; 1.767 caracteres), com `top_n` 3.

| | `cohere/rerank-5-pro` | `mongodb/rerank-3` |
|---|---|---|
| HTTP | 200 | 200 |
| modelo devolvido (`model`) | `rerank-v5.0-pro` | `rerank-3` |
| provedor (`provider`) | Cohere | VoyageAI by MongoDB |
| `usage` | `total_tokens` 519, `cost` 0,00002595 | `total_tokens` 641, `cost` 0,00003205 |
| latência (uma chamada, no cliente) | 2.983 ms | 1.280 ms |
| ordem | art. 252 (0,331), 210 (0,043), 218 (0,017) | art. 252 (0,677), 210 (0,371), 218 (0,350) |

- **O formato:** a resposta tem `id`, `model`, `provider`, `results` e `usage`. Cada resultado traz `index` (a posição do documento enviado), `relevance_score` e `document` com o `text` de volta. Os resultados vêm **ordenados pela nota, não pela ordem enviada**: o adaptador tem de mapear pelo `index`.
- **O custo vem na resposta** (`usage.cost`), e entra no orçamento com a fonte "provedor", como no R1. Não houve mínimo por chamada: o custo bate com os tokens × US$ 0,05 por milhão.
- **Os tokens:** 1.899 caracteres deram 519 tokens na Cohere e 641 na Voyage (de 3,0 a 3,7 caracteres por token), que conta a pergunta uma vez por documento. A estimativa da research R5 (3 caracteres por token) fica do lado pessimista.
- **A versão:** o `model` devolvido é o que fica na `versao` das notas.
- **A latência** de uma chamada só não decide o item da hipótese ("o comercial fica abaixo de 500 ms"): a primeira chamada inclui conexão nova. A T012 e a T013 medem nas 69 perguntas.
- **A cc-10:** os dois mantêm o art. 252 em primeiro, como a densa exata. É o essencial que o HNSW perdeu no S1 pelo desempate entre gêmeos; com 3 documentos, a chamada só confere o formato, e não mede ganho.
- **Gasto:** US$ 0,0000580, lançado no `orcamento.json` (`2026-12-27-verificacao-r4-cohere` e `-mongodb`). O orçamento passou de US$ 0,257681 para US$ 0,257739.

Nada invalida o plano.

## T005 · A régua

`rodar r2-pequeno-grande --so-busca` com o código do R4 (rodada `2026-12-27-124707-r2-pequeno-grande`), 59 perguntas:

| Medida | Rodada | Ponto de partida |
|---|---|---|
| recall com 2.000 caracteres | 0,754 | 0,754 |
| recall com 4.000 caracteres | 0,939 | 0,939 |
| recall com 8.000 caracteres | 0,973 | — |
| recall@30 | 1,000 | 1,000 |
| MRR | 0,936 | 0,936 |
| nDCG@10 | **0,564** | 0,564 |

**SC-002 cumprido.**

**Correção no caminho:** a spec, o plano, as tarefas, o quickstart e a discussão do R4 no `trilha-rag.md` traziam nDCG@10 de 0,565 e, no caso concreto, 0,450. Esses números são da rodada do pgvector com `ef_search` 100 (S1). O R4 parte da busca exata em memória, que dá 0,564 e 0,445. Os documentos foram corrigidos; o MRR (0,936) é igual nas duas.

## T008 · O reranker aberto, nas duas leituras

As notas do `bge-reranker-v2-m3` (revisão `953dc6f`), em CPU com 4 threads, guardadas em `notas/r4-bge-dispositivo.json` e `notas/r4-bge-artigo.json`. Custo zero.

**Como rodou:**
- **dispositivo:** uma vez só, 69 perguntas, 3.249 pares; 259 s de reranker (p50 3,2 s e p95 6,8 s por pergunta), e uns 11 minutos de relógio;
- **artigo:** em três partes (`--ate 23`, `--ate 46` e o resto), com pausas de 3 minutos; 2.070 pares, 19 cortados em 1.024 tokens; p50 16,3 s e p95 24,7 s por pergunta, uns 25 minutos de relógio.
- **Dois tropeços na execução, sem efeito nas notas:**
  - na primeira tentativa, um filtro de saída mal montado no zsh quebrou o pipe, e os comandos morreram antes da primeira nota;
  - na segunda, o Mac entrou em repouso durante uma pausa (o `sleep` não conta o tempo em repouso). As partes do artigo rodaram dentro do `caffeinate -i`.
- **Memória:** o sistema tinha 5 GB em swap durante a medição, e o processo ficou com 1,1 a 1,3 GB residentes para um modelo de 2,3 GB. Por isso o relógio passou do tempo do reranker, e o artigo ficou mais lento que na verificação (de 18 para 16 a 25 s por pergunta). Nenhum aviso térmico foi registrado pelo macOS.

**As rodadas** (`2026-12-27-142757-r4-bge-artigo` e `2026-12-27-142757-r4-bge-dispositivo`), contra a densa (`2026-12-27-124707-r2-pequeno-grande`), 59 perguntas:

| Medida | densa | bge, artigo | bge, dispositivo |
|---|---|---|---|
| recall com 2.000 caracteres | 0,754 | **0,792** | 0,573 |
| recall com 4.000 caracteres | 0,939 | **0,965** | 0,787 |
| recall com 8.000 caracteres | 0,973 | 0,989 | 0,904 |
| recall@5 / recall@10 | 0,935 / 0,969 | 0,984 / 0,989 | 0,833 / 0,901 |
| recall@30 | 1,000 | 1,000 | 1,000 |
| MRR | 0,936 | 0,887 | 0,688 |
| nDCG@10 | 0,564 | 0,558 | 0,476 |
| reranker por pergunta, p50 / p95 | — | 16,3 / 24,7 s | 3,2 / 6,8 s |

**Por tipo, com 2.000 caracteres:**

| | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| densa | 1,000 | 0,802 | 0,583 | 0,641 | 0,750 |
| bge, artigo | 1,000 | **0,672** | **0,800** | **0,769** | 0,800 |
| bge, dispositivo | 0,800 | 0,531 | 0,467 | 0,359 | 0,800 |

**A comparação pareada:**
- **artigo, com 2.000 caracteres:** ganhou 9, perdeu 3, empatou 47; teste do sinal p = 0,146; diferença média +0,038 [−0,041; +0,116]. Com 4.000: 5 a 3, p = 0,727, +0,025 [−0,025; +0,079]. **Não passa do acaso.**
- **dispositivo, com 2.000 caracteres:** ganhou 6, perdeu 16; p = 0,052; −0,181 [−0,299; −0,071]. Com 4.000: 4 a 13, p = 0,049, −0,153 [−0,260; −0,056]. **Perde, e com 4.000 a perda passa do acaso.**

**O que se vê:**
- **Ler o artigo ganha de ler o dispositivo, e com folga.** O dispositivo sozinho tira o contexto: a sanção sem o caput, o inciso sem a cabeça do artigo. O reranker passa a ordenar trechos que não dizem do que tratam, e perde em todos os tipos menos vários saltos.
- **Lendo o artigo, o ganho fica onde a hipótese previa:** várias normas (+0,217) e caso concreto (+0,128). A paráfrase perde (−0,130), e a literal não muda.
- **O MRR cai enquanto o recall sobe.** O MRR conta só a posição do primeiro essencial; o recall com 2.000 caracteres pede todos os essenciais em pouco texto. O reranker junta mais essenciais no topo nas perguntas que têm vários, mas às vezes põe em primeiro um artigo sem marcação ou marcado como "não se aplica" (cc-07 e cc-09 trazem o "não se aplica" em primeiro). Nas 14 perguntas em que o MRR mudou, 4 subiram e 10 desceram.
- **O tempo:** de 5 a 39 vezes o embedding da pergunta (≈ 630 ms), na CPU desta máquina.

## T011 · A estimativa dos comerciais, aprovada

`reranquear <configuração> --estimar`, sem chamar o provedor, com 3 caracteres por token e a pergunta contada em cada par (o pior caso):

| Configuração | Perguntas | Pares | Tokens | Estimativa |
|---|---|---|---|---|
| r4-cohere-artigo | 69 | 2.070 | 638.063 | US$ 0,032 |
| r4-cohere-dispositivo | 69 | 3.249 | 203.853 | US$ 0,010 |
| r4-voyage-artigo | 69 | 2.070 | 638.063 | US$ 0,032 |
| r4-voyage-dispositivo | 69 | 3.249 | 203.853 | US$ 0,010 |
| **Total** | | | ≈ 1,68 milhão | **≈ US$ 0,084** |

O teto é de US$ 0,10 por configuração, e restavam US$ 1,74 no orçamento da trilha. Quem estuda aprovou as quatro rodadas em 2026-12-27.

## T012 · A Cohere, nas duas leituras

**As notas** (`notas/r4-cohere-artigo.json` e `notas/r4-cohere-dispositivo.json`), pelo rerank do OpenRouter, uma chamada por pergunta, sem nenhuma falha nem nova tentativa. O provedor devolveu o modelo `rerank-v5.0-pro`.

| | artigo | dispositivo |
|---|---|---|
| pares | 2.070 (30 por pergunta) | 3.249 (47,1 por pergunta) |
| cortados | 0 | 0 |
| tokens cobrados | 451.357 | 148.101 |
| custo (provedor) | US$ 0,0226 | US$ 0,0074 |
| estimativa da T011 | US$ 0,032 | US$ 0,010 |
| custo por mil perguntas | US$ 0,33 | US$ 0,11 |
| latência por pergunta, p50 / p95 | 812 / 918 ms | 731 / 832 ms |

Os tokens cobrados ficaram em 71% e 73% da estimativa: a regra de 3 caracteres por token é pessimista, como se esperava.

**As rodadas** (`2026-12-27-160923-r4-cohere-artigo` e `2026-12-27-160924-r4-cohere-dispositivo`), contra a densa e o bge, 59 perguntas:

| Medida | densa | bge, artigo | Cohere, artigo | Cohere, dispositivo |
|---|---|---|---|---|
| recall com 2.000 caracteres | 0,754 | 0,792 | **0,823** | 0,751 |
| recall com 4.000 caracteres | 0,939 | **0,965** | 0,959 | 0,886 |
| recall com 8.000 caracteres | 0,973 | 0,989 | 0,989 | 0,945 |
| MRR | 0,936 | 0,887 | **0,977** | 0,864 |
| nDCG@10 | 0,564 | 0,558 | **0,603** | 0,547 |

**Por tipo, com 2.000 caracteres:**

| | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| densa | 1,000 | 0,802 | 0,583 | 0,641 | 0,750 |
| Cohere, artigo | 1,000 | 0,797 | **0,817** | **0,744** | 0,800 |
| Cohere, dispositivo | 1,000 | 0,781 | 0,550 | 0,641 | 0,800 |

**A comparação pareada:**
- **Cohere lendo o artigo contra a densa, com 2.000 caracteres:** ganhou 10, perdeu 2, empatou 47; p = 0,039; +0,069 [+0,003; +0,138]. **Passa do acaso**, por pouco. Com 4.000: 5 a 2, p = 0,453, +0,020 [−0,042; +0,079].
- **Cohere lendo o dispositivo contra a densa:** com 2.000, 6 a 5, p = 1,000, −0,003; com 4.000, 5 a 7, p = 0,774, −0,054. Empata com 2.000 e tende a perder com 4.000, sem passar do acaso.
- **Cohere contra bge, os dois lendo o artigo:** com 2.000, 4 a 2, p = 0,688, +0,031 [−0,020; +0,090]; com 4.000, 1 a 1. **Não passa do acaso.** A diferença está na paráfrase (0,672 → 0,797), onde o bge perdia da densa.

**O que se vê:**
- **A Cohere sobe o recall sem derrubar o MRR.** O bge subia o recall e derrubava o MRR (0,887), por pôr em primeiro um artigo "não se aplica". A Cohere sobe os dois (MRR 0,936 → 0,977), e o nDCG@10 vai de 0,564 a 0,603.
- **Ler o artigo, de novo, ganha de ler o dispositivo**, agora num modelo bem mais forte: a falta de contexto do dispositivo sozinho não é defeito do bge.
- **O tempo:** cerca de 0,8 s por pergunta pela API, contra 16 s do bge na CPU desta máquina.

## T013 · A Voyage, os gêmeos, a latência e o custo

**As notas** (`notas/r4-voyage-artigo.json` e `notas/r4-voyage-dispositivo.json`), sem falha nem nova tentativa:

| | artigo | dispositivo |
|---|---|---|
| pares | 2.070 | 3.249 |
| cortados | 0 | 0 |
| custo (provedor) | US$ 0,0278 | US$ 0,0086 |
| custo por mil perguntas | US$ 0,40 | US$ 0,12 |
| latência por pergunta, p50 / p95 | 884 / 1.159 ms | 658 / 898 ms |

**As rodadas** (`2026-12-27-161157-r4-voyage-artigo` e `2026-12-27-161157-r4-voyage-dispositivo`), 59 perguntas. As seis do R4 lado a lado:

| Medida | densa | bge, artigo | bge, disp. | Cohere, artigo | Cohere, disp. | Voyage, artigo | Voyage, disp. |
|---|---|---|---|---|---|---|---|
| recall com 2.000 caracteres | 0,754 | 0,792 | 0,573 | 0,823 | 0,751 | **0,842** | 0,742 |
| recall com 4.000 caracteres | 0,939 | 0,965 | 0,787 | 0,959 | 0,886 | **0,982** | 0,931 |
| MRR | 0,936 | 0,887 | 0,688 | 0,977 | 0,864 | **0,983** | 0,882 |
| nDCG@10 | 0,564 | 0,558 | 0,476 | 0,603 | 0,547 | **0,609** | 0,558 |
| por pergunta, p50 | — | 16,3 s | 3,2 s | 0,81 s | 0,73 s | 0,88 s | 0,66 s |
| por mil perguntas | — | US$ 0 | US$ 0 | US$ 0,33 | US$ 0,11 | US$ 0,40 | US$ 0,12 |

**Por tipo, com 2.000 caracteres (lendo o artigo):**

| | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| densa | 1,000 | 0,802 | 0,583 | 0,641 | 0,750 |
| bge | 1,000 | 0,672 | 0,800 | 0,769 | 0,800 |
| Cohere | 1,000 | 0,797 | 0,817 | 0,744 | 0,800 |
| Voyage | 1,000 | **0,823** | **0,817** | **0,795** | 0,800 |

**A comparação pareada, com 2.000 caracteres:**
- **Voyage lendo o artigo contra a densa:** ganhou 9, perdeu 0, empatou 50; p = 0,004; +0,088 [+0,034; +0,150]. **Passa do acaso, com folga.** Com 4.000: 5 a 1, p = 0,219, +0,042 [+0,003; +0,093].
- **Voyage lendo o dispositivo contra a densa:** 8 a 5, p = 0,581, −0,013. Empata.
- **Voyage contra bge (artigo):** 5 a 2, p = 0,453, +0,049 [+0,000; +0,109]. **Voyage contra Cohere (artigo):** 3 a 2, p = 1,000, +0,018 [−0,018; +0,061]. Nenhuma das duas passa do acaso.

**Os gêmeos (FR-010), pelo `posicao`:**

| Pergunta | Essencial | densa | as seis do R4 |
|---|---|---|---|
| par-07 | art162 | 1 | 1 em todas |
| cc-10 | art252 | 1 | 1 em todas |
| cc-10 | art259 | 15 | **2 em todas** |
| vs-03 | art252 | 1 | 1 em todas |

Os gêmeos de texto idêntico custaram recall no S1 por desempate no HNSW dos bancos. Na densa exata, que é a base do R4, eles já vêm em primeiro, e os seis rerankers os mantêm ali, nas duas leituras. A pergunta "o artigo desempata os gêmeos?" não se decide aqui: não havia empate para desfazer. O que muda é o segundo essencial do cc-10, que sobe da 15ª para a 2ª posição com qualquer reranker.

**A hipótese de quem estuda, conferida:**
- **"sobe pouco, +0,02 a +0,05, e não passa do acaso":** vale para o aberto (+0,038, p = 0,146). **Refutada para os comerciais:** a Cohere sobe +0,069 (p = 0,039) e a Voyage +0,088 (p = 0,004). O ganho fica, como previsto, nas várias normas e no caso concreto, e as literais não mudam.
- **"o artigo ganha do dispositivo":** **confirmada** nos três modelos. Lendo o dispositivo, nenhum ganha da densa, e o bge perde além do acaso com 4.000.
- **"o artigo é cortado onde passar do limite":** o bge cortou 19 de 2.070 artigos (1.024 tokens); os comerciais, nenhum (32 mil tokens).
- **"o aberto fica a menos de 0,02 do comercial":** **refutada.** O bge fica 0,031 abaixo da Cohere e 0,050 abaixo da Voyage, e derruba o MRR que os comerciais sobem. Pergunta a pergunta, a diferença ainda não passa do acaso (Voyage contra bge, p = 0,453).
- **"na CPU, segundos":** **confirmada** (16 s por pergunta, lendo o artigo). **"o comercial abaixo de 500 ms":** **refutada** (p50 de 660 a 880 ms, pelo OpenRouter).

**Gasto do R4:** US$ 0,0664 nas quatro rodadas, mais US$ 0,0001 da verificação da T002; total da trilha US$ 0,32 de US$ 2,00.

## T015 · O *late interaction* (ColBERT), opcional

**A escolha**, com a licença conferida no cartão de cada modelo (API do Hugging Face, 2026-12-27):

| Modelo | Licença | Línguas | Situação |
|---|---|---|---|
| `BAAI/bge-m3` (camada `colbert_linear`) | MIT | multilíngue, com português | **escolhido** |
| `jinaai/jina-colbert-v2` | CC-BY-NC-4.0 | 94 | fora: licença não comercial |
| `lightonai/GTE-ModernColBERT-v1` | Apache-2.0 | inglês | fora: sem português |
| `antoinelouis/colbert-xm` | MIT | 81, sem exemplos treinados nelas | fora: treinado só em inglês (MS MARCO) |

O BGE-M3 é o mesmo modelo do R1, que dá também um vetor por token pela camada `colbert_linear`. Nenhum dos quatro tem base Qwen.

**Como foi medido:** a codificação é a do `BGEM3FlagModel` (o último estado oculto sem o primeiro token, pela `colbert_linear`, normalizado). A nota é o MaxSim: a média, sobre os tokens da pergunta, do melhor casamento com algum token do artigo. O limite é de 8.192 tokens (do cartão), e nenhum artigo foi cortado. Revisão `5617a9f61b028005a4858fdac845db406aefb181`, 4 threads, carga do modelo em 6 s. Rodou em duas partes, com pausa no meio.

**O tempo:** cada artigo é codificado uma vez só e guardado (218 distintos nos 30 das 69 perguntas). A pergunta que traz artigos novos leva até 28 s (p95); a que só reaproveita artigos já vistos, cerca de 0,1 s. No total, 7,3 min, contra cerca de 20 min do cross-encoder lendo o artigo. Num produto, os artigos seriam codificados na carga, e só a pergunta ficaria para a hora da busca.

**A rodada** (`2026-12-27-164458-r4-colbert-artigo`), 59 perguntas:

| Medida | densa | ColBERT, artigo | bge cross-encoder, artigo |
|---|---|---|---|
| recall com 2.000 caracteres | **0,754** | 0,661 | 0,792 |
| recall com 4.000 caracteres | **0,939** | 0,822 | 0,965 |
| MRR | **0,936** | 0,844 | 0,887 |
| nDCG@10 | **0,564** | 0,522 | 0,558 |

**Por tipo, com 2.000 caracteres:** literal 1,000 → 0,900; paráfrase 0,802 → 0,760; várias normas 0,583 → 0,667; **caso concreto 0,641 → 0,282**; vários saltos 0,750 → 0,750.

**A comparação pareada:**
- **ColBERT contra a densa:** com 2.000, ganhou 5, perdeu 9, p = 0,424, −0,093 [−0,198; +0,006]; com 4.000, 3 a 10, p = 0,092, −0,117 [−0,212; −0,034]. Perde, sem passar do acaso no teste do sinal.
- **ColBERT contra o bge cross-encoder:** com 2.000, 4 a 15, p = 0,019; com 4.000, 1 a 13, p = 0,002. **Perde além do acaso.**
- **Os gêmeos:** par-07, cc-10 e vs-03 com o essencial em 1º, como na densa; o 2º essencial do cc-10 só sobe de 15 para 13.

**O que se vê:** o ColBERT não fica entre a densa e o cross-encoder: fica **abaixo da densa**. A perda está quase toda no caso concreto (0,641 → 0,282). O MaxSim premia o artigo que repete as palavras da pergunta, token a token. No caso concreto, a pergunta descreve uma situação com palavras do dia a dia e o artigo usa a linguagem da lei. O vetor único do Gemini (R1) e o cross-encoder, que lê pergunta e artigo juntos, aproximam os dois; o casamento por token não aproxima. Nas várias normas, em que a pergunta cita os termos da lei, o ColBERT ganha um pouco (0,583 → 0,667).

## T014 · A Voyage com 50 candidatos, opcional

O reranker de maior recall com 2.000 caracteres entre as seis rodadas foi a Voyage lendo o artigo (0,842). A `r4-voyage-artigo-50` é a mesma configuração com 50 candidatos em vez de 30. A estimativa (69 perguntas, 3.450 pares, ≈ 1,03 milhão de tokens, US$ 0,051 no pior caso) foi aprovada por quem estuda antes da chamada.

**As notas:** 3.450 pares, nenhum cortado, nenhuma falha; US$ 0,0447 (provedor), ou US$ 0,65 por mil perguntas; latência p50 1.019 ms, p95 1.489 ms.

**A rodada** (`2026-12-27-174445-r4-voyage-artigo-50`), 59 perguntas:

| Medida | densa | Voyage, 30 | Voyage, 50 |
|---|---|---|---|
| recall com 2.000 caracteres | 0,754 | **0,842** | 0,831 |
| recall com 4.000 caracteres | 0,939 | **0,982** | 0,977 |
| MRR | 0,936 | **0,983** | 0,978 |
| nDCG@10 | 0,564 | **0,609** | 0,607 |
| por pergunta, p50 | — | 884 ms | 1.019 ms |
| por mil perguntas | — | US$ 0,40 | US$ 0,65 |

**A comparação pareada:**
- **50 contra 30:** ganhou 0, perdeu 1, empatou 58, com 2.000 e com 4.000 caracteres. Não melhora.
- **50 contra a densa:** 9 a 1, p = 0,021, +0,076 [+0,017; +0,144]. Ainda passa do acaso, mas menos que com 30 (9 a 0, p = 0,004).
- **Os gêmeos:** iguais aos de 30.

**A pergunta que perdeu:** na par-10, o `art253-1`, que estava na 46ª posição da densa, foi para o 1º lugar, e o essencial saiu dos 2.000 caracteres (recall 0,667 → 0). É o risco previsto: com o recall@30 já em 1,000, os 20 candidatos a mais não trazem nenhum essencial novo, só mais artigos para o reranker pôr na frente por engano.

**O que se vê:** com esta busca, 30 candidatos bastam. Passar de 30 para 50 custa 63% a mais por pergunta e não ganha nada. Vale reabrir se a busca mudar e o recall@30 deixar de ser 1,000.

## T020 · Nada ligado, sem rede nos testes, e o gasto

- **SC-007:** a suíte inteira passa (628 testes) com a rede externa bloqueada pelo `conftest.py`, e a trava falha a sessão se `torch`, `sentence_transformers`, `litellm` ou os clientes dos bancos forem importados. O OpenRouter é simulado com `respx`, e o cross-encoder e o ColBERT entram com carregadores falsos.
- **SC-008:** nenhum processo do `rag-trilha` rodando, e o Docker nem está ligado, então nenhum contêiner do experimento. O R4 não subiu nenhum banco: a densa é a exata em NumPy, e o modelo aberto sai da memória quando o comando termina.
- **SC-004:** sete lançamentos do R4 no `orcamento.json`, somando **US$ 0,1111** (as duas chamadas da T002, as quatro rodadas comerciais e a Voyage com 50 candidatos), abaixo de US$ 0,50. A trilha está em US$ 0,368781 de US$ 2,00.
