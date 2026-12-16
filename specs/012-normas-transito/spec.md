# Feature Specification: E10 — Normas de trânsito: texto vigente, alterações e orientações oficiais

**Feature Branch**: `012-normas-transito`

**Created**: 2026-12-16

**Status**: Draft

**Input**: User description: "E10 do roteiro: normas de trânsito (Planalto e LexML). Responder a pergunta 4 do laboratório sobre texto legal: dada uma norma de trânsito (por exemplo o Código de Trânsito Brasileiro), mostrar o texto vigente de um dispositivo, a vigência e as alterações, sempre citando a norma, o dispositivo e a fonte, e dizendo "não encontrei" quando a fonte não cobrir. A primeira fase é a ficha das fontes em discovery/fichas/."

Decisões do usuário em 2026-12-16:
1. **Escopo:** consulta a dispositivo, um roteiro sobre acidente de trânsito com os dispositivos que tratam do tema e as orientações publicadas por órgãos públicos sobre o que fazer. As orientações são citadas e ficam separadas do texto da lei (Constituição VIII).
2. **Normas:** o Código de Trânsito Brasileiro (Lei nº 9.503/1997) e as leis que alteraram os artigos dele. As resoluções do Contran e as normas estaduais ficam fora, e o serviço diz "não encontrei" para elas.
3. **Alterações:** o texto vigente hoje e a lista das normas que alteraram o dispositivo, com a data. O texto numa data passada não é reconstruído.

**Pergunta do experimento**: a pergunta 4 do laboratório é "Sofri um acidente de trânsito: o que fazer e quais normas se aplicam?". O que é preciso para respondê-la só com fontes oficiais, citando em cada trecho a norma, o dispositivo, a vigência e a fonte, separando o texto da lei da orientação de um órgão e dizendo "não encontrei" quando a fonte não cobre? E o que as fontes de texto legal (Planalto e LexML) oferecem de fato: formato, estrutura, anotações de alteração e estabilidade?

**Timebox**: 4 sessões curtas. A primeira fase é a ficha das fontes. Se o prazo apertar, saem primeiro as orientações dos órgãos (US4): a pergunta continua respondida em parte pelo texto da lei e pelo roteiro. O corte fica registrado no `RESULTS.md`.

**Implementação**: um serviço próprio do laboratório, com contrato, como os anteriores. A tecnologia fica para o plano.

## User Scenarios & Testing *(mandatory)*

Os atores são a pessoa que pergunta (por exemplo, alguém que acabou de se envolver num acidente e quer saber quais regras existem) e o desenvolvedor, que opera o serviço e mais tarde usa as respostas como conjunto de avaliação do RAG. O serviço não aconselha ninguém sobre o caso dela: mostra o texto oficial, a orientação publicada e de onde cada trecho veio.

### User Story 1 - Conhecer as fontes antes de usá-las (Priority: P1)

Como desenvolvedor, quero uma ficha de cada fonte usada (o texto compilado do Planalto, o LexML e as páginas de orientação dos órgãos públicos), com acesso, formato, estrutura do texto, como as alterações aparecem, licença ou termos de uso e o grau de verificação de cada afirmação, para decidir o que dá para usar antes de construir.

**Why this priority**: as duas fontes de texto legal ainda não têm ficha, e o roteiro manda começar por ela. Sem saber como o texto e as alterações aparecem, nenhuma consulta pode prometer o texto vigente.

**Independent Test**: ler as fichas e conferir que cada afirmação de acesso, formato e termos aponta para a página oficial ou para uma sondagem datada, com o grau (confirmado, parcial ou não verificado).

**Acceptance Scenarios**:

1. **Given** as fontes do catálogo (`planalto-legislacao` e `lexml`), **When** as fichas são escritas, **Then** cada uma registra como obter o texto do CTB, o formato, como os dispositivos são marcados, como aparecem as redações alteradas, revogadas e vetadas, os termos de uso e os limites, com o grau de verificação.
2. **Given** as páginas de orientação candidatas, **When** são avaliadas, **Then** a ficha registra quais são oficiais (de um órgão público), o que cobrem e a data em que foram vistas, e descarta as que não são oficiais.
3. **Given** a sondagem real das fontes, **When** termina, **Then** o catálogo de fontes é atualizado com a hipótese de acesso conferida e um apontamento para a ficha.

---

### User Story 2 - Consultar um dispositivo do CTB (Priority: P1)

Como pessoa que pergunta, informo um dispositivo do Código de Trânsito (por exemplo, o art. 176, ou um inciso ou parágrafo dele) e recebo o texto vigente, a vigência, a lista das normas que o alteraram, com a data de cada uma, e a citação completa: norma, dispositivo, endereço oficial e data de coleta.

**Why this priority**: é o núcleo da pergunta 4 ("quais normas se aplicam") e a base das outras histórias. Sem o texto vigente com citação, o roteiro e as orientações não têm onde se apoiar.

**Independent Test**: pedir um conjunto de dispositivos (vigentes, alterados, revogados e inexistentes) e conferir cada resposta contra o texto compilado no Planalto, à mão.

**Acceptance Scenarios**:

1. **Given** um artigo vigente do CTB, **When** a pessoa o pede, **Then** recebe o texto vigente, idêntico ao do texto compilado oficial, com a norma (Lei nº 9.503, de 23 de setembro de 1997), o dispositivo, o endereço oficial e a data de coleta.
2. **Given** um dispositivo cuja redação foi dada por uma lei posterior, **When** a pessoa o pede, **Then** recebe o texto vigente e a lista das normas que o alteraram, cada uma com número, data e o tipo da mudança (redação dada, incluído, revogado), na ordem em que aconteceram.
3. **Given** um dispositivo revogado ou vetado, **When** a pessoa o pede, **Then** a resposta diz que ele não está em vigor, por qual norma foi revogado (ou que foi vetado) e desde quando, sem apresentar o texto antigo como vigente.
4. **Given** um dispositivo que não existe no CTB, ou uma norma fora do escopo (resolução do Contran, lei estadual), **When** a pessoa o pede, **Then** a resposta diz "não encontrei" e explica o que o serviço cobre.
5. **Given** uma alteração já publicada que ainda não entrou em vigor, **When** a pessoa pede o dispositivo, **Then** a resposta mostra o texto em vigor, avisa da redação futura e da data em que ela passa a valer, se a fonte informar.

---

### User Story 3 - Roteiro "acidente de trânsito" (Priority: P2)

Como pessoa que acabou de se envolver num acidente, peço o roteiro do tema e recebo a lista dos dispositivos do CTB que tratam de acidentes (por exemplo, o dever de prestar socorro, a permanência no local, a sinalização do local e os crimes de trânsito ligados a acidentes), agrupados por assunto, cada um com o texto vigente e a citação.

**Why this priority**: responde "quais normas se aplicam" sem exigir que a pessoa saiba o número do artigo. Depende da consulta a dispositivo (US2).

**Independent Test**: pedir o roteiro e conferir que cada item tem o texto vigente idêntico ao do Planalto, a citação e o assunto, e que nenhum item traz recomendação para um caso concreto.

**Acceptance Scenarios**:

1. **Given** o roteiro curado, **When** a pessoa o pede, **Then** recebe os assuntos e, em cada um, os dispositivos com texto vigente, vigência, alterações e citação, como na consulta a dispositivo.
2. **Given** um dispositivo do roteiro que foi alterado ou revogado depois da curadoria, **When** o roteiro é montado, **Then** o item mostra o estado atual (texto novo ou revogação), e não a versão da curadoria.
3. **Given** a curadoria do roteiro, **When** é revisada, **Then** cada item tem o motivo de estar ali (o assunto) e a lista não traz interpretação nem conselho ("você deve…"), só o texto e a citação.

---

### User Story 4 - Orientações oficiais sobre o que fazer (Priority: P3)

Como pessoa que acabou de se envolver num acidente, recebo também as orientações publicadas por órgãos públicos sobre o que fazer (por exemplo, como registrar a ocorrência e quando acionar o atendimento), cada uma com o órgão, o endereço oficial e a data de coleta, numa seção separada do texto da lei e marcada como orientação, não como norma.

**Why this priority**: completa o "o que fazer" da pergunta 4, mas depende de páginas que mudam sem aviso e não são texto legal. É o primeiro corte se o prazo apertar.

**Independent Test**: pedir as orientações e conferir que cada trecho existe na página oficial citada, na data de coleta, e que a resposta separa e rotula orientação e texto da lei.

**Acceptance Scenarios**:

1. **Given** as páginas oficiais escolhidas na ficha, **When** a pessoa pede as orientações, **Then** recebe trechos fiéis às páginas, cada um com órgão, título, endereço e data de coleta, numa seção marcada "orientação de órgão público".
2. **Given** uma orientação que cita um dispositivo do CTB, **When** a resposta é montada, **Then** o dispositivo citado aparece com o texto vigente da consulta a dispositivo, e uma divergência entre a orientação e o texto vigente fica registrada sem julgar qual está certa.
3. **Given** uma página de orientação fora do ar ou que mudou, **When** a pessoa pede as orientações, **Then** recebe a última cópia guardada com a data de coleta e o aviso de que pode estar desatualizada, ou "não encontrei" se nunca houve cópia.

---

### Edge Cases

- **Estrutura do dispositivo:** artigos com letra (por exemplo, "art. 61-A"), parágrafo único, parágrafos numerados, incisos, alíneas e itens. O pedido identifica o nível exato, e a resposta não mistura o texto de um nível com o de outro.
- **Redações sobrepostas no texto compilado:** o texto oficial costuma manter a redação antiga riscada junto da nova, com anotações como "(Redação dada pela Lei nº …)", "(Incluído pela Lei nº …)", "(Revogado pela Lei nº …)", "(Vide …)" e "(VETADO)". Só a redação em vigor é apresentada como texto; as anotações viram a lista de alterações.
- **Vacatio legis:** uma alteração publicada que ainda não entrou em vigor não é apresentada como texto vigente.
- **Fontes que divergem:** se o Planalto e o LexML discordarem sobre o texto ou a alteração, a resposta usa a fonte definida como principal na ficha e registra a divergência; a divergência não é resolvida por suposição.
- **Fonte fora do ar ou lenta:** a consulta responde com a última cópia guardada, marcada com a data de coleta, ou "não encontrei" se não houver cópia. A falha de uma fonte não derruba as outras partes da resposta.
- **A fonte muda o formato da página:** a extração percebe que não reconheceu a estrutura e falha com um erro claro, em vez de devolver texto truncado ou trocado.
- **Fora do escopo:** resolução do Contran, lei estadual ou municipal, portaria, jurisprudência ou uma pergunta sobre um caso concreto ("vou ser multado?"): "não encontrei", com o que o serviço cobre, sem tentar responder.
- **Dados pessoais:** o serviço não recebe nem guarda dados da pessoa ou do acidente (placas, nomes, local). Os pedidos identificam só dispositivos e temas.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O laboratório MUST ter uma ficha de cada fonte usada (texto compilado do Planalto, LexML e cada página de orientação), com acesso, formato, estrutura do texto, forma das alterações, termos de uso e limites, cada afirmação com o grau de verificação e a data da sondagem.
- **FR-002**: O catálogo de fontes MUST ser atualizado com o que as fichas confirmarem.
- **FR-003**: O serviço MUST devolver o texto vigente de um dispositivo do CTB (artigo, parágrafo, inciso, alínea ou item) idêntico ao do texto compilado oficial, sem as redações anteriores e sem as anotações de alteração misturadas ao texto.
- **FR-004**: Toda resposta com texto legal MUST citar a norma (tipo, número e data), o dispositivo, a fonte, o endereço oficial, a data de coleta e a vigência (desde quando a redação apresentada vale, quando a fonte informar).
- **FR-005**: O serviço MUST listar as normas que alteraram um dispositivo, com número, data e tipo da mudança (redação dada, incluído, revogado, vetado), na ordem cronológica.
- **FR-006**: O serviço MUST dizer que um dispositivo revogado ou vetado não está em vigor, por qual norma e desde quando, e MUST NOT apresentá-lo como texto vigente.
- **FR-007**: O serviço MUST responder "não encontrei", com uma explicação do que cobre, para dispositivos inexistentes, normas fora do escopo e perguntas sobre casos concretos.
- **FR-008**: O serviço MUST oferecer o roteiro "acidente de trânsito": assuntos com os dispositivos do CTB de cada um, montados a partir do texto vigente na hora da resposta, com o motivo de cada item estar no roteiro.
- **FR-009**: O serviço MUST oferecer as orientações dos órgãos públicos escolhidos na ficha, em seção separada do texto da lei, rotuladas como orientação, com órgão, endereço e data de coleta (US4).
- **FR-010**: Nenhuma resposta MUST aconselhar sobre um caso concreto, interpretar o texto ou dizer o que a pessoa deve fazer além do que o órgão publicou. Toda resposta MUST trazer o aviso de que não é aconselhamento jurídico.
- **FR-011**: O serviço MUST guardar a última cópia de cada fonte com a data de coleta e responder com ela quando a fonte estiver fora do ar, marcando que é uma cópia e de quando.
- **FR-012**: A extração MUST falhar de forma explícita quando não reconhecer a estrutura da fonte, sem devolver texto parcial como se fosse completo.
- **FR-013**: O serviço MUST NOT receber, guardar ou registrar dados pessoais ou dados do acidente de quem pergunta.
- **FR-014**: Os testes automatizados MUST rodar sem rede, com cópias gravadas das fontes.

### Key Entities

- **Norma:** uma lei (o CTB ou uma lei que o alterou), com tipo, número, data de assinatura, data de publicação e endereço oficial.
- **Dispositivo:** uma parte endereçável de uma norma (artigo, parágrafo, inciso, alínea, item), com o texto vigente, o estado (em vigor, revogado, vetado) e as alterações.
- **Alteração:** a relação entre um dispositivo e a norma que mudou o texto dele: tipo (redação dada, incluído, revogado, vetado), norma alteradora e data.
- **Roteiro:** um tema (acidente de trânsito) com assuntos, cada um com a lista dos dispositivos e o motivo de cada um estar ali.
- **Orientação:** um trecho publicado por um órgão público, com órgão, título, endereço, data de coleta e os dispositivos que ele cita.
- **Cópia da fonte:** o conteúdo obtido de uma fonte, com a data de coleta e a identificação da versão, usado para responder e para servir quando a fonte cair.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em pelo menos 30 dispositivos conferidos à mão contra o texto compilado oficial (incluindo pelo menos 10 alterados, 5 revogados ou vetados e 3 com artigo de letra), 100% dos textos vigentes e das listas de alterações são idênticos aos da fonte.
- **SC-002**: 100% das respostas com texto legal trazem norma, dispositivo, fonte, endereço oficial, data de coleta e vigência ou o motivo de a vigência não ser informada.
- **SC-003**: Em pelo menos 15 pedidos fora do escopo (dispositivos inexistentes, resoluções do Contran, leis estaduais, perguntas sobre casos concretos), 100% das respostas dizem "não encontrei" com a explicação do que o serviço cobre.
- **SC-004**: O roteiro "acidente de trânsito" responde a pergunta "quais normas se aplicam" num pedido, e cada item é conferido contra o texto oficial.
- **SC-005**: Se as orientações entrarem, 100% dos trechos existem na página oficial citada, na data de coleta, e ficam separados do texto da lei.
- **SC-006**: 95% das consultas a dispositivo e ao roteiro respondem em menos de meio segundo depois da primeira coleta, e com a fonte fora do ar a resposta vem da cópia guardada, marcada.
- **SC-007**: Nenhuma resposta contém conselho para um caso concreto, conferido por revisão de todos os textos fixos do serviço e por um teste de expressões proibidas.
- **SC-008**: A suíte de testes passa inteira sem rede.

## Assumptions

- O texto compilado do Planalto é a fonte principal do texto vigente e das anotações de alteração. O LexML entra para identificar normas (URN), metadados e, se a ficha mostrar, texto estruturado. Se a ficha mostrar o contrário, a fonte principal muda, com o motivo registrado.
- Os órgãos de orientação são federais e com página oficial (candidatos: Polícia Rodoviária Federal e Secretaria Nacional de Trânsito). Os Detrans estaduais entram só se a ficha achar uma página oficial estável; senão, ficam fora, com "não encontrei".
- A vigência apresentada é a que a fonte informa (data de publicação ou cláusula de vigência da norma alteradora). Quando a fonte não informar, a resposta diz isso, sem calcular prazos de vacância por conta própria.
- A curadoria do roteiro (quais dispositivos entram em cada assunto) é feita pelo desenvolvedor a partir do texto da lei e fica registrada com o motivo de cada item. Ela não é uma interpretação jurídica, e o RESULTS registra esse limite.
- As fontes não pedem cadastro nem chave; se pedirem, a chave fica fora do código (Constituição IX).
- O texto numa data passada não é reconstruído (decisão 3). As redações anteriores podem aparecer só como alteração listada, nunca como texto.
- A consulta é sob demanda, com cópia guardada; ingestão agendada fica fora.
