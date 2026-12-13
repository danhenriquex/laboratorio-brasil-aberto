# Sondagem do SGS (Banco Central) para o E5 — 2026-12-13

Chamadas reais a `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados/ultimos/{n}?formato=json`, feitas em 2026-12-13, entre cerca de 16:05 e 16:28 UTC, durante o `/speckit-plan`. São insumo do research (R11), não fixtures.

## Valores observados (rodada com 3 s entre chamadas e User-Agent próprio)

| Série | Nome oficial (abreviado) | Unidade | Últimos pontos |
|---|---|---|---|
| 20714 | Taxa média de juros das operações de crédito - Total | % a.a. | 01/09/2026: 32.38; 01/10/2026: 32.93 |
| 20716 | ... - Pessoas físicas - Total | % a.a. | 01/09/2026: 38.54; 01/10/2026: 38.40 |
| 20749 | ... recursos livres - PF - Aquisição de veículos | % a.a. | 01/09/2026: 26.18; 01/10/2026: 26.32 |
| 20772 | ... recursos direcionados - PF - Financiamento imobiliário com taxas de mercado | % a.a. | 01/09/2026: 14.20; 01/10/2026: 14.05 |
| 25497 | Taxa média mensal ... PF - imobiliário com taxas de mercado | % a.m. | 01/10/2026: 1.10; 01/09/2026: 1.11 (**ordem decrescente**) |
| 25498 | Taxa média mensal ... PF - imobiliário com taxas reguladas | % a.m. | 01/10/2026: 0.82; 01/09/2026: 0.87; 01/08/2026: 0.87 (**ordem decrescente**) |

Nomes e unidades conferidos no portal de dados abertos do BCB (`dadosabertos.bcb.gov.br/dataset/<código>-...`).

## Comportamentos observados

1. **Recusa com status 200 e HTML:** na primeira rodada (7 chamadas seguidas, sem intervalo, com o User-Agent padrão do curl), 20749, 20772, 20773 e 20716 vieram com status **200** e uma página HTML "Requisição inválida!" com um código de erro, em vez de JSON, intercaladas com respostas normais de 20714, 25497 e 25498. Repetidas com 3 s de intervalo e outro User-Agent, responderam JSON normalmente. A página tem a forma típica de um firewall de aplicação, que barra pedidos antes de chegarem à API; a causa (taxa de pedidos, User-Agent ou instabilidade) é **[não verificada]**: a quarta rodada, já com intervalo e User-Agent próprio, terminou em 503 (item 3).
2. **Ordem não garantida em `ultimos/N`:** 25497 e 25498 vieram em ordem decrescente; as demais, crescente.
3. **Bloqueio depois de várias rodadas:** às 16:26–16:28 UTC, a quarta rodada teve 4 consultas sem resposta em 20 s e depois **503** com HTML (`sgs-503-cabecalhos.txt`, `sgs-503-corpo.html`). A sondagem foi interrompida ali, para não insistir na fonte. Se é limite de taxa ou instabilidade: **[não verificado]**.
4. **Bloqueio também no navegador:** por volta das 19:15 UTC (16:15 em Brasília), a página de metadados do SGS aberta no navegador do usuário, na mesma rede, também respondeu "Requisição inválida". Isso sugere um bloqueio por endereço de origem, e não só pelo cliente usado. A causa e a duração do bloqueio são **[não verificadas]**. Lição: na execução real, no máximo uma consulta por série, com intervalo entre elas.
5. **Defasagem:** o último ponto das séries mensais em 2026-12-13 é 01/10/2026 (cerca de dois meses), coerente com a publicação no fim do mês seguinte descrita nas notas do BCB.
