# Contrato da linha de comando: acréscimos do R2

O R2 estende o [contrato do R1](../../015-rag-embeddings/contracts/cli.md). Os comandos continuam iguais, salvo o que está abaixo.

| Comando | O que muda | Rede |
|---|---|---|
| `rag-trilha indexar <configuracao>` | Lê o bloco `trecho` da configuração, divide o corpus e grava o índice da divisão em `dados/vetores/<modelo>/<versao>/divisoes/<nome>/`, copiado para `indices/<modelo>--<nome>.json`. A divisão por dispositivo continua na pasta do R1. As perguntas são copiadas do índice por dispositivo do mesmo modelo quando ele está completo e tem o mesmo formato. Na `semantica`, o corte usa os vetores do índice por dispositivo, que precisa existir | openrouter: sim, só para os trechos |
| `rag-trilha rodar <configuracao> --so-busca` | Usa o índice da divisão; as métricas contam os dispositivos cobertos pelos trechos; registra o recall com orçamento de 2.000, 4.000 e 8.000 caracteres, o texto entregue nos 30 primeiros e a citação exata. Com `entrega: artigo`, busca no índice por dispositivo e entrega os artigos | não |
| `rag-trilha comparar <rodada-a> <rodada-b>` | Acrescenta o teste do sinal e o bootstrap também no recall com 4.000 caracteres, ao lado do recall@30 | não |
| `rag-trilha tabela <rodada>... [--saida arquivo.md]` | Acrescenta a divisão, o recall com 4.000 caracteres, o texto entregue, a citação exata e o tamanho dos trechos | não |

## Recusas novas

| Situação | Comando | Mensagem (resumo) | Saída |
|---|---|---|---|
| Regra de divisão desconhecida, ou parâmetro faltando ou inválido (sobreposição maior ou igual ao tamanho, número de trechos menor que 1) | `indexar`, `rodar` | `a divisão <regra> precisa de <parâmetro>` ou `divisão desconhecida: <regra>` | 2 |
| `semantica` sem o índice por dispositivo completo do mesmo modelo | `indexar` | `a divisão semântica usa os vetores do índice por dispositivo de <modelo>; rode indexar <configuração por dispositivo>` | 2 |
| `entrega: artigo` com divisão diferente de `dispositivo` | `rodar` | `a entrega por artigo só vale com a busca por dispositivo` | 2 |
| Índice da divisão ausente, incompleto, ou de outra divisão ou outros textos | `rodar` | as mensagens do R1, com o nome da divisão: `índice de <modelo> (<divisão>) incompleto ou ausente; rode indexar <configuracao>` | 2 |

O formato do `indice.json` está em [`indice.schema.json`](indice.schema.json), que estende o do R1 com `divisao`, `tamanho_trechos` e `perguntas_reaproveitadas`.
