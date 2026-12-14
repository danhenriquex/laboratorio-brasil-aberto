# Verificação real do E6 — 2026-12-14

Execução contra a API de dados do Portal da Transparência, com a chave do laboratório lida do `.env` da raiz e nunca impressa. Foram seguidos os passos 2 a 7 do [quickstart](quickstart.md) por um roteiro automatizado, em duas rodadas:

- **1ª rodada (13:02–13:14, horário de Brasília):** achou dois defeitos, que viraram as tarefas T055 a T058 (fase 11, Convergência).
- **2ª rodada (13:22–14:06), depois das correções:** é o resultado que vale. Os números abaixo são dela, salvo quando dito.

Máquina: macOS 24.6 (Apple Silicon), Python 3.15, `uv` 0.13.15. Limite do serviço: 120 consultas por minuto, 75% para tarefas, 4 consultas em paralelo, prazo de 10 s. O registro de cada servidor ficou em `experiments/python/portal-transparencia/servico*.log`, que o git ignora.

## Passo 2: sem chave

| Pedido | Resultado |
|---|---|
| `GET /health` | `{"status":"ok","chave_configurada":false}` |
| `GET /v1/municipios/2507507/transferencias/2024-10` | 503 `servico-nao-configurado` em 24 ms, sem consultar a fonte |

## Passo 4: um mês

| Pedido | Status | Tempo | Consultas (`meta`) | Resultado |
|---|---|---|---|---|
| João Pessoa (2507507), 2024-10 | 200 | 1.214 ms | 11 | `total` `115250049.80`, 164 itens, soma de `por_tipo` igual ao total |
| Serra da Saudade (3166600), 2024-10 | 200 | 276 ms | 2 | `total` `1093323.58`, 20 itens |
| São Paulo (3550308), 2024-10 | 200 | 823 ms | 10 | `total` `582510016.12`, 147 itens |
| João Pessoa, 2026-12 (mês corrente) | 200 | 195 ms | 2 | **`publicado: true`, 15 itens, `15120464.52`**: o mês corrente já tinha o primeiro decêndio. Na sondagem da véspera, vinha vazio |
| 9999999, 2024-10 | 400 | 1,6 ms | — | `entrada-invalida` (UF 99), sem consulta |
| João Pessoa, 2024-13 | 400 | 1,3 ms | — | `entrada-invalida`, sem consulta |
| Benefícios de João Pessoa, 2024-10 | 200 | 382 ms | 11 | total `104373396.96`. Novo Bolsa Família `53530147.00` (82.155), BPC `47979491.96` (29.767), Seguro Defeso `12708.00` (3), Pé-de-Meia `2851050.00` (10.452); os outros 7 com `publicado: false` |
| `/v1/programas` | 200 | 1,3 ms | — | os 11 programas |

## SC-002: totais contra a soma feita direto na API

Para cada mês, um script independente do serviço (sem o código dele) pediu todas as páginas à API com a mesma chave e somou os valores. O site do Portal não foi usado, porque a consulta fica atrás de captcha.

| Município | Mês | Serviço | Soma direta | Itens | Páginas | Igual |
|---|---|---|---|---|---|---|
| João Pessoa | 2024-10 | 115250049.80 | 115250049.80 | 164 | 11 | sim |
| João Pessoa | 2024-06 | 170292412.52 | 170292412.52 | 59 | 4 | sim |
| João Pessoa | 2023-12 | 178712519.99 | 178712519.99 | 298 | 20 | sim |
| São Paulo | 2024-10 | 582510016.12 | 582510016.12 | 147 | 10 | sim |
| São Paulo | 2024-06 | 654504310.96 | 654504310.96 | 79 | 6 | sim |
| São Paulo | 2023-12 | 953505825.86 | 953505825.86 | 770 | 52 | sim (ver abaixo) |
| Serra da Saudade | 2024-10 | 1093323.58 | 1093323.58 | 20 | 2 | sim |
| Serra da Saudade | 2024-06 | 1380583.95 | 1380583.95 | 19 | 2 | sim |
| Serra da Saudade | 2023-12 | 1952990.46 | 1952990.46 | 28 | 2 | sim |

**São Paulo, 2023-12:**
- **1ª rodada:** 504 `fonte-lenta`. As 52 páginas eram lidas uma depois da outra, a cerca de 0,3 s cada, e passaram do prazo de 10 s. Virou a T057 (páginas em ondas paralelas).
- **2ª rodada, no roteiro:** 503 `servico-no-limite` em 2,6 s. O roteiro tinha feito cerca de 70 consultas no minuto anterior, e esse mês pede 55 (52 páginas e 3 descartadas). O limitador viu que não sairia dentro do prazo e recusou com `Retry-After`, como pede o FR-018.
- **Pedido isolado, com a janela vazia:** 200 em **3,6 s**, com 770 itens, o total idêntico, 52 consultas no `meta` e 55 consultas reais.

## Passo 5: tarefa de 60 meses (SC-003a, SC-003b)

João Pessoa, de 2020-01 a 2024-12.

| Medida | 1ª rodada | 2ª rodada |
|---|---|---|
| Criação | 202, `Location`, `na_fila` | igual |
| Mesmo pedido com a tarefa ativa | 200, mesmo `id` | igual |
| Estado final | **`falhou`** depois de 80 s: `resposta-inesperada-da-fonte`, "valor fora do formato esperado: '- 3.110,00'", sem dizer o mês | **`concluida`** em **246,7 s** |
| Meses | — | 60, em ordem; total `6992299495.17`, igual à soma dos meses |
| Consultas da tarefa | — | 375 (346 páginas no `meta` e 29 descartadas pelas ondas, 7,7%) |
| Espera somada na fila | — | 481 s (até 4 consultas esperam ao mesmo tempo, então a soma passa da duração) |
| Respostas 429 da fonte | nenhuma | nenhuma (`transparencia_novas_tentativas_total` sem nenhuma série) |
| Janela do limitador (amostras a cada 5 s) | máximo 120 | máximo 120; 90 com só a tarefa rodando (a cota de 75%) |
| Mesmo pedido depois de concluída | 202 `na_fila` (a anterior tinha falhado) | 202 já `concluida`: todos os meses guardados |
| Pedidos inválidos (fim antes do início, 180 meses, `dados` desconhecido) | 400, 400, 400 | 400, 400, 400 |

O defeito da 1ª rodada estava num item de 2022-06, página 2 (id 1154903091), com o valor `"- 3.110,00"`: sinal de menos, espaço e número. Virou a T055 (aceitar o formato) e a T056 (o erro de composição passa a dizer o mês).

**SC-003b, um pedido de um mês durante a tarefa:** São Paulo, 2023-05, feito 60 s depois do início, com a tarefa em 18 de 60 meses.
- **1ª rodada:** 504 em 10 s. O mês tem 823 itens (55 páginas), e o motivo era a leitura em sequência, não a fila.
- **2ª rodada:** **200 em 5,7 s**, com 823 itens e 55 páginas. A prioridade manteve a espera das 181 consultas interativas em 2,7 s somados.

## SC-006: p95 com o dado guardado

200 pedidos seguidos, depois da primeira consulta.

| Rota | p50 | p95 | máximo |
|---|---|---|---|
| Transferências, João Pessoa 2024-10 | 1,1 ms | 1,9 ms | 5,1 ms |
| Benefícios, João Pessoa 2024-10 | 0,8 ms | 0,9 ms | 5,5 ms |

Os 400 pedidos não fizeram nenhuma consulta à fonte. A meta era menos de 500 ms.

## Passo 6: fila, backoff e falhas

| Cenário | Resultado |
|---|---|
| `LIMITE_POR_MINUTO=20` e `TAREFAS_MAX=1`, tarefa de 24 meses de Serra da Saudade | `concluida` em 242 s, com 71 consultas. A janela nunca passou de 15, a cota da tarefa (75% de 20). Espera somada de 349 s |
| Segunda tarefa, diferente, com a fila cheia | 503 `servico-no-limite` com `Retry-After: 60` |
| Chave recusada (`TRANSPARENCIA_API_KEY=invalida-e6-teste`) | 502 `credenciais-recusadas` em 112 ms, com 1 consulta. O valor falso não aparece no corpo nem no registro |
| Fonte inexistente (`TRANSPARENCIA_URL=http://127.0.0.1:9`), mês não guardado (SC-007) | 502 `fonte-indisponivel` em **1,9 s**, depois das 2 novas tentativas. A meta era o prazo mais 2 s |
| Cópia vencida com a fonte caindo (proxy local desligado no meio, `VALIDADE_S=5`) | 200 com `meta.desatualizado: true`, o mesmo total e o mesmo `coletado_em` da primeira coleta |
| Correlação: `X-Correlation-Id: teste-1` | devolvido igual |

## Passo 7 e SC-004: a chave

- **Registros:** foram varridos 14, das duas rodadas, do clone e do pedido isolado, com 1.861 linhas. A chave não aparece, nem um trecho de 8 caracteres dela.
- **Repositório:** a varredura do T048 nos 905 arquivos versionados e novos também deu zero.

## SC-009: do clone à primeira resposta

Clone raso da `develop` a partir do GitHub, `uv sync`, `uv run --env-file ../../../.env portal-transparencia` e o primeiro pedido de um mês real.

| Cache do `uv` | Clone e `uv sync` | Até a 1ª resposta com dados |
|---|---|---|
| já preenchido | 3,7 s | 6,2 s |
| vazio (baixa todas as dependências) | 4,8 s | **6,8 s** |

O Python 3.15 já estava instalado. Sem ele, o `uv` baixa o interpretador, o que acrescenta alguns segundos. A meta era menos de 5 minutos.

## A resposta da fonte ao limite

Não apareceu. O serviço nunca passou de 120 consultas por minuto, e a fonte não respondeu 429 em nenhuma das duas rodadas. Como manda o T049, o limite não foi provocado.
