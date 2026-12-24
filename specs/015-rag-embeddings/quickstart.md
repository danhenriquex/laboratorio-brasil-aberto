# Roteiro de validação: R1 — Embeddings

Como provar, de ponta a ponta, que o R1 entrega o que a spec pede. Os comandos estão em [`contracts/cli.md`](contracts/cli.md) e no contrato do R0.

## Pré-requisitos

- O R0 pronto em `experiments/python/rag-trilha`: o conjunto aprovado e o corpus.
- `OPENROUTER_API_KEY` no `.env` da raiz do laboratório, só para os comerciais.
- Espaço para os modelos abertos: 2,3 GB o e5 e o Arctic, 4,6 GB o BGE-M3.

## 1. Testes sem rede (SC-007)

```bash
uv run pytest
```

Esperado: tudo passa, com a rede bloqueada e sem carregar modelo real.

## 2. A régua não mudou

```bash
uv run rag-trilha indexar r1-bge-m3
uv run rag-trilha rodar r1-bge-m3 --so-busca
uv run rag-trilha comparar 2026-12-23-191149-r0-ponto-de-partida <rodada-r1-bge-m3>
```

Esperado: 59 empates e as mesmas métricas do R0 (recall@30 0,474). Um `indexar` repetido diz "já indexado" sem carregar o modelo; `--refazer` força, com o teste do sinal "não passa do acaso" e o intervalo em torno de zero. As sanções aparecem com 6 de 39.

## 3. Os abertos (US1; SC-001 a SC-003)

```bash
uv run rag-trilha indexar r1-e5-large
uv run rag-trilha indexar r1-arctic-l-v2
uv run rag-trilha rodar r1-e5-large --so-busca      # duas vezes: métricas iguais
uv run rag-trilha rodar r1-arctic-l-v2 --so-busca
uv run rag-trilha comparar <rodada-r1-bge-m3> <rodada-r1-e5-large>
uv run rag-trilha comparar <rodada-r1-bge-m3> <rodada-r1-arctic-l-v2>
```

Esperado:
- cada indexação em menos de 30 min, com `indices/<modelo>.json` completo;
- a repetição dá as mesmas métricas;
- a comparação traz ganhou, perdeu e empatou por tipo, o teste do sinal, o intervalo e as sanções.

## 4. Os comerciais (US2; SC-004)

```bash
uv run rag-trilha orcamento
uv run rag-trilha indexar r1-openai-3-large
uv run rag-trilha indexar r1-gemini-2
uv run rag-trilha indexar r1-voyage-4-large
uv run rag-trilha orcamento
uv run rag-trilha rodar r1-openai-3-large --so-busca
uv run rag-trilha rodar r1-gemini-2 --so-busca
uv run rag-trilha rodar r1-voyage-4-large --so-busca
```

Esperado:
- cada indexação custa centavos e entra no orçamento, com a fonte do custo;
- a rodada não chama o provedor, porque usa os vetores guardados;
- o gasto do R1 fica abaixo de US$ 0,50.

Para ver a trava sem gastar: `uv run rag-trilha indexar r1-prova-da-trava`, a `r1-openai-3-large` com `teto_por_indexacao_usd` de US$ 0,00001. A indexação fica `incompleta` antes do primeiro lote, com saída 3 e sem lançamento no orçamento.

## 5. A hipótese (US3; SC-005, SC-006)

```bash
uv run rag-trilha tabela <rodada-bge-m3> <rodada-e5> <rodada-arctic> <rodada-openai> <rodada-gemini> <rodada-voyage> --saida ../../../specs/015-rag-embeddings/tabela.md
```

Esperado:
- a tabela sai em menos de 1 minuto, sem modelo;
- o `RESULTS.md` dá o veredito de cada item da hipótese com o número;
- o `docs/trilha-rag.md` registra o modelo escolhido e abre a discussão do R2.
