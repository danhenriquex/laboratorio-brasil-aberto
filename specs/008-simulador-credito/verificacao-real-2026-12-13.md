# Verificação real do E5: 2026-12-13

O E5 rodou localmente (`java -jar target/simulador-credito.jar`, porta 8005, JDK 25.0.1) com o E2 (`uv run series-bcb`, porta 8002) falando com o Banco Central, entre 18h05 e 18h15 de Brasília (21h05 a 21h15 UTC).

- Os tempos foram medidos no cliente.
- A configuração foi a padrão: prazo de 12 s para o E2 e validade de 1 h. A exceção é o passo 5, com validade de 1 s.
- Os scripts das conferências ficaram fora do repositório. O que eles mediram está aqui.

## 1. Simulações sem rede externa (quickstart, passo 3)

| Pedido | Status | Tempo | Conferência |
|---|---|---|---|
| Price, 1.290,00 em 4 meses a 1,99% a.m. | 200 | 12,5 ms | prestações 338,70 × 3 e 338,71; saldo final 0,00; premissas e aviso presentes |
| o mesmo em SAC | 200 | 6,4 ms | amortização 322,50; parcelas 348,17, 341,75, 335,34 e 328,92 |
| comparação, sem `sistema` | 200 | 7,8 ms | `valor_pago` e `juros` iguais aos das duas simulações; diferenças `price − sac` de 0,63 |
| 100.000,00 em 12 meses a taxa zero | 200 | 4,2 ms | 11 × 8.333,33 e a última 8.333,37; juros 0,00 |
| 20.000,00 em 24 meses, IOF à vista, seguro fixo e tarifa de 500,00 à vista | 200 | 8,5 ms | IOF 553,52; liberado 18.946,48 = valor − IOF − tarifa; CET 28,36% a.a. contra a taxa de 19,56% a.a. |
| pessoa jurídica em 2025-06-15, com IOF | 400 | 23,1 ms | "IOF de pessoa jurídica entre 2025-05-23 e 2025-07-15 não é oferecido…" |
| SAC com 6 meses de carência e juros incorporados | 200 | 7,1 ms | 6 linhas de carência com `juros_pagos` 0,00; saldo de 20.300,00 a 21.868,87 |
| Price com um extra de 5.000,00 no mês 12 (reduzir prazo) | 200 | 9,3 ms | `prazo_final_meses` 19; `economia_juros` 766,25 |
| `valor` −1, `prazo_meses` 0 e `sistema` "xyz" | 400 | 2,8 ms | 3 itens em `erros`: `valor`, `prazo_meses` e `sistema` |
| `GET /v1/modalidades` | 200 | 2,6 ms | 7 itens, sem consultar o E2 |
| `GET /v1/iof/aliquotas` | 200 | 1,8 ms | 4 períodos |
| `GET /health` | 200 | 2,4 ms | `{"status":"ok"}` |

## 2. Taxas de referência pelo E2 (passo 4, SC-011)

Simulação de 30.000,00 em 36 meses (Price) com cada forma de taxa. As chamadas ao E5 foram feitas com 3 s de intervalo, e cada uma gerou uma consulta do E2 ao SGS. Depois, cada série foi consultada uma vez direto no SGS (`ultimos/1`), também com 3 s de intervalo, às 21:07 UTC.

| Taxa pedida | Status | Tempo | Série | E5 (`referencia.valor`, data) | SGS direto | Taxa usada (% a.a.) |
|---|---|---|---|---|---|---|
| Selic + 0,5 | 200 | 521 ms | 432 | 13.750000, 2027-01-27 | `27/01/2027`, `"13.75"` | 14.250000 |
| `veiculos-pf` | 200 | 363 ms | 20749 | 26.320000, 2026-10-01 | `01/10/2026`, `"26.32"` | 26.320000 |
| `imobiliario-mercado-pf` | 200 | 302 ms | 20772 | 14.050000, 2026-10-01 | `01/10/2026`, `"14.05"` | 14.050000 |
| `imobiliario-regulado-pf` | 200 | 492 ms | 20773 | 10.260000, 2026-10-01 | `01/10/2026`, `"10.26"` | 10.260000 |
| `pessoal-nao-consignado-pf` | 200 | 487 ms | 20742 | 113.760000, 2026-10-01 | `01/10/2026`, `"113.76"` | 113.760000 |
| `consignado-inss-pf` | 200 | 424 ms | 20746 | 23.310000, 2026-10-01 | `01/10/2026`, `"23.31"` | 23.310000 |
| `capital-giro-pj` (tomador PJ) | 200 | 305 ms | 20723 | 23.720000, 2026-10-01 | `01/10/2026`, `"23.72"` | 23.720000 |

**SC-011: 7 de 7 idênticas**, em valor e em data de referência. Todas as respostas trouxeram:

- `meta.taxa_referencia` com `url_fonte` do SGS, `coletado_em` da coleta do E2 e `desatualizado: false`;
- `consultas` com a URL do E2;
- as premissas `taxa-referencia` e `sem-correcao-monetaria`.

Desta vez o SGS não recusou nenhuma consulta, nem com 200 e HTML nem com 503, como tinha feito na sondagem.

Dois achados:

- **A data da Selic é futura.** O SGS publica a meta Selic diária até a próxima reunião do Copom, então a observação mais recente tem data 27/01/2027. O E2 já tinha registrado isso na verificação dele (`specs/006-series-bcb/verificacao-real-2026-12-13.md`). O E5 repassa a data como a fonte publica, em `referencia.data_referencia`.
- **O E2 consulta por blocos.** Para as taxas médias, o `url_fonte` mostra `dataInicial=01/01/2020`. O E2 consulta o SGS por blocos de década e recorta a janela padrão (do dia 1º do mesmo mês do ano anterior até hoje). A última observação é a mesma.

## 3. Calculadora do Cidadão (SC-002)

Cinco casos de Price enviados ao formulário "Financiamento com prestações fixas" da Calculadora do Cidadão (`www3.bcb.gov.br/CALCIDADAO`), com 3 s de intervalo, e comparados com a primeira prestação do E5.

| Valor | Meses | Taxa (% a.m.) | E5 | Calculadora do Cidadão |
|---|---|---|---|---|
| 1.290,00 | 4 | 1,99 | 338.70 | 338,70 |
| 20.000,00 | 24 | 1,5 | 998.48 | 998,48 |
| 50.000,00 | 48 | 0,948879 (12% a.a.) | 1301.68 | 1.301,68 |
| 300.000,00 | 360 | 0,75 | 2413.87 | 2.413,87 |
| 8.000,00 | 12 | 3,5 | 827.87 | 827,87 |

**5 de 5 iguais ao centavo.** A calculadora só dá a prestação; a última parcela do E5, que absorve os centavos (R4), não tem com o que ser comparada ali.

## 4. E2 fora do ar (passo 5, SC-007)

Para este passo, o E5 foi reiniciado com `SIMULADOR_CREDITO_VALIDADE_S=1`.

1. Com o E2 no ar, uma simulação com a Selic: 200, 108 ms, `cache` "falta". O `coletado_em` da coleta original do E2 é 21:06:29.989Z.
2. Depois, o E2 foi parado e as simulações abaixo foram feitas.

| Pedido | Status | Tempo | Observação |
|---|---|---|---|
| `veiculos-pf`, sem cópia no E5 | 502 `fonte-indisponivel` | 57 ms | "não foi possível conectar ao serviço de séries (E2)" |
| Selic, com a cópia vencida (2 s depois) | 200 | 24 ms | `desatualizado: true`; `coletado_em` 21:06:29.989Z, o original; a consulta ao E2 marcada como desatualizada |
| taxa informada | 200 | 12 ms | normal |

O `/metrics` depois disso mostrou `simulador_credito_cache_total{chave="selic",resultado="desatualizado"} 1.0`, `{…resultado="falta"} 1.0` e `simulador_credito_erros_total{tipo="fonte-indisponivel"} 1.0`.

O registro trouxe uma linha JSON por pedido, sem valores do pedido. Exemplo (a 1ª simulação do passo 5):

```json
{"momento":"2026-12-13T21:07:48.886Z","nivel":"info","correlacao_id":"fc1ccfb8-8ea4-4e38-b955-f4f2a49dabca","metodo":"POST","rota":"/v1/simulacoes","status":200,"duracao_ms":100.8,"calculo_ms":24.0,"consultou_series":true,"series_ms":28.5,"cache":"falta"}
```

## 5. Desempenho (SC-006 e SC-010)

**Pior caso (SC-006, meta de p95 < 500 ms).** O pedido usado foi:

- 5.000.000,00 em 600 meses, Price, a 0,9% a.m.;
- carência de 60 meses com juros incorporados;
- IOF incorporado, seguro de 0,03% do saldo e 10 tarifas;
- 120 pagamentos extras, alternando os dois efeitos.

A tabela tem 660 linhas. Foram 20 pedidos de aquecimento e 200 medidos, em sequência:

| p50 | **p95** | mín. | máx. |
|---|---|---|---|
| 22,9 ms | **25,4 ms** | 21,4 ms | 947,5 ms |

O máximo foi um pedido isolado, provavelmente uma pausa da JVM. O p95 ficou 20 vezes abaixo da meta.

**Clone limpo à primeira simulação (SC-010, meta < 5 min, com o JDK já instalado).** Os passos foram:

1. `git clone` do repositório;
2. `./mvnw -DskipTests package` com um repositório Maven **vazio** (`-Dmaven.repo.local`), o que baixa 94 MB de dependências;
3. `java -jar` e a espera do `/health`;
4. a primeira simulação.

Deu **21 s** no total (17 s de compilação com o download). A distribuição do Maven do wrapper já estava em `~/.m2/wrapper`, então o download dela (cerca de 10 MB) não entrou na conta.
