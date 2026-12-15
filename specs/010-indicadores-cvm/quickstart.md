# Quickstart: E9 — Indicadores de empresas abertas (CVM)

Guia de validação ponta a ponta. Contrato: [contracts/indicadores-cvm/openapi.yaml](../../contracts/indicadores-cvm/openapi.yaml). Modelo: [data-model.md](data-model.md).

## Pré-requisitos

- `uv` instalado (ele baixa o Python, se faltar).
- Para a comparação com a Selic e o IPCA (passo 5): o serviço do E2 no ar em `127.0.0.1:8002`, com a série 4390 no catálogo.
- Nenhuma credencial.

## 1. Testes sem rede (SC-009)

```sh
cd experiments/python/indicadores-cvm
uv run pytest
```

Esperado: a suíte inteira passa com a rede bloqueada. Inclui os testes de paridade entre as duas formas de transformar e o teste que procura colunas de pessoas do cadastro na base.

## 2. Subir com a base de exemplo (SC-010)

```sh
uv run indicadores-cvm --base-exemplo
```

A opção carrega as fixtures versionadas (recortes reais de 2023 e 2024) sem rede e sobe o serviço em `127.0.0.1:8009`.

```sh
curl -s 127.0.0.1:8009/health
curl -s '127.0.0.1:8009/v1/empresas?busca=petrobras'
curl -s '127.0.0.1:8009/v1/empresas/9512/indicadores?inicio=2023&fim=2024'
```

Esperado:
- `/health` responde `{"status":"ok","base_carregada":true}`.
- A busca encontra a Petrobras (`009512`).
- Os indicadores trazem 2023 e 2024 com `situacao: entregue`, `demonstracao: consolidada` e a receita de 2024 igual a `"490829000000.00"`. Os indicadores vêm com 2 casas, e `meta.arquivos` lista os dois arquivos.

## 3. Casos fora do padrão (US1, US6)

Com a base de exemplo:

| Pedido | Esperado |
|---|---|
| banco (`/v1/empresas/1023/indicadores`) | `formato: instituicao_financeira`; indicadores nulos com `nao-se-aplica-ao-formato`; ativo total e lucros presentes |
| empresa com patrimônio negativo | `roe` e `divida_liquida_sobre_pl` nulos com `denominador-zero-ou-negativo` |
| empresa com linhas repetidas (CPX) | valores contados uma vez |
| intervalo com ano não carregado (`inicio=2020&fim=2024`) | 2020 a 2022 com `nao_carregado`; 2023 e 2024 com dados |
| só anos não carregados (`inicio=2015&fim=2016`) | 404 `ano-nao-carregado` com `anos: [2015, 2016]` |
| `inicio=2024&fim=2023` | 400 `entrada-invalida` |
| `/v1/empresas/999999` | 404 `nao-encontrado` |

## 4. Carga real (US2, SC-002, SC-005)

```sh
INDICADORES_DADOS=/tmp/e9-dados uv run indicadores-cvm
curl -si -X POST 127.0.0.1:8009/v1/cargas -H 'content-type: application/json' -d '{"anos":[2023,2024]}'
curl -s 127.0.0.1:8009/v1/cargas/<id>      # repetir até concluida
curl -s 127.0.0.1:8009/v1/base
```

Esperado:
- 202 com `Location`. A carga passa por `baixando`, `transformando` e `verificando`, e termina `concluida`, com o tempo de cada etapa.
- Um novo `POST` com os mesmos anos termina `inalterada` em menos de 10 s.
- Um `POST` com outros anos durante uma carga responde 409 `carga-em-andamento`.
- `/v1/base` lista os anos, o SHA-256, a data de cada arquivo e as verificações.

Depois, confira a receita, o lucro e o patrimônio de 5 empresas de setores diferentes contra a demonstração entregue à CVM (o `documento.link` de cada ano), e registre em `verificacao-real-<data>.md` (SC-002).

## 5. Comparação com a Selic e o IPCA (US3, SC-001, SC-008)

Com o E2 no ar:

```sh
curl -s '127.0.0.1:8009/v1/empresas/9512/indicadores?inicio=2020&fim=2025&comparar=true'
```

Esperado:
- Cada ano fechado traz `selic_ano` e `ipca_ano` (2024: `10.89` e `4.83`), os crescimentos reais e o `meta` do E2.
- O ano corrente vem com `motivo_comparacao: ano-nao-fechado`.

Com o E2 desligado, o mesmo pedido responde 200: os indicadores vêm completos, e a comparação vem nula com `e2-indisponivel`, ou como cópia vencida marcada com `desatualizado: true`.

## 6. Comparação das duas formas de transformar (US5, SC-004)

```sh
uv run python scripts/medir_transformacoes.py --anos 2010-2025 --repeticoes 3
```

Esperado: as duas bases são idênticas (o script compara todas as tabelas, linha a linha, e lista as diferenças que achar). Os tempos por etapa e a memória máxima de cada forma vão para o `RESULTS.md`.

Para trocar a forma do serviço: `INDICADORES_TRANSFORMACAO=dbt uv run indicadores-cvm`.

## 7. Operação (US7)

```sh
curl -s -H 'X-Correlation-Id: teste-e9' -D - '127.0.0.1:8009/v1/empresas/9512' -o /dev/null | grep -i correlation
curl -s 127.0.0.1:8009/metrics | grep indicadores_cvm_
```

Esperado: o identificador volta na resposta e aparece no registro JSON do pedido. As métricas mostram os pedidos, as cargas por resultado e forma, as etapas e as falhas das verificações.
