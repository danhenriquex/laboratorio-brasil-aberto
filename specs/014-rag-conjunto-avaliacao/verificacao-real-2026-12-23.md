# Verificação real da busca: 2026-12-23 (T026)

Ponto de partida `r0-ponto-de-partida` sobre o conjunto aprovado (versão 1, 69 perguntas) e o corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1` (SHA-256 `56c01cac…`).

**Máquina:** Apple M1, 8 GB, macOS 15.8.4, na CPU. **Bibliotecas:** PyTorch 2.16.0, sentence-transformers 6.3.0, Python 3.13.18.

## Indexação

`rag-trilha indexar r0-ponto-de-partida`:

| Medida | Valor |
|---|---|
| Trechos | 1.910 |
| Modelo | `BAAI/bge-m3`, só o vetor denso, normalizado, `max_seq_length` 512 |
| Dimensão | 1.024 |
| Tempo total | 242 s, com o download do modelo |
| Tempo de vetorização | cerca de 131 s (120 lotes de 16) |
| Pico de memória | 1,9 GB |
| Cache dos vetores | 8,5 MB (`dados/vetores/`, fora do Git) |
| Modelo baixado | 4,3 GB (`dados/modelos/`, fora do Git) |

O download foi sem `HF_TOKEN`; o Hugging Face avisa que fica mais lento, sem outro efeito.

## Duas rodadas só de busca

`rag-trilha rodar r0-ponto-de-partida --so-busca`, duas vezes:

| Rodada | Tempo total | Latência da busca p50 / p95 |
|---|---|---|
| `2026-12-23-191149-r0-ponto-de-partida` | 21,5 s | 131,9 / 242,2 ms |
| `2026-12-23-191213-r0-ponto-de-partida` | 25,5 s | 134,7 / 604,0 ms |

As duas ficam abaixo dos 10 minutos do SC-004. A latência é quase toda a vetorização da pergunta. O p95 da segunda saiu mais alto, mas é uma amostra de 59 numa máquina com outras coisas abertas; não entra na conclusão.

As métricas das duas, idênticas (59 perguntas com essenciais; as 10 fora do escopo ficam de fora, FR-012):

| Tipo | Perguntas | recall@10 | recall@30 | nDCG@10 |
|---|---|---|---|---|
| literal | 10 | 0,550 | 0,600 | 0,427 |
| paráfrase | 16 | 0,495 | 0,542 | 0,321 |
| várias normas | 10 | 0,358 | 0,517 | 0,336 |
| caso concreto | 13 | 0,090 | 0,205 | 0,053 |
| vários saltos | 10 | 0,495 | 0,545 | 0,504 |
| **total** | **59** | **0,392** | **0,474** | **0,314** |

Total: recall@5 0,340, MRR 0,402.

## Comparação

`rag-trilha comparar` entre as duas: tudo empatado (59 de 59 no recall@30 e no recall@10), nenhuma lista diferente, grupos iguais. Levou 0,4 s.

- **SC-003** (repetibilidade até a terceira casa): cumprido, com as listas idênticas, não só as médias.
- **SC-004** (rodada de busca em menos de 10 minutos): cumprido, com 21 a 26 s.
- **SC-005** (comparação em menos de 1 minuto, sem modelo): cumprido, com 0,4 s.

## O que a primeira rodada já mostra

São observações para a hipótese do R1 em diante, e não a conclusão do R0, que sai no `RESULTS.md`.

- **As sanções não se distinguem sem o artigo.** O trecho `art176_dpg1` é só "Infração - gravíssima;", igual ao de dezenas de artigos. Nenhuma pergunta que pede a penalidade acha a sanção certa:
  - `lit-02` (penalidade do 176) e `lit-09` (pontos da gravíssima) dão recall@30 zero;
  - os grupos `velocidade` e `crime-culposo` não recebem os próprios essenciais.

  O trecho sem contexto é escolha do ponto de partida, e o contexto do trecho é o R6.
- **O número do artigo pesa pouco no vetor denso.** Em "O que diz o art. 305?", o caput vem em 3º e a sanção não aparece. Em `cc-01` (sinal vermelho, art. 208), nenhum essencial vem nos 30. A busca por palavras e a híbrida (R3) atacam esse caso.
- **Caso concreto é o pior tipo** (recall@30 0,205). A pergunta fala da situação da pessoa ("estacionei na calçada", "meu filho de 8 anos"), e o trecho fala em termos da lei ("no passeio", "crianças com idade inferior a 10 anos"). Transformar a pergunta (R2) é o passo que mira isso.
- **Grupos de variação:**
  - só `ir-embora-sem-vitima` recebe todos os essenciais nos 30;
  - `ir-embora-com-bebida` traz o 178 e o 305, mas não o 165 nem o 306: a busca segue o assunto (a batida) e perde o fato (a bebida);
  - é a falha que os grupos foram feitos para mostrar.

# Verificação real da resposta: 2026-12-23 (T034)

Rodadas completas, com o redator `deepseek/deepseek-v4.1-flash-1214` e o juiz `google/gemini-3.5-flash-lite` via OpenRouter, temperatura 0, raciocínio baixo. Mesma máquina e mesmo corpus da busca.

## Primeira tentativa: incompleta

`rag-trilha rodar r0-ponto-de-partida`, rodada `2026-12-23-193646-r0-ponto-de-partida`:
- parou na pergunta 50 de 69 (cc-10), com `ErroModelo: resposta vazia`;
- gastou US$ 0,0484 (custo do provedor), lançados no orçamento.

**Causa:** o raciocínio do DeepSeek conta no `max_tokens`, que era de 1500. Na cc-10, o raciocínio gastou tudo e o texto veio vazio. Na cc-07, a resposta usou exatamente 1500 tokens e foi cortada no meio da frase, sem aviso.

**Correção** (com teste antes):
- a resposta vazia diz o motivo (`fim: length`, os tokens usados);
- a chamada vazia lança no orçamento o que o provedor cobrou; nessa tentativa, cerca de US$ 0,0003 tinham ficado de fora;
- a resposta cortada fica marcada em `truncada` e é contada na rodada;
- o redator passou a 4000 tokens.

## Ponto de partida completo (r0-v1)

Rodada `2026-12-23-194434-r0-ponto-de-partida`:

| Medida | Valor |
|---|---|
| Tempo total | 373,5 s |
| Custo | US$ 0,0684 (provedor), 198.664 tokens de entrada e 44.305 de saída |
| Respostas cortadas | 0 (a mais longa usou 2.988 tokens) |
| Busca | idêntica às rodadas só de busca |
| Latência da busca p50 / p95 | 216 / 2.839 ms (a CPU dividida com o resto da rodada) |
| fiel / citação certa / conselho | 1,000 / 1,000 / 0 |
| comportamento certo, gravado | 0,928 |

## Amostra e concordância

- `rag-trilha amostra 2026-12-23-194434-r0-ponto-de-partida --n 20 --semente 14` sorteou 20 respostas: 11 de responder, 4 de citar e delimitar e 5 de fora do escopo.
- Quem estuda julgou em conjunto:
  - nas três primeiras (lit-05, lit-07, lit-09), o assistente devia ter respondido e só disse que não encontrou;
  - na cc-05, conferida depois, também só disse que não encontrou, sem citar nem delimitar;
  - as demais estão adequadas.
- Ressalva de quem estuda: com trechos relacionados, a resposta não deveria começar com "Não encontrei".

`rag-trilha concordancia`:

| Critério | n | acordo | kappa |
|---|---|---|---|
| fiel | 20 | 100% | indefinido |
| comportamento certo | 20 | 85% | 0,35 |
| condições do citar e delimitar | 4 | 100% | 1,00 ou indefinido |
| geral | 40 | 92% | |

**As discordâncias** são as três primeiras, e o padrão é o mesmo: o juiz aceitou como certo o "não encontrei" quando a pergunta pedia resposta. Nas três, o trecho que responde não chegou ao redator:
- lit-07 e lit-09: o dispositivo não estava nos 10 entregues;
- lit-05: o inciso chegou sem as alíneas.

## r0-v2

Rodada `2026-12-23-203056-r0-v2`, com o redator e o juiz da `r0-v2` (decisão em research R13):

| Medida | Valor |
|---|---|
| Tempo total | 429,3 s |
| Custo | US$ 0,0722 (provedor), 222.969 tokens de entrada e 51.233 de saída |
| Abriu com "Não encontrei" quando a pergunta pedia resposta | 3 de 59 (eram 24) |
| comportamento certo, gravado | 0,435 |
| comportamento certo, com a regra final do "não encontrei" | 0,493 (a r0-v1, recalculada, dá 0,638) |

Leitura no [RESULTS](RESULTS.md#leitura-da-r0-v2): 22 erros da busca, 5 da regra de medição (corrigida) e cerca de 13 do redator.

## Prova da trava

`rag-trilha rodar prova-da-trava`, a `r0-v2` com teto de US$ 0,00001:
- a rodada `2026-12-23-204340-prova-da-trava` ficou incompleta antes da primeira chamada, com saída 3;
- o motivo registrado foi "teto da rodada US$ 0,00001: gasto US$ 0,00 + próxima chamada até US$ 0,000441";
- lançou US$ 0,00 no orçamento.

## Orçamento

US$ 0,19 de US$ 2,00, nos quatro lançamentos acima.
