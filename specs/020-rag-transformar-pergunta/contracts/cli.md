# Contrato da linha de comando: R5

Os comandos rodam em `experiments/python/rag-trilha`.

| Situação | Comando | Mensagem (resumo) | Saída |
|---|---|---|---|
| estimativa sem chamar | `transformar r5-hyde --estimar` | `59 perguntas, técnica hyde, ≈ T tokens; estimativa US$ X (transformação US$ A, embedding US$ B; teto da configuração US$ Y; restam US$ Z no orçamento)` | 0 |
| transformações de uma técnica | `transformar r5-hyde [--ate N]` | a estimativa, o progresso por pergunta e `transformações hyde-r5-v1-gemini-3.5-flash-lite: 59 perguntas, 0 na original; latência p50 X ms, p95 Y ms; custo US$ Z (provedor); vetores gravados` | 0 |
| transformação já feita | `transformar r5-hyde-original` | `as transformações hyde-r5-v1-… já estão completas; use --refazer para refazer` | 0 |
| transformações incompletas | `transformar r5-hyde` | `retomando hyde-r5-v1-… da pergunta N de 59` | 0 |
| estimativa acima do teto | `transformar` | `a estimativa (US$ X) passa do teto da configuração (US$ Y) ou do que resta no orçamento (US$ Z); nada foi chamado` | 2 |
| sem a chave | `transformar` | `OPENROUTER_API_KEY ausente no .env da raiz do laboratório` | 2 |
| provedor com erro | `transformar` | `a transformação falhou na pergunta N depois de 3 tentativas: <status>; as transformações ficam incompletas e o gasto até aqui foi lançado` | 3 |
| modelo Qwen | qualquer | `modelos Qwen ficam fora da trilha` | 2 |
| notas com a busca transformada | `reranquear r5-hyde-transformada [--estimar]` | a do R4, com `P pares, R reaproveitados de r4-voyage-artigo, N novos` na estimativa e no resumo | 0 |
| notas sem as transformações | `reranquear r5-hyde-original` | `as transformações hyde-r5-v1-… não estão completas; rode transformar r5-hyde` | 2 |
| reaproveitar notas de outro reranker | `reranquear` | `as notas de r4-… são de outro reranker ou de outra versão; não dá para reaproveitar` | 2 |
| rodada com transformação | `rodar r5-hyde --so-busca` | as linhas do R4, mais `transformação hyde (r5-v1, gemini-3.5-flash-lite): 0 na original; latência p50 X ms; US$ Y por mil perguntas` | 0 |
| rodada sem as transformações | `rodar r5-hyde --so-busca` | `as transformações hyde-r5-v1-… não estão completas; rode transformar r5-hyde` | 2 |
| vetores ausentes ou diferentes | `rodar` | `os vetores de hyde-r5-v1-… faltam ou não batem com o sha256 guardado; rode transformar --vetorizar` | 2 |
| só vetorizar de novo | `transformar r5-hyde --vetorizar` | refaz só os vetores, a partir dos textos guardados, com a estimativa do embedding | 0 |

A comparação, a tabela, o resumo e a página são os do R4 e leem só as rodadas, as transformações e as notas guardadas. A comparação de duas rodadas ganha o recall@30 ao lado, porque a transformação pode mudar os candidatos.
