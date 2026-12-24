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

## T013: o contexto igualado, sem custo

As três divisões rodaram de novo pelos índices guardados, com o orçamento de contexto e a citação.
- O recall@30 e os 30 primeiros de cada pergunta são iguais aos da T006 e da T010: 0 listas mudadas nas três comparações.
- A citação do dispositivo é 100% exata, como deve ser.

| | Dispositivo | Artigo | Tamanho fixo |
|---|---|---|---|
| Rodada | `2026-12-24-142403-r1-gemini-2` | `2026-12-24-142404-r2-artigo` | `2026-12-24-142406-r2-tamanho-fixo` |
| recall com 2.000 caracteres | 0,742 | 0,836 | 0,818 |
| recall com **4.000** caracteres | **0,797** | **0,945** | **0,931** |
| recall com 8.000 caracteres | 0,856 | 1,000 | 0,969 |
| trechos que cabem em 4.000 (média) | 51,7 | 6,8 | 5,4 |
| texto entregue nos 30 primeiros | 3.240 | 16.191 | 20.454 |
| citação exata | 100% | 3,3% | 0% |
| dispositivos no trecho de cada achado | 1,00 | 10,77 | 8,26 |

**Com 4.000 caracteres, por tipo:**

| Tipo | Dispositivo | Artigo | Tamanho fixo |
|---|---|---|---|
| literal | 0,800 | 1,000 | 1,000 |
| paráfrase | 0,885 | 0,969 | 0,969 |
| várias normas | 0,817 | 0,967 | 0,802 |
| caso concreto | 0,692 | 0,872 | 0,974 |
| vários saltos | 0,770 | 0,925 | 0,875 |

**Teste pareado no recall com 4.000 caracteres:**

| Comparação (A → B) | Ganhou / perdeu / empatou | Teste do sinal | Diferença média [IC 95%] |
|---|---|---|---|
| dispositivo → artigo | 20 / 5 / 34 | p = 0,004 | +0,148 [+0,066, +0,230] |
| dispositivo → tamanho fixo | 19 / 5 / 35 | p = 0,007 | +0,134 [+0,056, +0,212] |
| tamanho fixo → artigo | 5 / 2 / 52 | p = 0,453 | +0,014 [−0,040, +0,059] |

**Leitura:**
- **Com o mesmo texto entregue, o trecho grande ganha, e a diferença passa do acaso.** O artigo e o tamanho fixo acham cerca de 0,94 dos essenciais em 4.000 caracteres, contra 0,797 do dispositivo. A vantagem não vem de entregar mais texto: vem de o trecho grande carregar o contexto que o pequeno perde.
- **Entre o artigo e o tamanho fixo, não há diferença que passe do acaso** no total. Por tipo, o artigo ganha em várias normas (0,967 contra 0,802) e o fixo no caso concreto (0,974 contra 0,872), mas com 10 a 13 perguntas por tipo isso é sinal, e não conclusão.
- **O custo do trecho grande é a citação.** Só 3,3% dos essenciais achados pelo artigo vêm num trecho que é só ele, e em média o trecho que traz um essencial tem 10,8 dispositivos. Quem cita "art. 176, inciso V" precisa achar o inciso dentro do artigo.

**Correção na saída do `comparar`.** A linha nova saía como "contexto igualado. recall com 4.000": a troca da vírgula do milhar pelo ponto pegava também a vírgula da frase. O número passou a ser formatado à parte, e o teste confere a frase inteira.

## T016: as opcionais, semântica e busca no pequeno com entrega do grande

**A divisão semântica, conferida sem rede antes de gastar.** Os cortes usam os vetores do Gemini por dispositivo do R1.
- 364 trechos, como o artigo, mas bem desiguais: 103 têm um dispositivo só, e o maior tem 47 dispositivos e 8.808 caracteres (mais que o orçamento de 4.000).
- Mediana de 206 caracteres e média de 679.
- 84 trechos cruzam a fronteira entre artigos.

**Indexação** (`r2-semantica`): 364 trechos, 335 textos distintos, 16,9 s, US$ 0,0121 (provedor; o pior caso estimado era US$ 0,0164), com as perguntas copiadas do índice do R1. O orçamento foi a US$ 0,26 de US$ 2,00, e o R2 já gastou US$ 0,040.

**A busca no pequeno com entrega do grande** (`r2-pequeno-grande`) não indexou nada: usa o índice do R1 e entrega o artigo de cada achado.

**Rodadas**, duas de cada; a repetição dá 59 empates e nenhuma lista mudada.

| | Dispositivo | Artigo | Tamanho fixo | Semântica | Pequeno → grande |
|---|---|---|---|---|---|
| Rodada | `…142403-r1-gemini-2` | `…142404-r2-artigo` | `…142406-r2-tamanho-fixo` | `…143219-r2-semantica` | `…143222-r2-pequeno-grande` |
| recall@10 | 0,668 | 0,980 | 0,969 | 0,730 | 0,969 |
| recall@30 | 0,753 | 1,000 | 1,000 | 0,781 | 1,000 |
| recall com 2.000 caracteres | 0,742 | 0,836 | 0,818 | 0,530 | 0,754 |
| recall com **4.000** caracteres | 0,797 | **0,945** | 0,931 | **0,709** | **0,939** |
| recall com 8.000 caracteres | 0,856 | 1,000 | 0,969 | 0,778 | 0,973 |
| trechos em 4.000 (média) | 51,7 | 6,8 | 5,4 | 16,3 | 4,9 |
| citação exata | 100% | 3,3% | 0% | 4,3% | 3,3% |
| sanções nos 30 | 12/39 | 39/39 | 39/39 | 29/39 | 39/39 |

**Teste pareado no recall com 4.000 caracteres:**

| Comparação (A → B) | Ganhou / perdeu / empatou | Teste do sinal | Diferença média [IC 95%] |
|---|---|---|---|
| dispositivo → semântica | 14 / 17 / 28 | p = 0,720 | −0,088 [−0,212, +0,032] |
| dispositivo → pequeno → grande | 21 / 4 / 34 | p = 0,001 | +0,142 [+0,059, +0,226] |
| artigo → pequeno → grande | 3 / 4 / 52 | p = 1,000 | −0,006 [−0,065, +0,056] |
| artigo → semântica | 2 / 19 / 38 | p < 0,001 | −0,236 [−0,350, −0,124] |

**Leitura:**
- **A semântica é a pior divisão com o contexto igualado** (0,709) e perde do artigo com folga. Cortar pela semelhança entre vizinhos gera trechos muito desiguais: os grandes gastam o orçamento sozinhos, e os pequenos perdem o contexto como o dispositivo. A estrutura da lei corta melhor que o vetor.
- **Buscar pelo dispositivo e entregar o artigo empata com o artigo** (0,939 contra 0,945; p = 1,000). O vetor do dispositivo ordena os artigos tão bem quanto o vetor do artigo inteiro. Assim, o mesmo índice por dispositivo do R1 serve para as duas coisas, sem indexar de novo.
- **A citação da busca no pequeno, medida como o trecho entregue, é a do artigo (3,3%).** Mas o sistema sabe qual dispositivo trouxe cada artigo, e essa informação poderia orientar a citação. Isso não foi medido aqui e fica registrado como limitação para o RESULTS.
- **Com 2.000 caracteres, a busca no pequeno fica abaixo do artigo** (0,754 contra 0,836). O artigo de um dispositivo bem colocado pode ser grande e gastar o orçamento menor sozinho.

## T021 · SC-007, os testes sem rede e sem modelo

`unset VIRTUAL_ENV; uv run pytest -p no:cacheprovider` em `experiments/python/rag-trilha`: **345 passed em 2,1 s**, na branch `016-fechamento`.

A trava do `tests/conftest.py` vale para todos os testes:
- troca o `socket.connect` e o `getaddrinfo`, e só deixa passar o loopback;
- esconde o `.env` real e a chave do OpenRouter;
- falha a sessão se `litellm`, `sentence_transformers` ou `torch` forem importados.

Nenhum dos 345 testes chegou à trava, e nenhum dos testes novos do R2 precisou abrir exceção nela. Divisão, cobertura, orçamento de contexto, citação, comparação e tabela são todos testados com vetores e rodadas sintéticos.

## T025 · essenciais achados só por um pedaço (converge)

O converge achou um caso de borda da spec sem medida: "o resultado diz quantos essenciais só foram achados por um pedaço". A `citacao` passou a contar os essenciais achados nos 30 que nenhum dos 30 cobre inteiro, e a rodada ganhou `achados_em_parte` (`{achados, em_parte}`, no total e por tipo).

Rodadas novas pelos índices guardados, sem custo (o orçamento seguiu em US$ 0,26):

| Divisão | Rodada | recall@30 | recall com 4.000 | Essenciais achados nos 30 | Só por um pedaço |
|---|---|---|---|---|---|
| tamanho fixo | `2026-12-24-161329-r2-tamanho-fixo` | 1,000 | 0,931 | 151 | 3 (1 de paráfrase, 2 de várias normas) |
| artigo | `2026-12-24-161330-r2-artigo` | 1,000 | 0,945 | 151 | 0 |
| semântica | `2026-12-24-161330-r2-semantica` | 0,781 | 0,709 | 115 | 0 |

- As métricas de antes ficaram iguais às das rodadas da T013 e da T016.
- O tamanho fixo quase não depende de contar pedaços: só 2% dos achados chegam assim.
