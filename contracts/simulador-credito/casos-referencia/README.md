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
- **Seguro (R4):** fixo, ou percentual do saldo antes da parcela, arredondado; pago também na carência.
- **Tarifas:** as à vista saem do valor liberado; as incorporadas entram no valor financiado.
- **IOF (R8):** diário = `Σ A_k × proporção × alíquota diária × min(dias_k, 365)`, arredondado uma vez; adicional = `round(F × 0,38%)`. A soma usa o cronograma sem pagamentos extras. Com juros da carência incorporados, a proporção é `F / saldo no fim da carência`; sem isso, 1. Com o IOF incorporado, `F = desejado + tarifas incorporadas + IOF(F)`, por ponto fixo em centavos (até 50 voltas). Alíquotas: pessoa física 0,0082% ao dia desde 2022-01-01; pessoa jurídica 0,0041% de 2022-01-01 a 2025-05-22 e 0,0082% desde 2025-07-16; adicional de 0,38%.
- **CET (R9):** bisseção de 0 a 100.000% a.a., até o intervalo ficar abaixo de 10⁻¹⁴, com `Σ FC_j / (1+x)^(dias_j/365) = valor liberado` e a potência fracionária do `decimal`; anual com 2 casas meio para o par, e mensal equivalente com 6 casas. O Java desconta de outro jeito (um fator diário elevado aos intervalos), e a conferência entre os dois é o objetivo.
- **Carência (R4, R5):** nos `c` primeiros meses não há amortização. Com juros pagos, a parcela é `J + seguro` e o saldo não muda; com juros incorporados, `J` soma ao saldo e a parcela é só o seguro. A amortização começa no mês `c + 1`, sobre o saldo do fim da carência, com `prazo_meses` parcelas.
- **Pagamentos extras (R4):** o extra do mês `k` é pago junto com a parcela `k` e abate o saldo (no máximo o saldo; se zerar, a tabela termina ali). Com `reduzir_prazo`, o valor de referência (prestação Price ou amortização SAC) continua o mesmo, e a tabela acaba antes; com `reduzir_parcela`, o valor de referência é recalculado sobre o novo saldo com as parcelas que faltam.
- **Economia de juros:** juros pagos da mesma simulação sem pagamentos extras menos os juros pagos desta.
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

Todo caso traz o CET esperado (`cet.anual` e `cet.mensal_equivalente`). Os casos abaixo cobrem IOF, seguro e tarifas (SC-003); o nome do arquivo diz o sistema.

| Arquivo | Valor | Prazo | Taxa | Contratação | Origem |
|---|---|---|---|---|---|
| `price-custos-pf-iof-a-vista-24m` | 20.000,00 | 24 | 1,5% a.m. | 2026-03-10 | Pessoa física, IOF à vista; o prazo passa do teto de 365 dias |
| `sac-custos-pf-iof-incorporado-tarifa` | 60.000,00 | 48 | 2,1% a.m. | 2026-12-13 | IOF incorporado (ponto fixo) e tarifa de cadastro incorporada |
| `price-custos-pj-2024` | 150.000,00 | 36 | 1,2% a.m. | 2024-06-10 | Pessoa jurídica em 2024 (0,0041% ao dia) |
| `sac-custos-pj-2026` | 150.000,00 | 36 | 1,2% a.m. | 2026-02-10 | Pessoa jurídica em 2026 (0,0082% ao dia), IOF incorporado |
| `price-custos-seguro-percentual-tarifa-a-vista` | 250.000,00 | 120 | 0,85% a.m. | 2025-08-20 | Seguro de 0,03% do saldo, tarifa e IOF à vista |
| `sac-custos-seguro-fixo-iof-isento` | 300.000,00 | 360 | 0,75% a.m. | 2026-05-05 | Seguro fixo e IOF isento por declaração |
| `price-custos-curto-todos` | 8.000,00 | 12 | 3,5% a.m. | 2026-11-30 | IOF incorporado, seguro fixo e tarifas à vista e incorporada |

Os casos de carência (SC-005) existem nos dois sistemas (`price-*` e `sac-*`):

| Cenário | Valor | Prazo | Taxa | Contratação | Carência | Origem |
|---|---|---|---|---|---|---|
| `carencia-6m-pagos` | 30.000,00 | 36 | 1,8% a.m. | 2026-04-15 | 6 meses, juros pagos | O saldo fica igual ao financiado até a 7ª parcela |
| `carencia-12m-incorporados` | 200.000,00 | 240 | 0,9% a.m. | 2026-01-20 | 12 meses, juros incorporados | O saldo cresce, e a amortização começa sobre ele |
| `carencia-3m-incorporados-iof-seguro` | 15.000,00 | 24 | 2,5% a.m. | 2026-06-30 | 3 meses, juros incorporados | IOF incorporado (base pela parte de principal) e seguro de 0,05% do saldo também na carência |
| `carencia-1m-pagos-iof-seguro-fixo` | 9.000,00 | 12 | 12% a.a. | 2026-12-13 | 1 mês, juros pagos | IOF à vista e seguro fixo |

Os casos de pagamentos extras (SC-005) também existem nos dois sistemas:

| Cenário | Valor | Prazo | Taxa | Contratação | Extras | Origem |
|---|---|---|---|---|---|---|
| `extra-unico-reduzir-prazo` | 50.000,00 | 60 | 1,2% a.m. | 2026-02-15 | 10.000,00 no mês 12, reduzir prazo | O prazo final cai; o valor de referência não muda |
| `extra-unico-reduzir-parcela` | 50.000,00 | 60 | 1,2% a.m. | 2026-02-15 | 10.000,00 no mês 12, reduzir parcela | O mesmo extra recalculando o valor de referência sobre 48 parcelas |
| `extras-varios-dois-efeitos` | 120.000,00 | 120 | 0,95% a.m. | 2026-05-10 | meses 6, 24 e 60, os dois efeitos | Vários extras na mesma simulação |
| `extra-quita` | 20.000,00 | 36 | 2% a.m. | 2026-08-01 | 50.000,00 no mês 10 | O extra passa do saldo: quita, e a tabela termina na 10ª parcela |
| `extras-carencia-iof-seguro` | 40.000,00 | 48 | 1,6% a.m. | 2026-03-31 | meses 8 e 20 | Carência de 3 meses incorporada, IOF à vista sobre o cronograma sem extras e seguro de 0,04% do saldo |
