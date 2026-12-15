# Contratos do E9

O contrato deste experimento fica na raiz do repositório, como do E1 ao E6 (Constituição VI):

- [contracts/indicadores-cvm/openapi.yaml](../../../contracts/indicadores-cvm/openapi.yaml): contrato HTTP v1 (OpenAPI 3.1).
- [contracts/indicadores-cvm/README.md](../../../contracts/indicadores-cvm/README.md): rotas, carga, configuração (`INDICADORES_*`), licença e aviso da Constituição VIII.
- `contracts/indicadores-cvm/fixtures-cvm/`: recortes reais do DFP 2023 e 2024 e do cadastro, criados na implementação a partir da [sondagem de 2026-12-15](../sondagem-2026-12-15/README.md), sem as colunas de pessoas do cadastro, mais casos sintéticos, com o script que os gera.

O E9 também acrescenta a série SGS 4390 ao catálogo do E2 ([contracts/series-bcb/openapi.yaml](../../../contracts/series-bcb/openapi.yaml)), sem outra mudança no contrato do E2 (research.md, R10).
