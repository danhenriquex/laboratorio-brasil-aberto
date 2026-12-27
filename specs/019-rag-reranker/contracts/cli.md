# Contrato da linha de comando: R4

Os comandos rodam em `experiments/python/rag-trilha`.

| Situação | Comando | Mensagem (resumo) | Saída |
|---|---|---|---|
| estimativa sem chamar | `reranquear r4-cohere-artigo --estimar` | `69 perguntas, N pares, ≈ T tokens; estimativa US$ X (teto da configuração US$ Y; restam US$ Z no orçamento)` | 0 |
| notas de um comercial | `reranquear r4-cohere-artigo` | a estimativa, o progresso por pergunta e `notas de r4-cohere-artigo: 69 perguntas, N pares, cortados 0; latência p50 X ms, p95 Y ms; custo US$ Z (provedor)` | 0 |
| notas do aberto | `reranquear r4-bge-artigo [--ate N]` | `modelo BAAI/bge-reranker-v2-m3 carregado em X s (4 threads)`, o progresso e o mesmo resumo, com o custo US$ 0 | 0 |
| notas já completas | `reranquear r4-bge-artigo` | `as notas de r4-bge-artigo já estão completas; use --refazer para refazer` | 0 |
| notas incompletas | `reranquear r4-bge-artigo` | `retomando r4-bge-artigo da pergunta N de 69` | 0 |
| estimativa acima do teto | `reranquear` | `a estimativa (US$ X) passa do teto da configuração (US$ Y) ou do que resta no orçamento (US$ Z); nada foi chamado` | 2 |
| sem a chave | `reranquear` num comercial | `OPENROUTER_API_KEY ausente no .env da raiz do laboratório` | 2 |
| provedor com erro | `reranquear` | `o rerank falhou na pergunta N depois de 3 tentativas: <status>; as notas ficam incompletas e o gasto até aqui foi lançado` | 3 |
| modelo Qwen | qualquer | `modelos Qwen ficam fora da trilha` | 2 |
| rodada com reranker | `rodar r4-cohere-artigo --so-busca` | as linhas do R3, mais `reranker cohere/rerank-5-pro (artigo): N pares por pergunta, cortados C; latência p50 X ms` | 0 |
| rodada sem as notas | `rodar r4-bge-artigo --so-busca` | `as notas de r4-bge-artigo não estão completas; rode reranquear r4-bge-artigo` | 2 |
| notas de outra versão do corpus ou do conjunto | `rodar` | `as notas de r4-… são de outra versão do corpus ou do conjunto; rode reranquear --refazer` | 2 |
| posição dos essenciais | `posicao <rodada> [<rodada> …] --perguntas par-07,cc-10,vs-03` | uma linha por pergunta e rodada: `cc-10  r4-bge-artigo  essencial art-252 na posição 2 (densa: 9)` | 0 |

A comparação, a tabela e o resumo são os do R3 e leem só as rodadas e as notas guardadas.
