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

## T012: notas do reranker nas seis configurações (2026-12-27)

Aprovado pelo usuário depois do `reranquear --estimar`. A linha da estimativa passou a mostrar 4 casas, como no `transformar`.

| Configuração | Pares | Reaproveitados do R4 | Estimativa (pior caso) | Gasto real |
|---|---|---|---|---|
| reescrita-original | 2070 | 1617 | US$ 0,0074 | US$ 0,0064 |
| múltiplas-original | 2070 | 1700 | US$ 0,0060 | US$ 0,0053 |
| HyDE-original | 2070 | 1312 | US$ 0,0135 | US$ 0,0116 |
| reescrita-transformada | 2070 | 0 | US$ 0,0357 | US$ 0,0308 |
| múltiplas-transformada | 7380 | 1700 | US$ 0,0847 | US$ 0,0742 |
| HyDE-transformada | 2070 | 0 | US$ 0,0452 | US$ 0,0384 |
| **total** | | | **US$ 0,1926** | **US$ 0,1667** |

Nenhum par cortado. Com a T002 e a T008, o R5 gastou ≈ US$ 0,20 de US$ 0,50.

## T013: as seis rodadas com o reranker, contra o `r4-voyage-artigo` (2026-12-27)

Rodadas com `--so-busca`, sem chamada paga (só leem as notas). Referência: `2026-12-27-192715-r4-voyage-artigo`.

| Rodada | Recall 2.000 | Intervalo (B − A) | Sinal | Recall 4.000 | Recall@30 | MRR | nDCG@10 | Sanções |
|---|---|---|---|---|---|---|---|---|
| R4, Voyage lendo o artigo (A) | 0,842 | | | 0,982 | 1,000 | 0,983 | 0,609 | 39/39 |
| `2026-12-27-201948-r5-reescrita-original` | 0,831 | −0,011 [−0,034, +0,000] | 0 × 1 | 0,977 | 1,000 | 0,980 | 0,610 | 39/39 |
| `2026-12-27-201949-r5-multiplas-original` | 0,842 | +0,000 [+0,000, +0,000] | 0 × 0 | 0,977 | 1,000 | 0,983 | 0,609 | 39/39 |
| `2026-12-27-201950-r5-hyde-original` | 0,816 | −0,025 [−0,059, +0,000] | 0 × 3, p = 0,250 | 0,963 | 0,986 | 0,979 | 0,602 | 38/39 |
| `2026-12-27-201950-r5-reescrita-transformada` | 0,852 | +0,010 [−0,020, +0,044] | 2 × 1, p = 1,000 | 0,975 | 1,000 | 0,975 | 0,607 | 39/39 |
| `2026-12-27-201951-r5-multiplas-transformada` | 0,835 | −0,007 [−0,048, +0,032] | 2 × 3, p = 1,000 | 0,992 | 1,000 | 0,966 | 0,600 | 39/39 |
| `2026-12-27-201952-r5-hyde-transformada` | 0,818 | −0,024 [−0,071, +0,023] | 2 × 5, p = 0,453 | 0,968 | 0,986 | 0,989 | 0,604 | 38/39 |

Nas seis, as literais ficam em 1,000, como no R4.

**Tempo e custo por pergunta** (p50; o R4 soma 629 ms do embedding da pergunta e 884 ms do reranker, 1513 ms):

| Técnica e leitura | Transformação | Embedding | Reranker | Soma | A mais que o R4 | Por mil perguntas (transformação + embedding + reranker) |
|---|---|---|---|---|---|---|
| reescrita, original | 1523 ms | 629 ms | 657 ms* | 2808 ms | +1,3 s | 0,121 + 0,007 + 0,416 = US$ 0,543 |
| múltiplas, original | 1480 ms | 629 ms | 640 ms* | 2749 ms | +1,2 s | 0,173 + 0,010 + 0,412 = US$ 0,595 |
| HyDE, original | 1673 ms | 629 ms | 805 ms* | 3107 ms | +1,6 s | 0,280 + 0,019 + 0,434 = US$ 0,733 |
| reescrita, transformada | 1523 ms | 629 ms | 858 ms | 3009 ms | +1,5 s | 0,121 + 0,007 + 0,446 = US$ 0,574 |
| múltiplas, transformada | 1480 ms | 629 ms | 3142 ms | 5251 ms | +3,7 s | 0,173 + 0,010 + 1,409 = US$ 1,593 |
| HyDE, transformada | 1673 ms | 629 ms | 894 ms | 3195 ms | +1,7 s | 0,280 + 0,019 + 0,557 = US$ 0,856 |

\* Com a pergunta original, a chamada nova leva só os pares que faltavam, e por isso sai mais rápida. No produto, o reranker leria os 30 pares numa chamada, como no R4 (≈ 884 ms), e a soma fica ≈ 1,5 s acima do R4. O custo por mil já conta os reaproveitados pelo que custaram no R4. Nas múltiplas com a pergunta transformada, o reranker lê quatro vezes (as três versões e a original, uma a uma), e o custo triplica.

**As perguntas que mudaram no recall com 2.000** (pelo `posicao`): são trocas entre a 1ª e a 5ª posição, que bastam para tirar ou pôr um artigo nos 2.000 caracteres (cerca de três artigos).
- `vs-08` (0 → 0,75 nas três leituras transformadas): a reescrita escreve "inciso II do art. 162", e a primeira versão das múltiplas, "Art. 162, inciso II, c/c art. 261, § 9º": os dois artigos essenciais, de memória. O ganho vem do que o modelo sabe do CTB, não da busca.
- `par-10` (0,667 → 0 na reescrita e no HyDE com a original): a busca transformada troca os candidatos, e o art. 308 cai da 2ª para a 3ª posição.
- `vn-10` e `cc-07` (perdem nas transformadas): o reranker, lendo o texto transformado, põe o segundo essencial atrás de um artigo vizinho.

**Leitura, sem veredito (fica para o fechamento):**
- Com o reranker lendo a original, a transformação muda pouco o recall: −0,011 na reescrita, 0 nas múltiplas e −0,025 no HyDE, que perde dois essenciais nos 30. A hipótese dizia "menos de 0,01"; a reescrita passa por um fio e o HyDE passa mais.
- Com o reranker lendo o texto transformado: a reescrita empata (+0,010, dentro de 0,02), como a hipótese previa; o HyDE perde 0,024, dentro da faixa prevista (0,02 a 0,05); as múltiplas ficam em −0,007, e o recall com 4.000 sobe para 0,992.
- Nenhuma passa de +0,03 nem do acaso. O critério do produto não é atingido, e cada técnica soma de 1,2 a 3,7 s e de US$ 0,14 a US$ 1,19 por mil perguntas ao R4.

## T020: nada ligado, sem rede nos testes, gasto e chaves (2026-12-28)

- **SC-007, testes sem rede:** a suíte inteira passa (732 testes). O `conftest.py` bloqueia a rede e os imports do `litellm`, do `torch` e dos clientes dos bancos; o modelo, o embedding e o reranker são falsos.
- **SC-008, nada ligado:** nenhum processo do `rag-trilha` rodando e nenhum contêiner dos bancos do S1 de pé. O R5 não sobe peça nenhuma: as transformações e as notas ficam em arquivos, e as rodadas só os leem.
- **SC-004, gasto:** 15 lançamentos do R5 no `orcamento.json`, somando **US$ 0,2031** de US$ 0,50:
  - verificação real (T002): US$ 0,0004;
  - transformações e vetores (T008): US$ 0,0360;
  - notas do reranker (T012): US$ 0,1667.

  A trilha inteira está em US$ 0,5719 de US$ 2,00.
- **Chaves:** nenhuma chave (`sk-or-v1`, `OPENROUTER_API_KEY=` ou `Bearer`) nas transformações, nas notas, nas rodadas nem no orçamento.
