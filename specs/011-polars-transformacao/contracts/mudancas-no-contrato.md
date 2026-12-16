# Mudanças no contrato: E11

O contrato continua sendo o do E9, `contracts/indicadores-cvm/openapi.yaml`. As rotas, os parâmetros, os erros e as respostas não mudam. As mudanças são compatíveis: valores novos num enum e, com a US3, uma propriedade nova.

## Sempre

| Onde | Antes | Depois |
|---|---|---|
| `EstadoBase.transformacao` (`GET /v1/base`) | `enum: [dbt, pandas]` ou nulo | `enum: [dbt, pandas, polars]` ou nulo |
| `Carga.transformacao` (`POST /v1/cargas`, `GET /v1/cargas/{id}`) | `enum: [dbt, pandas]` | `enum: [dbt, pandas, polars]` |
| Descrição das métricas | `transformacao` em `cargas_total` e `carga_etapa_segundos` | acrescentar `polars` aos valores possíveis do rótulo |

## Só com a US3

| Onde | Mudança |
|---|---|
| `IndicadoresAno` (resposta de `/v1/empresas/{codigo_cvm}/indicadores`) | propriedade `giro_do_ativo: ValorIndicador`, obrigatória como as outras |
| Catálogo (`GET /v1/indicadores`) | o item `giro_do_ativo`, com fórmula `receita_liquida / ativo_total`, unidade `vezes` e os motivos de vazio |

A conformidade continua verificada pelos testes de contrato do E9 (validação de cada resposta dos testes de integração, agora com as três formas, e `openapi-spec-validator`).
