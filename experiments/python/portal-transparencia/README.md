# E6 — Recursos federais por município (Portal da Transparência)

**Pergunta:** o que é preciso para expor os recursos federais recebidos por um município como um serviço próprio, com procedência, quando a fonte exige uma chave pessoal e limita as requisições por minuto? E quanto custam a fila e o backoff quando o trabalho deixa de caber num pedido e vira uma tarefa?

Spec, plano e decisões: [`specs/009-portal-transparencia/`](../../../specs/009-portal-transparencia/). Contrato: [`contracts/portal-transparencia/openapi.yaml`](../../../contracts/portal-transparencia/openapi.yaml). Validação ponta a ponta: [quickstart](../../../specs/009-portal-transparencia/quickstart.md).

## Pré-requisitos

- `uv`.
- Para a execução real: a chave da API de dados do Portal da Transparência, tirada com uma conta gov.br, no `.env` da raiz do repositório:

  ```text
  TRANSPARENCIA_API_KEY=<valor>
  ```

  Só o valor, sem aspas. O `.env` não é versionado. Os testes não precisam da chave.

## Comandos

```bash
uv sync
uv run pytest                                          # sem rede e sem chave
uv run --env-file ../../../.env portal-transparencia   # http://127.0.0.1:8006
```

## Rotas

| Rota | O que devolve |
|---|---|
| `GET /v1/municipios/{codigo_ibge}/transferencias/{mes}` | total, totais por tipo e por tipo de favorecido, e os itens do mês |
| `GET /v1/municipios/{codigo_ibge}/beneficios/{mes}` | valor e beneficiários de cada um dos 11 programas, só agregados |
| `POST /v1/tarefas` | aceita um período `{dados, codigo_ibge, inicio, fim}` como tarefa (202 e `Location`) |
| `GET /v1/tarefas/{id}` | estado, progresso e, ao fim, a série ou o erro |
| `GET /v1/programas` | catálogo dos programas sociais |
| `GET /health` | `{"status": "ok", "chave_configurada": true}` |
| `GET /metrics` | métricas Prometheus (`transparencia_*`) |

Para "quanto João Pessoa recebeu em transferências e como evoluiu?":

1. `GET /v1/municipios/2507507/transferencias/2024-10` → o mês;
2. `POST /v1/tarefas` com `{"dados": "transferencias", "codigo_ibge": "2507507", "inicio": "2020-01", "fim": "2024-12"}` → o `id`;
3. `GET /v1/tarefas/{id}` até `estado` ser `concluida` → a série.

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

## A chave

A chave só sai do serviço no cabeçalho `chave-api-dados` das consultas à fonte. Ela não aparece em respostas, erros, registros, métricas, URLs da procedência nem fixtures. Os testes usam uma chave canário e procuram por ela em tudo o que o serviço produz.

## Dados pessoais

O serviço não chama as rotas por CPF, NIS ou de beneficiários. Benefícios aparecem só como valor e quantidade por município. Se o favorecido de uma transferência for pessoa física, a identificação dele é omitida.

## Aviso

Os dados são apresentados como o Portal os publica, com fonte e data de coleta. A fonte publica com defasagem, e uma lista vazia não distingue "não houve" de "ainda não publicado". O serviço não avalia a aplicação dos recursos nem a gestão municipal (Constituição VIII).
