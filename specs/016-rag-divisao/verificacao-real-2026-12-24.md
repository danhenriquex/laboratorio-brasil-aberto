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
