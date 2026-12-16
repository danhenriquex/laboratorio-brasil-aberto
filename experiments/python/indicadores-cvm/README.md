# Indicadores de empresas abertas (CVM) — E9

Serviço HTTP que responde "como esta empresa aberta se saiu nos últimos anos, comparada com a Selic e a inflação?" a partir das demonstrações financeiras anuais (DFP) que as companhias abertas entregam à CVM.

- Spec, plano e decisões: `specs/010-indicadores-cvm/` (`spec.md`, `plan.md`, `research.md`, `data-model.md`).
- Contrato: `contracts/indicadores-cvm/openapi.yaml` (rotas, configuração e licença em `contracts/indicadores-cvm/README.md`).
- Ficha da fonte: `discovery/fichas/cvm-dados-abertos.md`.

## Como funciona

1. **Carga** (a pedido do operador, `POST /v1/cargas`): baixa os zips anuais do DFP e o cadastro, extrai só o índice, o balanço e a DRE, reconstrói a base inteira num arquivo DuckDB novo, roda as verificações nos dados e só então troca a base. Um ano cujo arquivo não mudou não é transformado de novo.
2. **Consulta** (`GET /v1/empresas/{codigo_cvm}/indicadores`): lê a base atual, sem tocar na CVM. Cada ano traz os valores das demonstrações, seis indicadores, o motivo de cada vazio, a versão do documento e a procedência. Com `comparar=true`, traz a Selic e o IPCA do ano pelo serviço de séries do Banco Central (E2).

As premissas (consolidada quando existe, versão mais recente, comparativo do mesmo documento, formato das instituições financeiras, arredondamento só na resposta) estão em `GET /v1/indicadores` e no `research.md` (R7 a R9).

## Três formas de transformar

A transformação dos CSVs nas tabelas da base existe em três versões, que produzem tabelas idênticas:

- `pandas` (padrão): `src/indicadores_cvm/transformacao/pandas_.py`;
- `dbt`: o projeto em `transformacao_dbt/`, rodado em subprocesso com `dbt-duckdb`;
- `polars`: `src/indicadores_cvm/transformacao/polars_.py`, vetorizada, com a passagem ao DuckDB por Parquet (E11).

A escolha é por `INDICADORES_TRANSFORMACAO`. Comparar pandas e dbt é a segunda pergunta do E9 (US5); a forma polars é o E11 (`specs/011-polars-transformacao/`). As medições ficam no `RESULTS.md` de cada um.

## Rodar

```sh
uv run pytest                              # testes, sem rede
uv run indicadores-cvm --base-exemplo      # sobe em 127.0.0.1:8009 com as fixtures, sem rede
uv run indicadores-cvm                     # sobe com a base em ./dados (vazia na primeira vez)
curl -s -X POST 127.0.0.1:8009/v1/cargas -H 'content-type: application/json' -d '{"anos":[2023,2024]}'
curl -s '127.0.0.1:8009/v1/empresas/9512/indicadores?inicio=2023&fim=2024'
```

Para a comparação com a Selic e o IPCA, o serviço do E2 (`experiments/python/series-bcb`) precisa estar no ar em `127.0.0.1:8002`.

## Configuração

| Variável | Padrão |
|---|---|
| `INDICADORES_TRANSFORMACAO` | `pandas` (ou `dbt`, ou `polars`) |
| `INDICADORES_DADOS` | `./dados` |
| `INDICADORES_URL_CVM` | `https://dados.cvm.gov.br/dados/CIA_ABERTA` |
| `INDICADORES_URL_E2` | `http://127.0.0.1:8002` |
| `INDICADORES_PRAZO_DOWNLOAD_S` | `120` |
| `INDICADORES_PRAZO_E2_S` | `5` |
| `INDICADORES_VALIDADE_E2_S` | `86400` |
| `INDICADORES_INTERVALO_MAX_ANOS` | `20` |
| `INDICADORES_HOST`, `INDICADORES_PORTA` | `127.0.0.1`, `8009` |

O serviço não usa credenciais.

## Dados pessoais

Do cadastro da CVM só se leem as colunas da empresa. Os dados do responsável pela empresa (nome, endereço, telefone, e-mail) nunca entram na base, e o parecer dos auditores não é lido (Constituição VII).

## Aviso

O serviço apresenta números publicados pelas empresas, fórmulas e premissas. Não classifica empresas, não interpreta resultados e não recomenda investimentos (Constituição VIII). Isto não é aconselhamento financeiro.
