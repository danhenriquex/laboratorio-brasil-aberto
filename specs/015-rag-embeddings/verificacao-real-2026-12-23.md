# Verificação real do R1 — 2026-12-23

## T005: a régua não mudou

Configuração `r1-bge-m3`: a busca do `r0-ponto-de-partida` (BAAI/bge-m3, texto puro, busca densa exata, k=30), agora pelo índice guardado. Sem custo: modelo local.

```
uv run rag-trilha indexar r1-bge-m3            # primeira vez
uv run rag-trilha indexar r1-bge-m3 --refazer  # repetida, ver "Latência" abaixo
uv run rag-trilha rodar r1-bge-m3 --so-busca   # duas vezes
uv run rag-trilha comparar rodadas/2026-12-23-191149-r0-ponto-de-partida rodadas/2026-12-23-213719-r1-bge-m3
```

| Rodada | recall@5 | recall@10 | recall@30 | MRR | nDCG@10 | caso concreto recall@30 |
|---|---|---|---|---|---|---|
| `2026-12-23-191149-r0-ponto-de-partida` (R0) | 0,340 | 0,392 | 0,474 | 0,402 | 0,314 | 0,205 |
| `2026-12-23-213719-r1-bge-m3` | 0,340 | 0,392 | 0,474 | 0,402 | 0,314 | 0,205 |
| `2026-12-23-213720-r1-bge-m3` | 0,340 | 0,392 | 0,474 | 0,402 | 0,314 | 0,205 |

Contra o R0: **59 empates** no recall@30 e no recall@10, nenhum ganho nem perda, os mesmos valores por tipo. As duas rodadas do R1 são idênticas entre si. A rodada não vetoriza nada: a latência da busca caiu para p50 0,2 ms, p95 0,4 ms, porque o tempo de vetorizar a pergunta agora está no índice.

### Achado: textos repetidos desempatam pelo ruído, não pela ordem

16 das 69 listas mudaram na cauda, sem mudar nenhuma métrica. A maior diferença de score entre o R0 e o R1 foi de 1e-6. **Todas** as trocas foram entre trechos de texto idêntico:

- o corpus tem 371 trechos com texto repetido, em 34 textos distintos;
- os mais comuns: "Penalidade - multa." (75 vezes), "Infração - gravíssima;" (50), "Infração - média;" (49) e "Penalidade - multa;" (47).

Texto igual deveria dar vetor igual, empate exato e desempate pela ordem na lei. Mas os vetores variam cerca de 1e-6 conforme o lote em que o trecho caiu (o modelo roda na CPU, `device="cpu"`; o preenchimento até o maior texto do lote muda o formato das matrizes e a ordem das somas em ponto flutuante), e esse ruído decide qual das 75 "Penalidade - multa." entra nos 30. São justamente os `_dpg` das sanções, cujo recall o R1 mede à parte (T007).

Consequência: com trecho por dispositivo, o recall das sanções nesses textos é em parte sorte. O modelo não tem como distinguir a multa do art. 182 da do art. 220, porque o trecho não carrega o artigo; isso é assunto do R2 (trecho com contexto). Para o R1 não comparar ruído entre modelos, a saída é vetorizar cada texto distinto uma vez só e repetir o vetor: o empate fica exato e cai na ordem, igual para todo modelo, e o modelo comercial deixa de pagar 337 trechos (curtos: 3,6% dos caracteres). A decisão ficou com quem estuda, que aprovou a deduplicação (ver "T005 refeita").

## T005 refeita, com cada texto vetorizado uma vez só

**Hipótese de quem estuda:** com o empate decidido pela ordem da lei, o recall das sanções do BGE-M3 (6 de 39) **sobe um pouco**.

O índice passou a vetorizar 1573 textos distintos em vez de 1910 trechos e a repetir o vetor nos iguais (`textos_distintos` no `indice.json`). Refeito com `indexar r1-bge-m3 --refazer`, com duas rodadas `2026-12-23-215520-r1-bge-m3` e `2026-12-23-215521-r1-bge-m3`.

| | R0 | R1 antes | R1 com textos distintos |
|---|---|---|---|
| recall@30 | 0,474 | 0,474 | 0,474 |
| caso concreto recall@30 | 0,205 | 0,205 | 0,205 |
| Sanções (essenciais `_dpg` nos 30) | 6/39 | 6/39 | 6/39 |
| Demais essenciais nos 30 | 57/112 | 57/112 | 57/112 |
| Listas diferentes do R0 | — | 16 | 3 (`fora-09`, `cc-07`, `crime-culposo-morte`), sem mudar nenhum essencial |

As duas rodadas com textos distintos são idênticas lista a lista: o desempate não depende mais do lote.

**A hipótese não se confirmou: as sanções ficaram em 6 de 39.** O desempate só mexe em quem está na borda da posição 30, e os essenciais de sanção estão longe dela. Com a busca inteira, eles ficam assim:

| Posição no ranking | Essenciais de sanção | Com texto repetido |
|---|---|---|
| 1 a 30 | 6 | 0 |
| 31 a 100 | 6 | 5 |
| 101 a 300 | 7 | 2 |
| além de 300 | 20 | 15 |

Os 6 achados têm texto único. **Nenhum dos 22 essenciais de texto repetido é achado**: o problema não é desempate na margem, é que "Penalidade - multa." isolada não se parece com pergunta nenhuma. Isso reforça que as sanções dependem do trecho carregar o artigo (R2), e não do modelo; a deduplicação fica porque torna a medida repetível (a economia nos comerciais é de só 3,6% dos caracteres).

## Medidas do índice do BGE-M3

`indices/BAAI--bge-m3.json`. Os valores abaixo são da primeira indexação repetida (`--refazer`, antes da deduplicação). Com textos distintos: 1573 textos vetorizados, 108 s, pico de 1,49 GB e latência da pergunta com p50 de 119 ms e p95 de 155 ms.

| Medida | Valor |
|---|---|
| Trechos | 1910 |
| Dimensão | 1024 |
| Vetores dos trechos (`trechos.npz`) | 8,5 MB |
| Tempo (trechos + 69 perguntas) | 111 s (178 s na primeira) |
| Modelo em disco (arquivos do cache do Hugging Face) | 4,56 GB |
| Pico de memória do processo (RSS) | 1,56 GB |
| Trechos cortados no limite de 512 tokens | 0 |
| Latência de vetorizar uma pergunta | p50 121 ms, p95 145 ms |
| Custo | nenhum |

### Latência

- **Primeira indexação:** a latência saiu com p50 123 ms e p95 2.227 ms. Ela foi medida logo depois do lote grande dos trechos, com a máquina carregada.
- **Medição à parte:** num processo separado, com as 69 perguntas, deu p95 234 ms na primeira passada e 143 ms na segunda.
- **Indexação repetida:** deu p95 145 ms, e esse é o valor guardado.

Conclusão: a cauda é sensível à carga da máquina. Comparar a latência entre modelos pede rodar a indexação de cada um nas mesmas condições.

### Duas correções nas medidas

- **Tamanho do modelo:** a primeira indexação mostrou "modelo 0 MB". No cache novo do Hugging Face, a pasta do modelo só tem links para uma pasta `blobs` compartilhada, e a medida descartava links. Agora a medida segue os links do `snapshots/` e conta cada arquivo uma vez só.
- **Pico de memória:** o valor é o RSS máximo do processo (`getrusage`). O modelo roda na CPU, e os pesos em fp32 têm cerca de 2,2 GB, mais do que o pico medido de 1,5 GB. Não verifiquei a causa; uma possibilidade é o macOS deixar fora do RSS parte das páginas do arquivo de pesos mapeado em memória. Por isso o pico serve para comparar modelos na mesma máquina, não como a memória de que o modelo precisa. (Uma versão anterior deste registro atribuía o ruído e a memória à GPU por engano: o adaptador usa `device="cpu"`.)

## T007: a rodada com as sanções separadas

A rodada `2026-12-24-020830-r1-bge-m3` (o mesmo índice, depois da T007) grava `metricas.total.sancoes` e `metricas.total.outros`:

- sanções nos 30: 6 de 39 (0,154);
- demais essenciais nos 30: 57 de 112 (0,509).

São os números que o research R8 contou à mão no R0. Essa é a rodada de referência do BGE-M3 para a T009. O `comparar` contra o R0 agora mostra o teste do sinal (0 ganhos, 0 perdas, 59 empates; p = 1,000) e o intervalo da diferença média ([+0,000, +0,000]). As rodadas anteriores à T007 aparecem com as sanções como "—".

## T009: os modelos abertos

**Hipótese de quem estuda, antes da medição:** o Arctic Embed L v2.0 ganha um pouco do BGE-M3.

Sem custo: os três modelos rodam na CPU da máquina, e o orçamento continua em US$ 0,19 de US$ 2,00, sem lançamento novo.

### Busca

Referência: `2026-12-24-020830-r1-bge-m3`. Rodadas: e5 `2026-12-24-021832-r1-e5-large` e Arctic `2026-12-24-022248-r1-arctic-l-v2`.

| recall@30 | BGE-M3 | e5-large | Arctic L v2.0 |
|---|---|---|---|
| total (59) | 0,474 | 0,468 | **0,557** |
| literal (10) | 0,600 | 0,483 | 0,583 |
| paráfrase (16) | 0,542 | 0,505 | **0,688** |
| várias normas (10) | 0,517 | 0,508 | 0,550 |
| caso concreto (13) | 0,205 | 0,244 | 0,256 |
| vários saltos (10) | 0,545 | 0,645 | **0,720** |
| recall@10 | 0,392 | 0,412 | 0,469 |
| nDCG@10 | 0,314 | 0,371 | 0,399 |
| MRR | 0,402 | 0,501 | 0,523 |
| sanções nos 30 | 6/39 | 4/39 | 4/39 |
| demais essenciais nos 30 | 57/112 | 60/112 | **71/112** |

| Comparação (recall@30, B − A) | ganhou / perdeu / empatou | teste do sinal | diferença média [IC 95%] |
|---|---|---|---|
| BGE-M3 → e5 | 13 / 11 / 35 | p = 0,839, não passa do acaso | −0,006 [−0,099, +0,085] |
| BGE-M3 → Arctic | 13 / 2 / 44 | **p = 0,007, passa do acaso** | **+0,083 [+0,028, +0,143]** |
| e5 → Arctic | 13 / 6 / 40 | p = 0,167, não passa do acaso | +0,089 [+0,013, +0,174] |

### O que a medição diz

- **A hipótese de quem estuda se confirmou:** o Arctic ganha do BGE-M3, e passa do acaso. Foi mais que "um pouco": +8,3 pontos de recall@30, com intervalo de +2,8 a +14,3. O ganho vem da paráfrase (5 ganhos, nenhuma perda) e dos vários saltos (3 e 0). No literal, empata.
- **O e5 empata com o BGE-M3 no recall@30, mas ordena melhor:** o nDCG@10 sobe de 0,314 para 0,371 e o MRR de 0,402 para 0,501. Ele acha os mesmos dispositivos e põe mais deles no topo.
- **As sanções não melhoram com modelo nenhum:** 6/39 no BGE-M3 e 4/39 nos outros dois. O ganho do Arctic está todo nos demais essenciais (57 → 71 de 112). Isso confirma o achado da T005: as sanções dependem do trecho (R2), não do modelo.
- **e5 → Arctic, onde os dois testes discordam:** o teste do sinal não passa do acaso (13 contra 6, p = 0,167), mas o intervalo do bootstrap não chega a zero. O sinal só conta quem ganhou. O bootstrap pesa o tamanho de cada mudança, e os ganhos do Arctic sobre o e5 são maiores que as perdas. Com 59 perguntas, a leitura honesta é "provavelmente melhor, sem prova forte".
- **Contra a hipótese registrada do R1:**
  - o melhor modelo ficaria entre 0,49 e 0,53, e o Arctic passou da faixa com 0,557;
  - nenhum passaria de 0,60, e nenhum passou;
  - o caso concreto ficaria abaixo de 0,25, e o Arctic chegou a 0,256, no limite: são 13 perguntas, com 3 ganhos e 1 perda.

### Custo de cada modelo

| Medida | BGE-M3 | e5-large | Arctic L v2.0 |
|---|---|---|---|
| Dimensão | 1024 | 1024 | 1024 |
| Vetores dos trechos | 8,5 MB | 8,5 MB | 8,5 MB |
| Modelo em disco (arquivos baixados) | 4,56 GB | 2,26 GB | 2,29 GB |
| Tempo de indexação, com o modelo já baixado | 108 s | 98 s | 205 s |
| Tempo da primeira vez, com o download | — | 181 s | 250 s |
| Pico de memória (RSS) | 1,49 GB | 1,65 GB | 1,46 GB |
| Trechos cortados (limite de 512 tokens) | 0 | 0 | 0 |
| Latência da pergunta, p50 / p95 | 119 / 155 ms | 124 / 140 ms | 139 / 275 ms |
| Custo | nenhum | nenhum | nenhum |

- **Tempo e download:** o `tempo_s` inclui o carregamento do modelo, que acontece na primeira vetorização. Por isso o e5 e o Arctic foram refeitos com `--refazer` depois do download. Os índices refeitos deram as mesmas listas: 0 mudanças nas rodadas `2026-12-24-023411-r1-e5-large` e `2026-12-24-023413-r1-arctic-l-v2`.
- **Latência:** o p95 do Arctic oscilou entre 168 ms e 275 ms de uma indexação para a outra, com a máquina carregada. O p50 é a medida estável.
- **Tamanho do BGE-M3:** o repositório dele baixa mais arquivos do que os outros dois. Não verifiquei quais.

### SC-002 e SC-003

- **SC-002, rodadas repetíveis:** as duas rodadas de cada modelo são idênticas lista a lista, e as do e5 e do Arctic também batem com as do índice refeito.
- **SC-003, viabilidade:** nenhum modelo passou de 30 minutos nem de 2 GB de memória, então nenhum é inviável.

## T013: aprovação dos comerciais

Em 2026-12-24, quem estuda aprovou os três comerciais pelo OpenRouter, com o pior caso de US$ 0,036 somados:

| Modelo | Preço por milhão de tokens | Pior caso da indexação |
|---|---|---|
| `openai/text-embedding-3-large` | US$ 0,13 | US$ 0,0105 |
| `google/gemini-embedding-2` | US$ 0,20 | US$ 0,0162 |
| `mongodb/voyage-4-large` | US$ 0,12 | US$ 0,0097 |

Os preços foram reconferidos no catálogo público (`/api/v1/embeddings/models`) na mesma data. O catálogo não lista `supported_parameters` para nenhum dos três, então pergunta e trecho vão como texto puro.

**Hipótese mantida por quem estuda, já sabendo do Arctic (0,557):** o comercial ganha pouco.

## T014: os comerciais

### Gasto

| | Gasto (fonte "provedor") | Tokens de entrada | Pior caso estimado |
|---|---|---|---|
| Prova da trava (`r1-prova-da-trava`, teto US$ 0,00001) | US$ 0, sem chamada: índice `incompleto` antes do primeiro lote, saída 3, sem lançamento | — | — |
| OpenAI 3-large | US$ 0,0091 | 69.946 | US$ 0,0105 |
| Gemini Embedding 2 | US$ 0,0117 | 58.508 | US$ 0,0162 |
| Voyage 4 large | US$ 0,0083 | 69.576 | US$ 0,0097 |
| **R1 inteiro** | **US$ 0,029** | | limite de US$ 0,50 (SC-004) |

- O `usage.cost` veio nos três.
- O orçamento total foi de US$ 0,19 para US$ 0,22 de US$ 2,00.
- O Gemini conta menos tokens para o mesmo texto (58 mil contra 70 mil), porque o tokenizador é outro.

### Busca

| recall@30 | BGE-M3 | Arctic | OpenAI 3-large | Gemini 2 | Voyage 4 large |
|---|---|---|---|---|---|
| total (59) | 0,474 | 0,557 | 0,607 | **0,753** | 0,737 |
| literal (10) | 0,600 | 0,583 | 0,600 | 0,750 | **0,833** |
| paráfrase (16) | 0,542 | 0,688 | 0,833 | 0,839 | **0,885** |
| várias normas (10) | 0,517 | 0,550 | 0,630 | **0,817** | 0,605 |
| caso concreto (13) | 0,205 | 0,256 | 0,385 | 0,551 | **0,577** |
| vários saltos (10) | 0,545 | 0,720 | 0,520 | **0,820** | 0,745 |
| recall@10 | 0,392 | 0,469 | 0,498 | **0,668** | 0,625 |
| nDCG@10 | 0,314 | 0,399 | 0,406 | **0,566** | 0,514 |
| MRR | 0,402 | 0,523 | 0,537 | **0,722** | 0,665 |
| sanções nos 30 | 6/39 | 4/39 | 12/39 | 12/39 | 9/39 |
| demais essenciais nos 30 | 57/112 | 71/112 | 73/112 | **93/112** | **93/112** |

| Comparação (recall@30, B − A) | ganhou / perdeu / empatou | teste do sinal | diferença média [IC 95%] |
|---|---|---|---|
| BGE-M3 → OpenAI | 15 / 4 / 40 | p = 0,019, passa | +0,134 [+0,052, +0,219] |
| BGE-M3 → Gemini | 30 / 0 / 29 | p < 0,001, passa | +0,280 [+0,198, +0,364] |
| BGE-M3 → Voyage | 28 / 1 / 30 | p < 0,001, passa | +0,264 [+0,182, +0,348] |
| Arctic → OpenAI | 13 / 7 / 39 | p = 0,263, não passa | +0,050 [−0,034, +0,134] |
| Arctic → Gemini | 21 / 1 / 37 | p < 0,001, passa | +0,196 [+0,116, +0,282] |
| Arctic → Voyage | 19 / 1 / 39 | p < 0,001, passa | +0,180 [+0,107, +0,258] |

As duas rodadas de cada comercial são idênticas lista a lista (SC-002). As rodadas são, nesta ordem:

- OpenAI: `2026-12-24-025225` e `-025227-r1-openai-3-large`;
- Gemini: `2026-12-24-025228` e `-025230-r1-gemini-2`;
- Voyage: `2026-12-24-025231` e `-025233-r1-voyage-4-large`.

### Custo de cada comercial

| Medida | OpenAI 3-large | Gemini 2 | Voyage 4 large |
|---|---|---|---|
| Dimensão | 3072 | 3072 | 1024 |
| Vetores dos trechos | 24 MB | 24 MB | 9 MB |
| Tempo de indexação | 87 s | 111 s | 76 s |
| Latência da pergunta, p50 / p95 (pela rede) | 593 / 740 ms | 629 / 804 ms | 574 / 656 ms |
| Custo por mil perguntas | US$ 0,0033 | US$ 0,0045 | US$ 0,0031 |

Vetorizar a pergunta leva cerca de 600 ms pela rede, contra cerca de 120 ms nos abertos na CPU local. A busca em si continua abaixo de 1 ms.

### O que a medição diz

- **A hipótese de quem estuda não se confirmou: o comercial ganhou muito.** O Gemini e a Voyage passam o BGE-M3 em 26 a 28 pontos de recall@30, com quase nenhuma perda (30 a 0 e 28 a 1), e o Arctic em 18 a 20. Só a OpenAI fica na faixa do "ganha pouco" contra o Arctic: +0,05, sem passar do acaso.
- **O caso concreto melhorou muito antes do R5:** de 0,205 para 0,551 no Gemini e 0,577 na Voyage. A hipótese registrada (caso concreto só melhora no R5, abaixo de 0,25 no R1) também não se confirmou.
- **A faixa da hipótese do R1 foi superada:** previa o melhor modelo entre 0,49 e 0,53 e nenhum acima de 0,60. O Gemini chegou a 0,753, perto do teto teórico de 0,781 que quem estuda calculou com as sanções de texto idêntico.
- **Correção do que a T009 concluiu sobre as sanções.** A T009 disse que as sanções não melhoravam com modelo nenhum. Isso vale para as **22 de texto repetido** ("Penalidade - multa." e semelhantes): os comerciais acham no máximo 2 delas, e o BGE-M3 nenhuma. Já as **17 de texto único** sobem de 6 (BGE-M3) para 11 (OpenAI), 10 (Gemini) e 8 (Voyage). O trecho com contexto (R2) continua sendo a saída para as repetidas, e o modelo ajuda nas únicas.
- **Tipo de entrada:** pelo OpenRouter, nenhum dos três recebeu a marca de pergunta ou documento. Mesmo assim lideram, então a falta não impediu o ganho. Quanto ela custou fica sem medida, porque exigiria a API de cada provedor.
- **Para o produto:** a escolha agora é entre qualidade e dependência. O Gemini ou a Voyage dão cerca de +0,2 de recall@30 sobre o melhor aberto, por cerca de US$ 0,003 a US$ 0,005 por mil perguntas, uma chamada externa em cada consulta e cerca de 0,5 s a mais. O Arctic roda local, sem custo por consulta. Essa decisão é da US3 e do produto, não desta medição.

A chave não aparece em nenhum arquivo gravado: índices, rodadas, `orcamento.json`, vetores e specs (0 arquivos com ela).

## T019: testes sem rede (SC-007)

`uv run pytest` passou com 246 testes em 1,5 s, com estas travas do `conftest.py`:

- a rede externa bloqueada no `socket`;
- o `.env` real fora do alcance;
- a sessão falha se `litellm`, `sentence_transformers` ou `torch` forem importados.

O OpenRouter só aparece simulado, com o `respx`, em três arquivos de teste.

## Convergência (T023 e T024)

- **FR-007:** a rodada passou a registrar em `rodada.indice` a latência da pergunta e o custo por mil perguntas do índice que usou. As rodadas gravadas antes disso não foram reescritas; os mesmos números estão nos `indices/<modelo>.json`.
- **FR-006 nos comerciais:** a configuração ganhou `limite_tokens`, com o `context_length` do catálogo: 8192 na OpenAI e no Gemini e 32.000 na Voyage. A indexação conta os textos que passariam do limite no pior caso (caracteres ÷ 3). Os três índices comerciais já gravados não foram refeitos, para não gastar de novo, e ficam com esses campos nulos. O maior trecho tem 627 caracteres, cerca de 209 tokens no pior caso, então nenhum chegaria perto do limite.
