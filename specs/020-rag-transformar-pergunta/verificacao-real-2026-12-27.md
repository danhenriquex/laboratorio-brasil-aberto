# Verificação real do R5 (2026-12-27)

Na máquina do R0 (Apple M1, 8 GB), em `experiments/python/rag-trilha`, pelo `ModeloLiteLLM` do R0 (LiteLLM, rota `openrouter/`), com a chave do `.env` da raiz do laboratório.

## T002 · O modelo e os prompts `r5-v1`

Três chamadas aprovadas por quem estuda, uma por técnica, na pergunta `par-01` ("Posso usar o celular enquanto dirijo se estiver só segurando o aparelho?"), com temperatura 0 e `max_tokens` 300. Os prompts são os do research R2, sem mudança.

### O raciocínio não desliga

- **A primeira tentativa,** com `reasoning: {enabled: false}`, foi recusada pelo OpenRouter antes de rodar: `Reasoning is mandatory for this endpoint and cannot be disabled` (erro 400). Nada foi cobrado; o `orcamento.json` não mudou.
- **Com `reasoning: {effort: minimal}`,** o caminho que o research R1 previa, as três chamadas vieram com **0 token de raciocínio** (`completion_tokens_details.reasoning_tokens`). As nove configurações do R5 passam a usar `effort: minimal`.

### As respostas

| Técnica | Tokens (entrada / saída) | Custo (provedor) | Tempo |
|---|---|---|---|
| reescrita | 81 / 22 | US$ 0,0000793 | 3.418 ms |
| múltiplas consultas | 97 / 33 | US$ 0,0001116 | 1.466 ms |
| HyDE | 84 / 93 | US$ 0,0002577 | 1.504 ms |

- **O modelo devolvido** foi `google/gemini-3.5-flash-lite`, servido pelo Google. O `usage.cost` veio nas três chamadas (fonte `provedor`).
- **A reescrita** veio em uma linha: "É permitido conduzir veículo utilizando telefone celular apenas no suporte ou manuseá-lo enquanto estiver na direção?". Ela troca "dirijo" por "conduzir veículo" e "segurando" por "manuseá-lo", que são os termos do art. 252.
- **As múltiplas consultas** vieram em três linhas, sem numeração, como o prompt pede:
  - "Usar o celular ao volante infração CTB";
  - "Dirigir manuseando telefone celular";
  - "Condutor que segura o aparelho celular enquanto dirige comete infração".

  As versões vêm como termos de busca, e não como perguntas. O prompt não pede pergunta, então isso está no formato.
- **O HyDE** respeitou a proibição de inventar números: escreveu "**Art. [X]**", com o número em aberto, um *caput* e um parágrafo único, sem valor de multa. Mas veio com marcação de Markdown (`**`, `*`).

### Decisões que saem daqui

- **O raciocínio fica em `effort: minimal`** nas nove configurações. Com ele, a saída não gasta token de raciocínio, e o tempo é o de uma chamada curta.
- **A marcação de Markdown é retirada no código, e não no prompt.** A leitura da resposta tira os marcadores (`*`, `_`, `#` e crases) antes de guardar o texto, nas três técnicas. É uma limpeza determinística, que não muda o que o modelo foi instruído a fazer, e os prompts continuam `r5-v1`. O texto original de cada resposta não é guardado, só o limpo, e a regra vai para o `RESULTS.md`.
- **O tempo da primeira chamada** (3,4 s) foi o dobro das outras duas (1,5 s), provavelmente a conexão fria. A rodada mede todas as 59 chamadas e registra o p50 e o p95.
- **A estimativa do research R6 era pessimista na entrada:** os prompts reais têm de 81 a 97 tokens, e não 300. Com os números desta verificação, as transformações das três técnicas custam cerca de US$ 0,026 nas 59 perguntas (reescrita ≈ US$ 0,005, múltiplas ≈ US$ 0,007, HyDE ≈ US$ 0,015), e não US$ 0,054. Por mil perguntas: reescrita ≈ US$ 0,08, múltiplas ≈ US$ 0,11, HyDE ≈ US$ 0,26. A estimativa do comando (T007) continua pessimista, contando o `max_tokens` inteiro na saída.

**Gasto da T002:** US$ 0,000449, lançado no `orcamento.json` como `2026-12-27-verificacao-r5-<técnica>`. O orçamento da trilha está em US$ 0,3692 de US$ 2,00.

## T005 · A régua, com o código do R5

As duas referências rodaram de novo com o código da fundação (o bloco `transformacao` e a rodada com o vetor transformado), sem nenhuma chamada paga: a densa lê os vetores guardados do R1, e a Voyage lê as notas guardadas do R4.

| Rodada | recall@30 | 2.000 caracteres | 4.000 caracteres | MRR | nDCG@10 |
|---|---|---|---|---|---|
| `2026-12-27-192715-r2-pequeno-grande` | 1,000 | **0,754** | **0,939** | **0,936** | **0,564** |
| `2026-12-27-192715-r4-voyage-artigo` | 1,000 | **0,842** | **0,982** | **0,983** | **0,609** |

Os oito números batem até a terceira casa com o ponto de partida da spec (SC-002). A Voyage registra 30 pares por pergunta, nenhum cortado, e a latência guardada do R4 (p50 884 ms, p95 1.159 ms). Estas duas rodadas são as referências do R5.

## T008: transformações das três técnicas (2026-12-27)

Aprovado pelo usuário depois do `--estimar`. A estimativa pessimista de múltiplas (US$ 0,0571, com 3 versões vetorizadas) passava do teto de US$ 0,05; o teto de `r5-multiplas.yaml` subiu para US$ 0,08, com aprovação. É só a trava de gasto, não um parâmetro da medição. A linha da estimativa passou a mostrar 4 casas, para não arredondar para o teto.

| Técnica | Estimativa (pior caso) | Gasto real (modelo + vetores) | Na original | Latência p50 / p95 |
|---|---|---|---|---|
| reescrita | US$ 0,0496 | US$ 0,0071 + US$ 0,0004 | 0 | 1523 / 2125 ms |
| múltiplas | US$ 0,0571 | US$ 0,0102 + US$ 0,0006 | 0 | 1480 / 1798 ms |
| HyDE | US$ 0,0497 | US$ 0,0165 + US$ 0,0011 | 0 | 1673 / 1932 ms |

Total de US$ 0,0359 nas 59 perguntas, lançado no `orcamento.json`. Nenhuma pergunta caiu na original.

**O que se vê nos textos, antes de medir:** o modelo põe número de artigo da memória dele em 17 reescritas, em 18 perguntas de múltiplas e em 6 de HyDE (que pedia `[X]` e às vezes escreve `[Sem Número]`). Nas amostras conferidas o número está certo (art. 305 para a fuga do local, art. 176 para a omissão de socorro). Ganho que venha disso depende de o modelo conhecer a lei; no CTB ele conhece, numa norma menos citada talvez não. Fica para a análise da T009 e do fechamento, sem mexer no prompt.

## T009: as três técnicas sem reranker, contra a densa (2026-12-27)

Rodadas com `--so-busca`, sem chamada paga (os vetores das transformações vêm da T008). Referência: `2026-12-27-192715-r2-pequeno-grande` (densa, entrega por artigo).

| Rodada | Recall 2.000 | Intervalo (B − A) | Sinal | Recall 4.000 | Recall@30 | MRR | nDCG@10 | Sanções nos 30 |
|---|---|---|---|---|---|---|---|---|
| densa (A) | 0,754 | | | 0,939 | 1,000 | 0,936 | 0,564 | 39/39 |
| `2026-12-27-194408-r5-reescrita` | 0,757 | +0,003 [−0,047, +0,055] | 4 × 5, p = 1,000 | 0,922 | 1,000 | 0,928 | 0,559 | 39/39 |
| `2026-12-27-194408-r5-multiplas` | 0,694 | −0,061 [−0,131, +0,001] | 3 × 7, p = 0,344 | 0,900 | 1,000 | 0,856 | 0,529 | 39/39 |
| `2026-12-27-194409-r5-hyde` | 0,711 | −0,043 [−0,139, +0,046] | 7 × 10, p = 0,629 | 0,952 | 0,986 | 0,862 | 0,552 | 38/39 |

Recall com 2.000 caracteres por tipo (densa → técnica):

| Tipo | Densa | Reescrita | Múltiplas | HyDE |
|---|---|---|---|---|
| literal (10) | 1,000 | 1,000 | 0,900 | 0,800 |
| paráfrase (16) | 0,802 | 0,714 | 0,714 | 0,807 |
| várias normas (10) | 0,583 | 0,700 | 0,517 | 0,717 |
| caso concreto (13) | 0,641 | 0,615 | 0,641 | 0,590 |
| vários saltos (10) | 0,750 | 0,825 | 0,700 | 0,620 |

Transformação de cada técnica (nenhuma caiu na original):

| Técnica | Latência p50 / p95 | Por mil perguntas: transformação + embedding = total |
|---|---|---|
| reescrita | 1523 / 2125 ms | US$ 0,121 + 0,007 = US$ 0,128 |
| múltiplas | 1480 / 1798 ms | US$ 0,173 + 0,010 = US$ 0,184 |
| HyDE | 1673 / 1932 ms | US$ 0,280 + 0,019 = US$ 0,299 |

**Leitura, sem veredito (fica para o fechamento):**

- Nenhuma técnica passa do acaso contra a densa. A reescrita empata (+0,003); múltiplas e HyDE caem no recall com 2.000, com intervalos que encostam no zero ou o cruzam.
- A hipótese previa múltiplas como a melhor sem reranker (+0,03 a +0,06). Ela foi a pior: −0,061, e o intervalo quase todo abaixo de zero. Com o RRF, a original pesa um quarto da fusão; as versões trazem artigos vizinhos que empurram o essencial para fora dos primeiros 2.000 caracteres (MRR de 0,936 para 0,856), embora ele continue nos 30 (recall@30 de 1,000).
- O número de artigo que o modelo escreve de memória (T008) não fez as literais subirem: na densa elas já estavam em 1,000, e caem em múltiplas (0,900) e HyDE (0,800).
- O ganho por tipo aparece onde a hipótese esperava (várias normas: +0,117 na reescrita e +0,133 em HyDE), mas é pago com perda em paráfrase, caso concreto ou vários saltos, e com 10 perguntas por tipo não dá para separar do acaso.
- HyDE é a única que perde essencial nos 30 (recall@30 0,986, duas perguntas, uma sanção).
- Custo e latência ficam dentro da hipótese: até US$ 0,30 por mil perguntas (HyDE no limite, US$ 0,299) e 1,5 a 1,7 s no p50.
