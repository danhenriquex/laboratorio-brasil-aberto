# Medições das duas formas de transformar (US5)

Registro da comparação entre a forma `pandas` e a forma `dbt` (research.md R2, R16). As medições completas, de 2010 a 2025 com três repetições, entram no fechamento (T049). Este arquivo guarda as preliminares e o cenário 3 da US5 (o indicador novo).

## Medição preliminar: 2023 e 2024 reais

Medida em 2026-12-15 com `scripts/medir_transformacoes.py --anos 2023-2024 --repeticoes 3`, sobre os arquivos reais da CVM (1.441 documentos, 732 de 2023 e 709 de 2024, dos quais 1.438 entregues; 1.028.198 linhas de demonstração lidas).

**Ambiente:** macOS 15.8.3 arm64, 8 CPUs; Python 3.15.3, DuckDB 2.0.1, pandas 3.1.2, dbt-core 1.12.8, dbt-duckdb 1.12.0.

| Forma | Transformação (mediana) | Verificação (mediana) | Total (mediana) | Memória máxima (mediana) |
|---|---|---|---|---|
| pandas | 2,30 s | 0,05 s | 2,35 s | 269 MB (o processo) |
| dbt | 4,23 s | 2,78 s | 7,12 s | 789 MB (os subprocessos do dbt) |

- **Paridade:** as duas bases saíram idênticas, bit a bit, em todas as tabelas (zero diferenças).
- **A verificação do dbt é quase só a partida do dbt.** As oito consultas levam centésimos de segundo na forma pandas. No dbt, cada chamada (`dbt build` e `dbt test`) paga cerca de 2,5 s para subir o Python, ler o projeto e montar o grafo. Numa base maior, essa parte fixa pesa menos.
- **Memória:** o processo que chama o dbt fica em cerca de 63 MB; o pico é do DuckDB dentro do subprocesso do dbt, com 4 threads e as tabelas de trabalho materializadas. A variação entre repetições (690 a 818 MB) também vem dele.

## Tamanho das regras

Contado pelo script, sem comentários, docstrings nem linhas vazias. Fora da conta nas duas formas: o catálogo (`catalogo.py` e a semente `termos.csv`, os mesmos dados) e o código comum (leitura da base, tabela `arquivos`, chamada do subprocesso).

| Forma | Arquivos | Linhas |
|---|---|---|
| pandas | `pandas_.py` (348) e `verificacoes.py` (52) | 400 |
| dbt | SQL e Jinja (386) e YAML (67) em `transformacao_dbt/` | 453 |

## Cenário 3: o indicador novo (margem bruta)

`margem_bruta = resultado_bruto / receita_liquida`, em %, vazia com o resultado bruto ou a receita ausentes ou com receita ≤ 0. Antes, nos arquivos reais de 2023 e 2024, a conta DRE 3.03 é "Resultado Bruto" no plano geral (468 e 452 documentos consolidados); nos bancos é "Resultado Bruto de Intermediação Financeira", e ali os indicadores já não se aplicam ao formato. WEG 2024: 12.813.845 / 37.986.941 = 33,73%.

**Parte comum** (vale para as duas formas): o valor `resultado_bruto` e o indicador em `catalogo.py`, as duas propriedades no contrato e os testes (catálogo, WEG à mão, Banco do Brasil, rota).

| Forma | Arquivos tocados | O que mudou | Tempo |
|---|---|---|---|
| pandas | 1: `pandas_.py` | um bloco de 8 linhas em `calcular_indicadores` (o valor-base vem do catálogo sozinho) | menos de 1 min de edição; testes em 2 s |
| dbt | 3: `seeds/termos.csv`, `dbt_project.yml`, `macros/indicadores.sql` | 2 linhas na semente, o valor e o indicador nas listas de colunas, 6 linhas no macro (motivo e fórmula) | menos de 1 min de edição; testes da forma e da paridade em 47 s |

- O tempo de edição foi medido numa sessão com o Claude Code e não representa o de uma pessoa; o número de arquivos e de linhas é a medida comparável.
- Na forma pandas, o valor-base entra pelo catálogo sem tocar na transformação. No dbt, a semente e as listas de colunas repetem o catálogo, e dois testes (`test_sementes_iguais_ao_catalogo` e `test_listas_do_projeto_iguais_ao_catalogo`) acusam quando ficam diferentes.
- O ciclo de teste do dbt é mais lento (cada construção sobe o dbt duas vezes), o que pesa mais que a edição.
