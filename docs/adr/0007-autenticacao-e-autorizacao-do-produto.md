# ADR 0007: Autenticação com Keycloak em todos os ambientes e autorização no produto

- **Status:** aceita (2026-12-18)
- **Data:** 2026-12-18
- **Experimento de origem:** nenhum. Vem da fase de arquitetura do produto (`docs/arquitetura-produto.md`, blocos 1 e 5) e se apoia na [ADR 0006](0006-portabilidade-do-produto.md).

## Contexto
O primeiro corte do produto responde à pergunta 6: como uma empresa aberta se saiu nos últimos anos, comparada com a Selic e a inflação. Os dados são públicos, então o login não protege o dado em si. Ele protege o que é **do usuário** e o que é **de operação**. O projeto também quer exercitar autenticação e autorização como se faz no mercado.

A ADR 0006 fixou que o backend só fala OIDC: ele valida o JWT e não conhece o provedor. Faltava escolher o provedor e definir o que fica atrás do login.

## Decisão
1. **Keycloak como provedor OIDC em todos os ambientes:** local (Docker Compose) e produção (GCP). É o mesmo realm, os mesmos clients e os mesmos papéis, versionados como configuração (exportação do realm ou Terraform).
2. **O produto não guarda senha.** Cadastro, login e recuperação de conta ficam no Keycloak. O front usa o fluxo Authorization Code com PKCE. O backend valida o JWT pelo JWKS do realm (assinatura, `iss`, `aud`, expiração) e lê o `sub` e os papéis.
3. **O que fica atrás do login no primeiro corte:**
   - **Leitura pública sem login:** empresas, indicadores, Selic e IPCA. Um anônimo usa a pergunta 6 inteira.
   - **Lista de empresas acompanhadas (papel `usuario`):** cada pessoa vê e altera só a própria lista. A autorização é por dono, com o `sub` do token gravado na linha. Isso é regra do produto, não do Keycloak.
   - **Administração (papel `admin`):** disparar a ingestão e ver o estado das cargas, com histórico, verificações e versão publicada.
4. **Autenticação no Keycloak, autorização no produto.** O Keycloak diz quem é a pessoa e quais papéis ela tem. O produto decide o que cada papel e cada dono pode fazer, e testa isso como o resto do domínio.
5. **Falha isolada:** se o Keycloak cair, a leitura pública continua funcionando, porque não depende de token. Só o login, a lista e a administração ficam fora. O backend guarda as chaves do JWKS em cache, então tokens já emitidos continuam válidos até expirar.
6. **Dados do Keycloak:** num banco separado dentro da mesma instância de Postgres do produto, com usuário próprio. O produto não lê as tabelas do Keycloak.

## Alternativas consideradas
- **Keycloak no local e Identity Platform em produção:** produção barata e gerenciada. Descartada porque dois provedores exigem configuração equivalente em dois lugares, e o objetivo inclui operar o provedor de identidade.
- **Autenticação própria (senhas com argon2, sessões):** ensina o mecanismo, mas guardar senha num produto real é risco sem diferencial. Se for estudada, cabe como mini-experimento no laboratório, sem usuários reais.
- **Plataformas de conveniência (Supabase Auth, Firebase Auth direto no front):** descartadas pela ADR 0006 e pelo foco em peças de mercado.
- **Login obrigatório para tudo:** descartado porque os dados são públicos, e exigir login só adicionaria atrito e acoplaria a leitura à disponibilidade do Keycloak.

## Consequências
- **Fica mais fácil:**
  - o mesmo comportamento de login em todos os ambientes;
  - estudar OIDC, papéis e autorização por dono com uma ferramenta de mercado;
  - acrescentar novos clients depois (chave de API, MCP) sem mudar o backend.
- **Fica mais difícil:**
  - o Keycloak é um componente que precisamos operar: atualizações de segurança, backup do banco, disponibilidade e memória;
  - no Cloud Run, a partida a frio de uma aplicação Java pede instância mínima, que custa o tempo todo.
- **A revisitar:**
  - **onde o Keycloak roda em produção** (Cloud Run com instância mínima ou VM) e quanto ele custa, medido e comparado com os créditos (bloco 3, estimativas);
  - se o cadastro é aberto a qualquer pessoa ou só por convite;
  - a cota por usuário e a chave de API pessoal, que ficaram fora do primeiro corte.
