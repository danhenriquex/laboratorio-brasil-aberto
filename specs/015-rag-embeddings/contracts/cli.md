# Contrato da linha de comando: acréscimos do R1

O R1 estende o [contrato do R0](../../014-rag-conjunto-avaliacao/contracts/cli.md). Os comandos do R0 continuam iguais, salvo o que está abaixo.

| Comando | O que muda | Rede |
|---|---|---|
| `rag-trilha indexar <configuracao>` | Vetoriza o corpus e as 69 perguntas com o formato da configuração e grava o índice com o estado e as medidas (`indice.json`, copiado para `indices/<modelo>.json`). Com `fornecedor: openrouter`, chama o OpenRouter em lotes, com teto e lançamento no orçamento. Um índice `completo` com o mesmo formato não é refeito; `--refazer` força | local: só para baixar o modelo; openrouter: sim |
| `rag-trilha rodar <configuracao> --so-busca` | Usa só o índice guardado e registra o índice usado e o recall das sanções e dos demais | não |
| `rag-trilha comparar <rodada-a> <rodada-b>` | Acrescenta o teste do sinal, o intervalo por bootstrap e as sanções, A → B | não |
| `rag-trilha tabela <rodada>... [--saida arquivo.md]` | Novo. Uma linha por rodada, com a busca por tipo, as sanções e as medidas e o custo do índice | não |

## Recusas novas

| Situação | Comando | Mensagem (resumo) | Saída |
|---|---|---|---|
| Índice ausente ou incompleto | `rodar` | `índice de <modelo> incompleto ou ausente; rode indexar <configuracao>` | 2 |
| Índice com formato diferente do da configuração | `rodar` | `o índice de <modelo> foi feito com outro formato; rode indexar --refazer <configuracao>` | 2 |
| Índice de outro texto do corpus, ou pergunta aprovada que não está no índice | `rodar` | `o índice de <modelo> não bate com o corpus …` ou `a pergunta <id> não está no índice de <modelo>; rode indexar --refazer` | 2 |
| Falha do modelo local no meio | `indexar` | `índice de <modelo> incompleto: <erro>`; o `indice.json` fica `incompleto`, com o motivo | 3 |
| Configuração `openrouter` sem `preco` ou sem `teto_por_indexacao_usd` | `indexar` | `a configuração <nome> não tem <campo>` | 2 |
| Chave ausente | `indexar` com `openrouter` | `defina OPENROUTER_API_KEY no .env` | 2 |
| Teto da indexação ou do orçamento atingido | `indexar` | índice gravado como `incompleto`, com o motivo; o gasto vai para o orçamento | 3 |
| Erro do provedor (4xx, 5xx, prazo) | `indexar` | índice `incompleto`, mensagem sem a chave | 3 |
| Formato sem `{texto}` | `indexar`, `rodar` | `o formato de <pergunta/trecho> precisa ter {texto}` | 2 |

O formato do `indice.json` está em [`indice.schema.json`](indice.schema.json).
