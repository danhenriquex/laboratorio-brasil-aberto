# Contrato: indicadores de empresas abertas (CVM)

Contrato HTTP v1 do E9 ([openapi.yaml](openapi.yaml)). Especificação em `specs/010-indicadores-cvm/spec.md`, decisões em `specs/010-indicadores-cvm/research.md`.

## Rotas

| Rota | O que faz |
|---|---|
| `GET /v1/empresas?busca=` ou `?cnpj=` | busca por parte do nome (atual ou anterior) ou CNPJ, paginada (`pagina`, `itens` ≤ 100) |
| `GET /v1/empresas/{codigo_cvm}` | cadastro e anos com documento na base |
| `GET /v1/empresas/{codigo_cvm}/indicadores?inicio=&fim=&comparar=` | um item por ano, com valores, indicadores, motivos dos vazios e, com `comparar=true`, a Selic e o IPCA do ano |
| `GET /v1/indicadores` | catálogo: fórmula, contas, unidade, premissas e motivos. Não lê a base |
| `GET /v1/base` | anos carregados, data de cada arquivo, verificações nos dados, carga em curso e última carga |
| `POST /v1/cargas` `{"anos": [...]}` | carga em segundo plano (202 + `Location`); uma por vez |
| `GET /v1/cargas/{id}` | estado da carga, etapas, resultado por ano e verificações |
| `GET /health`, `GET /metrics` | saúde (sem consultar a CVM nem o E2) e métricas `indicadores_cvm_*` |

## Carga

A consulta nunca baixa arquivos. O operador pede a carga de anos; o serviço baixa os zips do DFP e o cadastro, extrai só o índice, o BPA, o BPP e a DRE, reconstrói a base inteira num arquivo novo com a forma de transformação configurada, roda as verificações nos dados e só então troca a base. Uma falha deixa a base anterior. Um ano com o mesmo SHA-256 da carga anterior não é transformado de novo.

## Configuração (`INDICADORES_*`)

| Variável | Padrão | Uso |
|---|---|---|
| `INDICADORES_TRANSFORMACAO` | `pandas` | `pandas` ou `dbt` |
| `INDICADORES_DADOS` | `./dados` | pasta dos arquivos baixados e da base |
| `INDICADORES_URL_CVM` | `https://dados.cvm.gov.br/dados/CIA_ABERTA` | base dos arquivos |
| `INDICADORES_URL_E2` | `http://127.0.0.1:8002` | serviço de séries do BCB (E2) |
| `INDICADORES_PRAZO_DOWNLOAD_S` | `120` | prazo por arquivo |
| `INDICADORES_PRAZO_E2_S` | `5` | prazo por consulta ao E2 |
| `INDICADORES_VALIDADE_E2_S` | `86400` | validade da cópia das séries |
| `INDICADORES_INTERVALO_MAX_ANOS` | `20` | maior intervalo por pedido (mudar sai do contrato v1) |
| `INDICADORES_HOST`, `INDICADORES_PORTA` | `127.0.0.1`, `8009` | escuta |

O serviço não usa credenciais.

## Licença e condições de uso

Os dados vêm do Portal de Dados Abertos da CVM, conjuntos "Cias Abertas: Documentos: Formulário de Demonstrações Financeiras Padronizadas (DFP)" e "Cias Abertas: Informação Cadastral", sob a **Open Database License (ODbL)**, que pede atribuição e compartilhamento pela mesma licença de bases derivadas. As fixtures em `fixtures-cvm/` são recortes desses arquivos e seguem a mesma licença.

## Aviso

O serviço apresenta números publicados pelas empresas, fórmulas e premissas. Não classifica empresas, não interpreta resultados e não recomenda investimentos (Constituição VIII). Isto não é aconselhamento financeiro.
