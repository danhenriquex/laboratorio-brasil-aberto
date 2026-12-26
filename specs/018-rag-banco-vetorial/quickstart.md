# Quickstart: S1 — Onde guardar os vetores

Os comandos rodam em `experiments/python/rag-trilha`. Nada no S1 chama a rede externa nem gasta. Os bancos leem os vetores do Gemini Embedding 2 por dispositivo, montados no R1 (`dados/vetores/`). Um banco ligado por vez.

## 1. A régua: a exata do pgvector

```bash
docker compose -f bancos/compose.yaml --profile pgvector up -d
uv run rag-trilha indexar s1-pgvector-exato
uv run rag-trilha rodar s1-pgvector-exato --so-busca
```

Deve dar 0,754 com 2.000 caracteres e 0,939 com 4.000, como a densa do R3, e vizinhos em comum 1,000 (SC-002).

## 2. Cada banco, exato e aproximado

```bash
uv run rag-trilha indexar s1-pgvector-hnsw && uv run rag-trilha rodar s1-pgvector-hnsw --so-busca
uv run rag-trilha filtro s1-pgvector-hnsw --lei <ampla>
uv run rag-trilha filtro s1-pgvector-hnsw --lei <seletiva>
docker compose -f bancos/compose.yaml --profile pgvector down -v

docker compose -f bancos/compose.yaml --profile qdrant up -d
uv run rag-trilha indexar s1-qdrant-padrao && uv run rag-trilha rodar s1-qdrant-padrao --so-busca
# ... s1-qdrant-exato, s1-qdrant-hnsw, os filtros
docker compose -f bancos/compose.yaml --profile qdrant down -v
```

O mesmo para o ChromaDB (`--profile chroma`, `s1-chroma-hnsw`).

## 3. A comparação e a tabela, com os bancos desligados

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
