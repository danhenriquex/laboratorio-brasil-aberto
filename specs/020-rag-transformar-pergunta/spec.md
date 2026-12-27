# Feature Specification: R5 — Transformar a pergunta na trilha de RAG

**Feature Branch**: `020-rag-transformar-pergunta`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "R5 da trilha de RAG (docs/trilha-rag.md), transformar a pergunta (reescrita, múltiplas consultas e HyDE), conforme a hipótese registrada. Manter fixos o Gemini Embedding 2 do R1, o pequeno→grande do R2, a busca densa do R3, o banco do S1 e a Voyage lendo o artigo do R4. Medir cada técnica sem reranker, com o reranker lendo a pergunta original e com o reranker lendo a pergunta transformada, com o recall com 2.000 caracteres, o MRR, o nDCG@10, a latência e o custo da chamada a mais."

**Pergunta do experimento**: transformar a pergunta antes de buscar ainda melhora a entrega, agora que todos os essenciais já estão nos 30 primeiros e o reranker já reordena? Qual técnica, em quais tipos de pergunta, e o reranker deve ler a pergunta original ou a transformada? Sem reranker, quanto a transformação segura? A chamada a mais se paga? A hipótese de quem estuda se confirma?

**A hipótese de quem estuda** (registrada em `docs/trilha-rag.md` antes da medição):
- **com o reranker lendo a pergunta original:** a transformação não muda o resultado; o recall com 2.000 caracteres fica a menos de 0,01 de 0,842 em qualquer técnica;
- **com o reranker lendo a pergunta transformada:** a reescrita empata (a menos de 0,02 de 0,842, sem passar do acaso) e o HyDE perde de 0,02 a 0,05; as literais (1,000) não sobem e podem cair;
- **sem reranker:** as múltiplas consultas sobem de +0,03 a +0,06 sobre 0,754 e passam do acaso, com o ganho na paráfrase e no caso concreto; o HyDE vem em segundo, e a reescrita sozinha ganha pouco;
- **custo e tempo:** a chamada a mais custa menos de US$ 0,30 por mil perguntas e acrescenta de 1 a 2 s por pergunta (p50);
- **critério para o produto:** só vale se passar de +0,03 sobre a configuração de hoje e do acaso; se o ganho aparecer só sem reranker, a transformação vira reforço do modo degradado.

**Timebox**: 2 sessões curtas. Se o prazo apertar, saem primeiro as variantes opcionais (FR-007). O corte fica registrado no `RESULTS.md`.

**Natureza**: experimento de medição para estudo. Usa o conjunto, o corpus e o medidor do R0, os vetores dos trechos guardados do R1, a entrega do R2, a busca densa do R3 e as notas guardadas do R4 (`experiments/python/rag-trilha`), sem mudar as perguntas aprovadas. Só muda o texto que vai para a busca e, numa das formas, o que o reranker lê. O gasto fica dentro do orçamento da trilha, e cada chamada paga só acontece depois da aprovação de quem estuda.

## User Scenarios & Testing *(mandatory)*

O ator é quem estuda RAG no laboratório: a pessoa que registrou a hipótese do R5 e decide o que vai para o produto.

### User Story 1 - A transformação sem reranker (Priority: P1)

Como quem estuda, quero transformar cada pergunta com as três técnicas, buscar na densa com o texto transformado e comparar com a densa da pergunta original, para saber quanto a transformação sozinha muda a busca e em quais tipos de pergunta.

**Why this priority**: é o efeito isolado da técnica, sem o reranker por cima, e é o que vale quando o reranker do produto cai e a busca volta para a ordem da densa.

**Independent Test**: gerar e guardar as transformações das 59 perguntas, vetorizar o texto transformado, rodar a densa com cada técnica e comparar com a densa original: o recall com 2.000 e 4.000 caracteres, o recall@30, o MRR e o nDCG@10, por tipo e pergunta a pergunta, com o teste do sinal e o bootstrap pareado.

**Acceptance Scenarios**:

1. **Given** a densa com a pergunta original, **When** a rodada roda sem transformação nem reranker, **Then** ela reproduz o ponto de partida da densa: recall de 0,754 com 2.000 caracteres e 0,939 com 4.000, MRR de 0,936 e nDCG@10 de 0,564.
2. **Given** uma pergunta e uma técnica, **When** a transformação é gerada, **Then** ela é guardada com o modelo, a versão do prompt, o texto gerado, os tokens, o custo e o tempo da chamada, e a rodada só lê o que foi guardado.
3. **Given** a reescrita ou o HyDE, **When** a busca roda, **Then** ela usa o vetor do texto transformado no lugar do vetor da pergunta, e o resto da busca (pequeno→grande, 30 candidatos, entrega por caracteres) não muda.
4. **Given** as múltiplas consultas, **When** a busca roda, **Then** a pergunta original e cada versão gerada fazem a sua busca densa, e as listas são fundidas pela RRF com o k do R3, antes de levar ao artigo.
5. **Given** uma técnica, **When** a rodada termina, **Then** ela registra o recall@30, porque aqui, ao contrário do R4, a transformação pode trazer ou tirar candidatos dos 30.

---

### User Story 2 - A transformação com o reranker, e o que ele lê (Priority: P1)

Como quem estuda, quero levar os 30 candidatos de cada técnica ao reranker do R4, uma vez com a pergunta original e uma vez com a pergunta transformada, e comparar com a configuração de hoje, para saber se a transformação ainda acrescenta alguma coisa e quanto custa.

**Why this priority**: é a pergunta de produto do R5. A configuração de hoje já está em 0,842; a transformação só entra se passar dela.

**Independent Test**: as rodadas de cada técnica com as duas leituras do reranker, comparadas com a Voyage lendo o artigo do R4 (0,842); a latência e o custo da transformação, ao lado dos do reranker.

**Acceptance Scenarios**:

1. **Given** a Voyage lendo o artigo sobre a densa original, **When** a rodada roda a partir das notas guardadas do R4, **Then** ela reproduz a configuração de hoje: recall de 0,842 com 2.000 caracteres e 0,982 com 4.000, MRR de 0,983 e nDCG@10 de 0,609, sem chamar o reranker.
2. **Given** o reranker lendo a pergunta original, **When** um candidato já tem nota guardada para a pergunta, **Then** a rodada reaproveita a nota e só chama o reranker para os candidatos novos.
3. **Given** o reranker lendo a pergunta transformada, **When** a técnica é a reescrita ou o HyDE, **Then** o reranker lê o texto transformado no lugar da pergunta, e as notas são guardadas à parte, por técnica.
4. **Given** o reranker lendo a pergunta transformada nas múltiplas consultas, **When** o reranker dá as notas, **Then** cada candidato recebe a nota de cada versão, e a nota dele é a maior; a rodada registra a regra.
5. **Given** uma técnica, **When** a rodada termina, **Then** ela registra a latência da transformação por pergunta (p50 e p95), o custo por mil perguntas da transformação, o do embedding do texto transformado e o do reranker, separados e somados.

---

### User Story 3 - Hipótese conferida e o que vai para o produto (Priority: P2)

Como quem estuda, quero que o resultado responda, item a item, à hipótese que registrei, e diga se alguma transformação entra na busca, em que caminho (o normal ou o degradado) e com que leitura, para fechar o R5.

**Why this priority**: é o método da trilha. A hipótese só ensina se for conferida com número.

**Independent Test**: ler no `RESULTS.md` cada item da hipótese com o veredito e o número, e uma tabela com o recall, o MRR, o nDCG@10, a latência e o custo de cada técnica em cada forma.

**Acceptance Scenarios**:

1. **Given** as rodadas de todas as técnicas, **When** o `RESULTS.md` é escrito, **Then** cada item da hipótese tem o veredito e o número.
2. **Given** as técnicas medidas, **When** o resultado é escrito, **Then** ele diz o que cada uma pediria no produto (a chamada a mais ao modelo, o tempo acrescentado antes da busca, o custo por mil perguntas e o que acontece se o modelo cair) e se ela vale no caminho normal, no degradado ou em nenhum.
3. **Given** o R5 fechado, **When** a trilha é retomada, **Then** o `docs/trilha-rag.md` traz os números, a escolha para os passos seguintes (com transformação ou sem), com o motivo, e abre a discussão do R6; o resumo da trilha e a página ganham o passo R5.

---

### Edge Cases

- **A transformação não pode ver o gabarito.** O prompt recebe só a pergunta; nada dos essenciais, do tipo da pergunta ou do corpus entra nele.
- **Prompt escrito antes de medir.** As instruções de cada técnica ficam fixas, com versão, antes da primeira rodada; não são ajustadas olhando o resultado do conjunto. Uma correção (por exemplo, o modelo responder fora do formato) vira versão nova e refaz todas as transformações da técnica.
- **Resposta fora do formato.** Nas múltiplas consultas, se o modelo não devolver as versões pedidas, a transformação da pergunta é refeita uma vez; se falhar de novo, a pergunta usa a original e a rodada conta quantas caíram nisso.
- **Pergunta fora do escopo.** As perguntas sem essenciais continuam fora das métricas de busca, como desde o R0, e não são transformadas.
- **Literais.** A reescrita e o HyDE podem trocar o termo exato da lei por um sinônimo; o resultado diz, nas literais, se algum essencial caiu.
- **Candidatos novos no reranker.** Se a transformação traz um artigo que não estava nos 30 da densa original, a nota dele é calculada e guardada; a estimativa de custo conta só os pares novos.
- **Provedor fora do ar ou com erro.** Uma chamada que falha é repetida com espera, como no R4; se continuar falhando, a transformação para sem gravar a pergunta como feita, e o gasto até ali fica no orçamento.
- **Modelo indisponível no provedor.** Se o modelo escolhido no plano não estiver disponível, o plano registra a troca antes de medir.
- **Teto do orçamento.** Se a estimativa de uma etapa passar do que resta no teto do R5, ela não roda.

## Requirements *(mandatory)*

### Functional Requirements

**Transformações**
- **FR-001**: O R5 MUST medir três técnicas sobre as 59 perguntas com essenciais: a reescrita (uma versão da pergunta com termos mais próximos dos da lei), as múltiplas consultas (três versões, fundidas pela RRF com a pergunta original) e o HyDE (uma resposta hipotética, escrita como trecho de lei, cujo vetor substitui o da pergunta).
- **FR-002**: As transformações MUST ser geradas por um único modelo de linguagem barato, escolhido no plano com a versão e o preço conferidos na data, com temperatura 0; modelos Qwen ficam de fora. Cada técnica tem um prompt com versão, escrito antes de medir.
- **FR-003**: As transformações MUST ser guardadas por técnica, versão do prompt e pergunta, com o modelo, o texto, os tokens, o custo e o tempo, para que repetir a rodada não chame o modelo de novo. Os vetores do texto transformado são guardados da mesma forma.

**Busca e reranker**
- **FR-004**: A busca MUST ser a densa do R3 com o pequeno→grande do R2, sobre os vetores guardados dos trechos do R1, mudando só o vetor da consulta (e, nas múltiplas consultas, a fusão pela RRF). A entrega de 2.000, 4.000 e 8.000 caracteres segue a nova ordem.
- **FR-005**: Cada técnica MUST ser medida em três formas: sem reranker; com a Voyage lendo o artigo e a pergunta original; e com a Voyage lendo o artigo e a pergunta transformada (nas múltiplas consultas, a maior nota entre as versões).
- **FR-006**: As rodadas de referência MUST reproduzir o ponto de partida: a densa original (0,754 e 0,939; MRR 0,936; nDCG@10 0,564) e a Voyage lendo o artigo do R4 (0,842 e 0,982; MRR 0,983; nDCG@10 0,609), a partir das notas guardadas.
- **FR-007**: O R5 SHOULD medir também, se couberem no timebox e no orçamento:
  - as múltiplas consultas com o HyDE como uma das versões, para ver se as duas técnicas somam;
  - a transformação com um segundo modelo de linguagem, para ver se o resultado depende do modelo que transforma.

**Rodadas e medidas**
- **FR-008**: Cada rodada MUST registrar, além do que o R4 registra, a técnica, a versão do prompt, o modelo que transformou, quantas perguntas caíram na original por erro de formato, a latência da transformação por pergunta (p50 e p95) e o custo por mil perguntas da transformação, do embedding do texto transformado e do reranker.
- **FR-009**: As métricas MUST ser as do R4: recall em k = 5, 10 e 30, MRR, nDCG@10, o recall com 2.000, 4.000 e 8.000 caracteres, o texto entregue e as sanções, por tipo de pergunta.
- **FR-010**: A comparação de duas rodadas MUST ser a do R4: teste do sinal e bootstrap pareado no recall com 2.000 caracteres, com o de 4.000, o MRR e o nDCG@10 ao lado.

**Operação, orçamento e segredos**
- **FR-011**: O gasto do R5 MUST ficar abaixo de US$ 0,50 e entrar no orçamento da trilha (`orcamento.json`), que não pode passar de US$ 2,00. Antes da primeira chamada paga, o comando mostra a estimativa de cada etapa (transformação, embedding e reranker), e quem estuda aprova.
- **FR-012**: Os modelos são chamados só durante a medição, e nada fica ligado no fim.
- **FR-013**: A chave de API MUST ficar no `.env` da raiz do laboratório, fora do repositório, dos argumentos, das transformações guardadas, das rodadas, dos prompts e das mensagens de erro (Constituição IX).
- **FR-014**: Os testes automatizados MUST rodar sem rede, com o modelo de linguagem, o embedding e o reranker atrás de interfaces que os testes substituem, e as respostas das APIs simuladas (Constituição IV).

**Resultados**
- **FR-015**: O `RESULTS.md` MUST responder a cada item da hipótese de quem estuda com o veredito e o número, trazer as limitações e dizer o que cada técnica pediria no produto e em que caminho ela valeria.
- **FR-016**: O `docs/trilha-rag.md` MUST ser atualizado com os números do R5, a escolha para os passos seguintes, com o motivo, e a discussão do R6 aberta.
- **FR-017**: O resumo da trilha (`docs/dados/trilha-rag.json`) e a página (`docs/painel/trilha-rag.html`) MUST ganhar o passo R5, com as rodadas de referência e a hipótese conferida.

### Key Entities

- **Técnica:** reescrita, múltiplas consultas ou HyDE, com o prompt e a versão dele.
- **Transformação guardada:** o texto gerado para uma pergunta por uma técnica, com o modelo, os tokens, o custo e o tempo, e o vetor dele.
- **Forma de leitura do reranker:** sem reranker, pergunta original ou pergunta transformada, com a regra das múltiplas consultas.
- **Rodada com transformação:** a do R4, com a técnica, a forma de leitura, as quedas para a original, a latência e o custo de cada etapa.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: As três técnicas são medidas nas 59 perguntas com essenciais do conjunto aprovado, na mesma versão do corpus do R0, nas três formas.
- **SC-002**: As rodadas de referência reproduzem o ponto de partida até a terceira casa decimal: a densa (0,754, 0,939, 0,936, 0,564) e a Voyage lendo o artigo (0,842, 0,982, 0,983, 0,609).
- **SC-003**: Repetir uma rodada a partir das transformações, dos vetores e das notas guardadas dá as mesmas métricas até a terceira casa decimal, sem chamar nenhum modelo.
- **SC-004**: O R5 gasta menos de US$ 0,50, e o total da trilha fica abaixo de US$ 2,00.
- **SC-005**: A comparação de qualquer rodada com o ponto de partida sai em menos de 1 minuto, a partir das rodadas guardadas.
- **SC-006**: O `RESULTS.md` dá o veredito de cada item da hipótese com o número que o decide.
- **SC-007**: Nenhum teste automatizado chama a rede ou carrega um modelo real.
- **SC-008**: Ao fim do R5, nenhum processo ou contêiner do experimento fica ligado.

## Assumptions

- **Conjunto e corpus:** os do R0, sem mudança: 69 perguntas aprovadas (versão 1), 59 com essenciais, e o corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`, com 1.910 dispositivos com texto em 364 artigos.
- **Ponto de partida:** a densa do R3 com o pequeno→grande do R2 (recall@30 de 1,000; 0,754 com 2.000 caracteres e 0,939 com 4.000; MRR 0,936; nDCG@10 0,564) e, por cima, a Voyage lendo o artigo do R4 (0,842 e 0,982; MRR 0,983; nDCG@10 0,609).
- **Candidatos pela busca exata em memória:** como no R4, para não depender de contêiner ligado nem misturar a variação do grafo com a da transformação.
- **Modelo que transforma:** a proposta é o `google/gemini-3.5-flash-lite`, já usado como juiz no laboratório, pelo OpenRouter; o plano confere a versão e o preço.
- **Medida principal:** o recall com 2.000 caracteres, como no R3 e no R4, com o MRR e o nDCG@10 ao lado; o recall@30 volta a importar, porque a transformação pode mudar os candidatos.
- **Ambiente:** a máquina de quem estuda (8 GB), sem GPU; todos os modelos são chamados por API, com a chave do `.env`.
- **Custo esperado:** a transformação, o embedding do texto transformado e o reranker dos pares novos, estimados antes de cada etapa. O orçamento da trilha tem US$ 1,63 livres.
- **Só a busca:** o R5 não roda o redator nem o juiz, como do R1 ao R4.
- **Fora de escopo:** mudar o embedding (R1), a divisão (R2), a busca (R3), o banco (S1) ou o reranker (R4); o contexto no trecho (R6); transformar a pergunta com o histórico da conversa; ajustar o prompt no conjunto.
