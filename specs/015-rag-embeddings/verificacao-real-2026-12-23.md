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

Texto igual deveria dar vetor igual, empate exato e desempate pela ordem na lei. Mas os vetores variam cerca de 1e-6 conforme o lote em que o trecho caiu (o preenchimento do lote muda a conta na GPU), e esse ruído decide qual das 75 "Penalidade - multa." entra nos 30. São justamente os `_dpg` das sanções, cujo recall o R1 mede à parte (T007).

Consequência: com trecho por dispositivo, o recall das sanções nesses textos é em parte sorte. O modelo não tem como distinguir a multa do art. 182 da do art. 220, porque o trecho não carrega o artigo; isso é assunto do R2 (trecho com contexto). Para o R1 não comparar ruído entre modelos, a saída é vetorizar cada texto distinto uma vez só e repetir o vetor: o empate fica exato e cai na ordem, igual para todo modelo, e o modelo comercial paga 337 trechos a menos. A decisão ficou com quem estuda (ver abaixo).

## Medidas do índice do BGE-M3

`indices/BAAI--bge-m3.json`, da indexação repetida (`--refazer`):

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
- **Pico de memória:** o valor é o RSS do processo. No Mac com MPS, a memória da GPU é a mesma da CPU, mas nem toda ela aparece no RSS. Os pesos em fp32 têm cerca de 2,2 GB, mais do que o pico medido. Por isso o pico serve para comparar modelos na mesma máquina, não como necessidade absoluta de memória.
