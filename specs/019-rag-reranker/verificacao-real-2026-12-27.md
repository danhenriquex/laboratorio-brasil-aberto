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

### Os comerciais

Pendente: a chamada pequena a cada modelo espera a aprovação de quem estuda.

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
