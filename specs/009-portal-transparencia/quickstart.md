# Quickstart: E6 — Portal da Transparência: recursos federais por município

Guia de validação ponta a ponta. As rotas e os formatos estão no [contrato](../../contracts/portal-transparencia/openapi.yaml), e as regras no [modelo de dados](data-model.md). Os valores esperados vêm da [sondagem de 2026-12-13](sondagem-2026-12-13/README.md).

## Pré-requisitos

- `uv` instalado.
- Para a execução real (passos 3 a 6): rede e a chave da API no `.env` da raiz, na linha `TRANSPARENCIA_API_KEY=<valor>`. O valor vai sem aspas e sem o JSON que o Portal mostra.
- **Nunca** cole a chave em comando, issue ou registro. Os comandos abaixo não a usam: quem lê a chave é o serviço.

## 1. Testes (sem rede, sem chave)

```bash
cd experiments/python/portal-transparencia
uv sync
uv run pytest
```

Esperado: todos os testes passam. O `conftest.py` recusa conexões fora do loopback (FR-040, SC-008). Os testes usam uma chave canário e conferem que ela não aparece em resposta, registro nem métrica (SC-004). O relógio e o sono são falsos, então os testes do limitador e do backoff não esperam de verdade.

## 2. Sem chave

```bash
uv run portal-transparencia     # sem --env-file: a chave não é lida
curl -s localhost:8006/health                                        # {"status":"ok","chave_configurada":false}
curl -s localhost:8006/v1/municipios/2507507/transferencias/2024-10  # 503 servico-nao-configurado
```

## 3. Subir com a chave

```bash
uv run --env-file ../../../.env portal-transparencia 2>&1 | tee servico.log   # http://127.0.0.1:8006
curl -s localhost:8006/health                          # "chave_configurada": true
```

## 4. Um mês (US1, US5)

| Pedido | Esperado |
|---|---|
| `curl -s localhost:8006/v1/municipios/2507507/transferencias/2024-10` | `total` `"115250049.80"`, 164 itens, os 2 tipos em `por_tipo` com soma igual ao `total`, um item de FPM de `"47954594.95"` somado, e `meta.consultas` com 11 páginas |
| `curl -s localhost:8006/v1/municipios/3166600/transferencias/2024-10` | 20 itens (2 páginas) |
| `curl -s localhost:8006/v1/municipios/3550308/transferencias/2024-10` | 147 itens (10 páginas) |
| `curl -s localhost:8006/v1/municipios/2507507/transferencias/2027-01` | 400 `entrada-invalida`: mês futuro |
| `curl -s localhost:8006/v1/municipios/2507507/transferencias/<mês corrente>` | 200, sem erro (FR-003). No começo do mês vem `publicado: false` e `total` `"0.00"`; depois do dia 10, os itens do primeiro decêndio, com a premissa `mes-parcial` (em 2026-12-14, 15 itens) |
| `curl -s localhost:8006/v1/municipios/9999999/transferencias/2024-10` | 400 `entrada-invalida` (UF 99) |
| `curl -s localhost:8006/v1/municipios/2507507/transferencias/2024-13` | 400 `entrada-invalida`, sem consulta à fonte |
| `curl -s localhost:8006/v1/municipios/2507507/beneficios/2024-10` | 11 programas; `novo-bolsa-familia` com `valor` `"53530147.00"` e `beneficiarios` 82155; `peti` e `garantia-safra` com `publicado: false` |
| `curl -s localhost:8006/v1/programas` | os 11 programas, em ordem fixa |

**Conferência (SC-002):** compare o total de João Pessoa e de mais 2 municípios com a consulta de transferências do site do Portal para o mesmo mês. Use 3 meses. Os valores devem ser idênticos.

## 5. Período como tarefa (US2)

```bash
curl -si -X POST localhost:8006/v1/tarefas -H 'Content-Type: application/json' \
  -d '{"dados":"transferencias","codigo_ibge":"2507507","inicio":"2020-01","fim":"2024-12"}'
# 202, Location: /v1/tarefas/<id>, estado na_fila
curl -s localhost:8006/v1/tarefas/<id>     # repita: meses_obtidos sobe até 60
```

Esperado:

- A mesma requisição repetida enquanto a tarefa está ativa devolve 200 com o mesmo `id` (FR-009a).
- Ao fim, `estado` é `concluida` e `resultado.meses` tem 60 meses em ordem, cada um com o seu `meta`, e o `total` é igual à soma dos meses.
- Nenhuma consulta recebe 429 da fonte (SC-003a). Confira com `curl -s localhost:8006/metrics | grep novas_tentativas`: não deve haver `motivo="limite"`.
- **Pedido de um mês durante a tarefa (SC-003b):** com a tarefa em andamento, `time curl -s localhost:8006/v1/municipios/3550308/transferencias/2023-05` responde dentro do prazo de 10 s.
- A tarefa repetida depois de concluída nasce já `concluida`, porque os meses estão guardados.
- Pedidos inválidos devolvem 400: `fim` antes de `inicio`, período de mais de 120 meses, ou `dados` desconhecido.

## 6. Fila, backoff e falhas (US3, US6, US7)

- **Limite baixo:** suba com `TRANSPARENCIA_LIMITE_POR_MINUTO=20` e crie uma tarefa de 24 meses. Em `/metrics`, `transparencia_consultas_ultimo_minuto` nunca passa de 20, e `transparencia_fila_espera_segundos` cresce.
- **Fila cheia:** com `TRANSPARENCIA_TAREFAS_MAX=1`, uma segunda tarefa diferente recebe 503 `servico-no-limite` com `Retry-After`.
- **Chave recusada:** suba com `TRANSPARENCIA_API_KEY=invalida uv run portal-transparencia`. Um mês ainda não guardado recebe 502 `credenciais-recusadas`, e a palavra `invalida` não aparece no corpo nem no registro.
- **Fonte fora:** suba com `TRANSPARENCIA_URL=http://127.0.0.1:9`. Um mês já guardado volta com `meta.desatualizado: true` depois da validade. Um mês não guardado devolve 502 `fonte-indisponivel` depois das novas tentativas, dentro de 10 s.
- **Correlação:** `curl -si localhost:8006/health -H 'X-Correlation-Id: teste-1'` devolve o mesmo `X-Correlation-Id`.

## 7. Vazamento da chave (SC-004)

Depois dos passos 3 a 6, procure o valor da chave no registro gravado em `servico.log`, sem mostrá-lo na tela:

```bash
uv run --env-file ../../../.env python -c "import os,sys; k=os.environ['TRANSPARENCIA_API_KEY']; print(k in open(sys.argv[1]).read())" servico.log
```

Esperado: `False`.
