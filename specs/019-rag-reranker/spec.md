# Feature Specification: R4 — Reranker sobre os 30 primeiros na trilha de RAG

**Feature Branch**: `019-rag-reranker`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "R4 da trilha de RAG (docs/trilha-rag.md), reranker sobre os 30 primeiros, conforme a hipótese registrada. Manter fixos o Gemini Embedding 2 do R1, o pequeno→grande do R2, a busca densa do R3 e o banco do S1. Reordenar os 30 candidatos com um reranker aberto e com comerciais, lendo o dispositivo achado ou o artigo entregue, e medir o recall com 2.000 caracteres, o MRR, o nDCG@10, a latência e o custo."

**Pergunta do experimento**: com os mesmos 30 candidatos, um reranker que lê a pergunta e o candidato juntos melhora a ordem? Quanto sobe o recall com 2.000 caracteres, em quais tipos de pergunta, quanto tempo ele acrescenta e quanto custa? Ler o artigo entregue ganha de ler o dispositivo achado? A hipótese de quem estuda se confirma?

**A hipótese de quem estuda** (registrada em `docs/trilha-rag.md` antes da medição):
- **quanto sobe:** pouco, de +0,02 a +0,05 no recall com 2.000 caracteres (0,754), concentrado no caso concreto e nas várias normas; as literais não mudam e podem piorar. Com 59 perguntas, o ganho não passa do acaso;
- **o que ele lê:** o artigo entregue ganha do dispositivo achado, porque desempata os textos idênticos e leva o contexto da sanção; o artigo é cortado onde passar do limite do modelo;
- **aberto ou comercial:** o aberto fica a menos de 0,02 do comercial; na CPU, acrescenta mais tempo que o embedding (segundos), e o comercial fica abaixo de 500 ms.

**Timebox**: 2 sessões curtas. Se o prazo apertar, saem primeiro as variantes opcionais (FR-006). O corte fica registrado no `RESULTS.md`.

**Natureza**: experimento de medição para estudo. Usa o conjunto, o corpus e o medidor do R0, os vetores guardados do R1, a entrega do R2 e a busca densa do R3 (`experiments/python/rag-trilha`), sem mudar as perguntas aprovadas. Só muda a ordem dos 30 candidatos antes da entrega. O gasto fica dentro do orçamento da trilha, e cada chamada paga só acontece depois da aprovação de quem estuda.

## User Scenarios & Testing *(mandatory)*

O ator é quem estuda RAG no laboratório: a pessoa que registrou a hipótese do R4 e decide o que vai para o produto.

### User Story 1 - A ordem com e sem reranker (Priority: P1)

Como quem estuda, quero reordenar os 30 candidatos da busca densa com um reranker e comparar a rodada com a densa sem reranker, para saber quanto a ordem melhora e em quais tipos de pergunta.

**Why this priority**: é a pergunta de qualidade do R4. Se o reranker não melhora a ordem, o tempo e o custo dele não importam.

**Independent Test**: rodar o conjunto com um reranker aberto, na máquina, e comparar com a densa: o recall com 2.000 e 4.000 caracteres, o MRR e o nDCG@10, por tipo e pergunta a pergunta, com o teste do sinal e o bootstrap pareado.

**Acceptance Scenarios**:

1. **Given** a busca densa e o pequeno→grande, **When** a rodada roda sem reranker, **Then** ela reproduz o ponto de partida: recall de 0,754 com 2.000 caracteres e 0,939 com 4.000, MRR de 0,936 e nDCG@10 de 0,564.
2. **Given** os 30 artigos candidatos de uma pergunta, **When** o reranker dá uma nota a cada par (pergunta, candidato), **Then** a entrega segue a nova ordem, e a rodada registra o modelo, a versão, o que ele leu e a nota de cada candidato.
3. **Given** um reranker, **When** a rodada termina, **Then** o recall@30 é o mesmo da densa (o reranker não traz nem tira candidatos), e as métricas de ordem saem por tipo de pergunta.
4. **Given** a rodada com reranker e a densa, **When** são comparadas, **Then** a comparação mostra o teste do sinal e o bootstrap pareado no recall com 2.000 caracteres, ao lado do de 4.000, do MRR e do nDCG@10.
5. **Given** as notas já calculadas para um modelo e um tipo de leitura, **When** a rodada é repetida, **Then** ela usa as notas guardadas, sem chamar o modelo, e dá as mesmas métricas.

---

### User Story 2 - O que ele lê, aberto contra comercial, tempo e custo (Priority: P1)

Como quem estuda, quero comparar o reranker lendo o dispositivo achado com o reranker lendo o artigo entregue, e um aberto na máquina com comerciais por API, medindo o tempo e o custo, para saber o que cada escolha custa além da ordem.

**Why this priority**: com ganhos parecidos, é isso que decide qual reranker, se algum, vai para o produto.

**Independent Test**: as rodadas do mesmo modelo com as duas leituras, e as rodadas de modelos diferentes com a mesma leitura, comparadas entre si; a latência do reranker por pergunta (p50 e p95) e o custo por mil perguntas.

**Acceptance Scenarios**:

1. **Given** a leitura do dispositivo, **When** um artigo tem mais de um dispositivo entre os achados, **Then** a nota do artigo é a do melhor dispositivo dele, e a rodada registra a regra.
2. **Given** a leitura do artigo, **When** o artigo passa do limite de texto do modelo, **Then** ele é cortado no limite, e a rodada registra quantos candidatos foram cortados.
3. **Given** um reranker, **When** a rodada termina, **Then** ela registra a latência do reranker por pergunta (p50 e p95), ao lado da busca e do embedding da pergunta (≈ 630 ms).
4. **Given** um reranker comercial, **When** a rodada termina, **Then** o custo dela entra no orçamento da trilha, e o resultado traz o custo por mil perguntas.
5. **Given** os gêmeos de texto idêntico que custaram recall no S1 (par-07, cc-10 e vs-03), **When** as rodadas das duas leituras terminam, **Then** o resultado diz, para cada um, se o essencial subiu.

---

### User Story 3 - Hipótese conferida e o que vai para o produto (Priority: P2)

Como quem estuda, quero que o resultado responda, item a item, à hipótese que registrei, e diga se um reranker entra na busca, qual e com que leitura, para fechar o R4.

**Why this priority**: é o método da trilha. A hipótese só ensina se for conferida com número.

**Independent Test**: ler no `RESULTS.md` cada item da hipótese com o veredito e o número, e uma tabela com o recall, o MRR, o nDCG@10, a latência e o custo de cada reranker e leitura.

**Acceptance Scenarios**:

1. **Given** as rodadas de todos os rerankers, **When** o `RESULTS.md` é escrito, **Then** cada item da hipótese tem o veredito e o número.
2. **Given** os rerankers medidos, **When** o resultado é escrito, **Then** ele diz o que cada um pediria no produto (processo ou chamada externa, memória, latência acrescentada, custo por mil perguntas e o que acontece se o provedor cair).
3. **Given** o R4 fechado, **When** a trilha é retomada, **Then** o `docs/trilha-rag.md` traz os números, a escolha para os passos seguintes (com reranker ou sem), com o motivo, e abre a discussão do R5.

---

### Edge Cases

- **Empate de notas.** Dois candidatos com a mesma nota do reranker mantêm a ordem da densa entre eles, para a rodada ser repetível.
- **Candidatos idênticos.** Dispositivos de texto idêntico recebem a mesma nota na leitura do dispositivo; o empate vai para a ordem da densa, e o resultado registra isso.
- **Artigo longo.** O artigo que passa do limite do modelo é cortado do início para o fim, sem pular o caput; a rodada conta os cortes.
- **Provedor fora do ar ou com erro.** Uma chamada que falha é repetida com espera; se continuar falhando, a rodada para sem gravar resultado parcial como completo, e o gasto até ali fica no orçamento.
- **Modelo aberto pesado.** O modelo roda em CPU. A rodada mostra o progresso, guarda as notas aos poucos e pode ser retomada de onde parou; o tempo total fica registrado. Medições longas de CPU cheia são evitadas, porque a máquina esquentou no S1.
- **Modelo indisponível no provedor.** Se um reranker comercial escolhido no plano não estiver disponível, o plano registra a troca antes de medir.
- **Teto do orçamento.** Se a estimativa de uma rodada passar do que resta no teto do R4, ela não roda.

## Requirements *(mandatory)*

### Functional Requirements

**Rerankers**
- **FR-001**: O R4 MUST medir pelo menos um reranker aberto, rodando na máquina, e pelo menos um comercial, por API, todos do tipo *cross-encoder*, sobre os mesmos 30 artigos candidatos de cada pergunta. Os modelos são escolhidos no plano, com a versão, o limite de texto e o preço conferidos na data; modelos Qwen ficam de fora.
- **FR-002**: Cada reranker MUST ser medido com duas leituras: o dispositivo achado (a nota do artigo é a do melhor dispositivo dele entre os achados) e o artigo entregue (cortado no limite do modelo).
- **FR-003**: Os candidatos MUST ser os 30 artigos que a densa do R3 entrega pelo pequeno→grande, a partir dos vetores guardados do R1, sem chamar o embedding. O reranker só muda a ordem: os mesmos 30 entram, e a entrega de 2.000, 4.000 e 8.000 caracteres segue a nova ordem.
- **FR-004**: A rodada sem reranker MUST reproduzir o ponto de partida (0,754 e 0,939; MRR 0,936; nDCG@10 0,564), e servir de referência de todas as comparações.
- **FR-005**: As notas do reranker MUST ser guardadas por modelo, leitura, pergunta e candidato, para que repetir a rodada ou mudar só a entrega não chame o modelo de novo.
- **FR-006**: O R4 SHOULD medir também, se couberem no timebox e no orçamento:
  - um reranker de *late interaction* (ColBERT), aberto, para ver onde ele fica entre a densa e o *cross-encoder*;
  - o reranker sobre mais candidatos (por exemplo, os 50 primeiros artigos), para ver se a ordem melhora quando há mais de onde escolher.

**Rodadas e medidas**
- **FR-007**: Cada rodada MUST registrar, além do que o R3 registra, o reranker (modelo, versão, aberto ou comercial), a leitura, quantos candidatos foram cortados, a latência do reranker por pergunta (p50 e p95) e o custo.
- **FR-008**: As métricas MUST ser as do R3: recall em k = 5, 10 e 30, MRR, nDCG@10, o recall com 2.000, 4.000 e 8.000 caracteres, o texto entregue e as sanções, por tipo de pergunta.
- **FR-009**: A comparação de duas rodadas MUST ser a do R3: teste do sinal e bootstrap pareado no recall com 2.000 caracteres, com o de 4.000, o MRR e o nDCG@10 ao lado.
- **FR-010**: O resultado MUST dizer, para os gêmeos de texto idêntico que custaram recall no S1 (par-07, cc-10 e vs-03), em que posição o essencial ficou em cada leitura.

**Operação, orçamento e segredos**
- **FR-011**: O gasto do R4 MUST ficar abaixo de US$ 0,50 e entrar no orçamento da trilha (`orcamento.json`), que não pode passar de US$ 2,00. Antes da primeira chamada paga, o plano estima o custo de cada rodada comercial, e quem estuda aprova.
- **FR-012**: O modelo aberto MUST rodar na máquina, sem serviço gerenciado. Os comerciais são chamados só durante a medição, e nada fica ligado no fim.
- **FR-013**: A chave de API MUST ficar no `.env` da raiz do laboratório, fora do repositório, dos argumentos, das rodadas, dos prompts e das mensagens de erro (Constituição IX).
- **FR-014**: Os testes automatizados MUST rodar sem rede e sem carregar modelo real, com o reranker atrás de uma interface que os testes substituem, e as respostas das APIs simuladas (Constituição IV).

**Resultados**
- **FR-015**: O `RESULTS.md` MUST responder a cada item da hipótese de quem estuda com o veredito e o número, trazer as limitações e dizer o que cada reranker pediria no produto.
- **FR-016**: O `docs/trilha-rag.md` MUST ser atualizado com os números do R4, a escolha para os passos seguintes, com o motivo, e a discussão do R5 aberta.
- **FR-017**: O resumo da trilha (`docs/dados/trilha-rag.json`) MUST ganhar o passo R4, com as rodadas de referência e a hipótese conferida.

### Key Entities

- **Reranker:** o modelo, a versão, aberto ou comercial, o limite de texto e o preço.
- **Leitura:** o que o reranker lê de cada candidato (dispositivo achado ou artigo entregue) e a regra que leva a nota ao artigo.
- **Notas guardadas:** a nota de cada par (pergunta, candidato), por modelo e leitura, com o tempo de cada chamada.
- **Rodada com reranker:** a do R3, com o reranker, a leitura, os cortes, a latência do reranker e o custo.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Os rerankers são medidos sobre os mesmos 30 candidatos das 59 perguntas com essenciais do conjunto aprovado, na mesma versão do corpus do R0, com o recall@30 igual ao da densa.
- **SC-002**: A rodada sem reranker reproduz o ponto de partida até a terceira casa decimal: 0,754 e 0,939 de recall, 0,936 de MRR e 0,564 de nDCG@10.
- **SC-003**: Repetir uma rodada a partir das notas guardadas dá as mesmas métricas até a terceira casa decimal, sem chamar o modelo.
- **SC-004**: O R4 gasta menos de US$ 0,50, e o total da trilha fica abaixo de US$ 2,00.
- **SC-005**: A comparação de qualquer rodada com a densa sai em menos de 1 minuto, a partir das rodadas guardadas.
- **SC-006**: O `RESULTS.md` dá o veredito de cada item da hipótese com o número que o decide.
- **SC-007**: Nenhum teste automatizado chama a rede ou carrega um modelo real.
- **SC-008**: Ao fim do R4, nenhum processo ou contêiner do experimento fica ligado.

## Assumptions

- **Conjunto e corpus:** os do R0, sem mudança: 69 perguntas aprovadas (versão 1), 59 com essenciais, e o corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`, com 1.910 dispositivos com texto em 364 artigos.
- **Ponto de partida:** a densa do R3 com o pequeno→grande do R2, com recall@30 de 1,000, recall de 0,754 com 2.000 caracteres e 0,939 com 4.000, MRR de 0,936 e nDCG@10 de 0,564.
- **Candidatos pela busca exata em memória:** o S1 mostrou que o pgvector escolhido (HNSW, `ef_search` 100) devolve o mesmo recall da busca exata em NumPy. O R4 tira os candidatos da busca exata, para não depender de contêiner ligado e não misturar a variação do grafo com a do reranker; o banco não muda o que o reranker recebe.
- **Medida principal:** o recall com 2.000 caracteres, como no R3 e no S1, com o MRR e o nDCG@10 ao lado; o de 4.000 continua para comparar com o R2.
- **Ambiente:** a máquina de quem estuda (8 GB), sem GPU. O modelo aberto roda em CPU; o comercial é chamado pela API do provedor, com a chave do `.env`.
- **Custo esperado:** só os comerciais, estimados no plano antes de medir. O orçamento da trilha tem US$ 1,74 livres.
- **Só a busca:** o R4 não roda o redator nem o juiz, como do R1 ao S1.
- **Fora de escopo:** mudar o modelo de embedding (R1), a divisão (R2), a busca (R3), o banco (S1), a pergunta (R5) ou o contexto do trecho (R6); usar um LLM generalista como reranker (fica como ideia para depois); ajustar o modelo no conjunto.
