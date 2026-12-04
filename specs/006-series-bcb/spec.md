# Feature Specification: E2 — Séries do Banco Central (SGS)

**Feature Branch**: `006-series-bcb`

**Created**: 2026-12-04

**Status**: Draft

**Input**: User description: "E2 — séries do BCB: consultar séries temporais do SGS do Banco Central (começando pela meta Selic e pelo IPCA), responder 'qual é a Selic atual e a inflação em 12 meses?', lidar com períodos, lacunas e a estabilidade da API, com fonte e data de coleta em toda resposta." (escrito a partir de `docs/roteiro.md`, da ficha `discovery/fichas/bcb-sgs.md` e da ADR 0001)

**Pergunta do experimento**: O que é preciso para expor séries temporais oficiais do Banco Central como um serviço próprio, que responda "qual é a Selic atual e a inflação em 12 meses?" com a data de referência de cada número, esconda os limites da fonte (janela máxima de consulta, valores como texto, filtros obrigatórios) e se comporte de forma previsível quando ela falha ou muda de regra? E, como segunda lição, o que muda ao consumir uma fonte do Banco Central no formato OData, a das expectativas de mercado, para pôr ao lado do valor atual o que o mercado espera para ele?

**Timebox**: 3 sessões curtas. A história de expectativas (P3) é a primeira a sair se o prazo apertar; nesse caso, ela fica registrada no `RESULTS.md` como não feita.

**Implementação**: uma só, sem comparação entre linguagens, conforme a decisão de manter cada experimento numa linguagem (a escolha fica para o plano, seguindo o roteiro). As convenções da ADR 0001 valem como no E1.

## User Scenarios & Testing *(mandatory)*

Os consumidores do serviço são o desenvolvedor do laboratório e, mais tarde, outros serviços e um agente de IA, que vai usar este serviço para responder à pergunta-guia nº 1 do roteiro. Todos falam com o serviço pela rede, seguindo o contrato publicado.

### User Story 1 - Saber a Selic atual e a inflação em 12 meses (Priority: P1)

Como consumidor, faço uma única pergunta e recebo a meta Selic em vigor e a inflação acumulada em 12 meses. Cada número vem com a data a que se refere (o dia da Selic, o mês do IPCA), a unidade e a procedência.

**Why this priority**: É a pergunta-guia nº 1 do roteiro e o motivo do experimento. Sozinha, já é um serviço útil para um agente de IA.

**Independent Test**: Com respostas simuladas do Banco Central para as duas séries, pedir os indicadores atuais e conferir os valores, as datas de referência, as unidades e a procedência.

**Acceptance Scenarios**:

1. **Given** o serviço no ar, **When** o consumidor pede os indicadores atuais, **Then** recebe a meta Selic mais recente (em % ao ano, com a data a que se refere) e o IPCA acumulado em 12 meses mais recente (em %, com o mês a que se refere), mais a fonte, o código oficial de cada série e a data e hora da coleta.
2. **Given** que o IPCA do mês anterior ainda não foi publicado, **When** o consumidor pede os indicadores atuais, **Then** recebe o último mês publicado, com o mês de referência explícito, e não um valor estimado.
3. **Given** que uma das duas séries não pode ser obtida e não há cópia dela, **When** o consumidor pede os indicadores atuais, **Then** recebe um erro padronizado que diz qual série falhou, e não uma resposta parcial sem aviso.

---

### User Story 2 - Consultar os valores de uma série num período (Priority: P1)

Como consumidor, escolho uma série do catálogo e um período, e recebo os valores em ordem cronológica, cada um com a sua data. Peço períodos longos sem me preocupar com o limite de janela da fonte.

**Why this priority**: É a base de qualquer análise (evolução da Selic, inflação mês a mês) e o que os experimentos seguintes vão usar, como o E9, que compara indicadores de empresas com a Selic e o IPCA.

**Independent Test**: Com respostas simuladas, pedir um período curto, um período maior que a janela máxima da fonte e um período sem dados, e conferir os valores, a ordem e a procedência.

**Acceptance Scenarios**:

1. **Given** uma série do catálogo e um período válido, **When** o consumidor pede os valores, **Then** recebe cada observação com a data (em formato de data padrão) e o valor numérico exatamente como publicado, em ordem cronológica, com a procedência.
2. **Given** um período maior que a janela máxima que a fonte aceita numa consulta, **When** o consumidor pede os valores, **Then** recebe o período inteiro, sem lacunas nem repetições nas emendas, como se fosse uma consulta só.
3. **Given** um período sem nenhuma observação publicada (por exemplo, antes do início da série), **When** o consumidor pede os valores, **Then** recebe uma lista vazia, e não um erro.
4. **Given** que o consumidor não informa o período, **When** pede os valores, **Then** recebe as observações dos últimos 12 meses.

---

### User Story 3 - Comportamento previsível quando o Banco Central falha ou muda (Priority: P2)

Como consumidor, quero saber exatamente o que aconteceu quando o serviço não consegue me dar o dado: se o erro foi meu, se a fonte está fora do ar, se demorou demais ou se respondeu algo inesperado. Quando o serviço já tem uma cópia do dado, prefiro recebê-la, sabendo de quando ela é.

**Why this priority**: A ficha da fonte registra que a API já mudou de regra (filtros de data obrigatórios desde 2025) e que o valor chega como texto. Tratar isso é o centro do aprendizado sobre a estabilidade da fonte (Constituição V).

**Independent Test**: Simular o Banco Central fora do ar, lento, recusando o período e respondendo conteúdo inesperado, com e sem cópia guardada, e verificar o tipo de erro, o tempo até a resposta e a indicação de cópia desatualizada.

**Acceptance Scenarios**:

1. **Given** um dado consultado há pouco e ainda dentro da validade, **When** o consumidor o pede de novo, **Then** recebe a mesma resposta sem nova consulta à fonte, com a data de coleta da consulta original.
2. **Given** a fonte fora do ar ou sem responder dentro do prazo, e nenhuma cópia guardada, **When** o consumidor pede um dado, **Then** recebe um erro padronizado de "fonte indisponível" ou "fonte lenta".
3. **Given** a fonte fora do ar e uma cópia guardada já fora da validade, **When** o consumidor pede o dado, **Then** recebe a cópia, marcada como desatualizada e com a data de coleta original.
4. **Given** a fonte respondendo algo fora do formato esperado (uma página de erro, um valor que não é número, uma data inválida ou um campo ausente), **When** o consumidor pede o dado, **Then** recebe um erro padronizado de "resposta inesperada da fonte", e nenhum valor parcial ou adivinhado.

---

### User Story 4 - Conhecer as séries disponíveis (Priority: P2)

Como consumidor, peço a lista de séries que o serviço oferece e, para cada uma, recebo o código oficial, o nome, a unidade, a periodicidade e o endereço da documentação oficial.

**Why this priority**: Um agente de IA precisa saber o que pode perguntar e em que unidade vêm os números. Evita interpretar um IPCA mensal como acumulado, ou uma taxa ao ano como ao mês.

**Independent Test**: Pedir o catálogo e conferir que cada série traz os metadados, e que pedir os valores de uma série fora do catálogo dá "não encontrado".

**Acceptance Scenarios**:

1. **Given** o serviço no ar, **When** o consumidor pede o catálogo, **Then** recebe as séries oferecidas, cada uma com código oficial, nome, unidade, periodicidade e endereço da documentação oficial, sem consultar o Banco Central.
2. **Given** um código de série que não está no catálogo, **When** o consumidor pede os seus valores, **Then** recebe um erro padronizado de "não encontrado", e a fonte não é consultada.

---

### User Story 5 - Expectativas de mercado para a Selic e o IPCA (Priority: P3)

Como consumidor, além dos valores realizados, quero saber o que o mercado espera para a Selic e para o IPCA, segundo a pesquisa de expectativas que o Banco Central publica (pesquisa Focus), com a data da pesquisa e a procedência. Assim, a resposta à pergunta-guia nº 1 pode mostrar, lado a lado, o valor atual e o esperado, sem que o serviço interprete a diferença.

**Why this priority**: Complementa a pergunta-guia nº 1 ("e o que se espera daqui para a frente?") e traz a lição de OData que o roteiro prevê para o E2. É P3 porque depende de uma segunda fonte, que ainda não tem ficha, e porque as histórias 1 a 4 já respondem à pergunta principal sem ela.

**Independent Test**: Com respostas simuladas da fonte de expectativas, pedir as expectativas mais recentes para a Selic e o IPCA e conferir valores, ano de referência, data da pesquisa e procedência.

**Acceptance Scenarios**:

1. **Given** o serviço no ar, **When** o consumidor pede as expectativas mais recentes, **Then** recebe, para a Selic e para o IPCA, a mediana das projeções para o fim do ano corrente e do ano seguinte, cada uma com o ano de referência, a data da pesquisa, o número de respondentes (quando a fonte informa) e a procedência.
2. **Given** a fonte de expectativas fora do ar e a de séries funcionando, **When** o consumidor pede os indicadores atuais, **Then** os indicadores atuais continuam respondendo normalmente; só o pedido de expectativas recebe o erro ou a cópia desatualizada.
3. **Given** um pedido de expectativas para um indicador fora dos oferecidos, **When** o serviço responde, **Then** devolve "não encontrado" sem consultar a fonte.
4. **Given** a fonte de expectativas devolvendo uma resposta sem a pesquisa mais recente para um dos anos, **When** o serviço responde, **Then** informa o que existe e diz claramente qual ano não teve projeção, sem estimar o valor ausente.

---

### User Story 6 - Saber se o serviço está saudável e como está sendo usado (Priority: P3)

Como desenvolvedor do laboratório, verifico se o serviço está no ar, acompanho os pedidos, os erros por tipo, o uso da cópia guardada e o tempo das consultas ao Banco Central, e sigo um pedido pelo identificador de correlação.

**Why this priority**: Atende os padrões de serviço da constituição (saúde, métricas e correlação). Não muda o que o consumidor recebe.

**Independent Test**: Fazer alguns pedidos simulados (com acerto e falta da cópia e um erro da fonte), consultar as métricas e conferir as contagens; enviar um identificador de correlação e encontrá-lo na resposta e no registro.

**Acceptance Scenarios**:

1. **Given** o serviço no ar, **When** se verifica a saúde, **Then** a resposta é imediata e não depende do Banco Central.
2. **Given** pedidos já atendidos, **When** se consultam as métricas, **Then** elas mostram os pedidos por rota, os erros por tipo, os acertos e as faltas da cópia guardada e o tempo das consultas à fonte.
3. **Given** um pedido com identificador de correlação, **When** o serviço responde, **Then** devolve o mesmo identificador e o registra junto com o pedido. Sem identificador, o serviço gera um.

---

### Edge Cases

- **Período invertido** (início depois do fim), **data inexistente** (31/02) ou **formato de data inválido**: "entrada inválida", sem consultar a fonte.
- **Período no futuro**: lista vazia, sem erro, porque a série ainda não tem observações ali.
- **Período maior que a janela da fonte**: o serviço divide em janelas e junta o resultado, sem repetir a observação da emenda. Um período que começa antes do início da série devolve só o que existe.
- **Período muito longo**: um limite documentado no contrato evita que um único pedido gere um número excessivo de consultas à fonte; acima dele, "entrada inválida" com o limite no detalhe.
- **Dias sem observação** (fins de semana e feriados em séries diárias): não são preenchidos nem interpolados. O consumidor recebe só as datas publicadas.
- **Valor publicado como texto**: convertido para número sem perder casas decimais nem trocar o separador. Um valor que não é número é "resposta inesperada da fonte".
- **Datas da fonte em formato dia/mês/ano**: devolvidas em formato de data padrão, sem trocar dia por mês.
- **Série mensal**: a data se refere ao mês (o primeiro dia do mês, como a fonte publica), e o contrato diz isso.
- **Selic entre reuniões do Copom**: a meta se repete dia a dia até mudar; a pergunta "Selic atual" usa a observação mais recente e informa a data dela.
- **Fonte recusando o pedido por falta de filtro ou período acima do limite**: o serviço nunca deve provocar isso; se acontecer, é "resposta inesperada da fonte", com o caso registrado para revisão.
- **Vários pedidos ao mesmo tempo pelo mesmo dado ainda não guardado**: uma consulta à fonte, compartilhada, inclusive na falha (a lição do E1).
- **Código de série fora do catálogo ou mal formado**: "não encontrado" ou "entrada inválida", sem consultar a fonte.
- **Expectativas entre pesquisas**: a pesquisa é semanal; entre duas publicações, a "mais recente" é a da última pesquisa, com a data dela, e não a do dia do pedido.
- **Expectativa para o ano corrente perto da virada do ano**: o ano de referência vem explícito em cada valor, para que "ano corrente" e "ano seguinte" não sejam confundidos quando a pesquisa e o pedido caem em anos diferentes.
- **Mais de uma linha para o mesmo indicador, ano e data** (a fonte pode publicar recortes diferentes da mesma pesquisa): o serviço usa um único recorte, documentado no contrato, e não mistura recortes numa mesma resposta.
- **Falha só na fonte de expectativas**: não afeta os pedidos de séries, e vice-versa.

## Requirements *(mandatory)*

### Functional Requirements

#### Dados e consultas

- **FR-001**: O serviço MUST responder com a meta Selic mais recente e o IPCA acumulado em 12 meses mais recente, numa única resposta, com a data de referência, a unidade e o código oficial de cada série.
- **FR-002**: O serviço MUST oferecer um catálogo fixo de séries, com no mínimo a meta Selic, o IPCA mensal e o IPCA acumulado em 12 meses. Cada série tem código oficial, nome, unidade, periodicidade e endereço da documentação oficial.
- **FR-003**: O serviço MUST devolver os valores de uma série do catálogo num período informado pelo consumidor, em ordem cronológica, cada um com data e valor.
- **FR-004**: Sem período informado, o serviço MUST devolver as observações dos últimos 12 meses.
- **FR-005**: O serviço MUST aceitar períodos maiores que a janela máxima da fonte, dividindo a consulta e juntando o resultado sem lacunas nem repetições, até um limite de período documentado no contrato.
- **FR-006**: Valores MUST ser devolvidos como número, exatamente como publicados, sem arredondamento nem perda de casas decimais. Datas MUST ser devolvidas em formato de data padrão (ano, mês e dia).
- **FR-007**: O serviço MUST NOT preencher, interpolar nem estimar observações ausentes, e MUST NOT calcular um indicador que a fonte publica como série oficial.

#### Procedência (Constituição II)

- **FR-008**: Toda resposta com dados MUST trazer a procedência (fonte, endereço consultado, documentação oficial e data e hora da coleta em UTC), conforme a ADR 0001, e o código oficial de cada série.
- **FR-009**: Uma resposta servida de cópia guardada MUST ter a data de coleta da consulta original, e uma cópia fora da validade MUST vir marcada como desatualizada.
- **FR-010**: O serviço MUST informar a licença da fonte (ODbL, conforme a ficha) na documentação do contrato.

#### Erros

- **FR-011**: Todos os erros MUST seguir o formato padronizado da ADR 0001, com os tipos entrada inválida, não encontrado, fonte indisponível, fonte lenta e resposta inesperada da fonte.
- **FR-012**: Entradas inválidas (série mal formada, data inválida, período invertido ou acima do limite) MUST ser rejeitadas antes de qualquer consulta à fonte.
- **FR-013**: Mensagens de erro MUST explicar o problema sem expor detalhes internos nem o corpo bruto da resposta da fonte. Quando a falha é de uma série específica, o erro MUST dizer qual.

#### Resiliência (Constituição V)

- **FR-014**: Cada consulta à fonte MUST ter um prazo máximo configurável.
- **FR-015**: O serviço MUST guardar uma cópia de cada dado obtido, com validade configurável, e atender pedidos pelo mesmo dado sem nova consulta enquanto ela for válida.
- **FR-016**: Quando a fonte falhar e houver cópia fora da validade, o serviço MUST devolver a cópia, marcada como desatualizada, em vez do erro.
- **FR-017**: Pedidos simultâneos pelo mesmo dado ainda não guardado MUST gerar uma única consulta à fonte, cujo resultado (inclusive o erro) é compartilhado.
- **FR-018**: Uma falha da fonte ou uma resposta inesperada num pedido MUST NOT afetar os demais pedidos nem derrubar o serviço.

#### Contrato e operação (Constituição VI)

- **FR-019**: O serviço MUST ter um contrato publicado e versionado no repositório, legível por máquina, com rotas, parâmetros, respostas, erros e limites, e a conformidade com ele MUST ser verificada automaticamente.
- **FR-020**: O serviço MUST oferecer verificação de saúde que não consulta a fonte, métricas (pedidos por rota, erros por tipo, uso da cópia guardada e tempo das consultas à fonte) e identificador de correlação devolvido e registrado em cada pedido.
- **FR-021**: Prazo, validade da cópia, limite de período e endereço de escuta MUST ser configuráveis sem alterar o código. O serviço não precisa de credenciais.

#### Expectativas de mercado (User Story 5)

- **FR-023**: O serviço MUST responder com as expectativas mais recentes de mercado para a meta Selic e para o IPCA, cada uma com a mediana das projeções, o ano de referência, a data da pesquisa e, quando a fonte informar, o número de respondentes.
- **FR-024**: As expectativas MUST vir separadas dos valores realizados, na resposta e no contrato, e MUST NOT ser combinadas com eles em nenhum cálculo (diferença, projeção, sinal de alta ou de baixa). O serviço apresenta os dois números e não interpreta (Constituição VIII).
- **FR-025**: A fonte de expectativas MUST seguir as mesmas regras das séries: procedência própria (FR-008), cópia guardada e desatualizada (FR-015 e FR-016), prazo (FR-014), erros padronizados (FR-011) e testes sem rede (FR-022). Uma falha nela MUST NOT afetar os pedidos de séries.
- **FR-026**: As consultas à fonte de expectativas MUST pedir só o necessário (indicadores, período e campos), em vez de baixar a base inteira e filtrar no serviço.

#### Testes (Constituição IV)

- **FR-022**: Os testes automatizados MUST rodar sem acesso à rede, com respostas da fonte gravadas ou simuladas.

### Key Entities

- **Série**: código oficial do Banco Central, nome, unidade (por exemplo, % ao ano ou % no período), periodicidade (diária ou mensal) e documentação oficial.
- **Observação**: data de referência e valor numérico de uma série.
- **Indicadores atuais**: a observação mais recente da meta Selic e a do IPCA acumulado em 12 meses, cada uma com a sua série e data de referência.
- **Procedência**: fonte, endereço consultado, documentação oficial, data e hora da coleta (UTC) e indicação de cópia desatualizada, como na ADR 0001.
- **Expectativa de mercado**: indicador (meta Selic ou IPCA), ano de referência, mediana das projeções, data da pesquisa, número de respondentes (quando houver) e a sua procedência.
- **Erro padronizado**: tipo, título, código de status, detalhe e identificador de correlação.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A pergunta "qual é a Selic atual e a inflação em 12 meses?" é respondida por um único pedido, com os dois números, as duas datas de referência e a procedência.
- **SC-002**: Numa execução real, os valores devolvidos são idênticos aos publicados pelo Banco Central para as mesmas datas, em 100% das observações comparadas.
- **SC-003**: Um período de 25 anos de uma série diária vem completo, sem lacunas nem repetições nas emendas, conferido contra respostas gravadas.
- **SC-004**: 100% das respostas com dados trazem fonte, código da série e data de coleta.
- **SC-005**: Com o dado já guardado, 95% dos pedidos são respondidos em menos de meio segundo, medidos na máquina local, e pedidos repetidos dentro da validade geram zero consultas adicionais à fonte.
- **SC-006**: Com a fonte fora do ar ou sem responder, 100% dos pedidos recebem um erro padronizado ou a cópia desatualizada dentro do prazo configurado mais uma margem de 2 segundos.
- **SC-007**: A suíte de testes passa inteira com a rede bloqueada.
- **SC-008**: Seguindo só a documentação do experimento, alguém sai do repositório clonado e obtém a primeira resposta do serviço em menos de 5 minutos.
- **SC-009**: Numa execução real, as medianas de expectativa devolvidas para a Selic e o IPCA são idênticas às publicadas pelo Banco Central para a mesma data de pesquisa, e 100% delas trazem o ano de referência e a data da pesquisa.

## Assumptions

- **Fonte**: a API de séries temporais do Banco Central (SGS), conforme a ficha `discovery/fichas/bcb-sgs.md`: sem autenticação, licença ODbL, janela máxima de 10 anos por consulta, `ultimos` limitado a 20, filtros de data obrigatórios desde 2025-03-26, valores como texto e datas em dia/mês/ano.
- **Códigos das séries**: a meta Selic é a série 432 (confirmada na ficha). Os códigos do IPCA mensal e do IPCA acumulado em 12 meses MUST ser confirmados na documentação oficial no plano, antes de qualquer código; a ficha deixou essa confirmação para o E2.
- **IPCA em 12 meses**: o serviço usa a série oficial de IPCA acumulado em 12 meses, se o Banco Central a publicar, em vez de calcular a partir do IPCA mensal (FR-007, Constituição I). Comparar o acumulado oficial com o produto dos 12 meses entra só como verificação nos testes, se for útil.
- **Validade da cópia**: 1 hora por padrão, menor que a do E1, porque a meta Selic muda depois de cada reunião do Copom e o IPCA sai uma vez por mês; uma resposta "atual" de um dia atrás pode estar errada. Configurável.
- **Prazo da fonte**: 10 segundos por padrão, como no E1. Na sondagem do E0, a fonte respondeu em cerca de 200 ms.
- **Sem paginação**: uma série diária de 25 anos tem alguns milhares de observações, pequenas o bastante para uma resposta. O limite de período (FR-005) protege a fonte.
- **Revisões**: se o Banco Central revisar um valor passado, a cópia guardada reflete a revisão quando vencer. O serviço não guarda histórico de revisões.
- **Fonte de expectativas**: o serviço de dados do Banco Central no formato OData que publica a pesquisa Focus (expectativas de mercado). Essa fonte **ainda não tem ficha** no catálogo: a ficha (acesso, limites, licença, formato e estabilidade) é a primeira tarefa da história 5, e as classificações dela são não verificadas até conferidas na documentação oficial. Se a ficha mostrar um impedimento (autenticação, licença incompatível, instabilidade), a história 5 sai do E2 e o motivo vai para o `RESULTS.md`.
- **Recorte das expectativas**: mediana das projeções anuais para o fim de cada ano, como a pesquisa Focus divulga no relatório semanal. O recorte exato (por exemplo, a janela de respondentes considerada) é escolhido no plano, a partir da ficha, e documentado no contrato.
- **Sem recomendação**: o serviço apresenta dados e não interpreta nem recomenda investimentos (Constituição VIII). Isso vale em dobro para as expectativas: o serviço não diz se o mercado está "otimista", "pessimista" ou "surpreso", nem calcula a diferença entre o esperado e o realizado.
- **Dados pessoais**: nenhum; são indicadores agregados.
- **Convenções**: procedência, erros, versionamento e observabilidade seguem a ADR 0001. A paginação da ADR não se aplica, por não haver paginação.
- **Relação com o serviço de localidades**: é uma fonte e um ciclo de dados diferentes; se vira um serviço próprio ou uma parte de um serviço existente fica para o plano (Constituição X).
- **Dependências**: nenhuma infraestrutura além do próprio serviço (Constituição X).
