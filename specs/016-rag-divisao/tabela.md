# R2 · tabela lado a lado das divisões

Gerada em 2026-12-24 pelo `rag-trilha tabela`, a partir dos `rodada.json` e dos índices em `indices/`. Todas as rodadas usam o mesmo modelo (Gemini Embedding 2), o mesmo corpus, as mesmas 59 perguntas e a busca densa exata; só muda a divisão do texto.

```
rag-trilha tabela rodadas/2026-12-24-142403-r1-gemini-2 rodadas/2026-12-24-142404-r2-artigo \
  rodadas/2026-12-24-142406-r2-tamanho-fixo rodadas/2026-12-24-143219-r2-semantica \
  rodadas/2026-12-24-143222-r2-pequeno-grande
```

| Modelo | Rodada | divisão | recall@30 | literal | paráfrase | várias normas | caso concreto | vários saltos | nDCG@10 | sanções nos 30 | recall com 4.000 caracteres | entregue nos 30 (caracteres) | citação exata | tamanho médio do trecho | dimensão | vetores | indexação | pergunta p50 | custo de indexar | por mil perguntas |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| google/gemini-embedding-2 | 2026-12-24-142403-r1-gemini-2 | dispositivo | 0,753 | 0,750 | 0,839 | 0,817 | 0,551 | 0,820 | 0,566 | 12/39 | 0,797 | 3.240 | 100,0% | — | 3072 | 24,2 MB | 111 s | 629 ms | US$ 0,011702 | US$ 0,004496 |
| google/gemini-embedding-2 | 2026-12-24-142404-r2-artigo | artigo | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 0,581 | 39/39 | 0,945 | 16.191 | 3,3% | 678 | 3072 | 4,6 MB | 18 s | 629 ms | US$ 0,012181 | US$ 0,004496 |
| google/gemini-embedding-2 | 2026-12-24-142406-r2-tamanho-fixo | tamanho_fixo-110-22 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 0,584 | 39/39 | 0,931 | 20.454 | 0,0% | 692 | 3072 | 5,6 MB | 20 s | 629 ms | US$ 0,015333 | US$ 0,004496 |
| google/gemini-embedding-2 | 2026-12-24-143219-r2-semantica | semantica-364 | 0,781 | 0,800 | 0,828 | 0,825 | 0,718 | 0,725 | 0,426 | 29/39 | 0,709 | 10.279 | 4,3% | 678 | 3072 | 4,6 MB | 17 s | 629 ms | US$ 0,012091 | US$ 0,004496 |
| google/gemini-embedding-2 | 2026-12-24-143222-r2-pequeno-grande | dispositivo, entrega artigo | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 0,564 | 39/39 | 0,939 | 23.634 | 3,3% | — | 3072 | 24,2 MB | 111 s | 629 ms | US$ 0,011702 | US$ 0,004496 |

Leitura das colunas:

- **recall@30** conta trechos: 30 artigos entregam muito mais texto que 30 dispositivos. Por isso a coluna que compara as divisões é o **recall com 4.000 caracteres**, que entrega os trechos em ordem até o orçamento.
- **entregue nos 30** é a média de caracteres dos 30 primeiros trechos de cada pergunta.
- **citação exata** é a fração dos essenciais achados nos 30 cujo primeiro trecho é só ele, inteiro, somando os essenciais de todas as perguntas.
- **tamanho médio do trecho** fica com traço no dispositivo e no pequeno→grande: o índice por dispositivo é o do R1, gravado antes desse campo existir.
- **indexação** e **custo de indexar** do pequeno→grande são os do índice por dispositivo, que ele reaproveita.

## Cada divisão contra o dispositivo

Pergunta a pergunta (`rag-trilha comparar`), A = dispositivo (rodada 142403), B = a divisão. Teste do sinal e intervalo de 95% por bootstrap pareado com 10.000 reamostragens, semente 14.

| Divisão (B) | recall@30 | sinal (ganhou/perdeu/empatou, p) | IC 95% | recall com 4.000 | sinal com 4.000 | IC 95% com 4.000 | sanções nos 30 |
|---|---|---|---|---|---|---|---|
| artigo | 0,753 → 1,000 | 27/0/32, p < 0,001 | +0,247 [+0,173; +0,323] | 0,797 → 0,945 | 20/5/34, p = 0,004 | +0,148 [+0,066; +0,230] | 12/39 → 39/39 |
| tamanho fixo (110/22 palavras) | 0,753 → 1,000 | 27/0/32, p < 0,001 | +0,247 [+0,173; +0,323] | 0,797 → 0,931 | 19/5/35, p = 0,007 | +0,134 [+0,056; +0,212] | 12/39 → 39/39 |
| semântica (364 trechos) | 0,753 → 0,781 | 18/11/30, p = 0,265 | +0,028 [−0,090; +0,142] | 0,797 → 0,709 | 14/17/28, p = 0,720 | −0,088 [−0,212; +0,032] | 12/39 → 29/39 |
| dispositivo, entrega artigo | 0,753 → 1,000 | 27/0/32, p < 0,001 | +0,247 [+0,173; +0,323] | 0,797 → 0,939 | 21/4/34, p = 0,001 | +0,142 [+0,059; +0,226] | 12/39 → 39/39 |

Recall com 4.000 caracteres por tipo de pergunta:

| Divisão | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| dispositivo | 0,800 | 0,885 | 0,817 | 0,692 | 0,770 |
| artigo | 1,000 | 0,969 | 0,967 | 0,872 | 0,925 |
| tamanho fixo | 1,000 | 0,969 | 0,802 | 0,974 | 0,875 |
| semântica | 0,800 | 0,703 | 0,667 | 0,744 | 0,625 |
| dispositivo, entrega artigo | 1,000 | 0,969 | 0,850 | 0,974 | 0,875 |

O recall@30 empata em +0,247 no artigo, no tamanho fixo e no pequeno→grande porque os três chegam a 1,000: com trechos grandes, 30 deles cobrem tudo o que as perguntas pedem. Quem separa as divisões é o contexto igualado. As comparações entre as divisões, além de cada uma contra o dispositivo, estão em `verificacao-real-2026-12-24.md` (T013 e T016).
