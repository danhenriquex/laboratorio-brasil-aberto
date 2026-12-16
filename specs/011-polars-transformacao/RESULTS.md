# Resultados: E11 — Terceira forma de transformar os dados da CVM (polars)

- **Pergunta que o experimento respondia:** uma biblioteca de tabelas em colunas, com execução em paralelo e avaliação adiada (polars), transforma os arquivos da CVM nos mesmos indicadores mais depressa, com menos memória ou com regras mais curtas do que as duas formas do E9? E isso basta para mudar a decisão da ADR 0005?
- **Timebox previsto / usado:** 2 sessões curtas / specify, plan, tasks, implementação e fechamento em 2026-12-15, numa sequência de sessões, com um PR por história. Nenhuma história foi cortada: o indicador novo (US3), que era o primeiro a sair, entrou.
- **Linguagem e ferramentas:** Python 3.15.3 via `uv`, polars 2.2.0 (8 threads), DuckDB 2.0.1, pandas 3.1.2, dbt-core 1.12.8 com dbt-duckdb 1.12.0. Testes com pytest, respx, jsonschema e openapi-spec-validator.
- **Data de conclusão:** 2026-12-15.

## Resposta à pergunta

**Mais depressa, sim. Com menos memória ou com regras mais curtas, não. A ADR 0005 se mantém, com uma revisão registrada.**

- **Tempo:** com 16 anos, a forma polars transforma em 2,7 s, contra 13,6 s da pandas e 14,1 s do dbt, cerca de 5 vezes mais rápido que as outras duas. Com 2 anos, 0,55 s contra 2,5 s e 4,0 s.
- **Memória:** com 16 anos, 1.263 MB, 2,7 vezes os 469 MB da pandas e abaixo dos 1.830 MB do dbt. A memória cresce com o volume, e o pico vem da leitura dos CSVs. O número de threads quase não muda isso.
- **Regras:** 455 linhas, contra 414 da pandas e 458 do dbt, com a mesma regra de contagem.
- **Indicador novo:** 1 arquivo e 4 linhas, contra 1 arquivo e 8 linhas na pandas e 2 arquivos e 6 linhas no dbt.
- **Ciclo de teste da forma:** cerca de 1 s, como a pandas.
- **Paridade:** as três bases são idênticas, bit a bit, nas fixtures, nos casos sintéticos, num empate de meio centavo e na carga real de 2010 a 2025.

Pelo critério combinado antes de medir (research R11), a ADR só mudaria se a polars fosse melhor em tempo ou memória sem perder em regras, esforço do indicador novo e ciclo de teste. Ela ganhou em tempo e perdeu em memória e no tamanho das regras. Nesta escala, a transformação inteira da pandas leva 14 s, numa carga que roda em segundo plano e é dominada pelo download (20 s). O ganho de tempo não muda nada que o consumidor veja, e a memória a mais vira custo de máquina. A ADR 0005 ganhou a seção "Revisão no E11", com os números e com o que faria a decisão mudar.

## As três formas (US1 a US3)

Mesmas regras, mesmos casos de referência, mesmas verificações. Detalhes em [`medicoes.md`](medicoes.md) e [`verificacao-real-2026-12-15.md`](verificacao-real-2026-12-15.md).

| Medida (mediana de 3, Apple M1) | pandas | dbt | polars |
|---|---|---|---|
| Transformação, 2023–2024 | 2,46 s | 3,98 s | 0,55 s |
| Verificação, 2023–2024 | 0,06 s | 2,51 s | 0,05 s |
| Memória máxima, 2023–2024 | 250 MB | 821 MB | 624 MB |
| Transformação, 2010–2025 | 13,65 s | 14,06 s | 2,67 s |
| Verificação, 2010–2025 | 0,05 s | 2,80 s | 0,05 s |
| Memória máxima, 2010–2025 | 469 MB | 1.830 MB | 1.263 MB |
| Linhas das regras (sem comentários) | 414 | 458 | 455 |
| Indicador novo (`giro_do_ativo`) | 1 arquivo, +8 | 2 arquivos, +6 −1 | 1 arquivo, +4 |
| Ciclo de teste da forma | cerca de 1 s | cerca de 47 s (E9) | cerca de 1 s |
| p95 das consultas, 10 anos, sem o E2 | 8,2 ms (E9) | 11,1 ms (E9) | 9,7 ms |

- As linhas da pandas e da polars incluem `tabelas.py` (DDL, 34) e `verificacoes.py` (52), comuns às duas.
- **Verificação:** pandas e polars rodam as mesmas oito consultas sobre a base. O dbt paga a partida de um segundo subprocesso.
- **De onde vem a memória da polars** (sondagem, 16 anos): só ler cada CSV e descartar já leva o processo a 565 MB (o maior arquivo tem 33 MB); ler e filtrar, a cerca de 1 GB. Com 1 thread, a forma usa cerca de 1 GB e fica 36% mais lenta. Por que a memória não volta entre um arquivo e outro não foi determinado (hipótese: o alocador guardando a memória liberada).

## Critérios de sucesso

| Critério | Resultado | Medido |
|---|---|---|
| SC-001 três bases idênticas | ✅ | fixtures, soma parcial, aspas soltas, três casos sintéticos, empate de meio centavo e carga real de 2010 a 2025: zero diferenças; a base do serviço com polars também é igual à pandas |
| SC-002 tempo e memória com 2 e 16 anos | ✅ | tabela acima, mediana de 3 repetições, as três formas na mesma rodada |
| SC-003 tamanho das regras com a mesma contagem | ✅ | 414, 458 e 455 linhas, pela função `linhas_python` e pelas regras de SQL e YAML do E9 |
| SC-004 p95 < 500 ms com a polars, sem o E2 | ✅ | 9,7 ms em 200 pedidos de 10 anos, depois de uma carga real de 16 anos com a polars |
| SC-005 suíte com a rede bloqueada, três formas | ✅ | 489 testes, três vezes seguidas (136 a 141 s cada); 503 depois da convergência, com as falhas da API também na forma polars |
| SC-006 RESULTS com os números e a decisão da ADR | ✅ | este documento e a seção "Revisão no E11" da ADR 0005 |
| SC-007 esforço do indicador novo | ✅ | `giro_do_ativo` nas três formas, bases idênticas depois da mudança |

## O que foi feito

- `src/indicadores_cvm/transformacao/polars_.py`: a terceira forma, escolhida por `INDICADORES_TRANSFORMACAO=polars`. Ela lê os CSVs em latin-1 com as aspas como texto, escolhe documento, cadastro e empresa por ordenações explícitas e calcula valores e indicadores com expressões sobre todas as empresas e anos de uma vez. A gravação no DuckDB usa a DDL comum e passa por Parquet.
- `transformacao/tabelas.py`: a DDL e as listas tiradas do catálogo, comuns às formas pandas e polars, para a polars não importar o pandas.
- Contrato com `polars` nos valores de `transformacao` e o indicador `giro_do_ativo`.
- Testes: paridade com três formas e um caso de empate no arredondamento; testes de unidade próprios da polars (empates, latin-1 com aspas, colunas do cadastro, linhas embaralhadas); integração parametrizada com as três formas; medição com as três formas e uma base adulterada.
- `scripts/medir_transformacoes.py` mede as três formas e compara cada uma com a pandas.

## Fontes e documentação oficial

As mesmas do E9: DFP e cadastro de companhias abertas no Portal de Dados Abertos da CVM, licença ODbL (ficha [`cvm-dados-abertos`](../../discovery/fichas/cvm-dados-abertos.md), verificada em 2026-12-15). Os 16 zips baixados na carga real deste experimento têm o mesmo SHA-256 dos baixados no E9.

Da polars, o comportamento usado foi conferido por execução, não pela documentação: `read_csv` com `encoding="latin-1"`, `quote_char=None` e `empty_string_is_null=False`; `scan_csv` só com `utf8` ou `utf8-lossy`; `str.to_decimal(scale=10)` exato; arredondamento de decimais meio para o par (research R3 e R4).

## Como executar localmente

```bash
cd experiments/python/indicadores-cvm
uv sync
uv run pytest                                                    # 503 testes, rede bloqueada
INDICADORES_TRANSFORMACAO=polars uv run indicadores-cvm --base-exemplo
curl -s 'localhost:8009/v1/empresas/9512/indicadores?inicio=2023&fim=2024'
uv run python scripts/medir_transformacoes.py --anos 2010-2025 --repeticoes 3
```

## Exemplos de requisição e resposta

Coletados em 2026-12-15 (noite, horário de Brasília), com a carga real feita pela forma polars, resumidos.

```text
GET /v1/base  → 200
  transformacao polars, 16 anos (2010–2025), 10.837 documentos, verificações sem erro
  avisos: contas_obrigatorias_geral 7, roe_plausivel 50, liquidez_plausivel 147, margem_plausivel 226

POST /v1/cargas {"anos": [2010..2025]}, pasta vazia  → concluida em 25,5 s
  download 20,3 s, extração 1,1 s, transformação 3,9 s, verificação 0,07 s
POST /v1/cargas, os mesmos anos  → inalterada em 7,6 s

GET /v1/empresas/9512/indicadores?inicio=2024&fim=2024  → 200
  giro_do_ativo {"valor": "0.44", "unidade": "razao", "motivo": null}; roe {"valor": "9.81", "unidade": "%"}
```

## O que funcionou

- Paridade bit a bit desde a primeira execução da paridade completa, nos 16 anos reais. O teste de paridade do E9 e as regras explícitas do E9 (R7, ordem e desempate) fizeram a maior parte do trabalho.
- Cálculo vetorizado gerado do catálogo: valores-base, motivos e premissas saem de um laço sobre `catalogo.VALORES`. Só os indicadores têm fórmula à mão, como nas outras formas.
- Centavos inteiros como base de tudo: o `Decimal(38,10)` vira `Int128`, o arredondamento meio para cima é aritmética inteira, e o double dos indicadores é `centavos ÷ 100`, que dá o mesmo valor do `float(Decimal)` da pandas.
- Passagem ao DuckDB por Parquet, sem acrescentar o pyarrow.

## O que falhou ou surpreendeu

- **Número ilegível vira nulo em silêncio.** `str.to_decimal` devolve nulo para um texto que não é número, ou vazio, sem erro. A pandas para a transformação nesse caso. Na polars, a conta viraria `conta-ausente` e a carga seria concluída com um motivo falso. A paridade não pegou, porque os dados reais e as fixtures não têm esse caso. Quem achou foi a convergência, comparando o caso de borda da spec com os testes de falha, que ainda não rodavam com a polars. A forma agora para a transformação, e os testes de falha da API rodam com as três formas.
- **O arredondamento padrão da polars é diferente.** O cast e o `round` de decimais arredondam meio para o par (0,125 → 0,12). A pandas e o DuckDB arredondam meio para cima. Sem a aritmética inteira, as formas divergiriam justamente nos empates. Um teste com meio centavo exato na Vivara (escala `UNIDADE`) cobre isso.
- **A leitura adiada não serve para os arquivos da CVM como estão.** `scan_csv` só aceita UTF-8, e os arquivos são latin-1. A forma lê cada arquivo inteiro com `read_csv`, que converte o encoding antes. A leitura com filtro empurrado para o arquivo exigiria converter para UTF-8 antes.
- **A memória cresce com o volume e não vem das threads.** Só ler já leva o processo a 565 MB com 16 anos. A causa não foi determinada.
- **O DuckDB não lê quadros da polars sem o pyarrow.** Nem direto, nem pela interface de cápsula do Arrow.
- **Parâmetros renomeados.** `missing_utf8_is_empty_string` não existe mais no polars 2.2; o equivalente é `empty_string_is_null=False`.
- **A transformação no serviço foi mais lenta que no script** (3,9 s contra 2,7 s). A diferença não foi investigada.

## Limitações

- Uma máquina só (Apple M1, 8 GB) e uma escala só (16 anos, 1,3 GB de CSV). Com muito mais volume, o tempo e a memória podem mudar de proporção.
- A alternativa de leitura em UTF-8 com `scan_csv` (research R3) não foi medida. Ela poderia mudar a memória.
- A busca das empresas (normalização Unicode) roda em Python, linha a linha, sobre a tabela pequena de empresas.
- A memória da polars foi medida como o máximo do processo (`ru_maxrss`), que inclui o que o alocador guarda sem usar.
- Pendências herdadas do E9 continuam: prazo de entrega da DFP **[não verificado]**, limites de requisição da CVM **[não verificado]**.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (a mesma do E9)
- [x] As condições de acesso foram verificadas (no E9; os arquivos baixados de novo são idênticos)
- [x] O dado foi consumido ou baixado
- [x] A estrutura dos dados foi inspecionada
- [x] Os casos de erro foram testados
- [x] O resultado pode ser reproduzido
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada

## Conceito de system design exercitado

**Implementações intercambiáveis atrás da mesma fronteira, comparadas por paridade.** A transformação é uma interface com três implementações escolhidas por configuração. O contrato entre elas não é a API Python: é a base gravada, conferida tabela a tabela, bit a bit. Com isso, trocar a implementação vira uma decisão de custo (tempo, memória, linhas), e não de risco. Lição: a otimização mais rápida só vale quando o tempo que ela corta está no caminho de alguém. Aqui, a carga roda em segundo plano e é dominada pelo download, então 11 s a menos não mudam a experiência de ninguém, e a memória a mais é custo real.

## Decisões e próximos passos

- ADR 0005: seção "Revisão no E11". A decisão se mantém (pandas no produto), com o que a mudaria: a transformação passar a ser o gargalo (ITR, mais fontes, carga síncrona) ou a memória da polars cair com a leitura em UTF-8.
- Próximos experimentos possíveis:
  - leitura da polars com `scan_csv` sobre arquivos convertidos para UTF-8 em fluxo, medindo memória e tempo;
  - polars no ITR (trimestrais), com mais arquivos por ano;
  - os estudos de engenharia de dados que continuam no roteiro (Delta Lake, Postgres e Dagster, MCP e RAG).
