# ADR 0010: Hospedagem no GCP em São Paulo, com Cloud Run e Cloud SQL compartilhado

- **Status:** aceita (2026-12-18)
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
7. **Depois dos créditos: ambiente efêmero.** O produto é desligado ao fim dos créditos e religado quando houver estudo, com Terraform (no repositório do produto, não aqui). Para religar sem perder nada:
   - **O que sobrevive desligado:** o bucket do armazenamento de objetos com os zips de todas as versões (bloco 2, retenção) e os dumps dos bancos, que custam centavos por mês. O Cloud SQL, o Keycloak e a API são destruídos.
   - **Antes de desligar:** dump de `produto` e `keycloak` para o bucket. O dump do `keycloak` guarda as contas; o realm já é configuração versionada (ADR 0007).
   - **Ao religar:** `terraform apply`, restaurar os dumps e rodar a ingestão incremental para alcançar o presente. Se um dump faltar, a base do produto se reconstrói dos zips guardados (a CVM apaga versões antigas, então os zips, e não a fonte, são a cópia de segurança).
   - **Ensaio obrigatório:** destruir e religar pelo menos uma vez ainda dentro dos créditos, medindo o tempo. Um restauro nunca testado não é plano.

8. **Front (acrescentado em 2026-12-18): web primeiro, em React com Vite e TypeScript, como SPA estática**, servida como arquivos (Firebase Hosting ou bucket do armazenamento de objetos; limites e custo: não verificado, a fechar com CI/CD), sem servidor próprio. Login pelo client público `produto-web` com PKCE (ADR 0007), sem reabrir aquela decisão. O cliente TypeScript da API é gerado a partir do OpenAPI, para ser reaproveitado pelo app em React Native (Expo), que vem depois do 1º corte.

## Gatilhos de revisão (decisões reversíveis)
- **Keycloak com tarefas de fundo atrasadas** (sessões que não expiram, limpeza lenta) por causa da CPU limitada fora dos pedidos: passar para a cobrança por instância (cerca de US$ 56 em vez de US$ 16 por mês).
- **Páginas públicas precisarem de SEO ou de chegar prontas ao compartilhar o link, ou o login subir para o padrão BFF** (tokens em cookie `httpOnly` num servidor do front): migrar o front para Next.js, reaproveitando os componentes React.
- **Mais de 5% dos pedidos da API com partida a frio** no tráfego real: API com mínimo 1 (cerca de US$ 10 a 14 por mês, estimativa).
- **Memória ou conexões do Cloud SQL no limite:** subir de máquina.

## Consequências
- **Positivas:** tudo gerenciado (backup, atualização, reinício), cabe nos créditos com folga, e cada ajuste acima é configuração, não reescrita.
- **Negativas:** banco sem SLA do provedor; Keycloak sem alta disponibilidade; dependência de serviços do GCP nas bordas, limitada pela ADR 0006.
- **Desligado, o produto fica fora do ar:** o SLO vale só enquanto o ambiente está ligado. Para portfólio, a demonstração passa a ser "religo em N minutos", com o tempo medido no ensaio.

## Conceito para estudar
- **Decisões reversíveis contra irreversíveis** (*two-way doors* e *one-way doors*): a análise se concentra na região e no provedor; cobrança, réplicas e tamanho de máquina se decidem rápido e se corrigem com medida.
- **Componente com estado em plataforma sem estado:** sem descoberta entre instâncias, um componente com cache de sessão fica limitado a uma réplica.
- **Infraestrutura como código e ambiente efêmero** (*cattle, not pets*): se o ambiente se recria por código, desligá-lo deixa de ser risco. O que precisa de cuidado são os dados, e por isso se separa o que é descartável (máquinas) do que é estado (bucket e dumps).
- **RPO e RTO:** quanto dado se aceita perder (RPO: o que mudou depois do último dump) e quanto tempo se leva para voltar (RTO: o tempo do ensaio). Backup sem restauro testado não tem RTO conhecido.
- **CSR, SSR e SSG:** quem monta o HTML e quando, trocando custo de servidor, tempo até o primeiro conteúdo e SEO.
- **BFF (*backend for frontend*):** servidor dedicado à interface, que guarda os tokens; apontado pelas recomendações de OAuth para navegador como o mais seguro.
- **SLA contra SLO:** o SLA é o que o provedor promete pagar; o SLO é o que nós nos comprometemos a entregar, e pode existir sem SLA por baixo.
