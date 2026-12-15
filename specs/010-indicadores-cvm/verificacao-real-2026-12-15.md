# Verificação real do E9 (2026-12-15)

Execução do serviço contra o portal de dados abertos da CVM e o serviço do E2, seguindo os passos 2, 4 e 5 do [quickstart.md](quickstart.md). O registro de cada pedido e carga ficou em `experiments/python/indicadores-cvm/servico.log` (ignorado pelo git); os trechos abaixo vêm dele.

## Verificações locais (T047)

- **Suíte sem rede (SC-009):** 400 testes passando, três vezes seguidas (117 s, 116 s e 116 s), sem falha intermitente. A suíte roda o dbt de verdade e constrói as bases das fixtures com as duas formas.
- **Contrato:** `validar_contrato()` sem erros; `openapi-spec-validator contracts/indicadores-cvm/openapi.yaml`: OK.
- **Compilação:** `python -m compileall -q src` sem erros.
- **Dados pessoais:** os valores reais das colunas do responsável no cadastro da CVM (nome, e-mail, logradouro e telefone, 7.051 valores com 8 caracteres ou mais) foram procurados em todos os 1.017 arquivos versionados ou novos do repositório, dentro dos zips também. Uma única ocorrência: os 8 dígitos de um telefone aparecem no meio das casas decimais de um `VL_CONTA` da DRE de 2024, e não como campo; é coincidência. Nenhum dado pessoal real está versionado.
