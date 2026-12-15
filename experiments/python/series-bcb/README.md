# E2 — Séries do Banco Central e expectativas de mercado

**Pergunta:** qual é a Selic atual e a inflação em 12 meses, e o que o mercado espera para elas, com fonte e data, a partir das APIs públicas do Banco Central?

Serviço HTTP somente leitura sobre duas fontes do Banco Central: o SGS (séries temporais) e o serviço OData de Expectativas de Mercado (pesquisa Focus). Spec, plano e decisões em [`specs/006-series-bcb/`](../../../specs/006-series-bcb/); contrato em [`contracts/series-bcb/openapi.yaml`](../../../contracts/series-bcb/openapi.yaml).

## Pré-requisitos

- [`uv`](https://docs.astral.sh/uv/) (ele baixa o Python 3.12 se for preciso).
- Nenhuma credencial.

## Testes (sem rede)

```bash
cd experiments/python/series-bcb
uv sync
uv run pytest
```

O `tests/conftest.py` recusa qualquer conexão fora do loopback. Os testes de integração validam cada resposta contra o `openapi.yaml`.

## Execução

```bash
uv run series-bcb          # http://127.0.0.1:8002
curl -s localhost:8002/v1/indicadores/atuais
```

Validação ponta a ponta: [quickstart](../../../specs/006-series-bcb/quickstart.md).

## Rotas

| Rota | O que devolve | Consulta a fonte? |
|---|---|---|
| `GET /v1/indicadores/atuais` | meta Selic (432) e IPCA em 12 meses (13522) mais recentes, cada um com a data de referência | sim (SGS) |
| `GET /v1/series` | catálogo: 432, 433, 13522 e as taxas médias de juros do crédito (20749, 20772, 20773, 20742, 20746, 20723), usadas pelo E5, e a Selic acumulada no mês (4390), usada pelo E9 | não |
| `GET /v1/series/{codigo}` | uma série do catálogo | não |
| `GET /v1/series/{codigo}/observacoes?inicio=&fim=` | observações no período (padrão: do dia 1º do mesmo mês do ano anterior até hoje; máximo de 30 anos) | sim (SGS) |
| `GET /v1/expectativas` | medianas da pesquisa Focus para a Selic e o IPCA, no ano corrente e no seguinte | sim (Focus, OData) |
| `GET /v1/expectativas/{indicador}` | o mesmo, só para `selic` ou `ipca` | sim (Focus, OData) |
| `GET /health` | `{"status": "ok"}` | não |
| `GET /metrics` | métricas Prometheus | não |

## Configuração

| Variável | Padrão |
|---|---|
| `SERIES_BCB_HOST` | `127.0.0.1` |
| `SERIES_BCB_PORTA` | `8002` |
| `SERIES_BCB_SGS_URL` | `https://api.bcb.gov.br/dados/serie` |
| `SERIES_BCB_EXPECTATIVAS_URL` | `https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata` |
| `SERIES_BCB_PRAZO_FONTE_S` | `10` (por pedido, somando todas as consultas que ele dispara) |
| `SERIES_BCB_VALIDADE_S` | `3600` |
| `SERIES_BCB_PERIODO_MAX_ANOS` | `30` |

## Aviso

Os dados são apresentados como o Banco Central os publica, com fonte e data. O serviço não compara expectativas com valores realizados e não recomenda investimentos (Constituição VIII).
