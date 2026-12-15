# ADR 0005: Transformação de dados no produto em Python, com verificações nos dados como consultas

- **Status:** aceita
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
- **polars no lugar de pandas:** não medido no E9. Fica como experimento curto no roteiro.

## Consequências
- **Mais fácil:** um só processo, um só ciclo de teste, o catálogo como fonte única das regras e a mesma pilha do restante do monólito.
- **Mais difícil:** linhagem e documentação das tabelas precisam ser escritas à mão. Não há a interface do dbt para quem só conhece SQL.
- **Revisitar se** o número de transformações crescer a ponto de a ordem entre elas virar um problema, se outra pessoa passar a manter as regras em SQL, ou se o orquestrador escolhido (Dagster, no estudo do roteiro) tornar o dbt barato de integrar.
