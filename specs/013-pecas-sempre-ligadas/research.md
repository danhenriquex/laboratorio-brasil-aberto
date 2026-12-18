# Research: E12 — Custo das peças sempre ligadas do produto

Pesquisa feita em 2026-12-18. Grau de verificação conforme a Constituição III: **confirmado** (fonte oficial), **parcial** (indício de terceiros ou página oficial possivelmente desatualizada), **não verificado**.

## R1. Versões das peças medidas

- **Decisão:** Keycloak na série 26.8 (imagem oficial `quay.io/keycloak/keycloak`, tag exata fixada na T001 da implementação) e Postgres 18, imagem oficial `postgres:18`.
- **Por quê:** a medida precisa valer para o produto. O Postgres 19 saiu em 19/11/2026 (página de notas de versão do postgresql.org, **parcial**: páginas em cache divergem), mas não confirmei se o Cloud SQL já oferece o 19. O 18 é a versão anterior, madura, e muito provavelmente está no Cloud SQL. A versão oferecida pelo Cloud SQL é conferida na documentação oficial na implementação; se o 19 estiver disponível, a decisão é registrada lá. Keycloak 26.8.2 aparece como a mais recente em fontes de terceiros (**parcial**); a tag é conferida em keycloak.org.
- **Alternativas:** Postgres 19 (mais novo, mas possivelmente fora do Cloud SQL ainda); Keycloak em modo `start-dev` (descartado como medida: não é o modo de produção, ver R3).
- **Conferência na implementação (T001, 2026-12-18):**
  - **Keycloak 26.8.3**, a mais recente da série 26.8: tags ativas no registro oficial (`quay.io/keycloak/keycloak`, API de tags) e página de downloads de keycloak.org. **Confirmado.**
  - **Cloud SQL:** a página oficial "Database versions and version policies" (docs.cloud.google.com/sql/docs/postgres/db-versions, atualizada em 2026-12-18) lista o **PostgreSQL 18 como padrão, na versão 18.6**, e o **19.0 em Preview** desde 17/12/2026, sob os termos de oferta pré-GA. **Confirmado.**
  - **Decisão mantida: Postgres 18, imagem oficial `postgres:18.6`**, a mesma versão menor do Cloud SQL. O 19 fica de fora porque ainda está em Preview, com suporte limitado, e o produto deve nascer numa versão GA. (A imagem oficial já tem 18.7; usar 18.6 mantém a paridade com o Cloud SQL.)

## R2. Referência oficial de memória do Keycloak

- **Decisão:** usar o guia oficial "Concepts for sizing CPU and memory resources" como hipótese a confrontar, não como resposta.
- **O que ele diz** (**parcial**: a página encontrada é da documentação da 26.0, da Red Hat): cerca de 1.250 MB pedidos por pod, já com caches do realm e 10.000 sessões; limite de cerca de 1.360 MB; heap em 70% do limite do contêiner mais cerca de 300 MB fora do heap; 1 vCPU para 15 logins por senha por segundo.
- **Por quê:** o guia mira alta disponibilidade e milhares de sessões. Com 1.000 consultas por dia, o produto está ordens de grandeza abaixo; a pergunta é quanto abaixo de 1.250 MB o Keycloak roda com folga. Essa diferença é o achado do experimento.

## R3. Modo de execução do Keycloak

- **Decisão:** modo de produção otimizado. Uma imagem local com `kc.sh build` (banco `postgres`, health ligado) e partida com `start --optimized`, HTTP ligado e hostname não estrito, só na máquina local.
- **Por quê:** é como ele rodaria no Cloud Run. O `build` antecipa a configuração e encurta a partida; medir `start-dev` subestimaria ou superestimaria o que importa. A imagem é local, para medição, e não é publicada em registro (Constituição X; spec, Assumptions).
- **Prontidão:** o endpoint de health `ready` (porta de gerenciamento 9000) mais um login de verdade. A partida só termina quando o primeiro token é emitido (spec, US1 cenário 1).
- **Alternativas:** `start-dev` (não é produção); medir só o `ready` (não prova que o login funciona).

## R4. Memória: o que ler e com que limite

- **Decisão:** limite de memória do contêiner fixado em cada rodada e registrado. Rodadas com limites de 512 MB, 768 MB e 1.024 MB. Para cada uma: se parte, se faz login, memória em repouso e memória máxima sob carga.
- **Leitura:** `memory.current` e `memory.stat` do cgroup v2 dentro do contêiner, com o uso sem o cache de arquivos inativos (o mesmo critério do `docker stats`). Amostra a cada 1 s durante a carga, guardando o máximo.
- **Por quê:** a JVM do Keycloak dimensiona o heap como fração do limite (R2), então "quanta memória ele usa" depende do limite dado. A pergunta útil é **o menor limite que funciona com folga**, porque é esse o tamanho que se paga.
- **Alternativas:** `docker stats` só no fim (perde o pico); medir sem limite (o heap cresce até o que a máquina deixa, e o número não diz nada).

## R5. Carga leve compatível com a premissa

- **Decisão:** a premissa de 1.000 consultas por dia é leitura pública, que **não toca o Keycloak** (ADR 0007: a leitura pública não exige login; o backend valida o JWT localmente com as chaves do JWKS em cache). O que chega ao Keycloak são logins, renovações de token e buscas do JWKS. Carga proposta, como hipótese generosa: 10% das consultas com login (100 logins por dia), com pico de 10 vezes a média, arredondado para cima: **1 login por segundo durante 2 minutos**, mais uma renovação de token por login e uma busca do JWKS a cada 10 s.
- **Login medido:** concessão por senha (direct access grant) num client de teste só para a medição. O produto usará Authorization Code com PKCE (ADR 0007), que tem o mesmo custo no servidor (verificar senha e emitir token) mais páginas HTML; para memória e CPU, a diferença é desprezível na ordem de grandeza. O client de teste fica registrado como só de medição.
- **Por quê:** reproduz a premissa, com folga, sem inventar carga que o produto não terá. Já é ~15 vezes abaixo do que o guia oficial dá para 1 vCPU (R2).
- **Conceito:** validação local de JWT tira o provedor de identidade do caminho de cada pedido. É por isso que o Keycloak pode ter SLO menor que a leitura (bloco 2).

## R6. Configuração do realm e segredos

- **Decisão:** um arquivo de realm versionado (`realm-produto.json`) com o realm, o client do produto (público, Authorization Code com PKCE), o client de medição (direct access grant) e os papéis `usuario` e `admin`, importado na partida. **Sem usuários nem senhas no arquivo.** Um script cria a conta de teste pela API de administração, com a senha lida do `.env` (Constituição IX). A senha do administrador do Keycloak e a do Postgres também ficam no `.env`.
- **Alternativas:** usuário com senha no JSON importado (descartado: segredo versionado).

## R7. Base do E9 no Postgres

- **Decisão:** gerar a base real de 2010 a 2025 com o próprio serviço do E9 (carga real, verificação manual registrada com data) e copiá-la para o Postgres com o DuckDB e a extensão `postgres`: o esquema é criado no Postgres com tipos equivalentes, chaves primárias e índices, e as linhas entram com `INSERT INTO pg.tabela SELECT * FROM tabela`. Depois, `VACUUM ANALYZE`.
- **Tipos:** `varchar` → `text`, `decimal(38,2)` → `numeric(38,2)`, `double` → `double precision`, `date` → `date`. As mesmas chaves primárias do E9.
- **Índices:** as chaves primárias de `empresas`, `documentos` e `resultados` cobrem a pergunta 6. `motivos` e `premissas_aplicadas` não têm chave; ganham índice em `(codigo_cvm, ano)`. Os índices fazem parte do tamanho medido (spec, FR-004).
- **Conferência (SC-004):** amostra de 10 empresas × 3 anos, todas as colunas de `resultados` e `documentos` comparadas campo a campo entre DuckDB e Postgres.
- **Por quê:** a regra de transformação não muda (spec, Assumptions); reaproveitar a carga do E9 garante a mesma base sem reescrever nada. Os arquivos usados (ano, `etag`, SHA-256) já ficam registrados na tabela `arquivos` do E9 e vão para o `RESULTS.md`.
- **Alternativas:** reescrever a carga para Postgres (fora do escopo e do timebox); `pg_dump` de outra origem (não existe).

## R8. Selic e IPCA da pergunta 6

- **Decisão:** uma tabela pequena `series_anuais (ano, selic_ano, ipca_ano, fonte, coletado_em)` no mesmo banco, preenchida uma vez a partir do SGS do Banco Central (séries 4390 e 13522, as mesmas do E9), com as mesmas regras de cálculo do `cliente_e2.py` do E9. A chamada real é verificação manual registrada com data; o resultado fica num CSV no diretório do experimento.
- **Por quê:** a spec tira a busca das séries da medição. No produto, essas séries estarão no banco (ingestão), então a consulta deve lê-las de lá.

## R9. Consulta da pergunta 6 e medição de latência

- **Decisão:** reproduzir as leituras que o E9 faz por pedido (`empresa`, `documentos`, `resultados`, `motivos`, `premissas_aplicadas`, mais `series_anuais`), traduzidas para Postgres, para uma empresa e um intervalo de anos. A latência medida é a do conjunto de leituras de um pedido, do cliente até o banco local, com conexão já aberta (como um pool).
- **Amostra:** 20 empresas variadas (grandes, pequenas, com e sem motivos de vazio), intervalo de 2010 a 2025, 10 aquecimentos descartados e 200 execuções medidas em ordem aleatória. Registro de p50, p95, p99 e máximo. Também a primeira execução após reiniciar o Postgres (cache frio), à parte.
- **Plano:** `EXPLAIN (ANALYZE, BUFFERS)` de cada consulta para uma empresa, registrado.
- **Por quê:** a meta do bloco 2 (p95 abaixo de 300 ms) é medida no servidor; aqui o "servidor" é o banco mais o código que monta a resposta, sem rede. A latência de rede até o Cloud SQL não está nessa medida e entra como margem.
- **Conceito:** percentis e latência de cauda; plano de execução e índice.

## R10. Preços e créditos

- **Decisão:** consultar as páginas de preço oficiais do GCP (Cloud Run, Cloud SQL para PostgreSQL, Compute Engine) e a calculadora oficial, na região `southamerica-east1` (São Paulo), com a data. Se a diferença para uma região dos EUA (`us-central1`) for grande, registrar as duas.
- **Peças a precificar:**
  - Cloud SQL: menor edição e máquina que comporta a base medida, com disco do tamanho medido mais folga e backups.
  - Keycloak no Cloud Run: instância mínima 1 com a CPU e a memória medidas, cobrança por instância (CPU sempre alocada).
  - Alternativa (spec, US3 cenário 4): Keycloak numa VM pequena do Compute Engine; e, à parte, o Postgres na mesma VM.
- **Créditos:** página oficial "Free Google Cloud features and trial offer" (docs.cloud.google.com/free). Terceiros citam US$ 300 por 90 dias (**parcial** até a conferência).
- **Por quê:** a Constituição III exige fonte oficial para preço e limite. Preço sem região e data não é reproduzível.

## R11. Linguagem e ferramentas dos scripts

- **Decisão:** Python 3.12 com `uv`, como os experimentos de dados do laboratório. Dependências: `httpx` (login e JWKS), `psycopg` 3 (consultas e tamanhos), `duckdb` (cópia da base). `pytest` para as funções puras.
- **Testes sem rede (Constituição IV):** funções puras (percentis, leitura do `memory.stat`, conversão de tipos, cálculo de custo e de meses de crédito, conferência de amostra) testadas com dados fixos. Logins, cargas e medições são verificações manuais, registradas com data.
- **Alternativas:** k6 ou Locust para a carga (descartados: a carga é de 1 login por segundo, um laço simples basta e não traz dependência nova).
