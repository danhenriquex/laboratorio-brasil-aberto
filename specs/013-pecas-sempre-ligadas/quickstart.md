# Quickstart: E12 — Custo das peças sempre ligadas do produto

Guia para repetir as medidas (SC-006). Os comandos exatos dos scripts ficam no `README.md` do experimento. Aqui ficam a ordem, os pré-requisitos e o resultado esperado de cada passo.

## Pré-requisitos

- Docker Desktop com pelo menos 4 GB de memória para contêineres.
- `uv` e Python 3.12.
- `.env` em `experiments/python/pecas-sempre-ligadas/`, criado a partir do `.env.exemplo`: senhas do Postgres, do administrador do Keycloak e das duas contas de teste (`usuario` e `admin`). Nunca versionado.
- A base do E9 de 2010 a 2025: uma carga real do serviço em `experiments/python/indicadores-cvm/` (`POST /v1/cargas` com o período). Esta é uma verificação manual que baixa cerca de 180 MB da CVM.

## 1. Testes sem rede

`uv run pytest` no diretório do experimento.
**Esperado:** todos passam, sem nenhuma chamada de rede.

## 2. Keycloak (US1)

Para cada limite de memória (512, 768 e 1.024 MB):
1. Subir Postgres e Keycloak com o limite escolhido. O realm é importado na partida.
2. Criar as contas de teste pela API de administração, com as senhas do `.env`.
3. Rodar a medição de partida: 3 partidas do zero, tempo até o primeiro token.
4. Esperar 5 minutos sem uso e ler a memória em repouso.
5. Rodar a carga leve: 1 login por segundo por 2 minutos, com renovação e JWKS. A memória é amostrada a cada 1 s.

**Esperado:** um JSON por limite em `specs/013-pecas-sempre-ligadas/medidas/`, com as partidas, a memória em repouso, a máxima e os logins falhos. O token da conta `admin` traz o papel `admin`. Um limite em que o Keycloak não parte fica registrado como `falhou`, com o motivo.

## 3. Base no Postgres (US2)

1. Criar o esquema (`sql/esquema.sql`) no banco `produto`.
2. Copiar a base do E9 do DuckDB para o Postgres e rodar `VACUUM ANALYZE`.
3. Buscar a Selic e o IPCA anuais no SGS, uma vez, gravar o CSV datado e carregar `series_anuais`.
4. Conferir a amostra de 10 empresas × 3 anos contra o DuckDB.
5. Medir o tamanho das tabelas, dos índices e do banco, e o número de linhas.
6. Medir a latência da pergunta 6: 10 aquecimentos, 200 execuções sobre 20 empresas, `EXPLAIN (ANALYZE, BUFFERS)`, e uma execução com cache frio depois de reiniciar o Postgres.

**Esperado:** conferência 100% idêntica (SC-004); tamanhos e p50, p95, p99 e máximo em `medidas/`; o p95 comparado com 300 ms.

## 4. Custo (US3)

1. Conferir nas páginas oficiais o valor, o prazo e as restrições dos créditos de avaliação.
2. Consultar os preços (São Paulo e, se a diferença for grande, `us-central1`) e registrar cada um com a fonte e a data.
3. Rodar o cálculo de custo com as medidas e os preços. Ele gera a tabela de peças dimensionadas e os meses cobertos pelos créditos.

**Esperado:** uma tabela de custo mensal por peça, a alternativa para a peça mais cara e o número de meses que cabem nos créditos. Cada preço tem fonte, região, data e grau de verificação (SC-005).

## 5. Fechamento

- O `RESULTS.md` responde à pergunta com os números e as premissas.
- O bloco 3 de `docs/arquitetura-produto.md` é atualizado (SC-001).
- O diário de `docs/system-design.md` ganha a lição.
- As peças locais são desligadas e os volumes removidos.
