# ADR 0005: Transformação de dados no produto em Python, com verificações nos dados como consultas

- **Status:** aceita (revisada no E11 em 2026-12-15, sem mudança de decisão)
- **Data:** 2026-12-15
- **Experimento de origem:** E9 (indicadores de empresas abertas, CVM)

## Contexto
O produto vai ingerir arquivos públicos (como os da CVM), guardá-los e servir o que foi calculado com a fonte (ADR 0004). A etapa entre o arquivo bruto e as tabelas servidas é uma transformação: filtrar, escolher versões, converter escalas, juntar e calcular. A ideia em aberto do roteiro perguntava se dbt com DuckDB compensa, contra código Python de propósito geral, para essa etapa.

O E9 respondeu com medição. As mesmas regras foram escritas duas vezes no mesmo serviço, com pandas e com dbt sobre DuckDB, e os mesmos casos de referência e testes nos dados valeram para as duas. As bases saíram idênticas nas fixtures e na carga real de 2010 a 2025 (`specs/010-indicadores-cvm/RESULTS.md`):

| Medida | pandas | dbt |
|---|---|---|
| Transformação + verificação, 2 anos | 2,35 s | 7,12 s |
| Transformação + verificação, 16 anos | 14,7 s | 16,7 s |
| Memória máxima, 16 anos | 489 MB | 1.788 MB |
| Linhas das regras | 400 | 453 |
| Arquivos tocados para um indicador novo | 1 | 3 (com o catálogo repetido em dois) |
| Ciclo de teste da forma | cerca de 2 s | cerca de 47 s |

As verificações nos dados (unicidade, um motivo para cada vazio, nenhuma coluna de dado pessoal, plausibilidade) foram o que barrou bases adulteradas, nas duas formas. Na forma pandas, elas são 52 linhas com oito consultas SQL sobre a base. A partida do dbt (cerca de 2,5 s por chamada) e o subprocesso pesam mais que o ganho de leitura em paralelo, que só aparece com muitos anos.

## Decisão
- A transformação do produto é **código Python dentro do módulo de ingestão**, no monólito, testado como o resto do código. pandas para leitura e regras, com DuckDB ou SQL onde a consulta for mais clara.
- As **verificações nos dados são consultas** sobre a base construída, com severidade (erro barra a publicação; aviso é registrado). Elas rodam **entre construir e publicar**, junto com a troca atômica.
- **Regras explícitas e deterministas**, sem depender da ordem das linhas: versão, desempate, formato, escala e duplicatas. O E9 mostrou que a ordem implícita escapa dos testes de valor.
- **Leitura literal dos arquivos de origem** (aspas como texto, colunas permitidas por lista), conferida contra todos os arquivos reais antes de valer.
- O dbt **não entra no produto** agora.

## Alternativas consideradas
- **dbt sobre DuckDB (ou sobre o Postgres do produto):** traz linhagem, documentação gerada e testes declarativos. Mas custa um subprocesso, uma partida fixa, 3,7 vezes a memória, o catálogo repetido em semente e listas, e um ciclo de teste muito mais lento. Os testes nos dados que ele traz cabem em poucas consultas. Compensaria com muitos modelos, várias pessoas editando as regras em SQL, ou a necessidade de linhagem como produto. Nada disso existe hoje.
- **dbt v2 (motor em Rust):** binário sem Python, adaptador DuckDB só pela linha de comando e licença própria **[parcial]**. Não foi medido.
- **SQL puro no DuckDB, sem pandas:** viável, e é o que o dbt executa por baixo. Fica como opção dentro desta decisão, módulo a módulo, quando a regra for melhor expressa como consulta.
- **polars no lugar de pandas:** medido no E11 (ver "Revisão no E11").

## Consequências
- **Mais fácil:** um só processo, um só ciclo de teste, o catálogo como fonte única das regras e a mesma pilha do restante do monólito.
- **Mais difícil:** linhagem e documentação das tabelas precisam ser escritas à mão. Não há a interface do dbt para quem só conhece SQL.
- **Revisitar se** o número de transformações crescer a ponto de a ordem entre elas virar um problema, se outra pessoa passar a manter as regras em SQL, ou se o orquestrador escolhido (Dagster, no estudo do roteiro) tornar o dbt barato de integrar.

## Revisão no E11 (2026-12-15)
O E11 escreveu as mesmas regras uma terceira vez, com polars, no mesmo serviço, e mediu as três formas na mesma rodada, com os mesmos arquivos (`specs/011-polars-transformacao/RESULTS.md`). As três bases saíram idênticas, bit a bit, nas fixtures e na carga real de 2010 a 2025.

| Medida (mediana de 3) | pandas | dbt | polars |
|---|---|---|---|
| Transformação, 16 anos | 13,6 s | 14,1 s | 2,7 s |
| Memória máxima, 16 anos | 469 MB | 1.830 MB | 1.263 MB |
| Transformação, 2 anos | 2,5 s | 4,0 s | 0,55 s |
| Linhas das regras | 414 | 458 | 455 |
| Indicador novo (`giro_do_ativo`) | 1 arquivo, 8 linhas | 2 arquivos, 7 linhas | 1 arquivo, 4 linhas |
| Ciclo de teste da forma | cerca de 1 s | cerca de 47 s | cerca de 1 s |

O critério foi fixado antes de medir (research R11 do E11): a decisão só mudaria se a polars fosse melhor em tempo ou memória com 16 anos, sem perder em tamanho das regras, esforço do indicador novo e ciclo de teste. Ela foi cerca de 5 vezes mais rápida, mas usou 2,7 vezes a memória da pandas e teve regras um pouco maiores. **A decisão se mantém:** pandas no produto, com as verificações como consultas.

- **Por que o tempo não pesa aqui:** a carga roda em segundo plano, e numa carga real de 16 anos o download levou 20 s e a transformação da pandas, cerca de 14 s. Nenhum consumidor espera por ela.
- **O que a polars exige a mais:** arredondamento meio para cima feito à mão (ela arredonda decimais meio para o par), leitura do arquivo inteiro por causa do latin-1 (`scan_csv` só lê UTF-8) e a passagem ao DuckDB por Parquet ou pelo pyarrow.
- **Revisitar se** a transformação entrar num caminho em que alguém espera (carga síncrona, ITR ou várias fontes na mesma janela de ingestão), ou se a leitura em UTF-8 com `scan_csv` baixar a memória da polars. A paridade e o script de medição do laboratório servem de ponto de partida para essa troca.
