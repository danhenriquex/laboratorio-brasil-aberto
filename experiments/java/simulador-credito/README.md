# E5 — Simulador de crédito (SAC e Price), em Java

**Pergunta do experimento:** quanto custa de verdade um financiamento, parcela a parcela, e como SAC e Price se comparam, quando sistema de amortização, IOF, seguro, tarifas, CET, carência, pagamentos extras e taxa de referência se combinam sem que uma regra conheça as outras?

O serviço calcula a tabela completa com `BigDecimal` (nada passa por `double`), explica cada premissa e cita a norma usada. A Selic e as taxas médias do Banco Central vêm do serviço de séries do E2 (`experiments/python/series-bcb/`), que é o dono desses dados ([ADR 0003](../../../docs/adr/0003-servicos-independentes-num-monorepo.md)). Contrato: [`contracts/simulador-credito/openapi.yaml`](../../../contracts/simulador-credito/openapi.yaml). Feito com Java 25 (LTS), Spring Boot 4.1, o `HttpClient` da JDK e o Micrometer.

## Pré-requisitos

- JDK 25: `brew install --cask temurin@25`. O instalador pede a senha de administrador.
- O Maven vem pelo wrapper (`./mvnw`), então não precisa instalar.
- `uv`, para regenerar os casos de referência e para subir o E2.

## Como rodar

Todos os comandos partem da raiz do repositório.

```bash
# testes (sem rede externa; o E2 é simulado com WireMock)
(cd experiments/java/simulador-credito && ./mvnw verify)

# regenerar os casos de referência (gerador independente em Python)
(cd contracts/simulador-credito/casos-referencia && uv run --no-project python gerar_casos.py)

# subir o serviço em 127.0.0.1:8005 (para a Selic e as taxas médias, suba antes o E2 em 8002)
(cd experiments/python/series-bcb && uv run series-bcb) &
(cd experiments/java/simulador-credito && ./mvnw -q spring-boot:run)
```

## Rotas

| Rota | O que devolve | Consulta o E2? |
|---|---|---|
| `POST /v1/simulacoes` | a tabela completa em SAC ou Price, com totais, IOF, CET e premissas | só com taxa `selic` ou `media_mercado` |
| `POST /v1/simulacoes/comparacao` | SAC e Price com a mesma entrada: resumos e diferenças (`price − sac`) | idem |
| `GET /v1/modalidades` | a Selic e as modalidades de taxa média, com a série do SGS | não |
| `GET /v1/iof/aliquotas` | os períodos de alíquota de IOF conhecidos e os não oferecidos | não |
| `GET /health` | `{"status": "ok"}` | não |
| `GET /metrics` | métricas Prometheus | não |

## Configuração

| Variável | Padrão |
|---|---|
| `SIMULADOR_CREDITO_HOST` | `127.0.0.1` |
| `SIMULADOR_CREDITO_PORTA` | `8005` |
| `SIMULADOR_CREDITO_SERIES_URL` | `http://127.0.0.1:8002` (o E2) |
| `SIMULADOR_CREDITO_PRAZO_SERIES_S` | `12` |
| `SIMULADOR_CREDITO_VALIDADE_S` | `3600` |
| `SIMULADOR_CREDITO_VALOR_MIN` / `_VALOR_MAX` | `100.00` / `100000000.00` |
| `SIMULADOR_CREDITO_PRAZO_MAX` | `600` (meses de amortização) |
| `SIMULADOR_CREDITO_TAXA_MENSAL_MAX` | `30` (% ao mês; vale também para referência + spread) |
| `SIMULADOR_CREDITO_CARENCIA_MAX` | `60` |
| `SIMULADOR_CREDITO_TARIFAS_MAX` | `10` |
| `SIMULADOR_CREDITO_EXTRAS_MAX` | `120` |
| `SIMULADOR_CREDITO_CASAS_DINHEIRO` | `2` (casas aceitas nos valores em reais, de 0 a 2) |
| `SIMULADOR_CREDITO_CASAS_TAXA` | `6` (casas aceitas nas taxas e percentuais, de 0 a 6) |

Os limites de entrada são os padrões do R13 e podem ser trocados sem mudar o código (FR-030). Valores fora das faixas aceitas (por exemplo, valor mínimo maior que o máximo, prazo acima de 1200 meses ou taxa acima de 100% ao mês) impedem a partida, com a propriedade e o motivo. As casas decimais aceitas na entrada só podem diminuir: a resposta mantém sempre 2 casas no dinheiro e 6 nas taxas. Os demais limites (valores de tarifa e de seguro, nome da tarifa, data de contratação) são fixos e estão no contrato.

## Aviso

É uma simulação. Os valores de uma operação real dependem da instituição e do contrato. O serviço não recomenda crédito, sistema, prazo ou antecipação de pagamentos, e não compara ofertas reais.

Roteiro completo: [`specs/008-simulador-credito/quickstart.md`](../../../specs/008-simulador-credito/quickstart.md).
