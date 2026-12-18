# ADR 0008: Módulos do produto por domínio, com a fonte como adaptador

- **Status:** aceita (2026-12-18)
- **Data:** 2026-12-18
- **Experimento de origem:** nenhum. Vem da fase de arquitetura do produto (`docs/arquitetura-produto.md`, bloco 5) e se apoia no E5, no E10, na [ADR 0003](0003-servicos-independentes-num-monorepo.md) e na [ADR 0006](0006-portabilidade-do-produto.md).

## Contexto
O produto é um monólito modular (ADR 0004). Faltava decidir por onde corta cada módulo: pela fonte de onde o dado vem (`cvm`, `bcb`, `ibge`) ou pelo domínio que o usuário pergunta (`empresas`, `economia`, `territorio`).

O laboratório já deu dois sinais:
- **E10:** a fonte mudou (o Planalto encerra a conexão de clientes identificados; o texto passou a vir do normas.leg.br), e a pergunta e o domínio ficaram iguais. Com módulos por fonte, isso seria uma mudança estrutural.
- **E5 → E2:** o simulador não fala com o Banco Central, fala com o serviço dono dos dados de economia (ADR 0003, regra 5). A fronteira já era de domínio.

## Decisão
1. **Módulos por domínio** (*bounded contexts*). Cada módulo tem a sua ingestão, com um adaptador por fonte (portas e adaptadores, ADR 0006), o seu modelo e a sua consulta.

| Módulo | Dono de | Fontes (adaptadores) | 1º corte |
|---|---|---|---|
| `empresas` | empresas abertas, demonstrações, indicadores | CVM | sim |
| `economia` | Selic, IPCA, expectativas | BCB SGS e Focus | sim (Selic e IPCA) |
| `contas` | lista de empresas acompanhadas, autorização por dono | o usuário, via Keycloak (ADR 0007) | sim |
| `territorio` | estados e municípios | IBGE | |
| `transparencia` | transferências a municípios | Portal da Transparência | |
| `legislativo` | proposições e votações | Câmara | |
| `normas` | texto legal e versões | normas.leg.br | |
| `credito` | simulador SAC e Price | nenhuma; usa `economia` | |
| `plataforma` | procedência, execução de jobs, validação de JWT, observabilidade, configuração | nenhuma | sim |

2. **Cada módulo é dono do seu schema no Postgres** (`empresas.*`, `economia.*`, `contas.*`). Nenhum módulo lê o schema de outro, nem por JOIN nem por chave estrangeira entre schemas. Um módulo que precisa de dado de outro pede pela interface pública dele (a forma é a próxima ADR, "como os módulos conversam").
3. **`contas` referencia empresas só pelo código CVM.** A lista é dado do usuário, e `empresas` continua só com dado público. Uma empresa que deixar de existir na base aparece na lista como não encontrada, sem apagar a linha do usuário.
4. **`plataforma` não conhece domínio.** Ela oferece ferramentas (procedência, jobs, autenticação, observabilidade) e não guarda regra de negócio. Uma regra que só um módulo usa fica nele.

## Alternativas consideradas
- **Módulos por fonte:** espelham a ingestão e isolam as particularidades de cada fonte. Descartada porque a regra de negócio se espalha (os indicadores cruzam CVM e BCB), e trocar de fonte obrigaria a mudar a estrutura (o caso do E10).
- **Um módulo só de ingestão, separado dos domínios:** concentra os jobs. Descartada porque separa o dado do seu dono: a regra de qual versão da demonstração vale (E9) é do domínio `empresas`, não de um módulo genérico de ingestão. A execução dos jobs, que é genérica, fica em `plataforma`.
- **Lista de acompanhadas dentro de `empresas`:** fica perto dos dados que referencia. Descartada porque mistura dado público com dado do usuário, com regras de autorização e retenção diferentes.
- **Schema compartilhado com JOIN entre módulos:** mais simples de consultar. Descartada porque o acoplamento pelo banco é o mais difícil de desfazer, e impediria extrair um módulo para um serviço no futuro.

## Consequências
- **Fica mais fácil:**
  - trocar a fonte de um domínio sem mexer nos outros;
  - saber quem é dono de cada dado;
  - extrair um módulo para um serviço, se um dia houver motivo nomeado (ADR 0004).
- **Fica mais difícil:**
  - consultas que cruzam domínios: a pergunta 6 junta, na memória, os indicadores de `empresas` com as séries anuais que `economia` entrega pela interface (16 linhas, custo desprezível);
  - manter a regra de não ler o schema alheio, que precisa de verificação automática (ver a próxima ADR).
- **A revisitar:**
  - se uma consulta entre domínios ficar cara na memória, a resposta é uma visão publicada pelo módulo dono (um contrato de leitura), não um JOIN no schema alheio.

**Conceito para estudar:** *bounded context* (DDD), coesão contra acoplamento e banco por serviço (*database per service*) aplicado a módulos.
