# ADR 0014: Observabilidade com OpenTelemetry e serviços gerenciados; entrega por GitHub Actions e Terraform em duas pilhas

- **Status:** aceita (2026-12-18)
- **Data:** 2026-12-18
- **Experimento de origem:** nenhum. Vem da fase de arquitetura do produto (`docs/arquitetura-produto.md`, bloco 5) e se apoia no E1 (logs JSON, id de correlação, `/metrics`), no E12 (custo das peças sempre ligadas), nos requisitos do bloco 2 e nas ADRs [0006](0006-portabilidade-do-produto.md), [0009](0009-comunicacao-entre-modulos-do-produto.md), [0010](0010-hospedagem-e-execucao-do-produto.md), [0011](0011-orquestracao-e-pipeline-de-dados-do-produto.md) e [0012](0012-parte-agentica-do-produto.md).

## Contexto
O bloco 2 fixou SLOs de disponibilidade, latência e frescor; a ADR 0010 decidiu desligar o ambiente depois dos créditos e religá-lo com Terraform, com um ensaio de destruir e religar. Faltava como medir os SLOs, como avisar e como entregar código e infraestrutura, sem acrescentar peças sempre ligadas (E12).

## Decisão
### Observabilidade
1. **Instrumentação por OpenTelemetry**, uma vez no código; o destino é configuração (ADR 0006).
2. **Logs:** JSON na saída padrão, coletados pelo Cloud Logging; o id de correlação do E1 passa a ser o id do trace.
3. **Traces:** Cloud Trace; as chamadas ao LLM vão também para o Langfuse pelo mesmo OpenTelemetry (ADR 0012).
4. **Métricas e SLOs:** Cloud Monitoring, com os SLOs do bloco 2 (leitura 99,5%, p95 de 300 ms, login 99%).
5. **SLO de frescor:** a ingestão emite a idade do dado de cada fonte (`agora − conferido_em`), com alerta acima do limite (CVM 7 dias, Selic e IPCA 24 h).
6. **Alertas** por taxa de consumo do orçamento de erro, por falha de job e por um *uptime check* da página pública, enviados por e-mail.
7. **Alerta de orçamento de billing no primeiro dia**, em 50%, 90% e 100% do previsto.
8. **Sem Prometheus nem Grafana no produto:** o Cloud Monitoring cumpre os dois papéis sem peça a operar. Eles são a saída pelos gatilhos abaixo e são estudados no E13.

### Entrega e infraestrutura
9. **GitHub Actions:** lint, testes sem rede, testes de contrato, import-linter (ADR 0009), build da imagem para o Artifact Registry e deploy.
10. **Workload Identity Federation** entre GitHub e GCP: token de vida curta, nenhuma chave JSON guardada.
11. **Terraform em duas pilhas:** a **permanente** (bucket de zips e dumps, estado do Terraform, Artifact Registry, alertas de billing) e a **efêmera** (Cloud SQL, serviços e jobs do Cloud Run, Scheduler). Desligar o ambiente (ADR 0010) destrói só a efêmera.
12. **Migrações com Alembic**, como Cloud Run Job antes do deploy, no padrão expandir e contrair.
13. **Deploy por revisões do Cloud Run com divisão de tráfego:** a nova sobe com 0%, é testada e recebe o tráfego; voltar atrás é virar o tráfego de volta.
14. **Front:** build do Vite publicado no Firebase Hosting pelo mesmo pipeline (ADR 0010, item 8).
15. **Um ambiente na nuvem (produção)**; o Docker Compose local é o ambiente de desenvolvimento e a prova de portabilidade.
16. **Ensaio da ADR 0010:** um comando `religar` (pilha efêmera, restauração dos dumps, ingestão incremental); o tempo medido vira o RTO declarado.

Não verificado: os níveis gratuitos do Cloud Logging, do Cloud Trace e do Firebase Hosting.

## Gatilhos de revisão
- **Sair do GCP, ou precisar de painéis que o Cloud Monitoring não faz bem:** Prometheus, Grafana e Jaeger pelo OpenTelemetry, ou Grafana lendo o próprio Cloud Monitoring.
- **Quebrar produção com algo que o ambiente local não pegou:** criar um ambiente de homologação, também efêmero.

## Consequências
- **Positivas:** nenhuma peça de observabilidade para operar; o SLO de frescor pega o job que falha em silêncio; deploy e volta sem parar o produto; desligar e religar o ambiente é um comando, com tempo medido.
- **Negativas:** painéis e alertas ficam no Cloud Monitoring (a instrumentação é portátil, os painéis não); sem homologação, o pipeline e o ambiente local carregam a confiança do deploy.

## Conceito para estudar
- **Os três pilares e o OpenTelemetry:** logs, métricas e traces, com a instrumentação separada do destino.
- **Alerta por taxa de consumo do orçamento de erro** (*burn rate*): quem alerta é a velocidade com que o orçamento acaba.
- **SLO de frescor:** em produto de dados, o dado no prazo é parte da disponibilidade.
- **Workload Identity Federation:** identidade federada em vez de segredo guardado.
- **Estados com ciclos de vida diferentes no Terraform:** o permanente separado do descartável.
- **Expandir e contrair, e canário por divisão de tráfego:** deploy sem parar o produto.
- **Comprar contra construir** (*buy vs. build*) na operação: o gerenciado compra tempo de quem opera sozinho.
