# Quickstart: R4 — Reranker sobre os 30 primeiros

Em `experiments/python/rag-trilha`. O `rag-trilha` lê sozinho o `.env` da raiz do laboratório; a `OPENROUTER_API_KEY` do R1 só é usada pelo `reranquear` dos comerciais.

## 1. O ponto de partida

```bash
uv run rag-trilha rodar r2-pequeno-grande --so-busca
```

Confere 0,754 e 0,939 de recall, 0,936 de MRR e 0,564 de nDCG@10 (SC-002).

## 2. O reranker aberto

```bash
uv run rag-trilha reranquear r4-bge-artigo --ate 3     # mede o tempo de 3 perguntas
uv run rag-trilha reranquear r4-bge-artigo             # retoma e termina
uv run rag-trilha rodar r4-bge-artigo --so-busca
uv run rag-trilha comparar rodadas/<r2-pequeno-grande> rodadas/<r4-bge-artigo>
```

O modelo roda em CPU com 4 threads. Se a projeção passar de 15 minutos, rode em partes com `--ate`, com pausas: a máquina esquentou no S1.

## 3. Os comerciais (com aprovação antes)

```bash
uv run rag-trilha reranquear r4-cohere-artigo --estimar
uv run rag-trilha reranquear r4-cohere-artigo
uv run rag-trilha rodar r4-cohere-artigo --so-busca
```

O mesmo para `r4-cohere-dispositivo`, `r4-voyage-artigo` e `r4-voyage-dispositivo`. Cada `reranquear` mostra a estimativa e para, sem chamar, se ela passar do teto da configuração ou do que resta no orçamento. O gasto vai para o `orcamento.json`, mesmo quando o provedor falha no meio. As notas ficam em `notas/` e não são pagas de novo: com elas completas, o `reranquear` só diz que já estão completas.

## 3a. Os opcionais

```bash
uv run rag-trilha reranquear r4-colbert-artigo --ate 35   # o ColBERT do BGE-M3, na máquina, em duas partes
uv run rag-trilha reranquear r4-colbert-artigo
uv run rag-trilha reranquear r4-voyage-artigo-50 --estimar  # 50 candidatos, com aprovação antes
uv run rag-trilha reranquear r4-voyage-artigo-50
```

Depois, `rodar … --so-busca` em cada uma, como acima.

## 4. Os gêmeos e a tabela

```bash
uv run rag-trilha posicao rodadas/<r2-pequeno-grande> rodadas/<r4-…> --perguntas par-07,cc-10,vs-03   # uma linha por essencial: posição na rodada e na densa
uv run rag-trilha tabela rodadas/<r2-pequeno-grande> rodadas/<r4-…>
uv run rag-trilha resumo
```

## Fim

Nada fica ligado: o modelo aberto sai da memória quando o comando termina, e os comerciais não deixam processo. Confira `orcamento.json`: o R4 fica abaixo de US$ 0,50.
