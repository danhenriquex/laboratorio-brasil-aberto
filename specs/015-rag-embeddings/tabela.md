# R1 — a tabela lado a lado

As rodadas de referência de cada modelo, todas sobre as 59 perguntas com essenciais do conjunto aprovado, na mesma versão do corpus do R0. Divisão por dispositivo, busca densa exata e k = 30. Gerada em 2026-12-24 com:

```
uv run rag-trilha tabela 2026-12-24-020830-r1-bge-m3 2026-12-24-021832-r1-e5-large 2026-12-24-022248-r1-arctic-l-v2 \
  2026-12-24-025225-r1-openai-3-large 2026-12-24-025228-r1-gemini-2 2026-12-24-025231-r1-voyage-4-large --saida …
```

Os valores por tipo são o recall@30 de cada tipo. As colunas da direita vêm do `indices/<modelo>.json`:

- **indexação:** o tempo com o modelo já baixado;
- **pergunta p50:** a latência de vetorizar uma pergunta, local nos abertos e pela rede nos comerciais.

| Modelo | Rodada | recall@30 | literal | paráfrase | várias normas | caso concreto | vários saltos | nDCG@10 | sanções nos 30 | dimensão | vetores | indexação | pergunta p50 | custo de indexar | por mil perguntas |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BAAI/bge-m3 | 2026-12-24-020830-r1-bge-m3 | 0,474 | 0,600 | 0,542 | 0,517 | 0,205 | 0,545 | 0,314 | 6/39 | 1024 | 8,5 MB | 108 s | 119 ms | nenhum | — |
| intfloat/multilingual-e5-large | 2026-12-24-021832-r1-e5-large | 0,468 | 0,483 | 0,505 | 0,508 | 0,244 | 0,645 | 0,371 | 4/39 | 1024 | 8,5 MB | 98 s | 124 ms | nenhum | — |
| Snowflake/snowflake-arctic-embed-l-v2.0 | 2026-12-24-022248-r1-arctic-l-v2 | 0,557 | 0,583 | 0,688 | 0,550 | 0,256 | 0,720 | 0,399 | 4/39 | 1024 | 8,5 MB | 205 s | 139 ms | nenhum | — |
| openai/text-embedding-3-large | 2026-12-24-025225-r1-openai-3-large | 0,607 | 0,600 | 0,833 | 0,630 | 0,385 | 0,520 | 0,406 | 12/39 | 3072 | 24,2 MB | 87 s | 593 ms | US$ 0,009093 | US$ 0,003293 |
| google/gemini-embedding-2 | 2026-12-24-025228-r1-gemini-2 | 0,753 | 0,750 | 0,839 | 0,817 | 0,551 | 0,820 | 0,566 | 12/39 | 3072 | 24,2 MB | 111 s | 629 ms | US$ 0,011702 | US$ 0,004496 |
| mongodb/voyage-4-large | 2026-12-24-025231-r1-voyage-4-large | 0,737 | 0,833 | 0,885 | 0,605 | 0,577 | 0,745 | 0,514 | 9/39 | 1024 | 8,5 MB | 76 s | 574 ms | US$ 0,008349 | US$ 0,003099 |

## Cada modelo contra o BGE-M3 (recall@30, pergunta a pergunta)

| Modelo | ganhou / perdeu / empatou | teste do sinal | diferença média [IC 95%] |
|---|---|---|---|
| e5-large | 13 / 11 / 35 | p = 0,839 | −0,006 [−0,099, +0,085] |
| Arctic L v2.0 | 13 / 2 / 44 | p = 0,007 | +0,083 [+0,028, +0,143] |
| OpenAI 3-large | 15 / 4 / 40 | p = 0,019 | +0,134 [+0,052, +0,219] |
| Gemini 2 | 30 / 0 / 29 | p < 0,001 | +0,280 [+0,198, +0,364] |
| Voyage 4 large | 28 / 1 / 30 | p < 0,001 | +0,264 [+0,182, +0,348] |

As comparações entre os comerciais e o Arctic, as medidas de cada índice e as observações estão em [verificacao-real-2026-12-23.md](verificacao-real-2026-12-23.md). O veredito da hipótese fica no `RESULTS.md`.
