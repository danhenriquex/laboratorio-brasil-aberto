# Quickstart: S1 — Onde guardar os vetores

Os comandos rodam em `experiments/python/rag-trilha`. Nada no S1 chama a rede externa nem gasta. Os bancos leem os vetores do Gemini Embedding 2 por dispositivo, montados no R1 (`dados/vetores/`). Um banco ligado por vez, e cada um desligado no fim:

```bash
docker compose -f bancos/compose.yaml --profile <banco> down -v
rm -rf dados/bancos/<banco>    # o volume é uma pasta do projeto: o down -v não a apaga
```

## 1. A régua: a exata do pgvector

```bash
docker compose -f bancos/compose.yaml --profile pgvector up -d --wait
uv run rag-trilha indexar s1-pgvector-exato
uv run rag-trilha rodar s1-pgvector-exato --so-busca
```

Deve dar 0,754 com 2.000 caracteres e 0,939 com 4.000, como a densa do R3, e vizinhos em comum 1,000 (SC-002).

## 2. Cada banco, exato e aproximado, com o filtro e a junção

```bash
uv run rag-trilha indexar s1-pgvector-hnsw && uv run rag-trilha rodar s1-pgvector-hnsw --so-busca
uv run rag-trilha filtro s1-pgvector-hnsw     # o amplo e o seletivo, escolhidos pela contagem; --lei <lei> para um só
uv run rag-trilha juncao s1-pgvector-hnsw     # os vizinhos com a fonte numa consulta SQL
docker compose -f bancos/compose.yaml --profile pgvector down -v && rm -rf dados/bancos/pgvector

docker compose -f bancos/compose.yaml --profile qdrant up -d --wait
uv run rag-trilha indexar s1-qdrant-padrao && uv run rag-trilha rodar s1-qdrant-padrao --so-busca
# ... s1-qdrant-exato, s1-qdrant-hnsw, o filtro e a junção (que diz o que seria preciso fora do banco)
docker compose -f bancos/compose.yaml --profile qdrant down -v && rm -rf dados/bancos/qdrant
```

O mesmo para o ChromaDB (`--profile chroma`, `s1-chroma-hnsw`).

Uma carga feita antes da US2 não tem as leis de cada dispositivo, e o `filtro` a recusa: `rode indexar <configuração> --refazer`. Cada `indexar` monta o grafo HNSW de novo, e o grafo muda a cada montagem (o recall do Qdrant e do ChromaDB variou entre 0,709 e 0,754).

## 3. Opcionais

```bash
# mais candidatos no HNSW (T016): no pgvector, o ef_search 100 devolve a régua
uv run rag-trilha indexar s1-pgvector-hnsw-ef100 && uv run rag-trilha rodar s1-pgvector-hnsw-ef100 --so-busca

# corpus sintético (T017): só tempo e espaço, com vetores aleatórios; a carga fica marcada no banco
uv run rag-trilha sintetico s1-qdrant-hnsw --n 20000
```

O sintético com 50.000 vetores ocupa a CPU por minutos (o índice HNSW do pgvector levou 5 min com 20.000) e esquenta a máquina.

## 4. A comparação e a tabela, com os bancos desligados

```bash
uv run rag-trilha comparar rodadas/<densa-do-R3> rodadas/<s1-...>
uv run rag-trilha tabela rodadas/<densa-do-R3> rodadas/<s1-...>... --saida /tmp/tabela.md
docker ps --filter name=rag-trilha    # nada ligado (SC-008)
```

## Testes

```bash
unset VIRTUAL_ENV; uv run pytest -p no:cacheprovider
```

Nenhum teste sobe contêiner, abre conexão com banco ou chama a rede.
