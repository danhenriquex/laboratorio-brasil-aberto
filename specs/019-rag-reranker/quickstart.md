# Quickstart: R4 — Reranker sobre os 30 primeiros

Em `experiments/python/rag-trilha`, com o `.env` da raiz do laboratório (a `OPENROUTER_API_KEY` do R1) carregado só para os comerciais.

## 1. O ponto de partida

```bash
uv run rag-trilha rodar r2-pequeno-grande --so-busca
```

Confere 0,754 e 0,939 de recall, 0,936 de MRR e 0,565 de nDCG@10 (SC-002).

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

O mesmo para `r4-cohere-dispositivo`, `r4-voyage-artigo` e `r4-voyage-dispositivo`. Cada `reranquear` mostra a estimativa e para se ela passar do teto. As notas ficam em `notas/` e não são pagas de novo.

## 4. Os gêmeos e a tabela

```bash
uv run rag-trilha posicao rodadas/<r2-pequeno-grande> rodadas/<r4-…> --perguntas par-07,cc-10,vs-03
uv run rag-trilha tabela rodadas/<r2-pequeno-grande> rodadas/<r4-…>
uv run rag-trilha resumo
```

## Fim

Nada fica ligado: o modelo aberto sai da memória quando o comando termina, e os comerciais não deixam processo. Confira `orcamento.json`: o R4 fica abaixo de US$ 0,50.
