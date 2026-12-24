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
