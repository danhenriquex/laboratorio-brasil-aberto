# Quickstart: E2 — Séries do Banco Central e expectativas de mercado

Guia de validação ponta a ponta. Rotas e formatos estão no [contrato](../../contracts/series-bcb/openapi.yaml); as regras, no [modelo de dados](data-model.md).

## Pré-requisitos

- `uv` instalado (ele baixa o Python 3.12 se for preciso).
- Rede só para a execução real (passo 3). Os testes não usam rede.

## 1. Testes (sem rede)

```bash
cd experiments/python/series-bcb
uv sync
uv run pytest
```

Esperado: todos passam. O `conftest.py` recusa qualquer conexão fora do loopback, então um teste que tentasse falar com o Banco Central falharia (SC-007, FR-022).

## 2. Subir o serviço

```bash
uv run series-bcb          # escuta em http://127.0.0.1:8002
```

## 3. Execução real (com rede)

| Pedido | Esperado |
|---|---|
| `curl -s localhost:8002/v1/indicadores/atuais` | `selic_meta` e `ipca_12_meses`, cada um com `data_referencia` e `valor`, mais `meta` com duas `consultas` (SC-001) |
| `curl -s localhost:8002/v1/series` | as três séries, com `verificacao` |
| `curl -s localhost:8002/v1/series/433/observacoes` | os últimos 12 meses de referência publicados, com datas no dia 1º |
| `curl -s 'localhost:8002/v1/series/432/observacoes?inicio=2000-01-01&fim=2024-12-31'` | 25 anos de observações diárias, sem datas repetidas, com 3 `consultas` (blocos 2000, 2010 e 2020) (SC-003) |
| `curl -s 'localhost:8002/v1/series/433/observacoes?inicio=2030-01-01&fim=2030-12-31'` | `observacoes: []`, sem erro e sem consulta à fonte |
| `curl -s localhost:8002/v1/expectativas` | `data_pesquisa`, 4 expectativas (Selic e IPCA × ano corrente e seguinte), `ausentes: []` |
| `curl -s localhost:8002/v1/expectativas/cambio` | 404 `nao-encontrado` |
| `curl -s 'localhost:8002/v1/series/432/observacoes?inicio=2024-02-31'` | 400 `entrada-invalida` |
| `curl -s 'localhost:8002/v1/series/432/observacoes?inicio=1990-01-01&fim=2024-12-31'` | 400 `entrada-invalida`, com o limite de 30 anos no `detail` |
| `curl -si localhost:8002/health -H 'X-Correlation-Id: teste-1'` | 200, com `X-Correlation-Id: teste-1` de volta |
| `curl -s localhost:8002/metrics \| grep series_bcb_` | contadores de pedidos, cache por fonte e o histograma da duração das consultas |

**Conferência de valores (SC-002 e SC-009):** compare o `valor` dos indicadores atuais com `https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1?formato=json` e `.../bcdata.sgs.13522/dados/ultimos/1?formato=json`, e as medianas com a consulta OData do [research](research.md#r8-expectativas-de-mercado-pesquisa-focus-odata). Os números devem ser idênticos.

## 4. Cópia guardada e falha da fonte

1. Repita `/v1/indicadores/atuais`: a segunda resposta tem o mesmo `coletado_em`, e `/metrics` mostra `resultado="acerto"` (SC-005).
2. Suba o serviço apontando para uma fonte inexistente, com validade curta:

   ```bash
   SERIES_BCB_SGS_URL=http://127.0.0.1:9 SERIES_BCB_VALIDADE_S=1 uv run series-bcb
   ```

   Esperado: `/v1/indicadores/atuais` responde 502 `fonte-indisponivel` em menos de 12 s, com o código e o nome da série no `detail` (SC-006, FR-013). Já `/v1/expectativas` continua respondendo normalmente, porque a falha de uma fonte não afeta a outra (FR-025).

## 5. Do clone à primeira resposta (SC-008)

Medir com um clone limpo: `git clone`, `cd experiments/python/series-bcb`, `uv sync`, `uv run series-bcb` e o primeiro `curl` em `/v1/indicadores/atuais`. A meta é menos de 5 minutos, e o resultado vai no `RESULTS.md`.
