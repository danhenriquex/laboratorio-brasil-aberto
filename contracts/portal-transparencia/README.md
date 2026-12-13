# Contrato: recursos federais por município (Portal da Transparência)

Contrato v1 do serviço do E6 ([spec](../../specs/009-portal-transparencia/spec.md), [decisões](../../specs/009-portal-transparencia/research.md)). Há uma implementação só, em Python, em `experiments/python/portal-transparencia/`. Os testes da implementação validam cada resposta contra o [openapi.yaml](openapi.yaml).

## Rotas

| Rota | O que devolve | Consultas à fonte (sem cópia guardada) |
|---|---|---|
| `GET /v1/municipios/{codigo_ibge}/transferencias/{mes}` | total, totais por tipo e por tipo de favorecido, e os itens do mês | 1 a ~12 (15 itens por página) |
| `GET /v1/municipios/{codigo_ibge}/beneficios/{mes}` | valor e beneficiários de cada um dos 11 programas, só agregados | 11 |
| `POST /v1/tarefas` | aceita um período `{dados, codigo_ibge, inicio, fim}` como tarefa (202 e `Location`) | 0 na hora; os meses que faltam entram na fila |
| `GET /v1/tarefas/{id}` | estado, progresso e, ao fim, a série ou o erro | 0 |
| `GET /v1/programas` | catálogo dos programas sociais | 0 |
| `GET /health` | `{"status": "ok", "chave_configurada": true}` | 0 |
| `GET /metrics` | métricas Prometheus (`transparencia_*`) | 0 |

Para responder "quanto João Pessoa recebeu em transferências e como evoluiu?":

1. `GET /v1/municipios/2507507/transferencias/2024-10` → o mês;
2. `POST /v1/tarefas` com `{"dados": "transferencias", "codigo_ibge": "2507507", "inicio": "2020-01", "fim": "2024-12"}` → o `id`;
3. `GET /v1/tarefas/{id}` até `estado` ser `concluida` → a série, mês a mês.

## Fila, limite e tarefas

- O serviço nunca faz mais que `TRANSPARENCIA_LIMITE_POR_MINUTO` consultas à fonte em 60 s, somando todos os pedidos e tarefas.
- Os pedidos de um mês passam à frente das tarefas, e as tarefas só usam até 75% da janela.
- Em limite excedido (429), erro 5xx, falha de conexão ou demora, o serviço tenta de novo com backoff exponencial e respeita o `Retry-After`. São até 2 novas tentativas num pedido de um mês e até 4 numa tarefa.
- Tarefas e resultados ficam na memória do processo. Num reinício, o `GET` da tarefa responde 404.

## Configuração

| Variável | Padrão |
|---|---|
| `TRANSPARENCIA_HOST` | `127.0.0.1` |
| `TRANSPARENCIA_PORTA` | `8006` |
| `TRANSPARENCIA_URL` | `https://api.portaldatransparencia.gov.br/api-de-dados` |
| `TRANSPARENCIA_API_KEY` | nenhum; sem ela, as rotas de dados respondem 503 `servico-nao-configurado` |
| `TRANSPARENCIA_PRAZO_S` | `10` |
| `TRANSPARENCIA_VALIDADE_S` | `86400` |
| `TRANSPARENCIA_LIMITE_POR_MINUTO` | `120` (de 6h a 23h59) |
| `TRANSPARENCIA_LIMITE_MADRUGADA_POR_MINUTO` | `120` (de 0h a 5h59) |
| `TRANSPARENCIA_FRACAO_TAREFAS` | `0.75` |
| `TRANSPARENCIA_CONSULTAS_PARALELAS` | `4` |
| `TRANSPARENCIA_TENTATIVAS_INTERATIVO` | `2` |
| `TRANSPARENCIA_TENTATIVAS_TAREFA` | `4` |
| `TRANSPARENCIA_TAREFAS_MAX` | `20` |
| `TRANSPARENCIA_PRAZO_TAREFA_S` | `1800` |
| `TRANSPARENCIA_VALIDADE_TAREFA_S` | `3600` |
| `TRANSPARENCIA_PERIODO_MAX_MESES` | `120` |

**A chave:** é pessoal, tirada no Portal com uma conta gov.br. Ela fica só no `.env` da raiz, que não é versionado, e é enviada à fonte no cabeçalho `chave-api-dados`. O serviço nunca a mostra em resposta, registro, métrica ou mensagem de erro.

## Fonte e condições de uso

- **API de dados do Portal da Transparência (CGU):** `https://api.portaldatransparencia.gov.br/api-de-dados`. Ficha: [discovery/fichas/portal-transparencia.md](../../discovery/fichas/portal-transparencia.md).
- **Limites da fonte [parcial]:**
  - 400 consultas por minuto das 6h às 23h59;
  - 700 por minuto da 0h às 5h59;
  - 180 por minuto nas "APIs restritas".

  Passar do limite pode suspender a chave. O padrão de 120 por minuto do serviço fica bem abaixo de todos eles.
- **Licença:** Decreto nº 8.777/2016 (Política de Dados Abertos do Poder Executivo federal).
- **Dados pessoais:** o serviço não chama as rotas por CPF, NIS ou de beneficiários. Benefícios aparecem só como valor e quantidade. Se o favorecido de uma transferência for pessoa física, a identificação dele é omitida.

## Aviso

Os dados são apresentados como o Portal os publica, com fonte e data de coleta. A fonte publica com defasagem (as transferências, cerca de 1 mês; os benefícios, cerca de 2), e uma lista vazia não distingue "não houve" de "ainda não publicado". O serviço não avalia a aplicação dos recursos nem a gestão municipal (Constituição VIII).
