# Quickstart: R7 — Gate de abstenção por nota mínima

Em `experiments/python/rag-trilha`, sem `.env` e sem rede: o R7 só lê as notas guardadas do R4.

```bash
unset VIRTUAL_ENV
uv run pytest -p no:cacheprovider -o addopts="" -q   # sem rede, com notas simuladas
uv run rag-trilha gate r7-gate-voyage                # a rodada do gate: grava rodadas/<data>-r7-gate-voyage/
uv run rag-trilha resumo                             # docs/dados/trilha-rag.json, com o bloco gate do R7
uv run rag-trilha pagina                             # docs/painel/trilha-rag.html
uv run rag-trilha orcamento                          # continua em US$ 0,57 de US$ 2,00
```

O que conferir:
1. A rodada diz 69 perguntas, 10 fora do escopo e 59 que pedem resposta.
2. Rodar `gate r7-gate-voyage` de novo dá os mesmos números, intervalos incluídos (SC-003).
3. O `gate.md` da rodada lista quais perguntas foram recusadas de cada lado, com a nota e o limiar de cada uma.
4. O orçamento não mudou (SC-002).
