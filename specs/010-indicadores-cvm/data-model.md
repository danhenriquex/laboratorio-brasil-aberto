# Data Model: E9 — Indicadores de empresas abertas (CVM)

**Data**: 2026-12-15 | **Plano**: [plan.md](plan.md) | **Pesquisa**: [research.md](research.md)

O serviço tem dois lados:

- **a carga**, que escreve uma base nova (um arquivo DuckDB) a partir dos arquivos da CVM, pela forma de transformação configurada;
- **a consulta**, que só lê as tabelas finais da base atual e monta as respostas do contrato.

As duas formas de transformar (R2) escrevem **exatamente as mesmas tabelas finais**, com os mesmos tipos. O teste de paridade compara essas tabelas.

## Entradas do consumidor

| Entrada | Regra | Erro |
|---|---|---|
| `codigo_cvm` | 1 a 6 dígitos; normalizado com zeros à esquerda para 6 (`9512` → `009512`) | `entrada-invalida` |
| `inicio`, `fim` (anos) | inteiros de 2010 até o ano corrente; `inicio ≤ fim`; `fim − inicio + 1 ≤ INDICADORES_INTERVALO_MAX_ANOS` (20). Sem `inicio`: `fim − 4`. Sem `fim`: o último ano carregado | `entrada-invalida`, com o limite no detalhe |
| `comparar` | booleano, padrão `false` | `entrada-invalida` |
| `busca` | 2 a 100 caracteres; comparado sem maiúsculas nem acentos | `entrada-invalida` |
| `cnpj` | 14 dígitos, com ou sem `.`, `/` e `-` | `entrada-invalida` |
| `pagina`, `itens` | ADR 0001: `pagina ≥ 1`; `itens` de 1 a 100, padrão 20 | `entrada-invalida` |
| `anos` (carga) | lista de 1 a 20 anos distintos, de 2010 até o ano corrente | `entrada-invalida` |

As entradas são validadas antes de tocar na base (FR-025).

## Tabelas finais da base

### `empresas`

| Coluna | Tipo | Origem |
|---|---|---|
| `codigo_cvm` | `VARCHAR(6)`, chave | `CD_CVM` |
| `cnpj` | `VARCHAR(14)`, só dígitos | `CNPJ_CIA` |
| `nome` | `VARCHAR` | `DENOM_SOCIAL` do cadastro; sem cadastro, o `DENOM_CIA` do índice mais recente |
| `nome_comercial` | `VARCHAR`, nulo | `DENOM_COMERC` |
| `situacao` | `VARCHAR` | `SIT` do cadastro; sem cadastro, `DESCONHECIDA` |
| `data_registro`, `data_cancelamento` | `DATE`, nulos | `DT_REG`, `DT_CANCEL` |
| `setor` | `VARCHAR`, nulo | `SETOR_ATIV` |
| `busca` | `VARCHAR` | nome, nome comercial e nomes anteriores, sem acentos e em minúsculas, separados por `|` |

Só as colunas permitidas do cadastro entram (R11). Uma empresa entra se tem ao menos um documento na base.

### `nomes_anteriores`

| Coluna | Tipo |
|---|---|
| `codigo_cvm` | `VARCHAR(6)` |
| `nome` | `VARCHAR`, um `DENOM_CIA` distinto dos índices |
| `primeiro_ano`, `ultimo_ano` | `INTEGER` |

### `documentos`

Um documento por empresa e ano: o de maior `DT_REFER` e, nele, o de maior `VERSAO` (R7).

| Coluna | Tipo | Origem |
|---|---|---|
| `codigo_cvm`, `ano` | chave composta | `CD_CVM`; ano de `DT_REFER` |
| `data_fim_exercicio` | `DATE` | `DT_REFER` |
| `versao` | `INTEGER` | `VERSAO` |
| `id_documento` | `VARCHAR` | `ID_DOC` |
| `data_entrega` | `DATE` | `DT_RECEB` |
| `link_documento` | `VARCHAR` | `LINK_DOC` |
| `demonstracao` | `consolidada` \| `individual` | R7 |
| `formato` | `geral` \| `instituicao_financeira` \| `seguradora` \| `outro` | R8 |
| `escala_original` | `MIL` \| `UNIDADE` | `ESCALA_MOEDA` |
| `situacao` | `entregue` \| `fora_do_padrao` | |
| `motivo` | `VARCHAR`, nulo | `conta-repetida-com-valores-diferentes`, `moeda-diferente-do-real`, `escala-desconhecida`, `data-invalida`, `sem-demonstracoes` |

Um documento no índice sem nenhuma linha nas demonstrações é `fora_do_padrao` com `sem-demonstracoes`. Um ano carregado sem documento da empresa não tem linha: a consulta responde `nao_entregue` (abaixo).

### `resultados`

Uma linha por documento `entregue`. Nos documentos `fora_do_padrao`, nada é calculado.

| Coluna | Tipo | Regra |
|---|---|---|
| `codigo_cvm`, `ano` | chave composta | |
| `receita_liquida`, `lucro_liquido`, `lucro_controladores`, `patrimonio_liquido`, `patrimonio_controladores`, `ativo_total`, `ativo_circulante`, `passivo_circulante`, `divida_bruta`, `caixa` | `DECIMAL(38,2)`, nulos | contas do `ÚLTIMO`, em reais (R7) |
| `receita_anterior`, `lucro_anterior`, `patrimonio_controladores_inicio` | `DECIMAL(38,2)`, nulos | as mesmas contas do `PENÚLTIMO` do mesmo documento (R9) |
| `margem_liquida`, `roe`, `divida_liquida_sobre_pl`, `liquidez_corrente`, `crescimento_receita`, `crescimento_lucro` | `DOUBLE`, nulos | razão sem arredondar (R9) |

### `motivos`

Por que um valor de `resultados` é nulo. Toda coluna nula de `resultados` tem exatamente uma linha aqui.

| Coluna | Tipo |
|---|---|
| `codigo_cvm`, `ano`, `campo` | chave composta; `campo` é o nome da coluna |
| `motivo` | `conta-ausente`, `nao-se-aplica-ao-formato`, `denominador-zero-ou-negativo`, `sem-patrimonio-do-inicio`, `base-negativa-ou-zero` |

### `premissas_aplicadas`

| Coluna | Tipo |
|---|---|
| `codigo_cvm`, `ano`, `campo` | chave composta |
| `premissa` | por exemplo `soma-parcial` (só uma das duas contas de uma soma existia) |

### `arquivos`

Um por ano carregado. É a fonte do estado da base (FR-005) e da procedência (FR-019).

| Coluna | Tipo |
|---|---|
| `ano` | `INTEGER`, chave |
| `url` | `VARCHAR` |
| `sha256`, `etag` | `VARCHAR` |
| `data_arquivo` | `TIMESTAMP` UTC (`last-modified`) |
| `coletado_em` | `TIMESTAMP` UTC (fim do download) |
| `empresas`, `documentos`, `linhas_lidas` | `INTEGER` |

### `verificacoes`

O resultado dos testes nos dados da última transformação (FR-023). As duas formas produzem a mesma lista.

| Coluna | Tipo |
|---|---|
| `teste` | `VARCHAR`, chave; por exemplo `resultados_unicos`, `contas_obrigatorias_geral`, `roe_plausivel` |
| `severidade` | `erro` \| `aviso` |
| `falhas` | `INTEGER` |

Um teste com severidade `erro` e falhas aborta a troca da base (a carga falha). Um `aviso` só é registrado. Os testes de plausibilidade (por exemplo, `|roe| > 10` ou liquidez acima de 100) são avisos: dados publicados podem ser estranhos e verdadeiros (Constituição III).

### `construcao`

Uma linha, gravada pela carga logo antes da troca da base. `GET /v1/base` lê dela a forma que construiu a base atual e quando.

| Coluna | Tipo |
|---|---|
| `transformacao` | `pandas` \| `dbt` |
| `carregada_em` | `TIMESTAMP` UTC |

## Entidades da resposta

### Resultado anual (um item por ano pedido)

```text
ano, situacao (entregue | nao_entregue | fora_do_padrao | nao_carregado),
possivelmente_incompleto, motivo (quando não entregue ou fora do padrão),
documento {versao, data_entrega, data_fim_exercicio, demonstracao, formato, escala_original, link},
valores {campo: {valor (Dinheiro | null), motivo | null, contas [códigos], premissas []}},
indicadores {campo: {valor (texto com 2 casas | null), unidade (% | razao), motivo | null}},
comparacao {selic_ano, ipca_ano, crescimento_real_receita, crescimento_real_lucro} | null,
motivo_comparacao | null
```

- `nao_carregado`: o ano está no intervalo, mas não está na base. Se nenhum ano do intervalo está carregado, a resposta é o erro `ano-nao-carregado` (404), com a lista dos anos.
- Fórmulas, contas e premissas fixas de cada indicador ficam no catálogo (`GET /v1/indicadores`). Cada resposta traz a lista das premissas gerais (`premissas`), como no E6.

### Empresa

`codigo_cvm, cnpj (14 dígitos), nome, nome_comercial, nomes_anteriores [], situacao, setor, anos [anos com documento na base]`.

### Carga

| Campo | Tipo |
|---|---|
| `id` | UUID |
| `anos` | lista |
| `estado` | `na_fila` → `baixando` → `transformando` → `verificando` → `concluida` \| `inalterada` \| `falhou` |
| `transformacao` | `dbt` \| `pandas` |
| `etapas` | `{download_s, extracao_s, transformacao_s, verificacao_s}` |
| `por_ano` | `{ano: {resultado: atualizado | inalterado | nao_publicado | falhou, sha256, data_arquivo}}` |
| `verificacoes` | lista de `{teste, severidade, falhas}` |
| `erro` | `{tipo, detalhe}` \| null |
| `criada_em`, `terminada_em` | instantes |

```text
na_fila ─▶ baixando ─▶ transformando ─▶ verificando ─▶ concluida
              │              │                │
              │              └────────────────┴──▶ falhou (base atual intocada)
              ├──▶ inalterada (todos os anos com SHA-256 igual ao da base atual)
              └──▶ falhou (download, zip inválido, disco)
```

As cargas vivem na memória do processo. Um reinício as perde, mas não perde a base: o estado da base vem da tabela `arquivos` da base atual.

## Estado em memória

- a conexão só leitura com a base atual e um contador de pedidos em curso por base, para fechar a anterior depois de uma troca (R6);
- a carga em curso e as últimas 20 cargas terminadas;
- a cópia das séries do E2, por série e intervalo, com validade de 24 h (R10);
- as métricas.

## Arquivos em disco (`INDICADORES_DADOS`, fora do Git)

```text
dados/
├── arquivos/dfp_cia_aberta_{ano}.zip     # o último zip baixado de cada ano
├── arquivos/cad_cia_aberta.csv
├── brutos/{ano}/{sha256}/*.csv           # os 7 membros extraídos (R5)
└── base/
    ├── atual                             # texto com o nome do arquivo da base atual
    └── base-{carga}.duckdb               # as duas últimas
```
