# Verificação real do R2 (2026-12-24)

Rodadas na máquina do R0 (Apple M1, 8 GB). Corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`, conjunto versão 1, Gemini Embedding 2 pelo OpenRouter, com o formato do R1.

## T006: a régua não mudou

A rodada agora conta os dispositivos cobertos pelos trechos (research R3). Na divisão por dispositivo, cada trecho cobre só ele, e a conta tem de dar a do R1.

- Comando: `rag-trilha rodar r1-gemini-2 --so-busca`, que lê o índice guardado no R1, sem vetorizar nada.
- Rodada: `2026-12-24-141355-r1-gemini-2`, comparada com a do R1, `2026-12-24-025228-r1-gemini-2`.
- Gasto: nenhum. O orçamento não mudou.

| | R1 | R2, por dispositivo |
|---|---|---|
| recall@5 | 0,573 | 0,573 |
| recall@10 | 0,668 | 0,668 |
| recall@30 | 0,753 | 0,753 |
| MRR | 0,722 | 0,722 |
| nDCG@10 | 0,566 | 0,566 |
| sanções nos 30 | 12/39 | 12/39 |
| demais essenciais nos 30 | 93/112 | 93/112 |

- As 59 perguntas empatam (teste do sinal: p = 1,000), e nenhuma lista de devolvidos mudou.
- O `rodada.json` traz `indice.divisao = "dispositivo"`.

**Resultado:** a régua é a mesma. O SC-002 está atendido: o 0,753 foi reproduzido até a terceira casa.

## T009: as divisões e a estimativa, sem rede

Divisões feitas pelo código sobre o corpus real. O custo é estimado pelo preço da configuração (US$ 0,20 por milhão de tokens) sobre os textos distintos.

| Configuração | Divisão | Trechos | Distintos | Média | Mediana | Máximo | Pior caso (3 caracteres por token) | Típico (4 caracteres por token) |
|---|---|---|---|---|---|---|---|---|
| `r1-gemini-2` | `dispositivo` | 1.910 | 1.573 | 129 | 105 | 627 | US$ 0,0158 | US$ 0,0118 |
| `r2-artigo` | `artigo` | 364 | 364 | 679 | 363 | 6.225 | US$ 0,0165 | US$ 0,0123 |
| `r2-tamanho-fixo` | `tamanho_fixo-110-22` | 446 | 446 | 692 | 692 | 803 | US$ 0,0206 | US$ 0,0154 |

- **Calibração:** a estimativa típica do dispositivo, US$ 0,0118, bate com o custo real do R1 (US$ 0,0117, do provedor).
- **Limite da tarefa:** nenhuma indexação passa de US$ 0,05.
- **Soma do pior caso das duas:** US$ 0,037, abaixo do teto de US$ 0,20 do R2.
- **Artigo:** o maior (art. 19, 6.225 caracteres, cerca de 2.075 tokens no pior caso) cabe no limite de 8.192 do Gemini.
- **Tamanho fixo:** a média ficou em 692 caracteres, perto dos 679 do artigo, como o plano queria. A diferença entre os dois mede a estrutura, e não o tamanho.

## T010: artigo e tamanho fixo, gasto real

**Indexação**, pelo OpenRouter, com as perguntas copiadas do índice por dispositivo do R1, sem nenhuma chamada para elas:

| Divisão | Trechos | Tempo | Vetores | Custo (provedor) | Tokens | Cortados |
|---|---|---|---|---|---|---|
| `artigo` | 364 | 18,1 s | 5 MB | US$ 0,0122 | 60.903 | 0 |
| `tamanho_fixo-110-22` | 446 | 20,2 s | 6 MB | US$ 0,0153 | 76.666 | 0 |

- O custo real ficou na estimativa típica da T009 (US$ 0,0123 e US$ 0,0154).
- O orçamento foi de US$ 0,22 para US$ 0,25 de US$ 2,00. O R2 gastou US$ 0,0275.
- Os lançamentos são `indexacao:google/gemini-embedding-2:artigo:<data>` e `…:tamanho_fixo-110-22:<data>`.

**Rodadas**, duas por divisão. A repetição dá 59 empates e nenhuma lista mudada (SC-003).

| | Dispositivo (T006) | Artigo | Tamanho fixo |
|---|---|---|---|
| Rodada | `2026-12-24-141355-r1-gemini-2` | `2026-12-24-141826-r2-artigo` | `2026-12-24-141829-r2-tamanho-fixo` |
| recall@5 | 0,573 | 0,966 | 0,931 |
| recall@10 | 0,668 | 0,980 | 0,969 |
| recall@30 | 0,753 | 1,000 | 1,000 |
| MRR | 0,722 | 0,941 | 0,872 |
| nDCG@10 | 0,566 | 0,581 | 0,584 |
| sanções nos 30 | 12/39 | 39/39 | 39/39 |
| caso concreto, recall@30 | 0,551 | 1,000 | 1,000 |
| ganhou / perdeu / empatou no recall@30, contra o dispositivo | — | 27 / 0 / 32 (p < 0,001) | 27 / 0 / 32 (p < 0,001) |
| texto médio entregue nos 5 primeiros | 639 caracteres | 3.083 | 3.384 |
| texto médio entregue nos 30 primeiros | 3.240 caracteres | 16.191 | 20.454 |

**Leitura com cuidado:**
- O recall@30 de 1,000 nas duas divisões é o efeito que o plano previa: 30 artigos entregam 5 vezes mais texto que 30 dispositivos. Esse número sozinho não compara as divisões. A comparação com o mesmo volume de texto entregue é a US2.
- Mesmo assim, há um sinal forte. Os 5 primeiros artigos entregam menos texto (3.083 caracteres) que os 30 primeiros dispositivos (3.240) e acham 0,966 dos essenciais, contra 0,753. A US2 mede isso com o orçamento exato e o teste pareado.
- O nDCG@10 quase não muda (0,566 → 0,581). Ele usa o maior nível por trecho, então um artigo com vários relevantes conta como um só.
