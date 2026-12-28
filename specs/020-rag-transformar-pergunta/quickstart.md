# Quickstart: R5 — Transformar a pergunta

Conferido em 2026-12-28 contra os comandos reais (T019): as 11 rodadas se repetem com as mesmas medidas, sem chamada paga, e o `--estimar` com tudo feito mostra 0 perguntas e US$ 0,0000.

Tudo roda em `experiments/python/rag-trilha`, com a chave do OpenRouter no `.env` da raiz do laboratório. Nenhuma chamada paga sai sem a estimativa aprovada antes.

## 1. As referências (sem custo)

```bash
uv run rag-trilha rodar r2-pequeno-grande --so-busca   # 0,754 e 0,939; MRR 0,936; nDCG@10 0,564
uv run rag-trilha rodar r4-voyage-artigo --so-busca    # 0,842 e 0,982; MRR 0,983; nDCG@10 0,609, das notas do R4
```

## 2. As transformações (pagas, uma vez por técnica)

```bash
uv run rag-trilha transformar r5-reescrita --estimar    # mostra a estimativa, não chama nada
uv run rag-trilha transformar r5-reescrita              # depois da aprovação
uv run rag-trilha transformar r5-multiplas
uv run rag-trilha transformar r5-hyde
```

As três formas de cada técnica dividem a mesma transformação; as configurações `-original` e `-transformada` encontram o arquivo pronto.

## 3. Sem reranker (US1)

```bash
uv run rag-trilha rodar r5-reescrita --so-busca
uv run rag-trilha rodar r5-multiplas --so-busca
uv run rag-trilha rodar r5-hyde --so-busca
uv run rag-trilha comparar <r2-pequeno-grande> <r5-multiplas>
```

## 4. Com a Voyage (US2)

```bash
uv run rag-trilha reranquear r5-hyde-original --estimar      # os pares novos; os do R4 são reaproveitados
uv run rag-trilha reranquear r5-hyde-original
uv run rag-trilha reranquear r5-hyde-transformada --estimar
uv run rag-trilha reranquear r5-hyde-transformada
uv run rag-trilha rodar r5-hyde-transformada --so-busca
uv run rag-trilha comparar <r4-voyage-artigo> <r5-hyde-transformada>
```

O mesmo para a reescrita e as múltiplas consultas.

## 5. Fechamento

```bash
uv run rag-trilha tabela <rodadas…> --saida ../../../specs/020-rag-transformar-pergunta/tabela.md
uv run rag-trilha resumo     # docs/dados/trilha-rag.json, com o passo R5 do referencias.yaml
uv run rag-trilha pagina     # docs/painel/trilha-rag.html
```

## Testes

```bash
uv run pytest -p no:cacheprovider
```

Nenhum teste chama a rede: o modelo, o embedding e o reranker são falsos nos testes.
