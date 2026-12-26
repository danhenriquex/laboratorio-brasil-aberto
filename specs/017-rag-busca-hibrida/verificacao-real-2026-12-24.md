# Verificação real do R3 (2026-12-24)

Rodadas na máquina do R0 (Apple M1, 8 GB). Corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`, conjunto versão 1. Nada no R3 chama a rede.

## T004: a régua não mudou

A comparação passou a fazer o teste pareado com 2.000 e com 4.000 caracteres, e a configuração passou a ler o campo `busca`. A densa do pequeno→grande, que é a referência do R3, tem de dar o mesmo que no R2.

- Comando: `rag-trilha rodar r2-pequeno-grande --so-busca`, que lê o índice guardado no R1, sem vetorizar nada.
- Rodada: `2026-12-24-195147-r2-pequeno-grande`, comparada com a do R2, `2026-12-24-143222-r2-pequeno-grande`.
- Gasto: nenhum. O orçamento seguiu em US$ 0,26 de US$ 2,00.

| | R2 | R3, a mesma configuração |
|---|---|---|
| recall com 2.000 caracteres | 0,754 | 0,754 |
| recall com 4.000 caracteres | 0,939 | 0,939 |
| recall@30 | 1,000 | 1,000 |
| sanções nos 30 | 39/39 | 39/39 |
| latência da busca (p50 / p95) | — | 1,5 ms / 1,6 ms |

- As 59 perguntas empatam nos três testes (recall@30, 2.000 e 4.000 caracteres; p = 1,000), e nenhuma lista mudou.
- O `comparar` mostra o de 2.000 antes do de 4.000.

**Achado:** a rodada já grava `latencia_busca_ms` (p50 e p95) desde o R0. O campo `tempo_busca_ms` que o plano previa seria redundante; a esparsa e a híbrida usam o que existe. O modelo de dados, a pesquisa e a T007 foram corrigidos.

**Resultado:** a régua é a mesma. O SC-002 está atendido.

## T009: as duas esparsas, sem custo

**Índices**, montados local, sem modelo nem rede:

| Índice | Trechos | Palavras distintas | Palavras por trecho | Tamanho | Tempo |
|---|---|---|---|---|---|
| `dispositivo--portugues-k1-1.2-b-0.75` | 1.910 | 2.724 | 12,3 | 1.229 KB | 0,41 s |
| `artigo--portugues-k1-1.2-b-0.75` | 364 | 2.724 | 64,6 | 557 KB | 0,41 s |

- O preparo reduz as 4.373 palavras distintas do corpus a 2.724 radicais.
- Preparo: `snowballstemmer` 3.2.1 e a lista de 203 palavras vazias do Postgres. A lista tira "não" e "sem", que mudam o sentido de um texto jurídico; o Postgres faz o mesmo.
- O radical do Snowball junta "multa" e "multas" ("mult"), mas não "infração" e "infrações" ("infraçã" e "infraçõ").

**Rodadas**, duas de cada; a repetição dá as mesmas métricas (SC-003). O orçamento seguiu em US$ 0,26.

| | Densa (T004) | Esparsa no dispositivo | Esparsa no artigo |
|---|---|---|---|
| Rodada | `…195147-r2-pequeno-grande` | `…201744-r3-esparsa-dispositivo` | `…201745-r3-esparsa-artigo` |
| recall com **2.000** caracteres | **0,754** | 0,399 | 0,483 |
| recall com 4.000 caracteres | 0,939 | 0,468 | 0,645 |
| recall@10 | 0,969 | 0,644 | 0,754 |
| recall@30 | 1,000 | 0,802 | 0,825 |
| MRR | — | 0,520 | 0,597 |
| nDCG@10 | 0,564 | 0,332 | 0,380 |
| sanções nos 30 | 39/39 | 26/39 | 28/39 |
| perguntas sem palavra do corpus | — | 0 | 0 |
| latência da busca (p50) | 1,5 ms | 0,8 ms | 0,3 ms |

**Com 2.000 caracteres, por tipo:**

| Tipo | Densa | Esparsa no dispositivo | Esparsa no artigo |
|---|---|---|---|
| literal | 1,000 | 0,900 | 0,900 |
| paráfrase | 0,802 | 0,125 | 0,292 |
| várias normas | 0,583 | 0,350 | 0,533 |
| caso concreto | 0,641 | 0,179 | 0,154 |
| vários saltos | 0,750 | 0,670 | 0,750 |

**Teste pareado com 2.000 caracteres** (com 4.000 ao lado):

| Comparação (A → B) | Ganhou / perdeu / empatou | p | Diferença [IC 95%] | Com 4.000 |
|---|---|---|---|---|
| densa → esparsa no dispositivo | 0 / 26 / 33 | < 0,001 | −0,355 [−0,469, −0,245] | −0,472, 0 / 31 / 28 |
| densa → esparsa no artigo | 2 / 19 / 38 | < 0,001 | −0,271 [−0,390, −0,161] | −0,294, 1 / 21 / 37 |
| esparsa no dispositivo → no artigo | 10 / 3 / 46 | 0,092 | +0,084 [−0,006, +0,177] | +0,178 [+0,090, +0,277], 12 / 0 / 47, p < 0,001 |

**Leitura:**
- **A esparsa sozinha perde da densa com folga**, nas duas unidades, e a diferença passa do acaso. A perda está onde a pergunta não usa as palavras da lei: paráfrase (0,802 → 0,125 e 0,292) e caso concreto (0,641 → 0,179 e 0,154).
- **Nas literais, quase empata** (1,000 → 0,900 com 2.000 caracteres e 1,000 nas duas com 4.000). Nos vários saltos, a esparsa no artigo empata (0,750).
- **A esparsa no artigo ganha da no dispositivo:** com 4.000 caracteres, por 12 a 0 (p < 0,001); com 2.000, por 10 a 3, sem passar do acaso (p = 0,092; o intervalo encosta no zero).
- **Nenhuma pergunta ficou sem palavra do corpus:** o vocabulário do CTB cobre o das perguntas, mesmo nas de caso concreto.

**A esparsa da híbrida: a esparsa no artigo**, a de maior recall com 2.000 caracteres (0,483 contra 0,399), escolhida antes de rodar a híbrida. A esparsa no dispositivo entra só na opcional `r3-hibrida-outra`.

## T012: a híbrida, sem custo

`indexar r3-hibrida` só achou o índice esparso no artigo já montado ("já montado"). As rodadas são `2026-12-25-000741-r3-hibrida` e `-2`; o carimbo é em UTC, por isso o dia 25. As duas repetições têm as mesmas listas nas 69 perguntas; só a latência muda (SC-003). O `orcamento.json` ficou igual, byte a byte (US$ 0,00).

| Medida | Densa (pequeno→grande) | Esparsa no artigo | Híbrida (RRF, k = 60) |
|---|---|---|---|
| recall com 2.000 caracteres | 0,754 | 0,483 | 0,633 |
| recall com 4.000 caracteres | 0,939 | 0,645 | 0,781 |
| recall@10 | 0,969 | 0,754 | 0,831 |
| recall@30 | 1,000 | 0,825 | 0,962 |
| nDCG@10 | 0,564 | 0,380 | 0,491 |
| sanções nos 30 | 39/39 | 28/39 | 37/39 |
| latência da busca (p50 / p95) | 1,5 / 1,6 ms | 0,3 / 0,4 ms | 2,6 / 2,9 ms |

**Com 2.000 caracteres, por tipo:**

| Tipo | Densa | Esparsa no artigo | Híbrida |
|---|---|---|---|
| literal | 1,000 | 0,900 | 1,000 |
| paráfrase | 0,802 | 0,292 | 0,615 |
| várias normas | 0,583 | 0,533 | 0,533 |
| caso concreto | 0,641 | 0,154 | 0,359 |
| vários saltos | 0,750 | 0,750 | 0,750 |

**Teste pareado com 2.000 caracteres** (com 4.000 ao lado):

| Comparação (A → B) | Ganhou / perdeu / empatou | p | Diferença [IC 95%] | Com 4.000 |
|---|---|---|---|---|
| densa → híbrida | 2 / 9 / 48 | 0,065 | −0,121 [−0,223, −0,028] | −0,158 [−0,257, −0,071], 2 / 13 / 44, p = 0,007 |
| esparsa no artigo → híbrida | 11 / 1 / 47 | 0,006 | +0,150 [+0,065, +0,243] | +0,136 [+0,065, +0,215], 12 / 0 / 47, p < 0,001 |

**Leitura:**
- **A híbrida perde da densa.** Com 2.000 caracteres, por 9 a 2; o sinal não passa do acaso (p = 0,065), mas o intervalo da diferença não toca o zero. Com 4.000, por 13 a 2, e aí passa do acaso (p = 0,007). Até o recall@30 cai (1,000 → 0,962: 3 perguntas perdem um essencial dos 30), e 2 sanções saem dos 30.
- **A perda está onde a esparsa é fraca:** paráfrase (0,802 → 0,615) e caso concreto (0,641 → 0,359). Nas literais e nos vários saltos, a híbrida empata com a densa.
- **A híbrida ganha da esparsa** com folga (11 a 1 com 2.000 caracteres, p = 0,006). Ela fica entre as duas, mais perto da densa.
- **Por quê:** a RRF dá o mesmo peso às duas listas. Ela ajuda quando as duas acertam perto e erram em perguntas diferentes. Aqui a esparsa quase nunca acerta onde a densa erra: na T009 ganhou da densa em só 2 perguntas e perdeu em 19. Então o que ela traz para o topo é, na maioria, artigo que a densa tinha deixado para trás com razão. Isso empurra para baixo artigos que a densa punha no topo (ver "Perguntas cuja lista mudou" no `comparar`: até nas literais entram e saem 5 a 20 artigos dos 30).
- **Custo de tempo:** a híbrida faz as duas buscas e a fusão, 2,6 ms no p50 contra 1,5 ms da densa; continua desprezível perto da vetorização da pergunta (≈ 630 ms).

## T013: as opcionais (a outra esparsa e o k), sem custo

Rodadas, cada uma repetida com as mesmas listas nas 69 perguntas (só a latência muda):
- `2026-12-26-131435-r3-hibrida-outra` e `-131436`;
- `2026-12-26-131437-r3-hibrida-k10` e `-131438`;
- `2026-12-26-131438-r3-hibrida-k100` e `-131439`.

O índice esparso no dispositivo já existia, e o `orcamento.json` ficou igual, byte a byte.

| Medida | Densa | Híbrida (artigo, k 60) | Outra esparsa (dispositivo, k 60) | k 10 | k 100 |
|---|---|---|---|---|---|
| recall com 2.000 caracteres | **0,754** | 0,633 | 0,556 | 0,658 | 0,633 |
| recall com 4.000 caracteres | **0,939** | 0,781 | 0,694 | 0,871 | 0,781 |
| recall@10 | 0,969 | 0,831 | 0,870 | **0,975** | 0,831 |
| recall@30 | **1,000** | 0,962 | 0,962 | 0,996 | 0,951 |
| sanções nos 30 | **39/39** | 37/39 | 37/39 | **39/39** | 36/39 |
| latência da busca (p50) | 1,5 ms | 2,6 ms | 4,1 ms | 3,2 ms | 3,0 ms |

**Com 2.000 caracteres, por tipo:**

| Tipo | Densa | Híbrida (k 60) | Outra esparsa | k 10 | k 100 |
|---|---|---|---|---|---|
| literal | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 |
| paráfrase | 0,802 | 0,615 | 0,469 | 0,615 | 0,615 |
| várias normas | 0,583 | 0,533 | 0,483 | 0,583 | 0,533 |
| caso concreto | 0,641 | 0,359 | 0,231 | 0,436 | 0,359 |
| vários saltos | 0,750 | 0,750 | 0,750 | 0,750 | 0,750 |

**Teste pareado com 2.000 caracteres** (com 4.000 ao lado):

| Comparação (A → B) | Ganhou / perdeu / empatou | p | Diferença [IC 95%] | Com 4.000 |
|---|---|---|---|---|
| híbrida → outra esparsa | 0 / 6 / 53 | 0,031 | −0,076 [−0,144, −0,023] | −0,088 [−0,161, −0,028], 0 / 7 / 52, p = 0,016 |
| híbrida → k 10 | 2 / 0 / 57 | 0,500 | +0,025 [+0,000, +0,068] | +0,090 [+0,023, +0,169], 6 / 1 / 52, p = 0,125 |
| híbrida → k 100 | 0 / 0 / 59 | 1,000 | +0,000 | +0,000, 0 / 0 / 59 |
| densa → outra esparsa | 0 / 14 / 45 | < 0,001 | −0,198 [−0,299, −0,107] | −0,246, 1 / 18 / 40, p < 0,001 |
| densa → k 10 | 3 / 8 / 48 | 0,227 | −0,096 [−0,195, −0,006] | −0,068 [−0,133, −0,017], 1 / 8 / 50, p = 0,039 |
| densa → k 100 | 2 / 9 / 48 | 0,065 | −0,121 [−0,223, −0,028] | −0,158, 2 / 13 / 44, p = 0,007 |

**Leitura:**
- **Nenhuma variação ganha da densa.** Mesmo a melhor (k 10) fica abaixo dela: com 2.000 caracteres, por 8 a 3, sem passar do acaso, mas com o intervalo abaixo de zero; com 4.000, por 8 a 1 (p = 0,039).
- **A outra esparsa piora a híbrida** (0 a 6 com 2.000 caracteres, p = 0,031), como a T009 previa: a esparsa no dispositivo é a mais fraca das duas.
- **O k mexe, e para o lado de dar mais peso ao topo de cada lista.** Com k 100, nada muda nos 2.000 caracteres. Com k 10, a híbrida melhora: o recall@10 sobe de 0,831 para 0,975, e com 4.000 caracteres o recall vai de 0,781 para 0,871 (o intervalo não toca o zero, o sinal não passa do acaso). As sanções voltam para 39/39.
- **Por quê:** com k grande, a nota de quem está no meio das duas listas (por exemplo, 20º nas duas: 2/80 = 0,025) passa a de quem está em 1º em só uma (1/61 ≈ 0,016). O artigo que a densa punha no topo e a esparsa não achava desce, e sobe um artigo morno nas duas. Com k 10, o 1º de uma lista (1/11 ≈ 0,091) volta a valer mais que o 20º nas duas (2/30 ≈ 0,067), e o topo da densa se segura.
- **A principal continua com k 60**, como manda a spec. O k 10 foi medido no mesmo conjunto, então escolhê-lo agora seria ajustar no conjunto.

## T018: o artigo citado na pergunta, com 2.000 caracteres

**A conta** (research R8), feita só com as rodadas guardadas:
- **Perguntas:** as que citam "art. N" no texto, que são as 10 literais e 7 de vários saltos (vs-01, vs-05 a vs-10). São 17 perguntas e 23 citações, porque 6 das de vários saltos citam dois artigos.
- **Números com letra:** "312-A" vira `art312-1`, como no corpus.
- **O que conta como entregue:** o artigo citado tem de estar entre os primeiros `orcamento["2000"]["trechos"]` da lista `devolvidos` da pergunta, ou seja, entre os artigos que cabem em 2.000 caracteres.

| Busca | Perguntas com todos os citados entregues | Citações entregues | Literais | Vários saltos |
|---|---|---|---|---|
| densa (`195147`) | **15/17** | **20/23** | 10/10 | 5/7 |
| esparsa no dispositivo (`201744`) | 13/17 | 18/23 | 9/10 | 4/7 |
| esparsa no artigo (`201745`) | 14/17 | 19/23 | 9/10 | 5/7 |
| híbrida, k 60 (`000741`) | **15/17** | **20/23** | 10/10 | 5/7 |
| híbrida com a outra esparsa, k 10 e k 100 (T013) | **15/17** | **20/23** | 10/10 | 5/7 |

**Onde cada uma perde** (posição do artigo citado na lista; "cabem" é quantos artigos cabem em 2.000 caracteres):
- **lit-07 (art. 302):** a esparsa no dispositivo põe o artigo em 4º, e só cabem 3. A no artigo põe em 2º e entrega.
- **lit-05 (art. 40):** a esparsa no artigo põe o art. 40 em 2º, e só cabe 1 (o art. 40 tem 1.500 caracteres).
- **vs-05 (art. 303 e 302):** a esparsa no dispositivo põe o art. 302 em 3º, e só cabem 2; as outras o põem em 2º e entregam.
- **lit-01 (art. 305):** as duas esparsas põem em 2º, e cabem de 3 a 4; entrega.
- **vs-07 (art. 293):** ninguém entrega. A densa põe o art. 293 em 12º, a esparsa no dispositivo em 24º, a no artigo em 18º e a híbrida em 8º a 14º. O número aparece no texto do artigo ("Art. 293.") e o preparo o mantém, mas só uma vez e só em 3 trechos. As palavras comuns da pergunta ("prazo", "parágrafo") somam mais nota nos artigos longos.
- **vs-08 (art. 261 e 162):** ninguém entrega nada. O art. 261, que todas põem em 1º, tem 3.143 caracteres e não cabe em 2.000. Como a régua não corta trecho, nada é entregue.

**Leitura:**
- **A esparsa não brilha no artigo citado.** Ela fica abaixo da densa (19/23 e 18/23 contra 20/23).
- **A densa já acha o artigo citado em 1º em todas as literais.** O Gemini Embedding 2 aprende o "art. 305" do próprio texto, e não sobra o que a esparsa salvar.
- **A híbrida empata com a densa aqui.** Nas literais, os dois topos concordam, e a fusão não estraga.
- **As duas perdas que sobram não são da busca.** Na vs-08, o artigo não cabe no orçamento. Na vs-07, o artigo citado é secundário na pergunta, e nenhuma das buscas o põe no topo.

## T021: os testes sem rede e sem modelo (SC-007), em 2026-12-26

- **Suíte inteira:** `unset VIRTUAL_ENV; uv run pytest -p no:cacheprovider` deu 415 testes passando em 2,7 s, com saída 0. Os testes do R3 (esparsa, fusão, busca na configuração, resumo, rodada híbrida, tabela e comparação) são 84 deles.
- **A trava de rede do `conftest.py` do R0 vale para todos:** um teste descartável que pede `socket.getaddrinfo("openrouter.ai", 443)` recebeu "rede externa bloqueada nos testes". O arquivo foi apagado em seguida.
- **Nenhum modelo real foi carregado:** o `pytest_sessionfinish` encerra com saída 1 se `litellm`, `sentence_transformers` ou `torch` estiverem em `sys.modules`, e a sessão terminou com 0. O BM25 e a RRF são NumPy e Python puros, e o `snowballstemmer` não abre rede.
