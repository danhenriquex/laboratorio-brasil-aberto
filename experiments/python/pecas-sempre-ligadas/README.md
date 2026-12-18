# E12 — Custo das peças sempre ligadas do produto

**Pergunta:** quanto custa por mês manter ligados o provedor de identidade (Keycloak, ADR 0007) e o banco relacional (Postgres) do produto, dimensionados pelo que consomem de fato, e isso cabe nos créditos de avaliação do GCP? A consulta da pergunta 6 cumpre o p95 de 300 ms?

**Timebox:** 1 dia. Spec, plano e tarefas em [`specs/013-pecas-sempre-ligadas/`](../../../specs/013-pecas-sempre-ligadas/).

Tudo roda na máquina local. Nada é implantado, nenhum recurso de nuvem é criado e a imagem do Keycloak não é publicada (ADR 0004).

## Preparação

```sh
cp .env.exemplo .env   # preencha as senhas
uv sync
uv run pytest          # só funções puras, sem rede
```

Os passos de medição estão no [quickstart](../../../specs/013-pecas-sempre-ligadas/quickstart.md); os comandos de cada um entram aqui na T029.
