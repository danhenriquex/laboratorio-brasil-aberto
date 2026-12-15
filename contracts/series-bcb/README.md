# Contrato: séries do Banco Central e expectativas de mercado

Contrato v1 do serviço do E2 ([spec](../../specs/006-series-bcb/spec.md), [decisões](../../specs/006-series-bcb/research.md)). Uma implementação só, em Python (`experiments/python/series-bcb/`). A conformidade é verificada nos testes da implementação, que validam cada resposta contra o [openapi.yaml](openapi.yaml).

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

Nenhuma credencial é necessária.

## Fontes e licença

- **SGS:** `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados`. Ficha: [discovery/fichas/bcb-sgs.md](../../discovery/fichas/bcb-sgs.md).
- **Expectativas de Mercado (Focus):** `https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/ExpectativasMercadoAnuais`. Ficha: `discovery/fichas/bcb-expectativas.md`, criada na história 5.
- **Licença:** ODbL. Para a 432 e as expectativas, confirmada nas páginas dos conjuntos. Para a 433 e a 13522, inferida, porque elas não têm página própria no portal. Para as taxas médias de juros (20749, 20772, 20773, 20742, 20746 e 20723), confirmada na busca do portal em 2026-12-13. Para a Selic acumulada no mês (4390), confirmada na mesma busca em 2026-12-15.

## Aviso

Os dados são apresentados como o Banco Central os publica, com fonte e data. O serviço não compara expectativas com valores realizados e não recomenda investimentos (Constituição VIII).
