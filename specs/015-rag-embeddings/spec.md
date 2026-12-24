# Feature Specification: R1 — Embeddings abertos e comerciais na busca da trilha de RAG

**Feature Branch**: `015-rag-embeddings`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description: "R1 da trilha de RAG (docs/trilha-rag.md), embeddings, conforme a hipótese registrada. Trocar só o modelo de embedding, com abertos multilíngues locais e comerciais por API, mantendo fixos o trecho por dispositivo e a busca densa exata do R0. Medir no conjunto do R0 a busca por tipo e pergunta a pergunta contra o BGE-M3, mais dimensão, espaço, tempo de indexação, latência e custo, e conferir a hipótese de quem estuda."

**Pergunta do experimento**: trocar o modelo de embedding melhora a busca de dispositivos do CTB, e onde? Quanto custa cada modelo em espaço, tempo e dinheiro? A hipótese de quem estuda se confirma?

**A hipótese de quem estuda** (registrada em `docs/trilha-rag.md` antes da medição):
- o comercial ganha pouco do BGE-M3;
- o caso concreto só melhora no R5;
- o melhor modelo do R1 fica com recall@30 entre 0,49 e 0,53, nenhum passa de 0,60, e o caso concreto fica abaixo de 0,25;
- o ganho maior fica na paráfrase e nas várias normas;
- o teto teórico é 0,781, porque as sanções de texto idêntico têm vetores idênticos em qualquer modelo.

**Timebox**: 2 sessões curtas. Se o prazo apertar, sai primeiro o segundo modelo comercial, e depois o terceiro aberto. O corte fica registrado no `RESULTS.md`.

**Natureza**: experimento de medição para estudo. Usa o conjunto, o corpus e o medidor do R0 (`experiments/python/rag-trilha`), sem mudar as perguntas aprovadas. Só a busca é medida: o embedding não muda o redator, e a resposta segue o que a busca entrega. Tudo roda na máquina local; os modelos comerciais são chamados por API.

## User Scenarios & Testing *(mandatory)*

O ator é quem estuda RAG no laboratório: a pessoa que registrou a hipótese do R1 e decide o que vai para o produto.

### User Story 1 - Modelos de embedding comparados na busca (Priority: P1)

Como quem estuda, quero rodar a busca do conjunto do R0 com cada modelo de embedding escolhido, com o mesmo trecho e a mesma busca do ponto de partida, e comparar cada um com o BGE-M3 por tipo e pergunta a pergunta, para saber se o modelo muda a busca e em que tipo de pergunta.

**Why this priority**: é a pergunta do experimento. Sem ela, o R1 não tem resultado.

**Independent Test**: indexar o corpus com um modelo, rodar a busca e comparar com a rodada do BGE-M3: a comparação mostra, por tipo, quantas perguntas ganharam, perderam e empataram, e se a diferença passa do ruído.

**Acceptance Scenarios**:

1. **Given** um modelo de embedding na configuração, **When** a rodada de busca termina, **Then** ficam registrados, no total e por tipo, o recall dos essenciais em k = 5, 10 e 30, o MRR e o nDCG@10, como no R0.
2. **Given** a rodada de um modelo e a do BGE-M3, **When** são comparadas, **Then** a comparação mostra, por tipo, ganhou, perdeu e empatou no recall@30 e no recall@10, lista as perguntas que mudaram e diz se a diferença no total passa do que o acaso explicaria.
3. **Given** um modelo que pede formatos diferentes para pergunta e trecho (um prefixo ou uma instrução), **When** ele vetoriza, **Then** usa o formato documentado pelo modelo, e o formato fica registrado na configuração.
4. **Given** um trecho maior do que o modelo aceita, **When** o corpus é indexado, **Then** a rodada registra quantos trechos foram cortados, em cada modelo.
5. **Given** a mesma configuração e os vetores guardados, **When** a rodada é repetida, **Then** as métricas são as mesmas, inclusive com modelo comercial.

---

### User Story 2 - O custo de cada modelo (Priority: P1)

Como quem estuda, quero saber, para cada modelo, a dimensão do vetor, o espaço do índice, o tempo para indexar o corpus inteiro, a latência por pergunta e o custo em dinheiro, para pesar o ganho na busca contra o que o modelo custa no produto e no armazenamento (S1).

**Why this priority**: um ganho pequeno com custo alto não vai para o produto, e a hipótese diz que o ganho é pequeno.

**Independent Test**: ler, para cada modelo, a tabela de dimensão, espaço, tempo de indexação, latência p50 e p95 da vetorização da pergunta e custo de indexar e de mil perguntas.

**Acceptance Scenarios**:

1. **Given** um modelo aberto, **When** o corpus é indexado, **Then** ficam registrados a dimensão, o espaço do índice, o tempo de indexação, o pico de memória e o tamanho do modelo baixado.
2. **Given** um modelo comercial, **When** o corpus é indexado, **Then** ficam registrados a dimensão, o espaço, o tempo, os tokens enviados e o custo, lançado no orçamento do R0.
3. **Given** uma rodada de busca, **When** termina, **Then** ficam registradas a latência p50 e p95 da vetorização da pergunta e, no comercial, o custo estimado por mil perguntas.
4. **Given** o orçamento, **When** a indexação ou a rodada de um modelo comercial iria passar do teto, **Then** a chamada é recusada antes de sair, e a indexação fica incompleta, como as rodadas do R0.

---

### User Story 3 - Hipótese conferida (Priority: P2)

Como quem estuda, quero que o resultado responda, item a item, à hipótese que registrei antes da medição, para aprender onde minha intuição sobre embeddings acertou e onde errou.

**Why this priority**: é o método da trilha. A hipótese só ensina se for conferida com número.

**Independent Test**: ler no `RESULTS.md` cada item da hipótese com "confirmada", "refutada" ou "inconclusiva", e o número que decide.

**Acceptance Scenarios**:

1. **Given** as rodadas de todos os modelos, **When** o `RESULTS.md` é escrito, **Then** cada item da hipótese tem o veredito e o número.
2. **Given** a hipótese do teto de 0,781, **When** as rodadas são medidas, **Then** o resultado traz o recall dos essenciais que são sanções separado dos demais, por modelo.
3. **Given** o R1 fechado, **When** a trilha é retomada, **Then** o `docs/trilha-rag.md` traz os números, o modelo escolhido para os passos seguintes e abre a discussão do R2.

### Edge Cases

- **Modelo comercial que muda sem aviso.** A mesma versão nominal pode devolver vetores diferentes depois de uma atualização do provedor. Os vetores ficam guardados com a data, e a rodada usa os guardados; reindexar é uma decisão explícita.
- **Vetores de pergunta.** No comercial, vetorizar as 69 perguntas a cada rodada custa e pode variar. Os vetores de pergunta também ficam guardados.
- **Modelo que não cabe na máquina** (Apple M1, 8 GB). Ele é registrado como inviável, com o motivo (memória ou tempo), e não entra na comparação.
- **Dimensão diferente entre modelos.** A busca exata por cosseno funciona com qualquer dimensão; os índices de modelos diferentes nunca se misturam.
- **Empate de pontuação.** O desempate pela ordem do dispositivo, do R0, continua valendo.
- **Provedor fora do ar ou sem cota.** A indexação fica incompleta, sem índice parcial usado numa rodada.

## Requirements *(mandatory)*

### Functional Requirements

**Modelos**
- **FR-001**: O R1 MUST medir pelo menos três modelos abertos que rodam na máquina local, o BGE-M3 do R0 entre eles, e pelo menos um modelo comercial por API. Os nomes e as versões são escolhidos no plano, conferindo o que existe na data, e quem estuda aprova a lista antes da primeira indexação paga.
- **FR-002**: Cada modelo MUST vetorizar pergunta e trecho do jeito documentado por ele (prefixo, instrução ou tipo de entrada), e o jeito MUST ficar registrado na configuração.
- **FR-003**: O trecho (um por dispositivo, com o rótulo do artigo no caput), a busca (densa, exata, por cosseno, k = 30, desempate pela ordem) e o conjunto (versão 1) MUST ser os do R0.

**Índices e rodadas**
- **FR-004**: Os vetores do corpus e das perguntas MUST ficar guardados por modelo, versão do corpus e texto, fora do repositório, com a data da indexação. Uma rodada MUST usar os vetores guardados quando existirem.
- **FR-005**: Uma indexação interrompida MUST ficar marcada como incompleta, e uma rodada MUST recusar um índice incompleto.
- **FR-006**: Cada indexação MUST registrar a dimensão, o espaço do índice, o tempo, os trechos cortados pelo limite do modelo e, nos abertos, o pico de memória e o tamanho do modelo; nos comerciais, os tokens e o custo.
- **FR-007**: Cada rodada MUST registrar, além do que o R0 registra, a latência p50 e p95 da vetorização da pergunta e, nos comerciais, o custo da rodada e o estimado por mil perguntas.

**Comparação**
- **FR-008**: A comparação de duas rodadas MUST dizer se a diferença no recall@30 total é maior do que o acaso explicaria, com um teste pareado sobre as perguntas, e mostrar o resultado do teste ao lado do ganhou, perdeu e empatou.
- **FR-009**: As rodadas MUST trazer o recall@30 dos essenciais que são sanções separado do dos demais essenciais.
- **FR-010**: O resultado MUST trazer uma tabela com uma linha por modelo, com a busca por tipo e o custo (FR-006 e FR-007), para leitura lado a lado.

**Orçamento e segredos**
- **FR-011**: O gasto com modelos comerciais MUST entrar no orçamento do R0 (`orcamento.json`) e respeitar o teto total de US$ 2,00. A indexação de um modelo comercial MUST ser conferida contra o teto antes de cada lote, com o pior caso.
- **FR-012**: As chaves de acesso MUST ficar no `.env` da raiz do laboratório, fora do repositório, dos argumentos, das rodadas e das mensagens de erro (Constituição IX).
- **FR-013**: Os testes automatizados MUST rodar sem rede e sem carregar modelos reais (Constituição IV; SC-008 do R0).

**Resultados**
- **FR-014**: O `RESULTS.md` MUST responder a cada item da hipótese de quem estuda com o veredito e o número, e trazer as limitações.
- **FR-015**: O `docs/trilha-rag.md` MUST ser atualizado com os números do R1, o modelo escolhido para os passos seguintes, com o motivo, e a discussão do R2 aberta.

### Key Entities

- **Modelo de embedding:** nome, versão, se é aberto ou comercial, dimensão, limite de entrada e o formato de pergunta e de trecho.
- **Índice:** os vetores do corpus de um modelo numa versão do corpus, com a data, o estado (completo ou incompleto) e as medidas da indexação.
- **Rodada de busca:** a do R0, com o modelo na configuração e as medidas novas (latência da vetorização da pergunta, custo).
- **Comparação:** a do R0, com o teste pareado e o recall das sanções separado.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Pelo menos três modelos abertos e um comercial são medidos sobre as 59 perguntas com essenciais do conjunto aprovado, na mesma versão do corpus do R0.
- **SC-002**: Repetir a rodada de qualquer modelo, com os vetores guardados, dá as mesmas métricas até a terceira casa decimal.
- **SC-003**: Cada modelo aberto medido indexa o corpus em menos de 30 minutos na máquina local; o que não couber é registrado como inviável, com o motivo.
- **SC-004**: O gasto do R1 com modelos comerciais fica abaixo de US$ 0,50, e o orçamento acumulado da trilha, abaixo de US$ 2,00.
- **SC-005**: A comparação de qualquer modelo com o BGE-M3 sai em menos de 1 minuto, a partir das rodadas guardadas, sem chamar modelo, e diz se a diferença passa do acaso.
- **SC-006**: O `RESULTS.md` dá o veredito de cada item da hipótese com o número que o decide.
- **SC-007**: Nenhum teste automatizado chama um modelo, uma API ou a rede.

## Assumptions

- **Conjunto e corpus:** os do R0, sem mudança: 69 perguntas aprovadas (versão 1), das quais 59 com essenciais, e o corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`. Ampliar o conjunto fica fora do R1.
- **Só a busca:** o R1 não roda o redator nem o juiz. O embedding só muda o que chega ao redator, e o R0 mostrou que a resposta acompanha a busca. As pendências da resposta do R0 ficam para quando o RAG for usado.
- **Modelos abertos candidatos:** multilíngues, com bom resultado em português e tamanho que caiba numa máquina de 8 GB na CPU (por exemplo, a família multilingual-e5 e modelos de embedding recentes de até cerca de 1 bilhão de parâmetros). A lista final sai do plano.
- **Acesso ao comercial:** quem estuda já tem chave do OpenRouter. Se o OpenRouter oferecer embeddings dos modelos escolhidos, ela é usada; se não, o plano diz qual chave seria preciso e quem estuda decide antes. A conferir no plano.
- **Custo esperado:** o corpus tem cerca de 1.910 trechos curtos e o conjunto, 69 perguntas. Indexar com um modelo comercial deve custar centavos de dólar; o número sai do plano, com o preço da data.
- **Teste pareado:** com 59 perguntas, só diferenças grandes passam do acaso. O teste escolhido no plano (por exemplo, o do sinal sobre ganhou e perdeu, ou bootstrap pareado) é o mesmo em toda a trilha daqui em diante.
- **Fora de escopo:** mudar o trecho (R2), a busca (R3), o armazenamento (S1) ou a pergunta (R5). Ajustar um modelo ao corpus (*fine-tuning*) também fica fora.
