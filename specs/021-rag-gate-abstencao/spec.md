# Feature Specification: R7 — Gate de abstenção por nota mínima na trilha de RAG

**Feature Branch**: `021-rag-gate-abstencao`

**Created**: 2026-12-28

**Status**: Draft

**Input**: User description: "R7 da trilha de RAG (docs/trilha-rag.md), enxuto: só o gate de abstenção pela nota mínima do reranker, medido nas notas da Voyage já guardadas no R4 (`notas/r4-voyage-artigo.json`), sem chamada nova. O limiar vem de validação cruzada, nunca do conjunto inteiro. O gate por juiz e a resposta com o gate ficam no backlog (#642)."

**Pergunta do experimento**: a maior nota que a Voyage dá entre os 30 candidatos separa as perguntas fora do escopo das que pedem resposta? Com um limiar escolhido sem olhar a pergunta medida, quantas fora do escopo o gate recusa, e quantas que pedem resposta ele recusa sem motivo? Isso basta para o gate entrar no produto? A hipótese de quem estuda se confirma?

**A hipótese de quem estuda** (registrada em `docs/trilha-rag.md` antes de olhar as notas):
- **separação:** a maior nota separa só em parte; a nota das 10 fora do escopo, todas de trânsito, se mistura com a das paráfrases e das de vários saltos; AUC entre 0,75 e 0,85;
- **recusas:** com o limiar da validação cruzada, o gate recusa de 4 a 6 das 10 fora do escopo e de 2 a 5 das 59 sem motivo, a maior parte em caso concreto e paráfrase;
- **limiar:** escolhido deixando uma pergunta de fora, pelo maior índice de Youden nas outras 68, e aplicado à que ficou de fora; o resultado vem com o intervalo de confiança por reamostragem;
- **critério para o produto:** adotar o gate se ele recusar pelo menos 5 das 10 fora do escopo e no máximo 2 das 59 (≈ 3%); abaixo disso, o "não encontrei" continua com o redator, e o gate por juiz (#642) vira o candidato quando o chat existir.

**Timebox**: 1 sessão curta. Não há variante opcional: o que não couber vai para o backlog.

**Natureza**: experimento de medição para estudo, sem custo. Usa o conjunto do R0 e as notas guardadas da Voyage lendo o artigo, do R4 (`experiments/python/rag-trilha`), sem mudar as perguntas aprovadas e sem chamar nenhum modelo.

## User Scenarios & Testing *(mandatory)*

O ator é quem estuda RAG no laboratório: a pessoa que registrou a hipótese do R7 e decide o que vai para o produto.

### User Story 1 - A maior nota separa as fora do escopo? (Priority: P1)

Como quem estuda, quero ver a maior nota da Voyage de cada uma das 69 perguntas, por comportamento esperado e por tipo, e a AUC dela, para saber se uma nota sozinha separa o que está fora do escopo do que pede resposta, antes de escolher qualquer limiar.

**Why this priority**: se a nota não separa, nenhum limiar salva o gate, e o R7 fecha aqui.

**Independent Test**: a partir das notas guardadas do R4, calcular a maior nota de cada pergunta, a AUC (fora do escopo contra as 59 que pedem resposta) com o intervalo por reamostragem, e a distribuição por tipo de pergunta.

**Acceptance Scenarios**:

1. **Given** as notas guardadas do R4, **When** a medição roda, **Then** cada uma das 69 perguntas tem a maior nota entre os 30 candidatos, e nenhuma chamada a modelo é feita.
2. **Given** as notas de uma versão de conjunto ou de corpus diferente da do R0, **When** a medição roda, **Then** ela para com uma mensagem clara, sem medir.
3. **Given** a maior nota de cada pergunta, **When** a separação é calculada, **Then** ela registra a AUC com o intervalo de confiança de 95% por reamostragem, e o mínimo, a mediana e o máximo da nota por comportamento (responder, citar e delimitar, não encontrei) e por tipo.

---

### User Story 2 - O gate com o limiar da validação cruzada (Priority: P1)

Como quem estuda, quero aplicar o gate com um limiar escolhido sem a pergunta medida e contar as recusas certas e as recusas sem motivo, para saber o que o gate faria com perguntas que ele nunca viu.

**Why this priority**: é a pergunta de produto do R7. Um limiar ajustado no conjunto inteiro mostraria um número que o produto não teria.

**Independent Test**: para cada pergunta, escolher o limiar nas outras 68 pelo maior índice de Youden e aplicá-lo a ela; contar as recusas nas 10 fora do escopo e nas 59, com o intervalo por reamostragem, e comparar com o "sem gate".

**Acceptance Scenarios**:

1. **Given** o "sem gate", **When** a rodada roda, **Then** ele recusa 0 das 10 fora do escopo e 0 das 59, como ponto de partida.
2. **Given** uma pergunta deixada de fora, **When** o limiar é escolhido, **Then** ele usa só as notas e os comportamentos das outras 68, e a rodada guarda o limiar de cada pergunta.
3. **Given** o gate aplicado às 69, **When** a rodada termina, **Then** ela registra as recusas certas (de 10), as recusas sem motivo (de 59, separadas em responder e caso concreto e por tipo), quais perguntas caíram em cada lado, e os intervalos de confiança de 95%.
4. **Given** a mesma rodada repetida, **When** ela roda de novo, **Then** os números saem iguais, com a semente da reamostragem registrada.

---

### User Story 3 - Hipótese conferida e o que vai para o produto (Priority: P2)

Como quem estuda, quero que o resultado responda, item a item, à hipótese que registrei e diga se o gate entra no produto, com que limiar e onde, para fechar o R7 e seguir para a nota do produto.

**Why this priority**: é o método da trilha. A hipótese só ensina se for conferida com número.

**Independent Test**: ler no `RESULTS.md` cada item da hipótese com o veredito e o número, e a decisão pelo critério registrado.

**Acceptance Scenarios**:

1. **Given** as rodadas do R7, **When** o `RESULTS.md` é escrito, **Then** cada item da hipótese tem o veredito e o número, e o critério do produto tem a decisão.
2. **Given** a decisão, **When** o resultado é escrito, **Then** ele diz o que o gate pediria no produto (o limiar fixo, a versão do reranker a que ele está preso, o que fazer quando o reranker cai e a resposta "não encontrei" com o que o serviço cobre) ou, se não entrar, por que o "não encontrei" fica com o redator.
3. **Given** o R7 fechado, **When** a trilha é retomada, **Then** o `docs/trilha-rag.md` traz os números, a escolha com o motivo, e abre a discussão da nota para o produto; o resumo da trilha e a página ganham o passo R7.

---

### Edge Cases

- **O gate não pode ver o gabarito da pergunta medida.** O limiar de cada pergunta vem só das outras 68; o comportamento esperado da pergunta medida só entra na contagem.
- **Empates de nota.** Se dois limiares dão o mesmo índice de Youden, vale o mais baixo (o que recusa menos), e a regra fica registrada.
- **Limiar entre duas notas.** O limiar é o ponto médio entre duas notas vizinhas, para que a pergunta medida não caia exatamente nele.
- **Caso concreto pede resposta.** As 13 de caso concreto esperam citar e delimitar, e não "não encontrei"; recusá-las conta como recusa sem motivo.
- **Pares cortados.** As notas de pares em que o artigo foi cortado para caber no reranker entram como estão; a rodada conta quantas perguntas têm a maior nota num par cortado.
- **Poucos exemplos.** Com 10 fora do escopo, cada uma vale 10 pontos percentuais; o resultado traz o intervalo e não afirma diferença que ele não sustenta.
- **Notas incompletas.** Se faltar nota para alguma pergunta ou o arquivo não estiver completo, a medição para, sem medir as outras.

## Requirements *(mandatory)*

### Functional Requirements

**Nota e separação**
- **FR-001**: O R7 MUST usar, para cada uma das 69 perguntas, a maior nota da Voyage entre os 30 candidatos das notas guardadas do R4 (`notas/r4-voyage-artigo.json`), conferindo a versão do conjunto e do corpus.
- **FR-002**: O R7 MUST NOT chamar nenhum modelo, embedding ou reranker; o gasto do R7 é zero e o orçamento da trilha não muda.
- **FR-003**: A separação MUST ser medida pela AUC (as 10 fora do escopo contra as 59 que pedem resposta), com o intervalo de confiança de 95% por reamostragem e semente fixa, e pela distribuição da nota por comportamento e por tipo.

**Gate**
- **FR-004**: O gate MUST recusar uma pergunta quando a maior nota fica abaixo do limiar, e deixar passar nos outros casos.
- **FR-005**: O limiar MUST ser escolhido por validação cruzada deixando uma de fora: para cada pergunta, o maior índice de Youden nas outras 68, com o ponto médio entre notas vizinhas e, no empate, o limiar mais baixo. O limiar nunca é ajustado no conjunto inteiro para relatar o resultado.
- **FR-006**: A rodada MUST registrar as recusas certas (de 10), as recusas sem motivo (de 59, por comportamento e por tipo), a lista das perguntas em cada lado, o limiar de cada pergunta e a faixa deles, e os intervalos de confiança de 95%.
- **FR-007**: A rodada MUST registrar também o limiar escolhido com as 69, só como o valor que iria para o produto, separado e marcado como tal; as métricas relatadas são as da validação cruzada.
- **FR-008**: O "sem gate" MUST ser registrado como ponto de partida (0 de 10 e 0 de 59).

**Rodadas e testes**
- **FR-009**: As rodadas do R7 MUST seguir o formato das rodadas da trilha, com o passo, a configuração, as versões do conjunto e do corpus e a origem das notas, e repetir uma rodada dá os mesmos números.
- **FR-010**: Os testes automatizados MUST rodar sem rede e sem as notas reais, com notas simuladas (Constituição IV).

**Resultados**
- **FR-011**: O `RESULTS.md` MUST responder a cada item da hipótese com o veredito e o número, aplicar o critério do produto e trazer as limitações (10 fora do escopo, todas de trânsito; nota de um só reranker; sem medir a resposta).
- **FR-012**: O `docs/trilha-rag.md` MUST ser atualizado com os números do R7, a escolha com o motivo e a discussão da nota para o produto aberta.
- **FR-013**: O resumo da trilha (`docs/dados/trilha-rag.json`) e a página (`docs/painel/trilha-rag.html`) MUST ganhar o passo R7.

### Key Entities

- **Maior nota da pergunta:** a nota mais alta da Voyage entre os 30 candidatos, com o artigo dela e se o par foi cortado.
- **Comportamento esperado:** responder, citar e delimitar ou "não encontrei", como no conjunto do R0; o gate só distingue "não encontrei" das outras duas.
- **Limiar da dobra:** o limiar escolhido sem uma pergunta, com o índice de Youden nas outras 68.
- **Rodada do gate:** as recusas de cada lado, as perguntas em cada lado, os limiares e os intervalos.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: As 69 perguntas do conjunto aprovado são medidas, a partir das notas do R4, na mesma versão do corpus do R0.
- **SC-002**: O R7 não faz nenhuma chamada paga, e o orçamento da trilha segue em US$ 0,57 de US$ 2,00.
- **SC-003**: Repetir a rodada dá os mesmos números, intervalos incluídos.
- **SC-004**: A rodada sai em menos de 1 minuto, a partir das notas guardadas.
- **SC-005**: O `RESULTS.md` dá o veredito de cada item da hipótese com o número que o decide, e a decisão do critério do produto.
- **SC-006**: Nenhum teste automatizado chama a rede ou carrega um modelo real.

## Assumptions

- **Conjunto e corpus:** os do R0, sem mudança: 69 perguntas aprovadas (versão 1), 46 para responder, 13 de caso concreto e 10 fora do escopo, e o corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`.
- **Notas:** as da Voyage lendo o artigo, sobre os 30 candidatos da densa do R3 com o pequeno→grande do R2, guardadas no R4 para as 69 perguntas. É a configuração escolhida para seguir no R4 e mantida no R5 (sem transformação da pergunta).
- **Por que o Youden:** dá o mesmo peso às duas taxas de erro, sem escolher um custo antes de ver o resultado; o critério do produto, com o peso maior para inventar, é aplicado depois, ao número da validação cruzada.
- **Só a busca:** o R7 enxuto não roda o redator nem o juiz; a abstenção é contada pela decisão do gate, e não pela resposta escrita.
- **Fora de escopo, no backlog:** o gate por juiz e a medição da resposta com o gate (#642); outras notas (a margem entre a primeira e a segunda, a densa sem reranker); outro reranker; ampliar as perguntas fora do escopo.
