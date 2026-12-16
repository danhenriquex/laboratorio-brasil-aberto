# Quickstart: E11 — Terceira forma de transformar (polars)

Validação de ponta a ponta. Tudo em `experiments/python/indicadores-cvm/` (`P/`).

## Pré-requisitos

- O serviço do E9 funcionando (`uv sync` em `P/`).
- Para a medição real: os zips da CVM de 2010 a 2025 e o cadastro numa pasta `dados/arquivos/` (o script baixa o que faltar).

## 1. Testes sem rede (SC-005)

```sh
uv run pytest
```

Esperado: a suíte inteira passa, com a paridade das três formas (fixtures, casos sintéticos, soma parcial, aspas soltas) e as rotas de integração rodando também com `polars`.

## 2. Serviço com a terceira forma (US1, SC-004)

```sh
INDICADORES_TRANSFORMACAO=polars uv run indicadores-cvm --base-exemplo
curl -s 127.0.0.1:8009/v1/base                      # "transformacao": "polars"
curl -s '127.0.0.1:8009/v1/empresas/9512/indicadores?inicio=2023&fim=2024'
```

Esperado: a carga das fixtures termina `concluida`, e a resposta é igual à das outras formas. `INDICADORES_TRANSFORMACAO=outra` recusa a subida e lista as três formas.

## 3. Medição das três formas (US2, SC-001 a SC-003)

```sh
uv run python scripts/medir_transformacoes.py --anos 2023-2024 --repeticoes 3
uv run python scripts/medir_transformacoes.py --anos 2010-2025 --repeticoes 3
```

Esperado: o JSON de saída traz as três formas, com a mediana dos tempos e da memória, as linhas das regras, a versão do polars e o tamanho do pool de threads, e `paridade` sem diferenças para `dbt` e `polars`. Com uma diferença, o script a lista e não apresenta a medição como válida.

## 4. Consultas com a terceira forma (SC-004)

Com a base real de 16 anos construída pela forma `polars` e o E2 desligado, 200 pedidos de indicadores de uma empresa em 10 anos: p95 abaixo de 500 ms.

## 5. Indicador novo (US3, SC-007)

`giro_do_ativo` aparece no catálogo e nas respostas, com fórmula e motivo, e as três bases continuam idênticas. O `RESULTS.md` registra os arquivos e linhas que cada forma pediu.

## 6. Fechamento (SC-006)

`specs/011-polars-transformacao/RESULTS.md` com os números das três formas e a seção "Revisão no E11" na ADR 0005.
