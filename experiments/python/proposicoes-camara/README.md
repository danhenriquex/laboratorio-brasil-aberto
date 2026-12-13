# E3 — Proposições da Câmara dos Deputados

**Pergunta do experimento:** o que é preciso para expor as proposições da Câmara dos Deputados como um serviço próprio, que responda "em que fase está este projeto de lei e como cada partido votou?" com procedência, escondendo a paginação, os filtros e os formatos da fonte, e se comportando de forma previsível quando ela falha?

Especificação, plano e decisões: [`specs/007-proposicoes-camara/`](../../../specs/007-proposicoes-camara/). Contrato: [`contracts/proposicoes-camara/openapi.yaml`](../../../contracts/proposicoes-camara/openapi.yaml). Validação ponta a ponta: [quickstart](../../../specs/007-proposicoes-camara/quickstart.md).

## Pré-requisitos

- [`uv`](https://docs.astral.sh/uv/) (ele baixa o Python se for preciso).

## Testes e execução

```bash
uv sync
uv run pytest              # sem rede: o conftest.py recusa conexões fora do loopback
uv run proposicoes-camara  # http://127.0.0.1:8003
```

## Rotas

| Rota | O que devolve | Consultas à Câmara (sem cópia guardada) |
|---|---|---|
| `GET /v1/proposicoes?tipo=&numero=&ano=&palavra_chave=&autor=&pagina=&itens=` | busca paginada; exige pelo menos um de `tipo`, `ano`, `palavra_chave` ou `autor` | 1 a 3 |
| `GET /v1/proposicoes/{id}` | a proposição, com autores e situação atual | 3 |
| `GET /v1/proposicoes/{id}/tramitacao` | todos os andamentos, em ordem | 1 |
| `GET /v1/proposicoes/{id}/votacoes` | as votações ligadas à proposição, sem resumo por partido | 1 |
| `GET /v1/votacoes/{id}` | uma votação, com resumo por partido e orientações | 4 |
| `GET /v1/votacoes/{id}/votos` | os votos individuais (id, nome, partido e UF) | 1 |
| `GET /health` | `{"status": "ok"}` | 0 |
| `GET /metrics` | métricas Prometheus | 0 |

A pergunta-guia em quatro pedidos:

```bash
curl -s 'localhost:8003/v1/proposicoes?tipo=PL&numero=2630&ano=2020'   # o id (pode haver mais de uma candidata)
curl -s localhost:8003/v1/proposicoes/2256735                          # a situação atual
curl -s localhost:8003/v1/proposicoes/2256735/votacoes                 # as votações e os seus ids
curl -s localhost:8003/v1/votacoes/2310837-8                           # o resumo por partido
```

## Configuração

| Variável | Padrão |
|---|---|
| `PROPOSICOES_CAMARA_HOST` | `127.0.0.1` |
| `PROPOSICOES_CAMARA_PORTA` | `8003` |
| `PROPOSICOES_CAMARA_URL` | `https://dadosabertos.camara.leg.br/api/v2` |
| `PROPOSICOES_CAMARA_PRAZO_FONTE_S` | `15` (por pedido, somando todas as consultas que ele dispara) |
| `PROPOSICOES_CAMARA_PRAZO_BUSCA_AUTOR_S` | `30` (só a busca por autor, a consulta mais lenta da Câmara) |
| `PROPOSICOES_CAMARA_VALIDADE_S` | `3600` |
| `PROPOSICOES_CAMARA_VALIDADE_LONGA_S` | `86400` (votações encerradas e órgãos) |
| `PROPOSICOES_CAMARA_CONSULTAS_PARALELAS` | `4` |

Nenhuma credencial é necessária.

## Dados pessoais

Sobre deputados, o serviço devolve só o identificador, o nome parlamentar, o partido e a UF. E-mail, foto e os demais campos da fonte são descartados na leitura e não aparecem no registro (Constituição VII; Ato da Mesa nº 45/2012).

## Aviso

Os dados são apresentados como a Câmara os publica, com fonte e data. O serviço não qualifica proposições, votos, partidos ou deputados (Constituição VIII).
