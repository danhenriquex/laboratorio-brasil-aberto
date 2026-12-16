# Data Model: E11 — Terceira forma de transformar (polars)

A base é a do E9 ([data-model do E9](../010-indicadores-cvm/data-model.md)): as mesmas tabelas, colunas, tipos e chaves. Aqui ficam só as mudanças.

## Base

| Tabela | Mudança |
|---|---|
| `empresas`, `nomes_anteriores`, `documentos`, `resultados`, `motivos`, `premissas_aplicadas`, `arquivos` | Nenhuma. A forma `polars` grava as mesmas linhas, idênticas às das outras formas (FR-001, FR-003). |
| `verificacoes` | Nenhuma. As mesmas 8 verificações, com os mesmos nomes e severidades (FR-005). |
| `construcao` | `transformacao` passa a aceitar `pandas` \| `dbt` \| `polars` (FR-006). |
| `resultados` (só com a US3) | Coluna `giro_do_ativo` (`DOUBLE`, razão sem arredondar), na posição do catálogo. |

**Regras de valor** (as do E9, com o que a terceira forma precisa garantir):
- valores-base em `DECIMAL(38,2)`, arredondados **meio para cima, para longe do zero**, a partir do valor exato (research R4);
- indicadores em `DOUBLE`, com as mesmas operações e na mesma ordem do R9 do E9;
- nenhuma escolha depende da ordem das linhas (research R5).

## Configuração

| Variável | Mudança |
|---|---|
| `INDICADORES_TRANSFORMACAO` | `pandas` (padrão) \| `dbt` \| `polars`. Um valor desconhecido impede a subida, com a lista das formas. |

## Medição (`scripts/medir_transformacoes.py`, JSON de saída)

```text
{
  gerado_em, anos,
  ambiente: { python, plataforma, cpus, duckdb, pandas, dbt-core, dbt-duckdb, polars, polars_threads },
  formas: {
    pandas | dbt | polars: {
      repeticoes: [ { transformacao_s, verificacao_s, total_s, memoria_max_mb, memoria_processo_mb,
                      memoria_subprocessos_mb, verificacoes_com_falha } ],
      mediana: { transformacao_s, verificacao_s, total_s, memoria_max_mb }
    }
  },
  dados: { por_ano: [ { ano, empresas, documentos, linhas_lidas } ], documentos_entregues },
  linhas_de_codigo: {
    dbt: { sql, yaml, total },
    pandas: { "pandas_.py", "tabelas.py", "verificacoes.py", total },
    polars: { "polars_.py", "tabelas.py", "verificacoes.py", total }
  },
  paridade: {                                              # cada forma comparada à base pandas
    identicas,                                             # verdadeiro só se nenhuma forma tiver diferença
    dbt | polars: { identicas, diferencas (até 50), total_de_diferencas }
  }
}
```

## Esforço do indicador novo (US3, registro no RESULTS.md)

| Campo | Conteúdo |
|---|---|
| parte comum | arquivos e linhas no catálogo, no contrato e nos testes |
| por forma | arquivos tocados e linhas mudadas além da parte comum |
