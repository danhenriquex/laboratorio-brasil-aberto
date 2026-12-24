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

Consequência: com trecho por dispositivo, o recall das sanções nesses textos é em parte sorte. O modelo não tem como distinguir a multa do art. 182 da do art. 220, porque o trecho não carrega o artigo; isso é assunto do R2 (trecho com contexto). Para o R1 não comparar ruído entre modelos, a saída é vetorizar cada texto distinto uma vez só e repetir o vetor: o empate fica exato e cai na ordem, igual para todo modelo, e o modelo comercial paga 337 trechos a menos. A decisão ficou com quem estuda, que aprovou a deduplicação (ver "T005 refeita").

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

Os 6 achados têm texto único. **Nenhum dos 22 essenciais de texto repetido é achado**: o problema não é desempate na margem, é que "Penalidade - multa." isolada não se parece com pergunta nenhuma. Isso reforça que as sanções dependem do trecho carregar o artigo (R2), e não do modelo; a deduplicação fica porque torna a medida repetível e barateia os comerciais.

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
