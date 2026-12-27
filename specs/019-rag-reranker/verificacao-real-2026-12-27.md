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
