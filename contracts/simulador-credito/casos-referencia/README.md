# Casos de referência do simulador de crédito (E5)

Cada arquivo `*.json` desta pasta traz um pedido (`pedido`, no formato de `POST /v1/simulacoes`) e o resultado esperado (`esperado`). O `gerar_casos.py` produz os arquivos a partir de uma implementação **independente** das regras: Python com `decimal` e só a biblioteca padrão, sem olhar o código Java nem compartilhar estrutura com ele (research R15). Os testes do serviço Java comparam cada linha da tabela, centavo a centavo, com estes arquivos.

Gerados em 2026-12-13. Para regenerar:

```bash
cd contracts/simulador-credito/casos-referencia
uv run --no-project python gerar_casos.py
```

Regenerar não deve mudar nenhum arquivo (`git diff` vazio). Se mudar, as regras mudaram, e a mudança precisa estar no research.

## Regras implementadas

- **Precisão (R3):** `decimal` com 34 dígitos. Dinheiro é arredondado para centavos no momento em que nasce, com `ROUND_HALF_UP`. Taxas em percentual são exibidas com 6 casas, com `ROUND_HALF_EVEN`, e usadas sem arredondar no cálculo.
- **Taxa (R6):** a taxa anual vira mensal por equivalência composta, `i_m = (1 + i_a)^(1/12) − 1`, com a potência fracionária do `decimal`. O serviço Java usa outro método (Newton, `exp` e `ln`); a conferência entre os dois é o objetivo.
- **Price (R4):** prestação `P = round(S·i / (1 − (1+i)^−n))`; com `i = 0`, `P = round(S/n)`. Juros `J = round(S·i)` e amortização `A = P − J`.
- **SAC (R4):** amortização `A = round(S/n)`, juros `J = round(S·i)` e parcela `A + J`.
- **Última parcela (R4):** `A = S`, o saldo restante, e a parcela é `A + J`. É a única linha que absorve a diferença de centavos.
- **A amortização nunca passa do saldo:** quando a alcança antes do prazo (centavos arredondados para cima num prazo longo, ou um pagamento extra), a tabela termina ali.
- **Vencimentos (R5):** a parcela `k` vence na data de contratação mais `k` meses, sempre contados da contratação; quando o dia não existe no mês, vale o último dia do mês.

## Casos

Os cenários abaixo existem nos dois sistemas (`price-*` e `sac-*`). Os 10 primeiros cumprem o SC-001; o último cobre o fim antecipado da tabela.

| Cenário | Valor | Prazo | Taxa | Contratação | Origem |
|---|---|---|---|---|---|
| `1290-4m-1_99am` | 1.290,00 | 4 | 1,99% a.m. | 2026-01-15 | Exemplo conferido na Calculadora do Cidadão (R10): prestação Price 338,70 |
| `100000-12m-taxa-zero` | 100.000,00 | 12 | 0 | 2026-03-10 | Taxa zero: 11 × 8.333,33 e a última 8.333,37 |
| `5000-1m-2am` | 5.000,00 | 1 | 2% a.m. | 2026-02-01 | Prazo de 1 mês |
| `300000-600m-0_9am` | 300.000,00 | 600 | 0,9% a.m. | 2026-04-05 | Prazo máximo |
| `100-6m-1am` | 100,00 | 6 | 1% a.m. | 2026-05-20 | Valor mínimo |
| `100000000-360m-0_75am` | 100.000.000,00 | 360 | 0,75% a.m. | 2026-06-30 | Valor máximo |
| `50000-48m-12aa` | 50.000,00 | 48 | 12% a.a. | 2026-07-07 | Taxa anual (mensal 0,948879%) |
| `2000-10m-30am` | 2.000,00 | 10 | 30% a.m. | 2026-08-08 | Taxa no limite |
| `10000-13m-1_5am-31jan` | 10.000,00 | 13 | 1,5% a.m. | 2024-01-31 | Vencimento em 29/02/2024 e nos fins de mês curtos |
| `123456_78-37m-2_345678am` | 123.456,78 | 37 | 2,345678% a.m. | 2025-10-31 | Todas as casas permitidas |
| `100-600m-0am` | 100,00 | 600 | 0 | 2026-09-15 | A amortização arredondada (0,17) zera o saldo na parcela 589 |

As fases seguintes do E5 acrescentam casos com IOF, seguro, tarifas e CET (US3), carência (US5) e pagamentos extras (US6).
