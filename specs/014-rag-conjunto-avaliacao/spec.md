# Feature Specification: R0 — Conjunto de avaliação e medição da trilha de RAG

**Feature Branch**: `014-rag-conjunto-avaliacao`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description: "R0 da trilha de RAG (docs/trilha-rag.md): o conjunto de avaliação e a medição, conforme a conclusão registrada no documento em 2026-12-23. Corpus: o CTB do E10. Conjunto variado de cerca de 60 perguntas, 10 de cada tipo (literal, paráfrase leiga, várias normas, fora do escopo, caso concreto, vários saltos), mais grupos de variação em que um fato muda e os dispositivos essenciais mudam com ele. Relevância em três níveis condicionada aos fatos da pergunta (essencial, relacionado, não se aplica). Métrica principal da busca: recall dos essenciais no k largo; ordem pelo nDCG com os níveis. Na resposta: fidelidade, citação certa, citar o que não se aplica conta como erro, e três comportamentos esperados (responder, citar e delimitar, não encontrei). Resultados por tipo e comparação pergunta a pergunta. Ponto de partida medido com a configuração mais simples."

**Pergunta do experimento**: como medir, de forma repetível e comparável entre rodadas, se uma configuração de RAG acha os dispositivos do CTB que importam para cada pergunta e se a resposta é fiel, cita certo e se abstém quando deve? E quanto a configuração mais simples consegue, como ponto de partida para os passos R1 a R9?

**Timebox**: 4 sessões curtas. Se o prazo apertar, a medição automática da resposta (US3) sai primeiro: a resposta do ponto de partida é conferida por quem estuda numa amostra, e o juiz automático passa para o R1. O corte fica registrado no `RESULTS.md`.

**Natureza**: experimento de medição para estudo. Não cria serviço nem contrato: o que ele entrega é o conjunto de avaliação versionado, um medidor que roda qualquer configuração sobre esse conjunto e os números do ponto de partida. Tudo roda na máquina local. O que pode ir para o produto são o conjunto e o método (ADR 0004), e não o código.

## User Scenarios & Testing *(mandatory)*

O ator é quem estuda RAG no laboratório: a mesma pessoa que escreve as hipóteses de cada passo da trilha, roda as rodadas e decide o que vai para o produto. Ela precisa de uma régua fixa para comparar técnicas sem confundir ruído com melhoria.

### User Story 1 - Conjunto de avaliação conferido (Priority: P1)

Como quem estuda, quero um conjunto de perguntas sobre o CTB em que cada pergunta diz o comportamento esperado e, para cada dispositivo que importa, se ele é essencial, relacionado ou não se aplica, conferido contra a versão do corpus, para que toda rodada da trilha seja medida contra as mesmas respostas certas.

**Why this priority**: sem o conjunto, nenhum passo da trilha é comparável. É a base de todo o resto.

**Independent Test**: abrir o conjunto e conferir: quantas perguntas há de cada tipo, quantos grupos de variação existem, se todo dispositivo marcado existe na versão do corpus e se cada pergunta foi aprovada por quem estuda, com data.

**Acceptance Scenarios**:

1. **Given** o conjunto pronto, **When** as perguntas são contadas por tipo, **Then** há pelo menos 10 perguntas de cada um dos seis tipos (literal, paráfrase leiga, várias normas, fora do escopo, caso concreto e vários saltos).
2. **Given** o conjunto pronto, **When** os grupos de variação são listados, **Then** há pelo menos 3 grupos, e em cada um as perguntas diferem por um fato e têm conjuntos de essenciais diferentes entre si.
3. **Given** uma pergunta marcada, **When** cada dispositivo marcado é procurado na versão do corpus, **Then** todos existem, e um identificador que não existe impede o conjunto de ser usado, com a pergunta e o identificador apontados.
4. **Given** uma pergunta dos tipos fora do escopo ou caso concreto, **When** o comportamento esperado é lido, **Then** é "não encontrei" ou "citar e delimitar", e nunca "responder".
5. **Given** o conjunto pronto, **When** a aprovação é conferida, **Then** toda pergunta tem a marca de quem a conferiu e a data, e nenhuma pergunta sem aprovação entra numa rodada.

---

### User Story 2 - Medição da busca, por tipo e pergunta a pergunta (Priority: P1)

Como quem estuda, quero rodar uma configuração de busca sobre o conjunto e receber o recall dos essenciais, o MRR e o nDCG com os níveis, no total e por tipo de pergunta, com o resultado de cada pergunta guardado, e comparar duas rodadas pergunta a pergunta, para saber se uma técnica melhorou de fato ou se a diferença é ruído.

**Why this priority**: é a medição que todos os passos R1 a R6 usam. Sem ela, o conjunto é só uma lista.

**Independent Test**: rodar a mesma configuração duas vezes e conferir que os números batem; rodar duas configurações diferentes e ler a comparação pergunta a pergunta.

**Acceptance Scenarios**:

1. **Given** uma configuração de busca e o conjunto, **When** a rodada termina, **Then** ficam registrados, no total e por tipo, o recall dos essenciais em k = 5, 10 e 30, o MRR e o nDCG@10, além da latência p50 e p95 da busca.
2. **Given** a mesma configuração e a mesma versão do corpus, **When** a rodada é repetida, **Then** as métricas da busca são as mesmas.
3. **Given** duas rodadas, **When** são comparadas, **Then** a comparação mostra, por tipo, em quantas perguntas a segunda ganhou, perdeu e empatou no recall dos essenciais, e lista as perguntas que mudaram.
4. **Given** uma pergunta sem essenciais (fora do escopo), **When** a rodada é medida, **Then** ela fica de fora das métricas de busca, com o motivo registrado, e conta só na medição da resposta.
5. **Given** um grupo de variação, **When** a rodada é medida, **Then** o resultado diz se a busca devolveu os essenciais de cada variação ou os mesmos dispositivos para todas.

---

### User Story 3 - Medição da resposta (Priority: P2)

Como quem estuda, quero que cada resposta gerada numa rodada seja medida pela fidelidade aos trechos recuperados, pela citação certa (norma, dispositivo e vigência), pela citação de algo que não se aplica e pelo comportamento esperado (responder, citar e delimitar, ou não encontrei), para saber se a resposta melhora junto com a busca.

**Why this priority**: a busca boa não garante resposta boa, mas os passos R1 a R3 mexem só na busca. A medição da resposta é indispensável a partir do R4 e do R7, e pode ser feita por amostra no ponto de partida.

**Independent Test**: rodar a medição da resposta sobre as respostas de uma rodada e comparar o julgamento automático com o de quem estuda, numa amostra.

**Acceptance Scenarios**:

1. **Given** as respostas de uma rodada, **When** são medidas, **Then** cada uma recebe:
   - se é fiel aos trechos;
   - se as citações existem e dizem aquilo;
   - se citou algum dispositivo marcado como "não se aplica";
   - se seguiu o comportamento esperado.
2. **Given** uma pergunta de caso concreto, **When** a resposta é medida, **Then** conta como acerto só se:
   - cita os dispositivos;
   - diz que não avalia o caso;
   - indica quem pode avaliá-lo;
   - não afirma nada sobre a pessoa.
3. **Given** uma resposta com "você deve", "recomenda-se" ou outra expressão de conselho, **When** é medida, **Then** conta como erro de comportamento (Constituição VIII, como no E10).
4. **Given** uma amostra de pelo menos 20 respostas julgadas também por quem estuda, **When** os dois julgamentos são comparados, **Then** a concordância fica registrada. Abaixo do mínimo, o julgamento automático não é usado para decidir nada até ser ajustado.

---

### User Story 4 - Ponto de partida medido (Priority: P2)

Como quem estuda, quero a configuração mais simples medida no conjunto, com uma busca só por significado, um trecho por dispositivo e nenhum refinamento, para que cada passo seguinte da trilha seja comparado contra ela.

**Why this priority**: o ponto de partida dá sentido aos números do R1 em diante. Ele depende do conjunto (US1) e da medição (US2).

**Independent Test**: ler no `RESULTS.md` as métricas do ponto de partida por tipo, o custo da rodada e a configuração exata usada.

**Acceptance Scenarios**:

1. **Given** o conjunto e o medidor prontos, **When** o ponto de partida é rodado, **Then** o `RESULTS.md` traz:
   - todas as métricas da busca, por tipo;
   - a medição da resposta (automática ou por amostra, conforme o corte);
   - a latência e o custo da rodada;
   - a configuração e a versão do corpus.
2. **Given** o ponto de partida medido, **When** a trilha é retomada, **Then** o `docs/trilha-rag.md` registra os números dele e abre a discussão da hipótese do R1.

### Edge Cases

- **Dispositivo revogado ou vetado.** Ele pode ser essencial, como numa pergunta sobre o que mudou. A resposta certa o cita com o estado ("revogado pela Lei nº ...") e não como texto em vigor.
- **Versão nova do corpus.** O conjunto vale para a versão em que foi conferido. Com outra versão, o medidor recusa a rodada até o conjunto ser conferido de novo.
- **Pergunta em que todo dispositivo marcado é "não se aplica".** Ela não tem essencial e é tratada como fora do escopo na busca.
- **Empate de pontuação na busca.** A ordem entre itens empatados precisa ser estável, ou a rodada deixa de ser repetível.
- **Rodada interrompida** (o modelo fora do ar, falta de cota). A rodada fica marcada como incompleta e não produz métricas parciais que possam ser lidas como resultado.
- **A mesma pergunta em dois tipos** (literal e várias normas, por exemplo). Cada pergunta tem um tipo só, o mais próximo da intenção; a escolha é revista na aprovação.
- **As orientações da PRF e do Ministério dos Transportes.** Elas não fazem parte do corpus do R0 (ver Assumptions); uma pergunta que só elas responderiam vai para fora do escopo.

## Requirements *(mandatory)*

### Functional Requirements

**Conjunto de avaliação**
- **FR-001**: O conjunto MUST ter pelo menos 60 perguntas, com pelo menos 10 de cada um dos seis tipos: literal, paráfrase leiga, várias normas, fora do escopo, caso concreto e vários saltos.
- **FR-002**: O conjunto MUST ter pelo menos 3 grupos de variação, cada um com perguntas que diferem por um fato (por exemplo, sem vítima, com vítima, com bebida) e conjuntos de essenciais diferentes.
- **FR-003**: Cada pergunta MUST ter um tipo, um comportamento esperado (responder, citar e delimitar, ou não encontrei) e, para cada dispositivo que importa, um nível: essencial, relacionado ou não se aplica.
- **FR-004**: Os dispositivos MUST ser identificados pelo id LexML do E10 e valer para uma versão declarada do corpus.
- **FR-005**: O conjunto MUST ser recusado inteiro, apontando a pergunta e o identificador, se algum dispositivo marcado não existir na versão do corpus.
- **FR-006**: Cada pergunta MUST registrar quem a conferiu e quando. Pergunta não aprovada não entra em rodada.
- **FR-007**: O conjunto MUST ser versionado no repositório, com as mudanças rastreáveis entre rodadas.
- **FR-008**: As perguntas MUST ser fictícias e não conter dado pessoal (Constituição VII).

**Medição da busca**
- **FR-009**: Uma rodada MUST medir, no total e por tipo, o recall dos essenciais em k = 5, 10 e 30, o MRR e o nDCG@10 com ganho igual ao nível (2, 1 e 0).
- **FR-010**: Uma rodada MUST guardar o resultado de cada pergunta (o que voltou, em que ordem e com que nível), para comparações futuras sem rodar de novo.
- **FR-011**: A comparação de duas rodadas MUST mostrar, por tipo, quantas perguntas ganharam, perderam e empataram no recall dos essenciais, e listar as que mudaram.
- **FR-012**: Perguntas sem essenciais MUST ficar de fora das métricas de busca, com o motivo registrado.
- **FR-013**: Para cada grupo de variação, a rodada MUST registrar se a busca devolveu os essenciais de cada variação.
- **FR-014**: Cada rodada MUST registrar a configuração completa, a versão do corpus, a data, a latência p50 e p95 da busca e o custo.

**Medição da resposta**
- **FR-015**: Cada resposta MUST ser medida em quatro pontos: fidelidade aos trechos recuperados; citações que existem e dizem o citado; citação de algum dispositivo "não se aplica" (que conta como erro); e o comportamento esperado.
- **FR-016**: No comportamento "citar e delimitar", o acerto MUST exigir quatro coisas: cita os dispositivos, diz que não avalia o caso, indica quem pode avaliá-lo e não afirma nada sobre a pessoa.
- **FR-017**: Uma resposta com expressão de conselho ao caso ("você deve", "recomenda-se" e as demais da lista do E10) MUST contar como erro de comportamento.
- **FR-018**: O julgamento automático das respostas MUST ser comparado com o de quem estuda numa amostra de pelo menos 20 respostas, e a concordância MUST ficar registrada antes de o julgamento ser usado numa decisão.

**Rodadas e resultados**
- **FR-019**: Uma rodada interrompida MUST ficar marcada como incompleta, sem métricas parciais.
- **FR-020**: Os testes automatizados MUST rodar sem rede, com respostas gravadas ou simuladas dos modelos (Constituição IV). As rodadas de medição chamam modelos de verdade, fora da suíte de testes, e registram a data.
- **FR-021**: Chaves de acesso a modelos MUST ficar fora do repositório (Constituição IX).
- **FR-022**: O ponto de partida MUST ser medido com uma busca só por significado, um trecho por dispositivo e nenhum refinamento (sem reranker, sem transformar a pergunta, sem contexto extra).
- **FR-023**: O `RESULTS.md` MUST trazer as métricas do ponto de partida por tipo, o custo e a latência, o método e as limitações. O `docs/trilha-rag.md` MUST ser atualizado com os números e a próxima discussão.

### Key Entities

- **Pergunta:** texto, tipo, comportamento esperado, grupo de variação (se houver), quem conferiu e quando.
- **Marcação:** para uma pergunta, um dispositivo (id LexML) e o nível dele: essencial, relacionado ou não se aplica.
- **Grupo de variação:** perguntas que diferem por um fato declarado, cada uma com os seus essenciais.
- **Versão do corpus:** o identificador da compilação do CTB em que o conjunto foi conferido.
- **Configuração:** tudo o que define como a busca e a resposta são feitas numa rodada.
- **Rodada:** uma configuração aplicada ao conjunto numa data, com o estado (completa ou incompleta), as métricas e o resultado de cada pergunta.
- **Comparação:** duas rodadas lado a lado, pergunta a pergunta e por tipo.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: O conjunto tem pelo menos 60 perguntas aprovadas, pelo menos 10 de cada tipo, e pelo menos 3 grupos de variação.
- **SC-002**: 100% dos dispositivos marcados existem na versão do corpus, conferidos automaticamente antes de cada rodada.
- **SC-003**: Repetir a rodada do ponto de partida dá as mesmas métricas de busca, até a terceira casa decimal.
- **SC-004**: Uma rodada de busca sobre o conjunto inteiro termina em menos de 10 minutos na máquina local, sem contar a indexação do corpus.
- **SC-005**: A comparação entre duas rodadas sai em menos de 1 minuto, a partir dos resultados guardados, sem chamar nenhum modelo.
- **SC-006**: O julgamento automático das respostas concorda com o de quem estuda em pelo menos 85% de uma amostra de 20 respostas. Abaixo disso, a concordância fica registrada, e a resposta do ponto de partida é medida só por quem estuda.
- **SC-007**: O ponto de partida está no `RESULTS.md` com o recall dos essenciais em k = 5, 10 e 30, o MRR e o nDCG@10 por tipo, a medição da resposta, a latência p95 e o custo da rodada.
- **SC-008**: Nenhum teste automatizado chama um modelo ou uma fonte de verdade.

## Assumptions

- **Corpus:** o CTB na versão da compilação usada no E10 (normas.leg.br, versão `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`), com os 2.453 dispositivos lidos pelo leitor do E10. A forma de obter e guardar a cópia fica para o plano.
- **Orientações fora do corpus:** os textos da PRF e do Ministério dos Transportes ficam fora do corpus do R0, para que o conjunto meça só o texto da lei. Eles podem entrar num passo posterior.
- **Quem escreve e quem confere:** o Claude propõe as perguntas e as marcações a partir do E10; quem estuda confere e aprova cada uma. A aprovação é o passo manual do experimento.
- **Ganho do nDCG:** igual ao nível (2, 1 e 0), e não 2^nível − 1, por ser mais fácil de ler. Fica fixo em todas as rodadas da trilha.
- **k:** 5, 10 e 30. O 30 é o "k largo" da busca, que alimenta o reranker no R4; o 5 e o 10 são o que costuma entrar no contexto do modelo.
- **Mínimo de concordância do juiz:** 85%, um ponto de partida comum em avaliação com juiz automático; a spec do R1 pode revê-lo com os números do R0.
- **Tamanho do conjunto:** 60 perguntas mostram diferenças grandes e escondem as pequenas. O conjunto cresce depois, onde o resultado ficar ambíguo, sem mudar as perguntas já aprovadas.
- **Fora de escopo:** escolher o melhor modelo de embedding (R1), a melhor divisão (R2) ou a melhor busca (R3). O R0 só mede o ponto de partida.
