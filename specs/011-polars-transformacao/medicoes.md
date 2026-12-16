# Medições do E11: três formas de transformar

## Preliminar: 2023 e 2024 (T014)

- **Quando:** 2026-12-16T02:17:32Z.
- **Comando:** `uv run python scripts/medir_transformacoes.py --anos 2023-2024 --repeticoes 3 --dados <pasta com os arquivos do E9>`.
- **Arquivos:** os zips reais da CVM de 2023 e 2024 e o cadastro, baixados no E9 e reaproveitados sem rede. 1.441 documentos (732 em 2023 e 709 em 2024), dos quais 1.438 entregues. 1.028.198 linhas lidas das demonstrações.
- **Ambiente:** Apple M1, 8 CPUs, 8 GB; macOS 15.8.3 (arm64); Python 3.15.3; DuckDB 2.0.1; pandas 3.1.2; dbt-core 1.12.8 com dbt-duckdb 1.12.0; polars 2.2.0, com 8 threads no pool.
- **Como:** cada construção roda num processo próprio. A memória máxima é a do processo para pandas e polars (o polars usa threads) e a dos subprocessos para o dbt. A transformação inclui a gravação da tabela `arquivos`; a verificação são as 8 consultas (pandas e polars) ou os testes do dbt.

### Medianas de 3 repetições

| Forma | Transformação | Verificação | Total | Memória máxima |
|---|---|---|---|---|
| pandas | 2,34 s | 0,056 s | 2,40 s | 284,9 MB |
| dbt | 4,22 s | 2,73 s | 6,96 s | 799,1 MB |
| polars | 0,58 s | 0,051 s | 0,63 s | 619,8 MB |

### Repetições

| Forma | Transformação (s) | Verificação (s) | Memória máxima (MB) |
|---|---|---|---|
| pandas | 2,614 · 2,269 · 2,340 | 0,069 · 0,054 · 0,056 | 259,8 · 286,7 · 284,9 |
| dbt | 4,357 · 4,219 · 4,173 | 2,687 · 2,737 · 2,734 | 816,9 · 799,1 · 787,2 |
| polars | 0,781 · 0,579 · 0,579 | 0,049 · 0,052 · 0,051 | 611,9 · 623,2 · 619,8 |

No dbt, o processo que chama o subprocesso ficou entre 61 e 68 MB, fora da coluna.

### Paridade e verificações

- **Paridade com a base pandas:** dbt 0 diferenças, polars 0 diferenças, em todas as tabelas.
- **Verificações:** as mesmas nas três formas e nas três repetições, nenhum erro; avisos `liquidez_plausivel` (9) e `margem_plausivel` (23), dados publicados que ficam como estão.

### Tamanho das regras (linhas com código, sem comentários, docstrings nem linhas vazias)

| Forma | Arquivos | Linhas |
|---|---|---|
| pandas | `pandas_.py` 322 + `tabelas.py` 34 + `verificacoes.py` 52 | 408 |
| dbt | SQL 386 + YAML 67 | 453 |
| polars | `polars_.py` 365 + `tabelas.py` 34 + `verificacoes.py` 52 | 451 |

### Leitura preliminar

- Com 2 anos, a polars transforma em cerca de um quarto do tempo da pandas e usa pouco mais que o dobro da memória dela, abaixo do dbt.
- **Hipótese para a memória, não verificada:** o `read_csv` com `encoding="latin-1"` converte cada arquivo inteiro para UTF-8 em memória antes de ler (research R3). Além disso, cada uma das 8 threads tem os seus buffers. A medição com 16 anos (T018) mostra se a memória cresce com o volume ou fica num patamar. A alternativa do R3 (converter para UTF-8 em fluxo e usar `scan_csv`) fica para depois, se sobrar tempo.
- Esta medição ainda não responde à pergunta: falta a de 16 anos, na mesma rodada para as três formas.

## Esforço do indicador novo: `giro_do_ativo` (US3, T015 e T016)

`giro_do_ativo = receita_liquida / ativo_total`, unidade `razao`, vazio com receita ausente ou ativo total ausente ou ≤ 0, e não se aplica fora do formato geral. Usa só valores-base que já existiam; nenhuma conta nova. Contagem pelo `git diff --numstat` (linhas acrescentadas/removidas).

| Parte | Arquivos tocados | Linhas |
|---|---|---|
| Comum: catálogo | `catalogo.py` | +7 |
| Comum: contrato | `openapi.yaml` (`IndicadoresAno.giro_do_ativo`) | +1 |
| Comum: testes | `test_catalogo.py`, `test_transformacao_pandas.py`, `test_transformacao_polars.py`, `test_api_indicadores.py` | +20 −4 |
| pandas | `pandas_.py` (um bloco em `calcular_indicadores`) | +8 |
| dbt | `dbt_project.yml` (lista de indicadores) e `macros/indicadores.sql` (motivo e fórmula, em dois ramos) | +6 −1 |
| polars | `polars_.py` (uma entrada no dicionário de `_indicadores`) | +4 |

- Nas três formas, a fórmula e os motivos são escritos à mão; nenhuma sai só do catálogo, porque o catálogo guarda a fórmula como texto para a resposta, não como expressão.
- O dbt tocou 2 arquivos e repete a lista de indicadores do catálogo no `dbt_project.yml`. Pandas e polars tocaram 1 arquivo cada e leem a lista do catálogo.
- Diferente da margem bruta no E9, a semente `termos.csv` do dbt não mudou, porque o indicador não pede conta nova.
- Com um indicador no catálogo e sem fórmula, a forma polars para a transformação (`NotImplementedError`), como o `raise_compiler_error` do dbt. A pandas não tem essa trava: a coluna ficaria vazia em `resultados`, sem motivo, e a verificação `motivo_para_cada_nulo` (erro) faria a carga falhar.
