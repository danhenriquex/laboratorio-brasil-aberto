# Quickstart: E5 — Simulador de crédito (SAC e Price)

Guia de validação ponta a ponta. Rotas e formatos estão no [contrato](../../contracts/simulador-credito/openapi.yaml); as regras, no [modelo de dados](data-model.md) e no [research](research.md).

## Pré-requisitos

- **JDK 25** (Temurin). Em 2026-12-13 ele foi instalado pelo SDKMAN (`sdk install java 25.0.1-tem`), sem senha de administrador; com o Homebrew, `brew install --cask temurin@25` pede senha. `java -version` deve mostrar 25. Se o `java` não estiver no PATH do terminal, use `export JAVA_HOME=$HOME/.sdkman/candidates/java/current`.
- **`uv`**, para o E2 e para o gerador de casos de referência.
- Rede só para a execução real (passo 4). Os testes não usam rede.

## 1. Testes (sem rede)

```bash
cd experiments/java/simulador-credito
./mvnw -o verify        # depois do primeiro ./mvnw verify, que baixa as dependências
```

Esperado: todos passam. Os testes comparam cada linha das tabelas com os casos de referência gerados de forma independente (SC-001, SC-003, SC-005), verificam as invariantes de soma em entradas geradas (SC-004), simulam o E2 com WireMock (SC-007) e validam cada resposta contra o contrato (FR-037). Nenhum teste fala com a rede externa (SC-009, FR-040).

Os casos de referência são regenerados assim, e o `git diff` deve sair vazio:

```bash
cd contracts/simulador-credito/casos-referencia
uv run --no-project python gerar_casos.py
```

Os testes do E2 continuam passando com as séries novas no catálogo:

```bash
cd experiments/python/series-bcb && uv run pytest
```

## 2. Subir os serviços

```bash
(cd experiments/python/series-bcb && uv run series-bcb)          # E2, em http://127.0.0.1:8002
(cd experiments/java/simulador-credito && ./mvnw spring-boot:run)  # E5, em http://127.0.0.1:8005
```

O E5 sobe e simula com taxa informada mesmo sem o E2.

## 3. Simulações (sem rede externa)

| Pedido | Esperado |
|---|---|
| `curl -s -X POST localhost:8005/v1/simulacoes -H 'Content-Type: application/json' -d '{"valor":"1290.00","prazo_meses":4,"sistema":"price","taxa":{"forma":"informada","valor":"1.99","periodo":"mensal"}}'` | 4 parcelas; prestação `"338.70"` (a da Calculadora do Cidadão); saldo final `"0.00"`; `meta.premissas` e `meta.aviso` presentes |
| o mesmo com `"sistema":"sac"` | amortização constante `"322.50"`, parcelas decrescentes, saldo final `"0.00"` |
| `POST /v1/simulacoes/comparacao` com o mesmo corpo, sem `sistema` | `sac` e `price` iguais aos das duas simulações acima; `diferencas` = `price − sac`; nenhuma recomendação |
| `{"valor":"100000.00","prazo_meses":12,"sistema":"price","taxa":{"forma":"informada","valor":"0","periodo":"mensal"}}` | 12 parcelas de `"8333.33"`, a última `"8333.37"`; juros zero |
| um pedido com IOF (`"iof":{"forma_pagamento":"a_vista"}`), seguro e uma tarifa à vista | `iof` com `aliquota_diaria` `"0.008200"`, `aliquota_adicional` `"0.380000"`, `norma` e `vigencia`; `valor_liberado` = valor − IOF − tarifa; `cet.anual` maior que a taxa anual |
| `"tomador":"pessoa_juridica"`, `"data_contratacao":"2025-06-15"` e IOF | 400 `entrada-invalida`, com o motivo do período não oferecido |
| carência de 6 meses com juros incorporados | 6 linhas com `carencia: true` e `juros_pagos` `"0.00"`; saldo crescente na carência; `totais.juros_incorporados` > 0 |
| um pagamento extra no mês 12 com `reduzir_prazo` | `prazo_final_meses` menor que o informado; `economia_juros` > 0 |
| `valor` `"-1"`, `prazo_meses` 0 e `sistema` `"xyz"` no mesmo pedido | 400 com 3 itens em `erros` |
| `GET /v1/modalidades` e `GET /v1/iof/aliquotas` | os catálogos, sem consultar o E2 |
| `GET /health` | `{"status":"ok"}`, imediato |

## 4. Execução real (com rede)

Com o E2 no ar e falando com o Banco Central:

| Pedido | Esperado |
|---|---|
| taxa `{"forma":"selic","spread":"0.5"}` | `taxa.referencia.serie` `"432"`; taxa anual = Selic + 0,5; `meta.taxa_referencia` com `coletado_em` e `consultas` ao E2 |
| taxa `{"forma":"media_mercado","modalidade":"veiculos-pf"}` | série `"20749"`, `data_referencia` do último mês publicado, igual ao valor da API do SGS (SC-011) |
| o mesmo para `imobiliario-mercado-pf` | série `"20772"`; premissa "sem correção monetária (TR, IPCA)" |

Registrar em `verificacao-real-AAAA-MM-DD.md`: a comparação com o SGS (SC-011), os 5 casos de Price na Calculadora do Cidadão (SC-002) e o p95 de 200 simulações com o prazo máximo, todos os custos, carência e 120 pagamentos extras (SC-006, meta < 500 ms).

## 5. E2 fora do ar

Pare o E2 e repita:

| Pedido | Esperado |
|---|---|
| taxa informada | 200, normal (SC-007) |
| taxa `selic` sem cópia guardada | 502 `fonte-indisponivel` em menos de 12 + 2 s |
| taxa `selic` com cópia vencida (`SIMULADOR_CREDITO_VALIDADE_S=1`, uma simulação com o E2 no ar, depois o E2 parado) | 200, com `meta.taxa_referencia.desatualizado: true` e o `coletado_em` original |
| `curl -s localhost:8005/metrics` | `simulador_credito_cache_total{chave="selic",resultado="desatualizado"}` ≥ 1 e `simulador_credito_erros_total{tipo="fonte-indisponivel"}` ≥ 1 |
