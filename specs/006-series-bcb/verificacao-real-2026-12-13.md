# Verificação real do E2 — 2026-12-13

Execução do serviço `series-bcb` contra as fontes reais do Banco Central, seguindo o passo 3 do [quickstart](quickstart.md) (T046) e as medições do T047. Máquina local (macOS, Apple Silicon), Python 3.15.3 via `uv`. Horários em UTC.

## Estado das fontes durante a verificação

O **SGS esteve instável** durante toda a janela (03:24–03:30 UTC, madrugada de sábado no horário de Brasília):

- 03:24: `api.bcb.gov.br` respondia **503** com uma página HTML do OpenShift ("Application is not available"), com qualquer `User-Agent`;
- 03:25:43: voltou (200 em 0,33 s);
- 03:26–03:28: alternou entre 200 em ~0,3 s e conexões que travavam por 15 s (o `curl` direto também travou, então não era o serviço);
- 03:29: 503 com HTML de novo, e às 03:29:49 voltou a responder.

O serviço de **expectativas (Olinda)** respondeu normalmente o tempo todo.

A instabilidade acabou servindo de teste real dos caminhos de falha (SC-006, FR-025): veja a seção "Falhas reais".

## Pedidos (passo 3 do quickstart)

| Hora | Pedido | Status | Tempo | Observação |
|---|---|---|---|---|
| 03:24:31 | `/v1/indicadores/atuais` | 502 `fonte-indisponivel` | 0,28 s | SGS em 503; o `detail` cita a 432 e a 13522 |
| 03:24:31 | `/v1/series` | 200 | 0,002 s | sem consulta à fonte |
| 03:24:31 | `/v1/series/433/observacoes` | 502 `fonte-indisponivel` | 0,13 s | cita "série 433 (IPCA: variação mensal)" |
| 03:24:31 | `/v1/series/432/observacoes?inicio=2000-01-01&fim=2024-12-31` | 502 | 0,34 s | SGS em 503 |
| 03:24:31 | `/v1/series/433/observacoes?inicio=2030-01-01&fim=2030-12-31` | 200, `observacoes: []` | 0,001 s | nenhuma consulta à fonte |
| 03:24:31 | `/v1/expectativas` | 200 | 0,38 s | `data_pesquisa = 2026-12-04`, 4 expectativas, `ausentes: []` |
| 03:24:31 | `/v1/expectativas/cambio` | 404 `nao-encontrado` | 0,002 s | |
| 03:24:31 | `/v1/series/432/observacoes?inicio=2024-02-31` | 400 `entrada-invalida` | 0,002 s | "inicio não é uma data válida" |
| 03:24:31 | `/v1/series/432/observacoes?inicio=1990-01-01&fim=2024-12-31` | 400 `entrada-invalida` | 0,001 s | "passa do limite de 30 anos por pedido" |
| 03:24:31 | `/health` com `X-Correlation-Id: teste-1` | 200 | — | `X-Correlation-Id: teste-1` devolvido |
| 03:25:55 | `/v1/indicadores/atuais` | 504 `fonte-lenta` | 10,02 s | SGS travando; o prazo de 10 s foi respeitado |
| 03:25:55 | `/v1/series/433/observacoes` | 200 | 0,47 s | 12 meses: de 2025-12-01 a 2026-11-01 |
| 03:25:56 | `/v1/series/432/observacoes?inicio=2000-01-01&fim=2024-12-31` | 200 | 0,65 s | 9.132 observações, 3 consultas (blocos 2000, 2010 e 2020) |
| 03:25:56 | `/v1/series/433/observacoes?inicio=2024-01-01&fim=2024-03-31` | 200 | 0,002 s | do bloco 2020 já guardado |
| 03:26:06 | `/v1/indicadores/atuais` | 200 | 0,15 s | 2 consultas; `coletado_em` repetido no pedido seguinte |

## Comparação valor a valor

| Critério | Comparação | Resultado |
|---|---|---|
| SC-002 | meta Selic: serviço `2027-01-27`, `13.75`; `ultimos/1` direto da 432: `27/01/2027`, `"13.75"` | idêntico |
| SC-002 | IPCA 12 meses: serviço `2026-11-01`, `4.82`; `ultimos/1` direto da 13522: `01/11/2026`, `"4.82"` | idêntico |
| SC-002 | 433 de jan. a mar. de 2024: serviço `0.42`, `0.83`, `0.16`; consulta direta: os mesmos três | idêntico |
| SC-009 | 4 medianas (Selic e IPCA × 2026 e 2027, pesquisa de 2026-12-04) contra a consulta OData do R8 | 4 de 4 idênticas, inclusive o número de respondentes |
| SC-003 | 432 de 2000-01-01 a 2024-12-31 (resposta das 03:25:56) contra a soma das três consultas diretas por década (01/01/2000–31/12/2009, 01/01/2010–31/12/2019, 01/01/2020–31/12/2024), baixadas às 03:29:49, quando o SGS voltou | 9.132 = 9.132 observações, sem repetição, em ordem crescente; **idênticas valor a valor** |

**Achado:** o `ultimos/1` da meta Selic (432) devolveu a data **27/01/2027**, no futuro. O SGS publica a meta diária até a próxima reunião do Copom, então a observação "mais recente" da série tem data futura. O serviço repassa a data como a fonte publica, e ela fica explícita em `data_referencia`. Já nas observações, os blocos são cortados no dia de hoje, então essas datas futuras não aparecem. Isso está conforme o caso de borda "Selic entre reuniões do Copom" da spec: a "Selic atual" usa a observação mais recente e informa a data dela.

## Medições (T047)

| Medida | Resultado | Meta |
|---|---|---|
| p95 de 200 pedidos guardados em `/v1/expectativas` (fonte real) | p50 0,8 ms; **p95 1,3 ms**; máx. 2,7 ms | < 500 ms (SC-005) |
| p95 de 200 pedidos guardados em `/v1/series` | p95 0,8 ms | — |
| p95 de 200 pedidos guardados em `/v1/indicadores/atuais`* | p50 0,7 ms; **p95 0,9 ms**; máx. 4,1 ms | < 500 ms (SC-005) |
| p95 de 200 pedidos guardados em `/v1/series/432/observacoes` de 25 anos* | p50 14,5 ms; **p95 27,4 ms**; máx. 32,0 ms | < 500 ms (SC-005) |
| Clone limpo → `uv sync` → serviço no ar → primeiro pedido | **12,2 s**, dos quais 10 s foram o prazo do primeiro pedido (504, com o SGS travando). Cache do `uv` já aquecido nesta máquina | < 5 min (SC-008) |

\* Com o SGS instável, essas duas medições usaram um **SGS falso local** (`http.server` na porta 8099) servindo as fixtures de `contracts/series-bcb/fixtures-bcb/`. Como os pedidos são servidos da cópia guardada, a fonte só é consultada no aquecimento; o tempo medido é o do serviço.

## Falhas reais e o passo 4 do quickstart (SC-006, FR-025)

- **Fonte inexistente** (`SERIES_BCB_SGS_URL=http://127.0.0.1:9 SERIES_BCB_VALIDADE_S=1`, porta 8003): `/v1/indicadores/atuais` respondeu **502 `fonte-indisponivel` em 4 ms**, com "série 432 (…)" e "série 13522 (…)" no `detail`. Na mesma instância, `/v1/expectativas` respondeu **200 em 0,22 s**: a falha de uma fonte não afetou a outra.
- **SGS real em 503:** 502 `fonte-indisponivel` em menos de 0,4 s, citando as séries.
- **SGS real travando:** 504 `fonte-lenta` em 10,02 s, dentro do prazo de 10 s + 2 s.
