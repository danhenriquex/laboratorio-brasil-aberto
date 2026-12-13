# Contrato: simulador de crédito (SAC e Price)

Contrato v1 do serviço do E5 ([spec](../../specs/008-simulador-credito/spec.md), [decisões](../../specs/008-simulador-credito/research.md), [modelo de dados](../../specs/008-simulador-credito/data-model.md)). Uma implementação só, em Java (`experiments/java/simulador-credito/`). A conformidade é verificada nos testes da implementação, que validam cada resposta contra o [openapi.yaml](openapi.yaml).

## Rotas

| Rota | O que devolve | Consulta o E2? |
|---|---|---|
| `POST /v1/simulacoes` | a tabela completa de um financiamento em SAC ou Price, com totais, IOF, CET e premissas | só com taxa `selic` ou `media_mercado` |
| `POST /v1/simulacoes/comparacao` | SAC e Price com a mesma entrada: resumos e diferenças (`price − sac`) | idem |
| `GET /v1/modalidades` | a Selic e as modalidades de taxa média oferecidas, com a série do SGS | não |
| `GET /v1/iof/aliquotas` | os períodos de alíquota de IOF conhecidos e os não oferecidos, com a norma | não |
| `GET /health` | `{"status": "ok"}` | não |
| `GET /metrics` | métricas Prometheus | não |

## Configuração

| Variável | Padrão |
|---|---|
| `SIMULADOR_CREDITO_HOST` | `127.0.0.1` |
| `SIMULADOR_CREDITO_PORTA` | `8005` |
| `SIMULADOR_CREDITO_SERIES_URL` | `http://127.0.0.1:8002` (o serviço de séries do E2) |
| `SIMULADOR_CREDITO_PRAZO_SERIES_S` | `12` (o E2 espera até 10 s pelo Banco Central) |
| `SIMULADOR_CREDITO_VALIDADE_S` | `3600` (cópia das taxas de referência) |
| `SIMULADOR_CREDITO_VALOR_MIN` / `_VALOR_MAX` | `100.00` / `100000000.00` |
| `SIMULADOR_CREDITO_PRAZO_MAX` | `600` (meses de amortização) |
| `SIMULADOR_CREDITO_TAXA_MENSAL_MAX` | `30` (% ao mês; vale também para referência + spread) |
| `SIMULADOR_CREDITO_CARENCIA_MAX` | `60` |
| `SIMULADOR_CREDITO_TARIFAS_MAX` | `10` |
| `SIMULADOR_CREDITO_EXTRAS_MAX` | `120` |
| `SIMULADOR_CREDITO_CASAS_DINHEIRO` | `2` (casas aceitas nos valores em reais, de 0 a 2) |
| `SIMULADOR_CREDITO_CASAS_TAXA` | `6` (casas aceitas nas taxas e percentuais, de 0 a 6) |

Os limites de entrada são os padrões do R13 e podem ser trocados sem mudar o código (FR-030). Valores fora das faixas aceitas (por exemplo, valor mínimo maior que o máximo, prazo acima de 1200 meses ou taxa acima de 100% ao mês) impedem a partida, com a propriedade e o motivo. As casas decimais aceitas na entrada só podem diminuir: a resposta mantém sempre 2 casas no dinheiro e 6 nas taxas. Os demais limites (valores de tarifa e de seguro, nome da tarifa, data de contratação) são fixos e estão no contrato.

Nenhuma credencial é necessária. Para usar a Selic ou as taxas médias, o E2 precisa estar no ar (`uv run series-bcb`, em `experiments/python/series-bcb`).

## Normas e fontes

- **IOF:** Decreto nº 6.306/2007, art. 7º, I, "b" (alíquota diária sobre o principal de cada parcela), § 1º (teto de 365 dias) e § 15 (adicional de 0,38%); isenção habitacional no art. 9º, I. Os períodos e as alíquotas estão em `GET /v1/iof/aliquotas`. Pessoa jurídica entre 2025-05-23 e 2025-07-15 não é oferecida (Decretos 12.466 e 12.499/2025, Decreto Legislativo 176/2025 e ADC 96 no STF). Verificado em 2026-12-13.
- **CET:** Resolução CMN nº 4.881/2020, art. 4º (dias corridos, base 365, taxa anual com 2 casas pela NBR 5891). Verificado em 2026-12-13.
- **Taxas de referência:** meta Selic (SGS 432) e taxas médias de juros das operações de crédito (SGS 20749, 20772, 20773, 20742, 20746 e 20723), do Banco Central, servidas pelo E2. Licença: ODbL, conforme o portal de dados abertos do Banco Central.
- **Conferência do Price:** Calculadora do Cidadão do Banco Central ("Financiamento com prestações fixas").

## Aviso

É uma simulação (Constituição VIII). Os valores de uma operação real dependem da instituição e do contrato. O serviço não recomenda crédito, sistema, prazo ou antecipação de pagamentos, e não compara ofertas reais. As taxas de referência não são a taxa que o consumidor obteria, e a simulação não aplica correção monetária (TR, IPCA).
