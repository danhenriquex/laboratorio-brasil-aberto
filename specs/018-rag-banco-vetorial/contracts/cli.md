# Contrato da linha de comando: S1

Os comandos rodam em `experiments/python/rag-trilha`. Os bancos sobem com `docker compose -f bancos/compose.yaml --profile <banco> up -d` e descem com `down -v`.

| Situação | Comando | Mensagem (resumo) | Saída |
|---|---|---|---|
| carga de um banco | `indexar s1-pgvector-hnsw` | `banco pgvector 0.x: 1910 vetores, índice hnsw halfvec (m 16, ef_construction 64) em N s; espaço X MB; memória em repouso Y MB` | 0 |
| carga já feita | `indexar s1-pgvector-hnsw` | `banco pgvector já carregado com o índice hnsw; use --refazer para refazer` | 0 |
| banco desligado | `indexar` ou `rodar` | `banco pgvector não responde em 127.0.0.1:5433; suba com docker compose -f bancos/compose.yaml --profile pgvector up -d` | 2 |
| carga de outra configuração no banco | `rodar s1-qdrant-hnsw` | `o banco qdrant tem a carga de s1-qdrant-exato; rode indexar s1-qdrant-hnsw` | 2 |
| rodada pelo banco | `rodar s1-qdrant-hnsw --so-busca` | as linhas do R3, mais `vizinhos em comum com a exata: 30 0,997  100 0,990` e `vizinhos devolvidos: menor 100, mediana 100` | 0 |
| rodada sem `--so-busca` | `rodar s1-chroma-hnsw` | `a busca pelo banco só roda com --so-busca no S1` | 2 |
| consulta com filtro | `filtro s1-pgvector-hnsw [--lei <lei>]` | `filtro <lei> (N dispositivos, amplo\|seletivo\|escolhida) [variante]: vieram em média X de E, todos com o atributo: sim; vizinhos em comum: Y; latência p50 Z ms` (E: os esperados, até 30) | 0 |
| carga feita antes do filtro | `filtro s1-qdrant-hnsw` | `a carga de s1-qdrant-hnsw não tem as alteracoes; rode indexar s1-qdrant-hnsw --refazer` | 2 |
| junção | `juncao s1-pgvector-hnsw` | `junção numa consulta: sim; os mesmos vizinhos da busca sozinha em N de N, na mesma ordem em M; latência p50 X ms com a fonte, Y ms sem` (nos outros: `junção numa consulta: não; …`) | 0 |
| corpus sintético (opcional) | `sintetico s1-qdrant-hnsw --n 20000` | `sintético de 20000 vetores em 3072 dimensões no qdrant (hnsw): carga X s, índice Y s; espaço Z MB; memória em repouso W MB` e `latência no cliente: p50 … ms, p95 … ms; dentro do banco: p50 … ms; busca exata em NumPy: p50 … ms; vizinhos devolvidos: menor N` | 0 |
| banco desconhecido ou parâmetro que o banco não tem | qualquer | `banco desconhecido: X` / `o banco qdrant não conhece o parâmetro ef_search` | 2 |
| `halfvec` fora do pgvector, ou `hnsw` em `vector` no pgvector | `indexar` | `o hnsw do pgvector só indexa 3072 dimensões em halfvec` | 2 |

A comparação, a tabela e o resumo são os do R3 e não precisam do banco ligado.
