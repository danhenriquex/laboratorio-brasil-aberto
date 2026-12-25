# Quickstart: R3 — Busca densa, esparsa e híbrida

Os comandos rodam em `experiments/python/rag-trilha`. Nada no R3 chama a rede nem gasta.

## 1. A régua: a densa do pequeno→grande

```bash
uv run rag-trilha rodar r2-pequeno-grande --so-busca
```

Deve dar 0,754 com 2.000 caracteres e 0,939 com 4.000, como no R2 (SC-002).

## 2. As esparsas

```bash
uv run rag-trilha indexar r3-esparsa-dispositivo    # local, menos de 10 s
uv run rag-trilha indexar r3-esparsa-artigo
uv run rag-trilha rodar r3-esparsa-dispositivo --so-busca
uv run rag-trilha rodar r3-esparsa-artigo --so-busca
uv run rag-trilha comparar rodadas/<densa> rodadas/<esparsa-artigo>
```

O `comparar` mostra o teste do sinal e o bootstrap com 2.000 caracteres (o principal) e com 4.000.

## 3. A híbrida

O `r3-hibrida.yaml` usa a esparsa que teve o melhor recall com 2.000 caracteres no passo 2.

```bash
uv run rag-trilha rodar r3-hibrida --so-busca
uv run rag-trilha comparar rodadas/<densa> rodadas/<hibrida>
```

Opcionais: `r3-hibrida-outra`, `r3-hibrida-k10` e `r3-hibrida-k100`.

## 4. A tabela

```bash
uv run rag-trilha tabela rodadas/<densa> rodadas/<esparsa-dispositivo> rodadas/<esparsa-artigo> rodadas/<hibrida> --saida /tmp/tabela.md
```

## Testes

```bash
unset VIRTUAL_ENV; uv run pytest -p no:cacheprovider
```

Nenhum teste chama a rede nem carrega modelo.
