# Fixtures do Banco Central (E2)

Respostas das fontes usadas pelos testes do serviço `series-bcb`, que nunca chamam a rede (Constituição IV, FR-022).

- **Reais:** copiadas sem alteração de [`specs/006-series-bcb/sondagem-2026-12-05/`](../../../specs/006-series-bcb/sondagem-2026-12-05/), gravadas em **2026-12-05, entre 12:21 e 12:26 UTC** ([research.md](../../../specs/006-series-bcb/research.md)). As URLs abaixo foram reconstruídas a partir do nome de cada arquivo e da consulta descrita no research.
- **Sintéticas:** escritas à mão ou geradas por [`gerar_sinteticos.py`](gerar_sinteticos.py), a partir da forma das reais. Não representam valores publicados.

Bases: `SGS = https://api.bcb.gov.br/dados/serie` e `OData = https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata`.

## SGS

| Arquivo | Origem | Tipo |
|---|---|---|
| `sgs-432-2010-a-2019.json` | `{SGS}/bcdata.sgs.432/dados?formato=json&dataInicial=01/01/2010&dataFinal=31/12/2019` (200, 3.652 observações) | real |
| `sgs-433-ultimos-2.json` | `{SGS}/bcdata.sgs.433/dados/ultimos/2?formato=json` | real |
| `sgs-13522-ultimos-2.json` | `{SGS}/bcdata.sgs.13522/dados/ultimos/2?formato=json` | real |
| `sgs-433-1970-a-1985.json` | `{SGS}/bcdata.sgs.433/dados?formato=json&dataInicial=01/01/1970&dataFinal=31/12/1985` (começa em 01/01/1980) | real |
| `sgs-433-2024-01-a-03.json` | `{SGS}/bcdata.sgs.433/dados?formato=json&dataInicial=01/01/2024&dataFinal=31/03/2024` | real |
| `sgs-4390-2024.json` | `{SGS}/bcdata.sgs.4390/dados?formato=json&dataInicial=01/01/2023&dataFinal=31/12/2024`, só as 12 observações de 2024 (gravado em 2026-12-15 para o E9) | real |
| `sgs-432-mais-de-10-anos-406.json` | `{SGS}/bcdata.sgs.432/dados?formato=json&dataInicial=…` com mais de 10 anos (406) | real |
| `sgs-433-futuro-404.json` | `{SGS}/bcdata.sgs.433/dados?formato=json` com período no futuro (404 `Value(s) not found`) | real |
| `sgs-432-ultimo.json` | forma de `{SGS}/bcdata.sgs.432/dados/ultimos/1?formato=json`; a sondagem não gravou um `ultimos/1` da 432 | sintético |
| `sgs-13522-ultimo.json` | o último item de `sgs-13522-ultimos-2.json` | sintético (derivado de real) |
| `sgs-432-2000-a-2009.json` | uma observação por dia corrido de 01/01/2000 a 31/12/2009, valor `19.00` (`gerar_sinteticos.py`) | sintético |
| `sgs-432-2020-a-hoje.json` | uma observação por dia corrido de 01/01/2020 a 05/12/2026, valor `15.00` (`gerar_sinteticos.py`) | sintético |
| `sgs-valor-nao-numerico.json` | valor `"n/d"` | sintético |
| `sgs-data-invalida.json` | data `"2026-12-01"` (fora do `dd/MM/aaaa`) | sintético |
| `sgs-campo-ausente.json` | item sem `valor` | sintético |
| `sgs-pagina-html.html` | página HTML no lugar do JSON | sintético |
| `sgs-20749-periodo.json` | forma de `{SGS}/bcdata.sgs.20749/dados?formato=json&dataInicial=01/01/2020&dataFinal=…`, com os dois últimos pontos observados na sondagem do E5 em 2026-12-13 (01/09/2026: 26.18; 01/10/2026: 26.32; [`specs/008-simulador-credito/sondagem-2026-12-13/`](../../../specs/008-simulador-credito/sondagem-2026-12-13/README.md)) | sintético (derivado de real) |
| `sgs-20749-desordenado.json` | os mesmos pontos em ordem decrescente, como o SGS devolveu as séries 25497 e 25498 na sondagem do E5 | sintético (derivado de real) |

## Expectativas de mercado (Focus, OData)

| Arquivo | Origem | Tipo |
|---|---|---|
| `focus-anuais-ipca-e-selic-top40.json` | `{OData}/ExpectativasMercadoAnuais?$filter=(Indicador eq 'IPCA' or Indicador eq 'Selic') and baseCalculo eq 0&$orderby=Data desc&$top=40&$select=Indicador,Data,DataReferencia,Mediana,numeroRespondentes&$format=json` (40 linhas, data mais recente 2026-11-27) | real |
| `focus-filtro-malformado-400.txt` | `{OData}/ExpectativasMercadoAnuais?$filter=…` malformado (400, sem `Content-Type`, JSON embrulhado em `/* */`) | real |
| `focus-sem-value.json` | envelope sem `value` | sintético |
