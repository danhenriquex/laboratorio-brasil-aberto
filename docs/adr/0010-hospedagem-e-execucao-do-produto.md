# ADR 0010: Hospedagem no GCP em São Paulo, com Cloud Run e Cloud SQL compartilhado

- **Status:** aceita (2026-12-18), com o plano para depois dos créditos em aberto
- **Data:** 2026-12-18
- **Experimento de origem:** E12 ([RESULTS](../../specs/013-pecas-sempre-ligadas/RESULTS.md)), que mediu a memória do Keycloak, o tamanho da base e o custo de cada combinação. Completa a [ADR 0004](0004-laboratorio-e-produto-em-repositorios-separados.md) (GCP), a [ADR 0006](0006-portabilidade-do-produto.md) (núcleo portável) e a [ADR 0007](0007-autenticacao-e-autorizacao-do-produto.md) (Keycloak).

## Contexto
O E12 mostrou que o custo do produto vem das peças sempre ligadas (banco e Keycloak), não do tráfego: 1.000 consultas por dia cabem no nível gratuito do Cloud Run. As combinações medidas vão de US$ 30 a US$ 133 por mês em São Paulo, e os créditos de avaliação são US$ 300 por 90 dias.

## Decisão
1. **Região `southamerica-east1` (São Paulo).** Custa cerca de 1,5 vez Iowa, mas um pedido do Brasil a Iowa gasta de 130 a 160 ms de ida e volta (ordem de grandeza, não medido), metade do p95 de 300 ms. Região é decisão cara de desfazer, então pesa a latência.
2. **Banco: Cloud SQL para Postgres 18, `db-g1-small`** (1,7 GiB, compartilhado), com os bancos `produto` e `keycloak` na mesma instância. Não tem SLA do provedor: o SLO de 99,5% da leitura é compromisso nosso, com orçamento de erro de 3,6 h por mês.
3. **Keycloak: Cloud Run com cobrança por pedido, 768 MiB, mínimo 1 e máximo 1 instância.** O Keycloak guarda sessões num cache que precisa de descoberta entre instâncias, e o Cloud Run não permite que instâncias se falem; por isso, uma réplica. Se cair, outra sobe em 6 a 7 s (E12) e as sessões abertas se perdem, o que cabe no SLO de 99% do login e não afeta a leitura pública (ADR 0007).
4. **API: Cloud Run com cobrança por pedido, mínimo 0.** Sem cache em memória no 1º corte: a API lê o Postgres (p95 de 3 a 5 ms no E12), com uma única fonte de verdade.
5. **Ingestão: Cloud Run Jobs.** Quem os dispara fica para a ADR de orquestração.
6. **Custo previsto: cerca de US$ 57 por mês** (US$ 171 dos US$ 300 em 90 dias).

## Gatilhos de revisão (decisões reversíveis)
- **Keycloak com tarefas de fundo atrasadas** (sessões que não expiram, limpeza lenta) por causa da CPU limitada fora dos pedidos: passar para a cobrança por instância (cerca de US$ 56 em vez de US$ 16 por mês).
- **Mais de 5% dos pedidos da API com partida a frio** no tráfego real: API com mínimo 1 (cerca de US$ 10 a 14 por mês, estimativa).
- **Memória ou conexões do Cloud SQL no limite:** subir de máquina.

## Consequências
- **Positivas:** tudo gerenciado (backup, atualização, reinício), cabe nos créditos com folga, e cada ajuste acima é configuração, não reescrita.
- **Negativas:** banco sem SLA do provedor; Keycloak sem alta disponibilidade; dependência de serviços do GCP nas bordas, limitada pela ADR 0006.
- **Em aberto:** o plano para depois dos créditos (manter, reduzir ou desligar e religar).

## Conceito para estudar
- **Decisões reversíveis contra irreversíveis** (*two-way doors* e *one-way doors*): a análise se concentra na região e no provedor; cobrança, réplicas e tamanho de máquina se decidem rápido e se corrigem com medida.
- **Componente com estado em plataforma sem estado:** sem descoberta entre instâncias, um componente com cache de sessão fica limitado a uma réplica.
- **SLA contra SLO:** o SLA é o que o provedor promete pagar; o SLO é o que nós nos comprometemos a entregar, e pode existir sem SLA por baixo.
