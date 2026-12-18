# Resultados: E12 — Custo das peças sempre ligadas do produto

- **Pergunta que o experimento respondia:** quanto custa por mês manter ligados o provedor de identidade (Keycloak, ADR 0007) e o banco relacional (Postgres) do produto, dimensionados pelo que consomem de fato, e isso cabe nos créditos de avaliação do GCP? A consulta da pergunta 6 cumpre o p95 de 300 ms?
- **Timebox previsto / usado:** 1 dia / 1 dia (2026-12-18), com spec, plano, tarefas, medição e fechamento.
- **Linguagem e ferramentas:** Python 3.15.3 via `uv`, httpx, psycopg 3, DuckDB (ponte E9 → Postgres), pytest. Keycloak 26.8.3 e Postgres 18.6 em Docker Compose, com limite de memória por contêiner.
- **Data de conclusão:** 2026-12-18.

## Resposta à pergunta

**Cabe nos créditos, e a pergunta 6 tem folga de cerca de 60 vezes. O custo depois dos créditos fica entre US$ 30 e US$ 97 por mês, conforme a forma de rodar o Keycloak e o tamanho do banco.**

- **Keycloak:** precisa de **768 MiB**. Com 512 MiB, morre por falta de memória no primeiro login sob carga. A partida a frio leva de 6 a 7 s, o que justifica instância mínima 1.
- **Base:** **8,1 MB** no Postgres (44.449 linhas, com índices), conferida campo a campo contra o E9. A estimativa de guardanapo errou por cerca de 50 vezes, porque contou o formato da fonte e não o do dado guardado.
- **Pergunta 6:** **p95 de 4,7 ms** localmente, contra a meta de 300 ms.
- **Custo:** com os US$ 300 por 90 dias, todas as combinações cabem, exceto a com SLA no banco (Cloud SQL Enterprise), que esgota os créditos por volta do dia 68. A peça que mais pesa é o Keycloak sempre ligado, e a **forma de cobrança do Cloud Run** muda o seu custo em 3,5 vezes (US$ 16 contra US$ 56 por mês).

A escolha entre as combinações é da fase de arquitetura (bloco 5, "Plataforma de hospedagem" e "Execução"), não deste experimento. Ele entrega os números e o que cada opção perde.

## Keycloak (US1)

Medido em 2026-12-18, na máquina local (Apple M1, Docker Desktop com 8 CPUs e 4 GB), com o Keycloak 26.8.3 em modo de produção otimizado (`kc.sh build` + `start --optimized`), banco no Postgres 18.6 local e o realm do produto (clients `produto-web` e `medicao`, papéis `usuario` e `admin`). Dados brutos em [`medidas/keycloak-1024.json`](medidas/keycloak-1024.json), [`keycloak-768.json`](medidas/keycloak-768.json) e [`keycloak-512.json`](medidas/keycloak-512.json).

| Limite do contêiner | Partidas até o 1º token (s) | Mediana | Repouso (5 min sem uso) | Pico na carga leve | Logins | Resultado |
|---|---|---|---|---|---|---|
| 1.024 MB | 8,14 / 6,51 / 6,82 | 6,8 s | 543 MB | 577 MB | 120, 0 falhas | concluída |
| 768 MB | 7,65 / 5,68 / 5,87 | 5,9 s | 519 MB | 551 MB | 120, 0 falhas | concluída |
| 512 MB | 24,43 / 5,59 / 5,98 | 6,0 s | 511 MB | — | morreu no 1º segundo | **falhou: OOMKilled (código 137)**, nas duas tentativas |

Carga leve (research R5): 1 login por segundo durante 120 s, com uma renovação por login e o JWKS a cada 10 s. É uma hipótese generosa para a premissa de 1.000 consultas por dia, porque a leitura pública não passa pelo Keycloak.

**Leitura:**
- **O menor limite que funciona é 768 MB**, com cerca de 40% de folga sobre o pico medido (551 MB). Com 512 MB, o Keycloak parte e fica de pé em repouso, encostado no limite, mas o primeiro login sob carga leva o processo a ser morto pelo kernel.
- **A memória acompanha o limite:** 543 MB com 1.024 e 519 MB com 768. A JVM dimensiona o heap como fração do limite (70%), então "quanto ele usa" sem limite não diz nada. O número útil é o menor limite com folga.
- **Bem abaixo do guia oficial:** a referência de dimensionamento cita cerca de 1.250 MB por pod (research R2, parcial), mas para alta disponibilidade e 10.000 sessões em cache. Na escala do produto, 768 MB bastam.
- **Partida a frio de 6 a 7 s** até o primeiro token, sem o tempo de baixar a imagem. Em escala até zero, o primeiro login depois de um período ocioso esperaria isso, mais o tempo de o Cloud Run subir a instância (não medido aqui). É o argumento para a instância mínima.
- A primeira partida com 512 MB levou 24,4 s: um ponto fora da curva, provavelmente pressão de memória durante a inicialização. Ele aparece só nesse limite.

**Achados de configuração:**
- O `defaultRole` de um realm importado só funciona se o papel composto estiver declarado em `roles.realm`. Sem isso, a conta comum não recebia `usuario`.
- O Keycloak acrescenta `offline_access` e `uma_authorization` a toda conta, e avisa que a opção *Full scope allowed* do client está obsoleta. Nenhum dos dois afeta a medida; para o produto, vale desligar o *full scope* e limitar os papéis no token.

## Base e pergunta 6 (US2)

Medido em 2026-12-18 sobre a base real do E9 (carga `5c0ea465`, 2010 a 2025, transformação pandas, 10.837 documentos) copiada para o Postgres 18.6 local. Dados em [`medidas/base-e9.json`](medidas/base-e9.json), [`conferencia.json`](medidas/conferencia.json), [`tamanho.json`](medidas/tamanho.json), [`latencia.json`](medidas/latencia.json) e [`explain-pergunta6.txt`](medidas/explain-pergunta6.txt).

**Conferência (SC-004):** 10 empresas sorteadas × 2022 a 2024, todas as colunas de `resultados` e `documentos`: 1.080 campos, **todos idênticos** ao DuckDB do E9.

**Tamanho (depois de `VACUUM ANALYZE`):**

| Tabela | Linhas | Dados | Índices | Total |
|---|---|---|---|---|
| `documentos` | 10.837 | 2,38 MB | 0,34 MB | 2,76 MB |
| `resultados` | 10.831 | 2,15 MB | 0,34 MB | 2,52 MB |
| `motivos` | 20.235 | 1,69 MB | 0,30 MB | 2,03 MB |
| `empresas` | 1.227 | 0,25 MB | 0,05 MB | 0,34 MB |
| outras 5 | 1.319 | — | — | 0,43 MB |
| **Base** | **44.449** | **6,6 MB** | **1,2 MB** | **8,1 MB** |

O banco `produto` inteiro ocupa 16 MB, e o banco `keycloak`, 14,3 MB.

**A estimativa do bloco 3 errou por cerca de 50 vezes.** Ela supunha perto de 1 milhão de linhas e centenas de MB, contando "empresas × anos × dezenas de contas", como se cada conta virasse uma linha. Mas o E9 não guarda as linhas das demonstrações: guarda **uma linha por empresa e ano** com os 14 valores escolhidos e os 8 indicadores. Os 180 MB de zips brutos ficam fora do banco (no produto, no armazenamento de objetos, bloco 2). A lição: **estime o formato do dado guardado, não o da fonte.**

**Latência da pergunta 6:** 7 consultas por pedido (empresa, nomes anteriores, documentos, resultados, motivos, premissas e séries anuais), 20 empresas (as 10 maiores receitas de 2024 e 10 sorteadas entre as que têm motivo de vazio), 10 aquecimentos, 200 execuções, conexão aberta.

| p50 | p95 | p99 | Máximo | Cache frio (Postgres reiniciado) |
|---|---|---|---|---|
| 2,5 ms | **4,7 ms** | 6,7 ms | 9,9 ms | 16,9 ms |

Todas as consultas usam índice (chave primária ou `(codigo_cvm, ano)`), com tempo de execução no servidor abaixo de 0,05 ms cada. O resto é ida e volta entre cliente e banco: sete consultas em sequência. **A meta de 300 ms tem folga de cerca de 60 vezes.** No Cloud SQL, cada ida e volta passa pela rede (não medido aqui); mesmo a 2 ms por consulta, seriam cerca de 15 ms por pedido. Se um dia isso pesar, as sete consultas viram uma ou duas.

## Custo (US3)

Cálculo em `medidas/custo.json` (`uv run pecas custo`), feito a partir de `medidas/precos.json`. Os preços são de lista do GCP em São Paulo (`southamerica-east1`), conferidos em 2026-12-18. O mês tem 730 horas. Créditos: US$ 300 por 90 dias (confirmado).

**Dimensionamento a partir das medidas:**
- **Keycloak com 768 MiB:** é o menor limite que passou, com pico de 551 MB. Com 512 MiB, ele morreu por falta de memória.
- **Postgres:** a base inteira (produto e Keycloak) ocupa cerca de 30 MB. O que dimensiona a máquina são as conexões e o cache, não os dados. Por isso o disco fica no mínimo de 10 GB (o mínimo é não verificado).

**Peças:**

| Peça | US$/mês |
|---|---|
| Cloud SQL db-f1-micro (0,6 GiB, compartilhada, sem SLA) | 14,20 |
| Cloud SQL db-g1-small (1,7 GiB, compartilhada, sem SLA) | 41,00 |
| Cloud SQL Enterprise com 1 vCPU (dedicada, com SLA) | 76,64 |
| Keycloak no Cloud Run, instância mínima 1, cobrança por instância (descontado o nível gratuito) | 56,28 |
| Keycloak no Cloud Run, instância mínima 1, cobrança por pedido (ocioso mais 100 logins por dia, estimativa) | 16,12 |
| Keycloak em VM e2-small | 20,91 |
| Tudo numa VM e2-medium (Keycloak, Postgres e API) | 41,83 |

**Combinações:**

| Combinação | US$/mês | Meses cobertos pelos créditos | O que perde |
|---|---|---|---|
| Cloud SQL g1-small + Keycloak no Cloud Run por instância | 97,27 | 3,0 (usa US$ 292 dos 300) | Banco sem SLA. Quase sem folga nos créditos |
| Cloud SQL g1-small + Keycloak no Cloud Run por pedido | **57,11** | 3,0 (usa US$ 171) | A CPU fica limitada fora dos pedidos, então as tarefas de fundo do Keycloak andam devagar. Banco sem SLA |
| Cloud SQL f1-micro + Keycloak no Cloud Run por pedido | 30,32 | 3,0 (usa US$ 91) | 0,6 GiB para os dois bancos. Sem SLA |
| Cloud SQL Enterprise + Keycloak por instância | 132,91 | **2,26 (os créditos acabam por volta do dia 68)** | Nada técnico. É a única com SLA no banco |
| Cloud SQL g1-small + Keycloak em VM e2-small | 61,91 | 3,0 (usa US$ 186) | Operar a VM: atualizações, TLS e reinício por nossa conta |
| Tudo numa VM e2-medium | 41,83 | 3,0 (usa US$ 125) | Ponto único de falha, backup manual e nenhuma peça gerenciada |

**Fica fora da conta:** a API e a ingestão no Cloud Run por pedido, que escalam a zero e cabem no nível gratuito com a premissa de 1.000 consultas por dia, e os zips no armazenamento de objetos, que custam centavos. Os preços desses itens em São Paulo são **não verificados**.

**Leitura:**
- O custo vem das duas peças sempre ligadas, como a estimativa de guardanapo previa.
- A **forma de cobrança do Cloud Run** pesa mais que a escolha da máquina. Com instância mínima 1, a cobrança por pedido cobra o tempo ocioso 6 vezes mais barato que a cobrança por instância: US$ 16 contra US$ 56 por mês para o mesmo Keycloak.
- **Todas as opções, menos a com SLA no banco, cabem nos 90 dias de créditos.** A conta que importa vem depois dos créditos: de US$ 30 a US$ 97 por mês, ou seja, de US$ 360 a US$ 1.170 por ano.

## Reprodução do zero (SC-006)

Em 2026-12-18, com o volume do Postgres removido, um `.env` novo e a imagem reconstruída, os comandos do README (`pecas keycloak 768m`, `pecas base`, `pecas custo`) reproduziram as medidas na mesma ordem de grandeza. Saída em [`medidas/reproducao/`](medidas/reproducao/).

| Medida | Original | Reprodução |
|---|---|---|
| Keycloak 768 MiB: partidas até o 1º token | 7,65 / 5,68 / 5,87 s | 5,55 / 4,86 / 5,20 s |
| Keycloak 768 MiB: repouso / pico | 519 / 551 MB | 522 / 548 MB |
| Logins falhos | 0 de 120 | 0 de 120 |
| Conferência com o E9 | idêntica | idêntica |
| Base | 8,1 MB | 8,1 MB |
| Pergunta 6: p50 / p95 / p99 | 2,5 / 4,7 / 6,7 ms | 2,5 / 3,6 / 4,5 ms |
| Cache frio | 16,9 ms | 13,5 ms |
| Custo da combinação recomendada | US$ 57,11 | US$ 57,11 |

A memória do Keycloak e o tamanho da base repetem quase exatamente. Partida e latência variam de 20% a 30%, o que não muda nenhuma conclusão.

## Fontes e documentação oficial
Verificadas em 2026-12-18; detalhes, URLs e grau de verificação em [`medidas/precos.json`](medidas/precos.json) e em [`research.md`](research.md).
- Créditos de avaliação do GCP (US$ 300, 90 dias): confirmado.
- Preços do Cloud SQL, Cloud Run e Compute Engine em `southamerica-east1`: confirmados, exceto o disco da VM (não verificado).
- Versões: Keycloak 26.8.3 (quay.io e keycloak.org) e Postgres 18.6, padrão do Cloud SQL (o 19 está em Preview desde 2026-12-17).
- Dimensionamento oficial do Keycloak: parcial (o guia cita cerca de 1.250 MB por pod para alta disponibilidade).

## Como executar localmente
Ver o [README do experimento](../../experiments/python/pecas-sempre-ligadas/README.md): `uv run pecas keycloak <limite>`, `uv run pecas base` e `uv run pecas custo`.

## O que funcionou
- Medir a JVM pelo menor limite que passa, e não pelo uso sem limite, deu um número que vira configuração.
- Copiar a base do E9 por uma ponte DuckDB em memória e conferir 1.080 campos garantiu que a medida de tamanho e latência é sobre o dado real.
- Guardar cada preço com fonte, região e data permitiu recalcular o custo sem nova pesquisa.

## O que falhou ou surpreendeu
- A estimativa do tamanho da base errou por cerca de 50 vezes.
- O `defaultRole` de um realm importado não se aplica sem o papel composto declarado.
- Na cobrança por pedido, o Cloud Run cobra o tempo ocioso da instância mínima cerca de 6 vezes mais barato que na cobrança por instância.
- A primeira partida com 512 MiB levou 24 s, sob pressão de memória.
- **A primeira reprodução do zero falhou** (T031): a medição de partida pedia o login de uma conta de teste antes de criá-la. Na rodada original, as contas já existiam no volume, criadas durante o desenvolvimento. Corrigido com uma preparação que sobe o Keycloak e cria as contas antes das partidas. Um estado esquecido no ambiente é o motivo de refazer do zero.

## Limitações
- **Medida local é indício, não verdade de produção:** Apple M1 e Docker Desktop, sem a rede entre Cloud Run e Cloud SQL. A latência no Cloud SQL deve ficar perto de 15 ms por pedido (estimativa, não medida).
- A carga leve do Keycloak é uma hipótese (1 login por segundo), e a CPU ativa na cobrança por pedido (100 logins por dia de 0,2 s) é estimativa.
- Preços são de lista, sem impostos nem descontos de uso contínuo. O disco mínimo do Cloud SQL (10 GB) e o disco da VM não foram verificados.

## Checklist de conclusão
- [x] A fonte foi identificada e documentada
- [x] As condições de acesso foram verificadas
- [x] O dado foi consumido ou baixado
- [x] A estrutura dos dados foi inspecionada
- [x] Os casos de erro foram testados (512 MiB e conferência com diferença)
- [x] O resultado pode ser reproduzido
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada

## Conceito de system design exercitado
**Estimativa de guardanapo confrontada com medição, e custo como requisito não funcional.** O custo de um sistema pequeno vem do que fica ligado o tempo todo (capacidade provisionada), não do tráfego. A estimativa serve para achar a peça que domina; a medição corrige a ordem de grandeza. A entrada está no "Diário por experimento" de `docs/system-design.md`.

## Decisões e próximos passos
- Atualiza o bloco 3 de `docs/arquitetura-produto.md` e alimenta as decisões de hospedagem e execução do bloco 5.
- ADRs da fase de arquitetura escritas durante o experimento: 0008 (fronteira dos módulos) e 0009 (comunicação entre módulos).
- Próximo: decidir a combinação de hospedagem e o plano para depois dos créditos.
