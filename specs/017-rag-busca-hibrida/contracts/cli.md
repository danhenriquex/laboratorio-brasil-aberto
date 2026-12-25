# Contrato da linha de comando: acréscimos do R3

O R3 estende o [contrato do R2](../../016-rag-divisao/contracts/cli.md). Os comandos continuam iguais, salvo o que está abaixo.

| Comando | O que muda | Rede |
|---|---|---|
| `rag-trilha indexar <configuracao>` | Com `busca: {tipo: esparsa}`, divide o corpus pela divisão do bloco `trecho`, prepara o texto e grava o índice esparso em `dados/esparso/<versao>/<nome>/`, copiado para `indices/esparso--<nome>.json`. Não abre lançamento no orçamento. Com `busca: {tipo: hibrida}`, monta o índice esparso do bloco `esparsa`; o denso tem de existir | não |
| `rag-trilha rodar <configuracao> --so-busca` | Com a esparsa, busca pelo BM25 na unidade da divisão e entrega o artigo. Com a híbrida, funde pela RRF as listas de artigos da densa e da esparsa. Registra a busca, a unidade, o `k_rrf`, o tempo de busca e as perguntas sem palavra do corpus | não |
| `rag-trilha comparar <rodada-a> <rodada-b>` | O teste do sinal e o bootstrap com 2.000 e com 4.000 caracteres, o de 2.000 primeiro, ao lado do recall@30 | não |
| `rag-trilha tabela <rodada>... [--saida arquivo.md]` | Acrescenta a busca, a unidade, o recall com 2.000 caracteres e o tempo de busca | não |

## Recusas novas

| Situação | Comando | Mensagem (resumo) | Saída |
|---|---|---|---|
| `busca` desconhecida, ou parâmetro inválido (`preparo` diferente de `portugues`, `k1` ≤ 0, `b` fora de 0 a 1, `k_rrf` ≤ 0) | `indexar`, `rodar` | `busca desconhecida: <tipo>` ou `a busca <tipo> precisa de <parâmetro>` | 2 |
| Esparsa ou híbrida sem `--so-busca` | `rodar` | `a busca <tipo> só roda com --so-busca até o redator usar o R3` | 2 |
| Híbrida com a densa sem `entrega: artigo` | `rodar` | `a híbrida funde artigos: a densa precisa de entrega: artigo` | 2 |
| Índice esparso ausente, incompleto, ou de outra divisão, preparo ou textos | `rodar` | `índice esparso <nome> incompleto ou ausente; rode indexar <configuracao>` | 2 |
| Índice denso ausente na híbrida | `rodar` | a mensagem do R2 | 2 |

O formato do `indice.json` esparso está em [`indice-esparso.schema.json`](indice-esparso.schema.json).
