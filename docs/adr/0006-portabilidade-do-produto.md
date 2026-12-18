# ADR 0006: Produto portável no núcleo, com serviços gerenciados do GCP nas bordas

- **Status:** aceita (2026-12-18)
- **Data:** 2026-12-18
- **Experimento de origem:** nenhum em particular. A decisão vem da fase de arquitetura do produto (`docs/arquitetura-produto.md`), na discussão sobre plataformas mais baratas que o GCP.

## Contexto
A ADR 0004 põe o produto no GCP. A escolha tem dois motivos: rodar em produção e exercitar uma nuvem de mercado com serviços gerenciados (Cloud Run, Cloud SQL, Identity Platform, Secret Manager). O produto começa com os créditos de avaliação de uma conta nova, que expiram. Valor e prazo estão **não verificados** na documentação oficial; fontes de terceiros citam US$ 300 por 90 dias.

Depois dos créditos, pode ser preciso mudar para algo mais barato: o nível gratuito do Cloud Run com um Postgres de fora, ou uma VM com Docker Compose (Oracle Always Free ou uma VPS barata). Se o código depender diretamente das APIs proprietárias do GCP, essa mudança vira reescrita. Se não depender, vira só uma mudança de deploy.

Portabilidade não é multinuvem. O produto roda num lugar só. O objetivo é manter baixo o custo de sair dele.

## Decisão
O núcleo do produto usa só interfaces padrão de mercado. O que é específico do GCP fica na borda: na configuração, na infraestrutura como código ou atrás de uma interface do próprio produto (porta e adaptador).

| Necessidade | Interface padrão no núcleo | No GCP | Alternativa sem reescrita |
|---|---|---|---|
| Execução | Imagem de contêiner (OCI); servidor HTTP e jobs como comandos da mesma imagem | Cloud Run (serviço e jobs) | Docker Compose numa VM, Kubernetes |
| Banco | Postgres, SQL padrão, migrações versionadas | Cloud SQL | Postgres em VM, outro Postgres gerenciado |
| Arquivos | Porta `Armazenamento` (gravar, ler, listar por chave) | GCS | Disco local nos testes, API compatível com S3 |
| Autenticação | OIDC: o backend só valida JWT (assinatura via JWKS, `iss`, `aud`, expiração) | Identity Platform | Keycloak, Auth0, outro provedor OIDC |
| Autorização | Regras do próprio produto, sobre o id do usuário | — | — |
| Configuração e segredos | Variáveis de ambiente (12-factor); o código não chama a API de segredos | Secret Manager injetado no Cloud Run | `.env` ou o gerenciador de segredos de outra plataforma |
| Agendamento | O job é um comando (`ingerir cvm`); quem dispara fica fora | Cloud Scheduler + Cloud Run Jobs | cron, ou o orquestrador que for escolhido |
| Fila de trabalhos | Tabela no Postgres, enquanto bastar (como a fila do E6, mas durável) | — | Pub/Sub ou Cloud Tasks atrás de uma porta, se a necessidade for comprovada |
| Observabilidade | Logs JSON na saída padrão; métricas e traces com OpenTelemetry | Cloud Logging, Cloud Trace e Cloud Monitoring, como destino do exportador | Prometheus, Grafana, Jaeger |
| Infraestrutura | Terraform | Provedor `google` | Outro provedor no mesmo Terraform |

Regras:
1. **O código de domínio e de aplicação não importa SDK de nuvem.** Só os adaptadores importam.
2. **Interface só onde há alternativa real.** Postgres e OIDC já são o padrão e não ganham camada própria. Uma porta para o banco que só troca Postgres por Postgres seria abstração sem uso.
3. **A prova de portabilidade é o ambiente local.** O produto inteiro sobe com Docker Compose: Postgres, armazenamento local ou compatível com S3 e o **Keycloak** como provedor OIDC. Se ele sobe ali, sobe numa VM. O provedor de produção (Keycloak ou Identity Platform) se decide no item de autenticação.
4. **Serviço proprietário no núcleo exige ADR.** Exemplos: Firestore, BigQuery como banco de leitura, Pub/Sub sem porta. A ADR precisa dizer o ganho e o custo de saída.

## Alternativas consideradas
- **Aproveitar todo o GCP** (Firestore, Pub/Sub, Workflows, BigQuery direto no código): menos código e mais recursos prontos. Descartada porque prende o produto à plataforma enquanto o custo ainda é incerto, e porque o modelo do produto (Postgres e ingestão em lote) não precisa disso.
- **Multinuvem ativa:** rodar em dois provedores ao mesmo tempo. Descartada porque dobra a operação sem nenhum requisito que a peça.
- **Começar fora do GCP** (VM com Docker Compose): custo zero e mais controle. Descartada como ponto de partida porque o objetivo também é exercitar serviços gerenciados de mercado. Fica como plano de saída, viável por causa desta ADR.
- **Plataformas de conveniência** (Supabase, Vercel para o backend): banco, autenticação e deploy prontos. Descartadas porque escondem as peças que o projeto quer exercitar e acoplam autenticação e dados a um fornecedor.

## Consequências
- **Fica mais fácil:**
  - trocar de hospedagem quando os créditos acabarem;
  - testar tudo localmente, sem nuvem;
  - estudar cada peça com o nome de mercado (OIDC, OpenTelemetry, Terraform, contêiner).
- **Fica mais difícil:**
  - recursos gerenciados que exigiriam SDK no núcleo ficam de fora ou atrás de uma porta, o que significa um pouco mais de código;
  - é preciso manter o Docker Compose local funcionando como prova.
- **A revisitar:**
  - a plataforma de hospedagem depois dos créditos (item do bloco 5 de `arquitetura-produto.md`);
  - a fila no Postgres, se o volume ou a necessidade de entrega em leque pedir Pub/Sub;
  - o orquestrador da ingestão (Dagster ou Cloud Scheduler), que precisa disparar o mesmo comando nos dois casos.
