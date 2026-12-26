# R3 · tabela lado a lado das buscas

Gerada em 2026-12-26 pelo `rag-trilha tabela`, a partir dos `rodada.json` e dos índices em `indices/`. Todas as rodadas usam o mesmo corpus, as mesmas 59 perguntas e o pequeno→grande do R2 (busca no índice por dispositivo, entrega o artigo). A esparsa no artigo é a exceção: ela busca e entrega o artigo. Só muda a busca. Todas rodaram com `--so-busca`, sem custo.

```
rag-trilha tabela rodadas/2026-12-24-195147-r2-pequeno-grande rodadas/2026-12-24-201744-r3-esparsa-dispositivo \
  rodadas/2026-12-24-201745-r3-esparsa-artigo rodadas/2026-12-25-000741-r3-hibrida \
  rodadas/2026-12-26-131435-r3-hibrida-outra rodadas/2026-12-26-131437-r3-hibrida-k10 \
  rodadas/2026-12-26-131438-r3-hibrida-k100
```

| Modelo | Rodada | divisão | busca | recall@30 | literal | paráfrase | várias normas | caso concreto | vários saltos | nDCG@10 | sanções nos 30 | recall com 2.000 caracteres | recall com 4.000 caracteres | entregue nos 30 (caracteres) | citação exata | tamanho médio do trecho | dimensão | tamanho do índice | indexação | pergunta p50 | busca p50 | custo de indexar | por mil perguntas |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| google/gemini-embedding-2 | 2026-12-24-195147-r2-pequeno-grande | dispositivo, entrega artigo | densa | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 0,564 | 39/39 | 0,754 | 0,939 | 23.634 | 3,3% | — | 3072 | 24,2 MB | 111 s | 629 ms | 1,5 ms | US$ 0,011702 | US$ 0,004496 |
| — | 2026-12-24-201744-r3-esparsa-dispositivo | dispositivo, entrega artigo | esparsa no dispositivo | 0,802 | 1,000 | 0,719 | 0,850 | 0,564 | 1,000 | 0,332 | 26/39 | 0,399 | 0,468 | 38.318 | 3,3% | — | — | 1,3 MB | 0,4 s | — | 0,8 ms | — | — |
| — | 2026-12-24-201745-r3-esparsa-artigo | artigo | esparsa no artigo | 0,825 | 1,000 | 0,740 | 0,950 | 0,564 | 1,000 | 0,380 | 28/39 | 0,483 | 0,645 | 27.539 | 3,2% | — | — | 0,6 MB | 0,4 s | — | 0,3 ms | — | — |
| google/gemini-embedding-2 | 2026-12-25-000741-r3-hibrida | dispositivo, entrega artigo | híbrida: esparsa no artigo, k 60 | 0,962 | 1,000 | 0,922 | 1,000 | 0,923 | 1,000 | 0,491 | 37/39 | 0,633 | 0,781 | 28.551 | 2,8% | — | 3072 | 24,2 MB | 111 s | 629 ms | 2,6 ms | US$ 0,011702 | US$ 0,004496 |
| google/gemini-embedding-2 | 2026-12-26-131435-r3-hibrida-outra | dispositivo, entrega artigo | híbrida: esparsa no dispositivo, k 60 | 0,962 | 1,000 | 0,922 | 1,000 | 0,923 | 1,000 | 0,456 | 37/39 | 0,556 | 0,694 | 33.128 | 2,8% | — | 3072 | 24,2 MB | 111 s | 629 ms | 4,1 ms | US$ 0,011702 | US$ 0,004496 |
| google/gemini-embedding-2 | 2026-12-26-131437-r3-hibrida-k10 | dispositivo, entrega artigo | híbrida: esparsa no artigo, k 10 | 0,996 | 1,000 | 0,984 | 1,000 | 1,000 | 1,000 | 0,524 | 39/39 | 0,658 | 0,871 | 26.018 | 3,3% | — | 3072 | 24,2 MB | 111 s | 629 ms | 3,2 ms | US$ 0,011702 | US$ 0,004496 |
| google/gemini-embedding-2 | 2026-12-26-131438-r3-hibrida-k100 | dispositivo, entrega artigo | híbrida: esparsa no artigo, k 100 | 0,951 | 1,000 | 0,922 | 1,000 | 0,872 | 1,000 | 0,491 | 36/39 | 0,633 | 0,781 | 29.225 | 2,8% | — | 3072 | 24,2 MB | 111 s | 629 ms | 3,0 ms | US$ 0,011702 | US$ 0,004496 |

Leitura das colunas:

- **recall com 2.000 caracteres** é a medida principal do R3: a densa parte de 0,754 e deixa espaço para ganho. O **de 4.000** fica ao lado, para comparar com o R2.
- **busca** diz a busca e, na esparsa e na híbrida, a unidade do índice esparso (BM25, `k1` 1,2, `b` 0,75, preparo `portugues`) e o `k` da RRF.
- **busca p50** é a mediana do tempo de busca de uma pergunta já vetorizada, sem a chamada ao modelo de embedding (a **pergunta p50**, cerca de 630 ms, é a mesma para a densa e a híbrida).
- Na esparsa, o modelo, a dimensão e os custos ficam com traço. **Tamanho do índice** é o arquivo do índice esparso, e **indexação** é o tempo de montá-lo na máquina. Na densa e na híbrida, o tamanho é o dos vetores do índice denso, que a híbrida reaproveita; o índice esparso da híbrida (0,6 MB) não entra na coluna.
- **recall@30** conta artigos: a esparsa no artigo e as buscas que entregam o artigo têm o mesmo tamanho de trecho, então a coluna compara, mas o contexto igualado continua sendo a medida justa.

## Cada busca contra a densa

Pergunta a pergunta (`rag-trilha comparar`), A = densa (rodada 195147, a mesma lista do pequeno→grande do R2), B = a busca. Teste do sinal e intervalo de 95% por bootstrap pareado com 10.000 reamostragens, semente 14.

| Busca (B) | recall com 2.000 | sinal com 2.000 (ganhou/perdeu/empatou, p) | IC 95% com 2.000 | recall com 4.000 | sinal com 4.000 | IC 95% com 4.000 | sanções nos 30 |
|---|---|---|---|---|---|---|---|
| esparsa no dispositivo | 0,754 → 0,399 | 0/26/33, p < 0,001 | −0,355 [−0,469; −0,245] | 0,939 → 0,468 | 0/31/28, p < 0,001 | −0,472 [−0,593; −0,350] | 39/39 → 26/39 |
| esparsa no artigo | 0,754 → 0,483 | 2/19/38, p < 0,001 | −0,271 [−0,390; −0,161] | 0,939 → 0,645 | 1/21/37, p < 0,001 | −0,294 [−0,410; −0,186] | 39/39 → 28/39 |
| híbrida, esparsa no artigo, k 60 | 0,754 → 0,633 | 2/9/48, p = 0,065 | −0,121 [−0,223; −0,028] | 0,939 → 0,781 | 2/13/44, p = 0,007 | −0,158 [−0,257; −0,071] | 39/39 → 37/39 |
| híbrida, esparsa no dispositivo, k 60 (opcional) | 0,754 → 0,556 | 0/14/45, p < 0,001 | −0,198 [−0,299; −0,107] | 0,939 → 0,694 | 1/18/40, p < 0,001 | −0,246 [−0,353; −0,144] | 39/39 → 37/39 |
| híbrida, esparsa no artigo, k 10 (opcional) | 0,754 → 0,658 | 3/8/48, p = 0,227 | −0,096 [−0,195; −0,006] | 0,939 → 0,871 | 1/8/50, p = 0,039 | −0,068 [−0,133; −0,017] | 39/39 → 39/39 |
| híbrida, esparsa no artigo, k 100 (opcional) | 0,754 → 0,633 | 2/9/48, p = 0,065 | −0,121 [−0,223; −0,028] | 0,939 → 0,781 | 2/13/44, p = 0,007 | −0,158 [−0,257; −0,071] | 39/39 → 36/39 |

Recall com 2.000 caracteres por tipo de pergunta:

| Busca | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| densa | 1,000 | 0,802 | 0,583 | 0,641 | 0,750 |
| esparsa no dispositivo | 0,900 | 0,125 | 0,350 | 0,179 | 0,670 |
| esparsa no artigo | 0,900 | 0,292 | 0,533 | 0,154 | 0,750 |
| híbrida, k 60 | 1,000 | 0,615 | 0,533 | 0,359 | 0,750 |
| híbrida, esparsa no dispositivo | 1,000 | 0,469 | 0,483 | 0,231 | 0,750 |
| híbrida, k 10 | 1,000 | 0,615 | 0,583 | 0,436 | 0,750 |
| híbrida, k 100 | 1,000 | 0,615 | 0,533 | 0,359 | 0,750 |

Recall com 4.000 caracteres por tipo de pergunta:

| Busca | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| densa | 1,000 | 0,969 | 0,850 | 0,974 | 0,875 |
| esparsa no dispositivo | 1,000 | 0,125 | 0,417 | 0,205 | 0,875 |
| esparsa no artigo | 1,000 | 0,479 | 0,567 | 0,462 | 0,875 |
| híbrida, k 60 | 1,000 | 0,740 | 0,817 | 0,564 | 0,875 |
| híbrida, esparsa no dispositivo | 1,000 | 0,594 | 0,733 | 0,410 | 0,875 |
| híbrida, k 10 | 1,000 | 0,865 | 0,817 | 0,821 | 0,875 |
| híbrida, k 100 | 1,000 | 0,740 | 0,817 | 0,564 | 0,875 |

**Nenhuma busca ganha da densa.** A esparsa perde em tudo, menos nas literais e nos vários saltos, onde empata ou quase. A híbrida fica entre as duas. A de k 10 é a mais perto da densa, e mesmo ela perde com 4.000 caracteres (p = 0,039). O artigo citado na pergunta está na [verificação real](verificacao-real-2026-12-24.md), seção T018: a densa e a híbrida entregam 20 das 23 citações, e as esparsas 19 e 18.
