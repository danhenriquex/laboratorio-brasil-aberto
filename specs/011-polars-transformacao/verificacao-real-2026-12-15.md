# Verificação real do E11 (2026-12-15)

Execução com os arquivos reais da CVM, de 2010 a 2025, na noite de 2026-12-15 (horário de Brasília; 2026-12-16 em UTC).

## Ambiente

Apple M1, 8 CPUs, 8 GB; macOS 15.8.3 (arm64); Python 3.15.3; DuckDB 2.0.1; pandas 3.1.2; dbt-core 1.12.8 com dbt-duckdb 1.12.0; polars 2.2.0 (8 threads no pool).

## 1. Medição das três formas (SC-001 a SC-003)

`uv run python scripts/medir_transformacoes.py --anos <anos> --repeticoes 3 --dados <pasta>`, com os zips baixados no E9 e reaproveitados. As três formas rodaram na mesma rodada, cada construção num processo próprio. A memória é a máxima do processo (pandas e polars) ou dos subprocessos (dbt). A transformação inclui a gravação da tabela `arquivos`.

### 2023–2024 (1.441 documentos, 1.438 entregues, 1.028.198 linhas lidas), 2026-12-16T02:43:01Z

| Forma | Transformação | Verificação | Total | Memória máxima | Repetições (transformação; memória) |
|---|---|---|---|---|---|
| pandas | 2,46 s | 0,060 s | 2,51 s | 249,8 MB | 2,72 · 2,46 · 2,35 s; 250 · 229 · 285 MB |
| dbt | 3,98 s | 2,51 s | 6,46 s | 820,8 MB | 4,57 · 3,98 · 3,89 s; 840 · 821 · 768 MB |
| polars | 0,55 s | 0,047 s | 0,60 s | 623,9 MB | 0,73 · 0,53 · 0,55 s; 624 · 611 · 625 MB |

### 2010–2025 (10.837 documentos, 10.831 entregues, 7.117.708 linhas lidas), 2026-12-16T02:43:34Z

| Forma | Transformação | Verificação | Total | Memória máxima | Repetições (transformação; memória) |
|---|---|---|---|---|---|
| pandas | 13,65 s | 0,052 s | 13,70 s | 468,8 MB | 13,65 · 13,65 · 13,47 s; 469 · 490 · 454 MB |
| dbt | 14,06 s | 2,80 s | 16,85 s | 1.830,4 MB | 15,43 · 13,41 · 14,06 s; 1.802 · 2.220 · 1.830 MB |
| polars | 2,67 s | 0,048 s | 2,71 s | 1.262,9 MB | 2,93 · 2,66 · 2,67 s; 1.263 · 1.260 · 1.275 MB |

- **Paridade (SC-001):** com 2 e com 16 anos, 0 diferenças da forma dbt e 0 da forma polars em relação à base pandas, em todas as tabelas.
- **Verificações:** iguais nas três formas. Nenhum erro. Avisos com 16 anos: `contas_obrigatorias_geral` 7, `roe_plausivel` 50, `liquidez_plausivel` 147, `margem_plausivel` 226 (os mesmos do E9).
- **Tamanho das regras (SC-003)**, linhas com código, já com o `giro_do_ativo`: pandas 414 (`pandas_.py` 328 + `tabelas.py` 34 + `verificacoes.py` 52), polars 455 (369 + 34 + 52), dbt 458 (SQL e Jinja 391 + YAML 67).

## 2. De onde vem a memória da forma polars (sondagem)

Um script à parte mediu a memória máxima de um processo que só faz uma parte da forma polars, com os 16 anos:

| O que o processo faz | Threads | Tempo | Memória máxima |
|---|---|---|---|
| lê cada CSV com `polars_.ler` e descarta | 8 | 2,22 s | 565 MB |
| lê os índices e as demonstrações, filtra as contas usadas | 8 | 2,44 s | 994 MB |
| `polars_.transformar` inteiro | 1 | 3,71 s | 1.053 MB |
| `polars_.transformar` inteiro | 2 | 2,96 s | 1.130 MB |
| `polars_.transformar` inteiro | 4 | 2,77 s | 1.016 MB |
| `polars_.transformar` inteiro | 8 | 2,72 s | 997 MB |

- O pico vem da leitura: só ler e descartar já leva o processo a 565 MB, e o maior CSV tem 33 MB (1,3 GB no total). O que a forma guarda depois do filtro é pequeno.
- O número de threads quase não muda a memória: com 1 thread, a forma usa cerca de 1 GB e fica 36% mais lenta.
- **Não determinado:** por que a memória não volta entre um arquivo e outro. A hipótese do research (a conversão de latin-1 para UTF-8 do arquivo inteiro) explica algumas cópias de um arquivo, não 565 MB. A hipótese mais provável, não verificada, é o alocador guardando a memória liberada. A alternativa do R3 (converter para UTF-8 em fluxo e usar `scan_csv`) não foi medida.
- A diferença entre a sondagem (cerca de 1 GB) e a medição (1,26 GB) é o resto da construção no mesmo processo: a tabela `arquivos` e as verificações no DuckDB.

## 3. Carga real pelo serviço com a forma polars (SC-004)

`INDICADORES_TRANSFORMACAO=polars INDICADORES_PORTA=8033 INDICADORES_DADOS=<pasta nova> uv run indicadores-cvm`, sem o E2 no ar (nada respondendo na porta dele).

| Carga | Tempo | Estado | Etapas |
|---|---|---|---|
| 1ª, 2010–2025, pasta vazia (download real) | 25,5 s | `concluida` | download 20,3 s, extração 1,1 s, transformação 3,9 s, verificação 0,07 s |
| 2ª, os mesmos anos | 7,6 s | `inalterada` | download 7,4 s (16 anos `inalterado`) |

- `GET /v1/base`: `transformacao: polars`, 16 anos, 10.837 documentos, só os avisos acima.
- Os 16 zips baixados nesta carga têm o mesmo SHA-256 dos zips da medição.
- A base do serviço comparada com a base pandas da medição: 0 diferenças nas tabelas finais. Só diferem a tabela `arquivos` (instantes do download) e a `construcao`, que só o serviço grava.
- **p95:** 200 pedidos de indicadores de 10 anos (2015–2024), alternando 5 empresas: mediana 7,5 ms, **p95 9,7 ms**, p99 22,1 ms, máximo 44,9 ms. No E9: 8,2 ms (pandas) e 11,1 ms (dbt).
- Petrobras 2024: `giro_do_ativo` `0.44` (razão), `roe` `9.81` (%).
- A transformação dentro do serviço (3,9 s, numa única carga) foi mais lenta que a mediana do script (2,7 s). No serviço, a carga roda numa thread do servidor, e não num processo só dela. A diferença não foi investigada.
