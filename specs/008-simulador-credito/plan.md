# Implementation Plan: E5 — Simulador de crédito (SAC e Price)

**Branch**: `008-simulador-credito` | **Date**: 2026-12-13 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/008-simulador-credito/spec.md`

## Summary

Serviço HTTP em Java que simula financiamentos em SAC e Price. Ele devolve a tabela completa, centavo a centavo, com IOF, seguro, tarifas, CET, carência e pagamentos extras, e compara os dois sistemas. A taxa pode ser informada pelo consumidor ou vir de uma taxa de referência do Banco Central: a meta Selic ou a taxa média de mercado de uma modalidade. Essas taxas são pedidas ao serviço de séries do E2, o primeiro caso de comunicação entre serviços do laboratório (ADR 0003).

Abordagem:

- **Mesma pilha do E4:** Java 25 e Spring Boot 4.1.3, com o contrato OpenAPI 3.1 escrito à mão em `contracts/simulador-credito/`. Correlação, problem+json, registro e métricas são copiados do E4, nunca importados (R1, R2).
- **Precisão:** `BigDecimal` em tudo. Dinheiro é arredondado para centavos quando nasce (`HALF_UP`), e a diferença de centavos vai só para a última parcela de cada trecho. Taxas, raízes e o CET usam 34 dígitos, sem `double` (R3).
- **Domínio:** um motor percorre os meses e pergunta a cada regra só o que é dela. O sistema de amortização (Strategy) dá o valor de referência e a amortização. Carência e pagamentos extras recortam o cronograma em trechos. Seguro, IOF, tarifas e CET ficam à parte (R4). É a resposta à pergunta do experimento.
- **Normas conferidas na fonte oficial:**
  - **IOF:** Decreto 6.306/2007, com uma tabela de alíquotas por período e tomador. Pessoa jurídica entre 23/05 e 15/07/2025 é recusada por causa da disputa judicial (R8).
  - **CET:** Resolução CMN 4.881/2020, com dias corridos, base 365 e 2 casas (R9).
- **Taxas médias:** 6 séries do SGS, conferidas no portal de dados abertos do Banco Central (R11). Elas entram no catálogo do E2, uma mudança que só acrescenta séries e não quebra o contrato (R7).
- **Conferência independente:** casos de referência gerados por um script Python com `decimal`, comparados linha a linha pelos testes Java. A Calculadora do Cidadão confere o Price (R10, R15).

Detalhes em [research.md](research.md).

## Technical Context

**Language/Version**: Java 25 (LTS, Temurin). A máquina local está sem JDK em 2026-12-13; a primeira tarefa o instala (R1)

**Primary Dependencies**:

- runtime: Spring Boot 4.1.3 (`spring-boot-starter-webmvc`, `spring-boot-starter-validation`, `spring-boot-starter-actuator` só para o Micrometer), `micrometer-registry-prometheus`, Jackson (com o Spring) e `java.net.http.HttpClient` (JDK);
- build: Maven 3.10.2 pelo Maven Wrapper, como o E4.

**Storage**: nenhum banco. Os catálogos (alíquotas de IOF e modalidades) são constantes no código, com a data de verificação. A cópia das taxas de referência fica em memória

**Testing**:

- JUnit 5, AssertJ e Spring Boot Test (`MockMvc`); WireMock 3.13.2 simula o E2;
- `json-schema-validator` (networknt, Draft 2020-12) e `jackson-dataformat-yaml` validam cada resposta contra o `openapi.yaml`;
- casos de referência em `contracts/simulador-credito/casos-referencia/`, gerados por `gerar_casos.py` (Python, `decimal`);
- testes de propriedade com semente fixa, sem biblioteca nova;
- no E2, `pytest` com uma fixture nova de série de taxa média.

**Target Platform**: máquina local (macOS, arm64). Escuta em `127.0.0.1:8005`

**Project Type**: web service (API HTTP de cálculo, sem estado)

**Performance Goals**: p95 < 500 ms para a maior simulação (600 parcelas, carência de 60 meses, todos os custos e 120 pagamentos extras), sem contar o E2 (SC-006). O custo dominante esperado é o CET por bisseção em `BigDecimal`, medido na implementação

**Constraints**:

- nenhum `double` em dinheiro, taxas ou CET (FR-005; R3);
- prazo de 12 s por consulta ao E2, cópia de 1 h, cópia vencida em falha, consulta única por chave e nenhuma nova tentativa (FR-022; R7);
- todas as entradas validadas antes do cálculo e antes do E2, com todos os erros de uma vez (FR-029);
- nenhum dado que identifique quem simula, nem na resposta nem no registro; o registro não guarda os valores simulados (FR-035);
- testes sem rede externa (FR-040).

**Scale/Scope**: 2 sistemas, 6 modalidades mais a Selic, 4 linhas de alíquota de IOF e 6 rotas. A maior resposta tem 660 linhas de tabela (algumas centenas de KB)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | IOF no texto compilado do Decreto 6.306 (planalto.gov.br); CET na Resolução CMN 4.881/2020 (BCB); séries no portal de dados abertos e na nota metodológica do BCB; a Calculadora do Cidadão como conferência. Terceiros só como indício, marcados (R8 a R11) | ✅ |
| II. Rastreabilidade | Toda resposta traz `calculado_em`, `versao_regras` e as premissas. O IOF cita a norma e a vigência; o CET, a resolução; a taxa de referência leva série, data de referência, `coletado_em` e `desatualizado` vindos do E2 (FR-032) | ✅ |
| III. Verificar antes de afirmar | Cada item com grau: alíquotas [confirmado]; mérito da ADC 96 [parcial]; IOF incorporado e indexador no imobiliário [não verificado], tratados como premissas. O período controverso de PJ é recusado em vez de adivinhado | ✅ |
| IV. Testes sem rede | WireMock em loopback, casos de referência versionados e rede externa bloqueada nos testes | ✅ |
| V. Resiliência | O E2 é tratado como fonte externa: prazo, erros de domínio, cópia com validade, cópia vencida e consulta única por chave. A falha do E2 não afeta a taxa informada | ✅ |
| VI. Contrato como fronteira | OpenAPI 3.1 próprio e validado. O E5 fala com o E2 só pelo contrato do E2, e nenhum código é compartilhado com o E2 nem com o E4 | ✅ |
| VII. Privacidade | O pedido não tem campo que identifique pessoa. O tipo de tomador é o único dado sobre ele. O registro não guarda valores | ✅ |
| VIII. Cautela jurídica e financeira | Normas citadas com vigência; premissas separam a norma da interpretação do serviço (IOF incorporado, carência); aviso de simulação em toda resposta; nenhuma recomendação (FR-033, FR-034) | ✅ |
| IX. Segredos fora do código | Nenhuma credencial; configuração por `SIMULADOR_CREDITO_*` | ✅ |
| X. Simplicidade | Um serviço, sem banco nem Docker. A mudança no E2 é só o catálogo. O serviço é separado porque a linguagem é outra e o ciclo de dados também (cálculo, não coleta) (ADR 0003) | ✅ |

**Padrões de serviço (Additional Constraints)**:

- `/health` e `/metrics` ✅;
- `/v1/...` ✅;
- `X-Correlation-Id`, devolvido e repassado ao E2 ✅;
- paginação: não se aplica, porque a tabela inteira sai numa resposta (spec, Assumptions);
- **POST:** é a primeira rota POST do laboratório. Ela é sem estado e idempotente na prática, e a ADR 0001 ganha a seção "Uso no E5" no fechamento (R12).

**Reavaliação pós-design (Fase 1)**: o contrato e o modelo de dados não introduziram violação. O `meta` com premissas e aviso é obrigatório nas duas rotas de cálculo; o pedido não tem campo pessoal (`unevaluatedProperties: false`); o CET e o IOF trazem a norma como campo obrigatório. O contrato foi validado com `openapi-spec-validator`. **Gate: PASS.**

## Project Structure

### Documentation (this feature)

```text
specs/008-simulador-credito/
├── spec.md                  # ajustada no plano (Assumptions: IOF e CET conferidos; Simples fora)
├── plan.md                  # este arquivo
├── research.md              # decisões R1–R15
├── data-model.md            # entradas, saídas, invariantes, cópia guardada
├── quickstart.md            # validação ponta a ponta
├── sondagem-2026-12-13/     # chamadas reais ao SGS e o README do que se observou
├── contracts/
│   └── README.md            # aponta para contracts/simulador-credito/
├── checklists/
│   └── requirements.md
├── tasks.md                 # /speckit-tasks
└── RESULTS.md               # fechamento
```

### Source Code (repository root)

```text
contracts/simulador-credito/
├── openapi.yaml                         # contrato v1 (OpenAPI 3.1)
├── README.md                            # rotas, configuração, normas, aviso
└── casos-referencia/
    ├── gerar_casos.py                   # cálculo independente (Python, decimal), versionado
    ├── README.md                        # fórmulas, origem de cada caso, data
    └── *.json                           # entrada e tabela esperada de cada caso

experiments/java/simulador-credito/      # E5
├── pom.xml, mvnw, .mvn/                 # como o E4
├── README.md
└── src/
    ├── main/java/io/github/danhenriquex/brasilaberto/simulador/
    │   ├── SimuladorApplication.java
    │   ├── config/                      # Configuracao (SIMULADOR_CREDITO_*), recusa de inf/NaN
    │   ├── dominio/                     # sem Spring
    │   │   ├── Dinheiro.java, Taxa.java, Matematica.java   # BigDecimal, raízes, exp/ln
    │   │   ├── SistemaAmortizacao.java, Sac.java, Price.java
    │   │   ├── Carencia.java, PagamentosExtras.java, Seguro*.java
    │   │   ├── MotorCronograma.java      # trechos, parcelas, invariantes
    │   │   ├── Iof.java, AliquotasIof.java, Cet.java, Tarifas.java
    │   │   ├── Modalidades.java, Premissas.java
    │   │   └── Simulador.java            # monta a simulação e a comparação
    │   ├── taxas/                        # cliente do E2, cópia guardada, consulta única por chave
    │   ├── api/                          # controllers, leitura e validação do pedido, problem+json, correlação
    │   └── operacao/                     # métricas e registro JSON (do E4)
    └── test/java/...                     # unit (domínio, casos de referência, propriedades), integração (MockMvc + WireMock), contrato

experiments/python/series-bcb/            # E2: só o catálogo, o contrato e uma fixture
├── src/series_bcb/catalogo.py            # +6 séries de taxa média (R11)
└── tests/                                # catálogo e observações de uma série nova
```

**Structure Decision**:

- **Serviço:** `experiments/java/simulador-credito/`, ao lado do E4.
- **Contrato e casos de referência:** `contracts/simulador-credito/`, no padrão dos outros serviços.
- **Domínio sem Spring:** o pacote `dominio` não importa o framework, para que o motor, as regras e os testes de referência rodem como Java puro.
- **E2:** a mudança fica restrita ao catálogo, ao contrato e aos testes do E2. Ela entra no mesmo PR do E5 (ADR 0003, regra 4).

## Complexity Tracking

| Item | Por que é necessário | Alternativa mais simples rejeitada porque |
|---|---|---|
| Matemática em `BigDecimal` própria (raiz enésima, `exp` e `ln`) (R3, R9) | FR-005 proíbe aproximação em dinheiro. A conversão de taxa e o CET têm potências fracionárias, que o `BigDecimal` não oferece | `double`: rápido e suficiente para 2 casas, mas abriria uma exceção à regra central do experimento. Uma biblioteca (big-math): dependência a mais para três funções |
| Gerador independente em Python (R15) | Uma fórmula errada no Java passaria nos próprios testes. Uma segunda implementação, sem código comum, pega isso | Valores esperados escritos à mão: poucos casos, e caros de manter com carência e extras |
| Mudança no E2 dentro do E5 (R7) | O E2 é o dono dos dados do Banco Central (ADR 0003) | O E5 consultar o SGS direto: duplica um cliente do Banco Central e tira do E2 o papel de dono |
