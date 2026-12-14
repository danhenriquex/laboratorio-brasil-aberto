# Feature Specification: E6 — Portal da Transparência: recursos federais por município

**Feature Branch**: `009-portal-transparencia`

**Created**: 2026-12-13

**Status**: Draft (ajustada no plano pela sondagem de 2026-12-13; esclarecida em 2026-12-13: escopo com transferências e benefícios sociais agregados; períodos atendidos como tarefas acompanhadas pelo consumidor)

**Input**: User description: nenhuma além do comando. Decisões do usuário em 2026-12-13: (1) o escopo cobre as transferências e os benefícios sociais agregados por município; (2) um período é aceito como tarefa, e o consumidor acompanha o progresso até a série ficar pronta. A spec foi escrita a partir de `docs/roteiro.md` e de três outras fontes:
- **Do roteiro:** o E6 é o "Portal da Transparência", em Python, e ensina "chave, limite de requisições, fila e backoff". A pergunta 5 do roteiro é "Quanto este município recebeu em transferências e como evoluiu?".
- **Do catálogo** (`discovery/sources.json`, `portal-transparencia-api`): a fonte exige chave de API e tem limites de requisição informados.
- **Da documentação da API** (especificação OpenAPI oficial, lida em 2026-12-13):
  - a chave vai no cabeçalho `chave-api-dados` e é obtida por cadastro no Portal;
  - existe uma rota de transferências do Poder Executivo federal filtrável por município e mês;
  - existem rotas de benefícios sociais agregados por município;
  - as listas são paginadas.

**Pergunta do experimento**: O que é preciso para expor os recursos federais recebidos por um município como um serviço próprio, que responda "quanto este município recebeu em transferências e como evoluiu?" com procedência, quando a fonte exige uma chave pessoal e limita o número de requisições por minuto? Isso inclui respeitar os limites mesmo sob muitos pedidos, nunca expor a chave e continuar previsível quando a fonte recusa ou falha. E, como lição do roteiro para o E6, o que custam a fila e o backoff: quanto tempo um pedido espera, quantas consultas cabem num minuto e o que muda no serviço quando o trabalho deixa de caber num pedido e vira uma tarefa acompanhada?

**Timebox**: 4 sessões curtas, uma a mais que o E2 e o E3, pelas tarefas de período (decisão 2). Se o prazo apertar, sai primeiro a história dos benefícios sociais (US5), que fica registrada no `RESULTS.md` como não feita.

**Implementação**: uma só, em Python, conforme o roteiro, sem comparação entre linguagens. As convenções da ADR 0001 valem como no E1 a E5. É o primeiro serviço do laboratório com chave de API e o primeiro que tenta de novo uma consulta à fonte (backoff). Até o E5, todos falhavam de imediato.

## User Scenarios & Testing *(mandatory)*

Os consumidores do serviço são o desenvolvedor do laboratório e, mais tarde, outros serviços e um agente de IA, que vai usar este serviço para responder à pergunta 5 do roteiro. Todos falam com o serviço pela rede, seguindo o contrato publicado. O município é identificado pelo código do IBGE. Achar o código a partir do nome é o papel do serviço de localidades (E1), e não deste.

### User Story 1 - Saber quanto um município recebeu num mês (Priority: P1)

Como consumidor, informo o código IBGE de um município e um mês, e recebo o total de transferências do Poder Executivo federal para ele naquele mês. Recebo também o total por tipo de transferência e a lista das transferências que compõem cada tipo, como a fonte publica, com a procedência.

**Why this priority**: É a primeira metade da pergunta 5 e a consulta básica do experimento. Sozinha, já exercita a chave, a paginação da fonte e a procedência.

**Independent Test**: Com respostas simuladas da fonte, pedir um município e um mês e conferir o total, os totais por tipo (que somam o total geral), os itens e a procedência.

**Acceptance Scenarios**:

1. **Given** um município com transferências no mês, **When** o consumidor pede o mês, **Then** recebe o total, os totais por tipo de transferência e os itens de cada tipo como a fonte publica, com a procedência; **and** a soma dos totais por tipo é exatamente o total geral, e a soma dos itens de cada tipo é exatamente o total do tipo.
2. **Given** um município sem nenhuma transferência publicada no mês, **When** o consumidor pede o mês, **Then** recebe total zero com a lista vazia e a indicação de que a fonte não publicou transferências para o mês, e não um erro.
3. **Given** um mês cujas transferências ocupam várias páginas na fonte, **When** o consumidor pede o mês, **Then** recebe todas as transferências do mês, sem repetições nem faltas entre as páginas da fonte.
4. **Given** um código IBGE mal formado ou um mês inválido (mês 13, ano com dois dígitos, mês futuro), **When** o consumidor pede, **Then** recebe "entrada inválida" com a explicação de cada campo recusado, sem consultar a fonte.
5. **Given** um código IBGE bem formado que a fonte não reconhece, **When** o consumidor pede, **Then** recebe o comportamento do cenário 2, e o contrato documenta essa limitação. A sondagem de 2026-12-13 mostrou que a fonte responde igual (200, lista vazia) a município inexistente, mês sem transferência e mês não publicado, então não dá para devolver "não encontrado".

---

### User Story 2 - Ver como os recursos evoluíram num período (Priority: P1)

Como consumidor, informo o código IBGE de um município e um período (mês inicial e mês final). O serviço aceita o pedido como uma tarefa e me devolve um identificador. Com ele, acompanho o progresso (quantos meses já foram obtidos, de quantos) até a tarefa terminar. Pronta a tarefa, recebo a série mensal: para cada mês, o total recebido e o total por tipo de transferência, mais o total do período e a data de coleta de cada mês.

**Why this priority**: É a segunda metade da pergunta 5. Com a US1, responde à pergunta inteira. Também é o caso que mais exige da fonte, com uma consulta por mês e às vezes várias páginas, por isso é onde os limites de requisição pesam.

**Independent Test**: Com respostas simuladas da fonte, criar a tarefa de um período de vários meses, acompanhar o progresso até o fim e conferir a série, os totais, a ordem dos meses e que cada mês é idêntico ao pedido do mês isolado (US1).

**Acceptance Scenarios**:

1. **Given** um período válido, **When** o consumidor o pede, **Then** recebe de imediato o identificador da tarefa e o estado inicial; **and When** acompanha a tarefa até ela terminar, **Then** recebe um item por mês, em ordem cronológica, com o total e o total por tipo; **and** cada mês é idêntico ao que a US1 devolve para o mesmo mês; **and** o total do período é a soma exata dos meses.
2. **Given** meses do período sem transferências publicadas, **When** o consumidor pede o período, **Then** esses meses aparecem com total zero e a mesma indicação do cenário 2 da US1, sem lacunas na série.
3. **Given** um período com o mês inicial depois do final, ou maior que o máximo documentado no contrato, **When** o consumidor o pede, **Then** recebe "entrada inválida" com o máximo permitido.
4. **Given** uma tarefa em andamento, **When** o consumidor a acompanha, **Then** recebe o estado (na fila, em andamento, concluída ou falhou), quantos meses já foram obtidos e de quantos, e a data em que a tarefa foi criada, sem que o acompanhamento consulte a fonte.
5. **Given** um período cujas consultas não cabem no limite de requisições de um minuto (por exemplo, 5 anos), **When** a tarefa roda, **Then** ela leva o tempo que o limite exigir, sem nunca ultrapassá-lo, e termina com a série completa.
6. **Given** meses do período já consultados e guardados, **When** a tarefa roda, **Then** consulta a fonte só para os meses que faltam ou que passaram da validade; **and** se todos os meses tiverem cópia válida, a tarefa já nasce concluída.
7. **Given** o mesmo município e período pedidos de novo enquanto uma tarefa igual está na fila ou em andamento, **When** o consumidor os pede, **Then** recebe a tarefa que já existe, e não uma nova, para não gastar a cota duas vezes.
8. **Given** um identificador de tarefa desconhecido ou de uma tarefa cujo resultado já expirou, **When** o consumidor o acompanha, **Then** recebe "não encontrado", com a explicação de que tarefas e resultados têm validade documentada no contrato.
9. **Given** o número de tarefas na fila no máximo configurado, **When** o consumidor pede um novo período, **Then** recebe o erro padronizado de "serviço no limite de consultas à fonte", com a indicação de quando tentar de novo, e nenhuma tarefa é criada.

---

### User Story 3 - Respeitar os limites da fonte: fila e backoff (Priority: P2)

Como desenvolvedor do laboratório, quero que o serviço nunca ultrapasse o limite de requisições da fonte, mesmo quando muitos pedidos chegam ao mesmo tempo. Se a fonte sinalizar que o limite foi excedido, ou falhar de forma passageira, o serviço espera e tenta de novo com intervalos crescentes, dentro do prazo do pedido. A chave não pode ser bloqueada por excesso.

**Why this priority**: É a lição do roteiro para o E6 e o que a tabela de resiliência do board marca como planejado para ele: limite de requisições do lado do cliente, nova tentativa com backoff e variação aleatória. É P2 porque, com poucos pedidos, a US1 e a US2 funcionam sem fila. A fila só faz diferença sob carga.

**Independent Test**: Contra uma fonte simulada que conta as requisições por minuto e responde "limite excedido" ou falhas passageiras, disparar muitos pedidos ao mesmo tempo e conferir que a fonte nunca recebe mais que o limite configurado. Conferir também que as novas tentativas seguem intervalos crescentes com variação e respeitam o prazo do pedido, e que os pedidos atendidos têm os dados certos.

**Acceptance Scenarios**:

1. **Given** um limite configurado de N consultas por minuto à fonte, **When** chegam pedidos que exigem mais de N consultas num minuto, **Then** a fonte recebe no máximo N consultas em qualquer janela de um minuto, e as demais esperam a vez.
2. **Given** a fonte respondendo "limite excedido" ou uma falha passageira, **When** o serviço consulta, **Then** ele tenta de novo após um intervalo crescente com variação aleatória, até um número máximo de tentativas e sempre dentro do prazo do pedido. Esgotadas as tentativas ou o prazo, o consumidor recebe o erro padronizado correspondente.
3. **Given** a fonte informando quanto tempo esperar antes de tentar de novo, **When** o serviço recebe essa informação, **Then** ele espera pelo menos esse tempo.
4. **Given** um pedido que não pode ser atendido dentro do prazo por causa da fila, **When** o prazo se esgota, **Then** o consumidor recebe um erro padronizado que diz que o serviço está no limite de consultas à fonte, distinto de "fonte indisponível" e de "fonte lenta". O serviço não faz nenhuma consulta à fonte por esse pedido depois do prazo.
5. **Given** uma resposta da fonte que indica erro do pedido (por exemplo, parâmetro recusado) ou chave recusada, **When** o serviço a recebe, **Then** ele não tenta de novo.
6. **Given** a fonte com limites diferentes por horário (a confirmar na ficha), **When** o serviço está configurado com esses limites, **Then** usa o limite do horário vigente.

---

### User Story 4 - Proteger a chave da fonte (Priority: P2)

Como desenvolvedor do laboratório, configuro a chave da fonte uma vez, fora do código. Quero ter certeza de que ela nunca aparece numa resposta, num erro, num registro, numa métrica ou no contrato. Quero também saber de forma clara quando ela falta ou foi recusada.

**Why this priority**: É o primeiro serviço do laboratório com um segredo (Constituição IX). Um vazamento da chave a expõe a abuso e pode bloqueá-la. É P2 porque não muda o dado que o consumidor recebe.

**Independent Test**: Configurar uma chave conhecida e fazer pedidos de todos os tipos, incluindo erros da fonte que ecoam o pedido. Depois, procurar a chave em todas as respostas, registros e métricas. Subir o serviço sem chave e com uma chave recusada e conferir os erros.

**Acceptance Scenarios**:

1. **Given** qualquer pedido, com sucesso ou com erro, **When** se examinam a resposta, o registro do pedido e as métricas, **Then** a chave não aparece em nenhum deles, nem parcialmente.
2. **Given** o serviço sem chave configurada, **When** um consumidor pede dados, **Then** recebe um erro padronizado que diz que o serviço não está configurado para consultar a fonte, sem consultar a fonte. **And** a verificação de saúde informa que a chave falta, sem mostrar nada dela.
3. **Given** a fonte recusando a chave, **When** um consumidor pede dados, **Then** recebe um erro padronizado que diz que a fonte recusou as credenciais do serviço, sem tentar de novo e sem expor a chave nem a resposta bruta da fonte.
4. **Given** uma cópia guardada válida, **When** a chave está ausente ou foi recusada, **Then** o consumidor ainda recebe a cópia, porque ela não depende de nova consulta.

---

### User Story 5 - Ver os benefícios sociais pagos no município (Priority: P2)

Como consumidor, informo o código IBGE de um município e um mês (ou um período) e recebo, para cada programa social federal oferecido, o valor pago e a quantidade de beneficiários no município, só em números agregados, com a procedência.

**Why this priority**: Completa a pergunta 5 com uma parte grande dos recursos federais que chegam ao município pelas pessoas, e não pela prefeitura. A fonte publica esses números agregados por município, sem dado pessoal. Faz parte do escopo por decisão do usuário (decisão 1). Convênios e recursos recebidos por favorecido ficam de fora.

**Independent Test**: Com respostas simuladas da fonte, pedir os benefícios de um município num mês e conferir, por programa, o valor e a quantidade de beneficiários, a procedência e a ausência de qualquer dado de pessoa.

**Acceptance Scenarios**:

1. **Given** um município e um mês, **When** o consumidor pede os benefícios, **Then** recebe, para cada programa do catálogo documentado no contrato, o valor pago e a quantidade de beneficiários, com a procedência.
2. **Given** um programa sem pagamento no mês (porque ainda não existia ou já foi encerrado), **When** o consumidor pede o mês, **Then** o programa aparece sem valor e com a indicação de que a fonte não publicou dado para o mês, e não com zero inventado.
3. **Given** qualquer resposta de benefícios, **When** o consumidor a lê, **Then** ela não traz nome, CPF, NIS nem qualquer outro dado de beneficiário (Constituição VII).
4. **Given** um período, **When** o consumidor pede os benefícios, **Then** o pedido vira uma tarefa, nas mesmas regras da US2, e o resultado é a série mensal por programa.

---

### User Story 6 - Comportamento previsível quando a fonte falha (Priority: P2)

Como consumidor, quero saber exatamente o que aconteceu quando o serviço não consegue me dar o dado: se o erro foi meu, se a fonte está fora do ar, se demorou, se recusou a chave, se o serviço está no limite de consultas ou se a fonte respondeu algo inesperado. Quando o serviço já tem uma cópia do dado, prefiro recebê-la, sabendo de quando ela é.

**Why this priority**: É o comportamento do E1 a E5 (Constituição V). A novidade é que a falha pode vir no meio de uma série de vários meses.

**Independent Test**: Simular a fonte fora do ar, lenta, recusando a chave, respondendo "limite excedido" e respondendo conteúdo inesperado, inclusive no meio de um período, com e sem cópia guardada. Verificar o tipo de erro, o tempo até a resposta e a indicação de cópia desatualizada.

**Acceptance Scenarios**:

1. **Given** um dado consultado há pouco e ainda dentro da validade, **When** o consumidor o pede de novo, **Then** recebe a mesma resposta sem nova consulta à fonte, com a data de coleta original.
2. **Given** a fonte fora do ar ou sem responder no prazo, sem cópia guardada, **When** o consumidor pede um dado, **Then** recebe um erro padronizado de "fonte indisponível" ou "fonte lenta", depois das novas tentativas que a US3 permite.
3. **Given** a fonte fora do ar e uma cópia fora da validade, **When** o consumidor pede o dado, **Then** recebe a cópia, marcada como desatualizada, com a data de coleta original.
4. **Given** uma tarefa em que a consulta de um dos meses falha mesmo depois das novas tentativas, **When** a tarefa termina, **Then** ela fica como "falhou", com o erro padronizado do mês que falhou, ou como concluída com os meses servidos de cópia marcados como desatualizados. Nunca termina com uma série com meses faltando sem aviso.
5. **Given** a fonte respondendo algo fora do formato esperado, **When** o consumidor pede o dado, **Then** recebe "resposta inesperada da fonte", sem valor parcial ou adivinhado.

---

### User Story 7 - Saber se o serviço está saudável, no limite e como está sendo usado (Priority: P3)

Como desenvolvedor do laboratório, verifico se o serviço está no ar e se tem chave. Acompanho os pedidos, os erros por tipo, o uso da cópia guardada, as consultas à fonte por minuto, o tempo de espera na fila e as novas tentativas. Sigo um pedido pelo identificador de correlação.

**Why this priority**: Atende os padrões de serviço da constituição e mostra a lição do experimento em números: quanto a fila e o backoff custam. Não muda o que o consumidor recebe.

**Independent Test**: Fazer pedidos simulados com acerto e falta da cópia, fila cheia, novas tentativas e erros da fonte. Consultar as métricas e conferir as contagens. Enviar um identificador de correlação e encontrá-lo na resposta e no registro.

**Acceptance Scenarios**:

1. **Given** o serviço no ar, **When** se verifica a saúde, **Then** a resposta é imediata, não consulta a fonte e informa se a chave está configurada, sem mostrar nada dela.
2. **Given** pedidos já atendidos, **When** se consultam as métricas, **Then** elas mostram:
   - os pedidos por rota e os erros por tipo;
   - os acertos e as faltas da cópia guardada;
   - as consultas à fonte, com o resultado e o tempo de cada uma;
   - o tempo de espera na fila e as novas tentativas, com o motivo;
   - as tarefas por estado e a duração das tarefas concluídas.
3. **Given** um pedido com identificador de correlação, **When** o serviço responde, **Then** devolve o mesmo identificador e o registra junto com o pedido. Sem identificador, o serviço gera um.

---

### Edge Cases

- **Código IBGE de um estado ou do país** em vez de um município: "entrada inválida", com a explicação de que o serviço trata municípios.
- **Município criado ou extinto no período** (há municípios instalados depois de 2000): os meses em que ele não existia aparecem como meses sem transferências publicadas, sem erro.
- **Valores negativos** publicados pela fonte, como estornos ou devoluções: entram nos totais como publicados e aparecem nos itens, sem serem descartados nem somados como positivos.
- **Dado revisado pela fonte depois de publicado**: a validade da cópia limita por quanto tempo o serviço devolve o valor antigo. O contrato documenta que o dado reflete a fonte na data de coleta.
- **Mês recente ainda não publicado** pela fonte, que publica com defasagem: aparece como mês sem transferências publicadas, e o contrato registra a defasagem observada na ficha. A fonte não permite distinguir "não publicado ainda" de "não houve transferência", e o serviço não inventa essa distinção.
- **Tipos de transferência novos ou fora do vocabulário conhecido**: aparecem com o nome como a fonte publica, marcados como não reconhecidos, sem serem descartados nem somados a outro tipo.
- **Transferências constitucionais** (como o Fundo de Participação dos Municípios): a sondagem de 2026-12-13 confirmou que estão na rota, no tipo "Constitucionais e Royalties" (FPM, FUNDEB, royalties, ITR, CIDE). O contrato e as premissas dizem o que o total cobre e o que fica de fora.
- **Transferências ao estado, a entidades ou a pessoas no município**: o contrato define quais favorecidos entram no total do município, conforme a fonte permite filtrar, e as premissas dizem isso.
- **Vários pedidos ao mesmo tempo pelo mesmo mês ainda não guardado**: uma consulta à fonte, compartilhada, inclusive na falha (a lição do E1). Isso também economiza a cota de requisições.
- **Limite da fonte excedido por outro uso da mesma chave**, fora do serviço: o serviço recebe "limite excedido" sem ter passado do próprio limite e reage com o backoff da US3.
- **Chave revogada com o serviço no ar**: os pedidos passam a receber o erro de credenciais recusadas da US4, e as cópias guardadas continuam servidas.
- **Pedido de um mês cancelado pelo consumidor enquanto espera na fila**: a consulta à fonte ainda não feita não é feita, e a cota não é gasta à toa.
- **Serviço reiniciado com tarefas na fila ou em andamento**: as tarefas e os resultados vivem no processo e se perdem. O consumidor que as acompanha recebe "não encontrado" e pede de novo; os meses já guardados no processo também se perdem. O contrato documenta isso.
- **Tarefa que passa do prazo máximo de uma tarefa** (configurável): termina como "falhou", com o erro padronizado de "serviço no limite de consultas à fonte", e as consultas que faltavam não são feitas.
- **Pedido de um mês enquanto uma tarefa ocupa a fila**: os dois disputam o mesmo limite por minuto. O plano decide a prioridade, para que um pedido de um mês não espere uma tarefa inteira de 60 meses, e a registra no contrato.
- **Mudança de horário com limite diferente no meio de uma fila**: o serviço passa a usar o limite do novo horário, sem ultrapassar nenhum dos dois.
- **Dados de pessoas**: a fonte tem rotas por CPF e NIS e listas de beneficiários com nome. O serviço não as usa nem repassa (Constituição VII).

## Requirements *(mandatory)*

### Functional Requirements

#### Transferências

- **FR-001**: O serviço MUST devolver, para um município (código IBGE) e um mês, o total de transferências do Poder Executivo federal, o total por tipo de transferência e os itens de cada tipo, como a fonte publica.
- **FR-002**: A soma dos itens de cada tipo MUST ser exatamente o total do tipo, e a soma dos totais por tipo MUST ser exatamente o total do mês, em valores monetários sem perda de precisão.
- **FR-003**: Um mês sem transferências publicadas MUST vir com total zero, lista vazia e a indicação de que a fonte não publicou transferências, e não como erro.
- **FR-004**: O serviço MUST percorrer todas as páginas da fonte necessárias para compor um mês, sem repetições nem faltas.
- **FR-005**: O contrato e as premissas da resposta MUST dizer o que o total cobre: quais tipos de transferência e quais favorecidos, e o que fica de fora (por exemplo, transferências constitucionais, se a fonte não as publicar nessa rota).

#### Evolução no período

- **FR-006**: O serviço MUST aceitar o pedido de um município e um período como uma tarefa e devolver de imediato o identificador e o estado inicial. A tarefa concluída MUST devolver a série mensal em ordem cronológica, sem lacunas, com o total e o total por tipo de cada mês, o total do período e a data de coleta de cada mês.
- **FR-007**: Cada mês da série MUST ser idêntico ao que o FR-001 devolve para o mesmo mês.
- **FR-008**: O tamanho máximo do período MUST estar documentado no contrato e ser configurável.
- **FR-009**: Uma tarefa MUST ter um estado consultável (na fila, em andamento, concluída, falhou), com os meses obtidos e o total de meses, e o acompanhamento MUST NOT consultar a fonte. A tarefa MUST NOT ultrapassar o limite da fonte nem terminar com uma série incompleta sem aviso.
- **FR-009a**: Um pedido igual a uma tarefa na fila ou em andamento (mesmo município, mesmo período, mesmos dados) MUST devolver a tarefa existente.
- **FR-009b**: O número máximo de tarefas na fila, o prazo máximo de uma tarefa e a validade do resultado de uma tarefa concluída MUST ser configuráveis e documentados no contrato. Pedido além do máximo de tarefas MUST receber o erro padronizado de "serviço no limite de consultas à fonte", com a indicação de quando tentar de novo.
- **FR-009c**: Tarefas e resultados vivem no processo do serviço. Um reinício os perde, e isso MUST estar documentado no contrato.
- **FR-009d**: Os pedidos de um mês e as tarefas MUST dividir o mesmo limite por minuto, com uma prioridade documentada que impeça um pedido de um mês de esperar uma tarefa inteira.
- **FR-010**: Ao compor um período, a tarefa MUST consultar a fonte só para os meses sem cópia válida. Se todos tiverem cópia válida, a tarefa MUST nascer concluída.

#### Benefícios sociais

- **FR-011**: O serviço MUST devolver, para um município e um mês (ou um período, como tarefa nas regras do FR-006 ao FR-010), o valor pago e a quantidade de beneficiários de cada programa de um catálogo documentado no contrato, só em números agregados.
- **FR-012**: Um programa sem dado publicado no mês MUST vir sem valor e com a indicação de que a fonte não publicou, e não com zero inventado.

#### Limites da fonte: fila e backoff

- **FR-013**: O serviço MUST limitar as próprias consultas à fonte a um número configurável por janela de um minuto, inclusive sob pedidos simultâneos, com limites por horário quando configurados.
- **FR-014**: Consultas além do limite MUST esperar a vez numa fila, e a espera MUST contar no prazo do pedido.
- **FR-015**: Respostas de "limite excedido" e falhas passageiras da fonte MUST ser tentadas de novo com intervalo crescente e variação aleatória. O número máximo de tentativas MUST ser configurável, e todas as tentativas MUST caber no prazo do pedido.
- **FR-016**: Quando a fonte informar quanto tempo esperar, o serviço MUST esperar pelo menos esse tempo antes de tentar de novo.
- **FR-017**: Erros do pedido e credenciais recusadas MUST NOT ser tentados de novo.
- **FR-018**: Um pedido cujo prazo se esgota na fila MUST receber o erro padronizado de "serviço no limite de consultas à fonte", e as consultas dele ainda não feitas MUST NOT ser feitas.

#### Chave da fonte (Constituição IX)

- **FR-019**: A chave MUST ser configurada fora do código, por variável de ambiente ou arquivo `.env` não versionado. O repositório MUST trazer só um exemplo sem valor real.
- **FR-020**: A chave MUST NOT aparecer em respostas, erros, registros, métricas, no contrato nem em fixtures, nem parcialmente.
- **FR-021**: Sem chave configurada, os pedidos que exigem a fonte MUST receber o erro padronizado de "serviço não configurado para consultar a fonte", sem consultar a fonte. A verificação de saúde MUST informar a falta da chave sem mostrar nada dela.
- **FR-022**: Credenciais recusadas pela fonte MUST resultar num erro padronizado próprio, distinto de "fonte indisponível", sem expor a chave nem a resposta bruta da fonte.

#### Procedência (Constituição II)

- **FR-023**: Toda resposta com dados MUST trazer a procedência (fonte, endereço consultado sem a chave, documentação oficial e data e hora da coleta em UTC), conforme a ADR 0001.
- **FR-024**: Uma resposta montada a partir de várias consultas MUST informar a data de coleta de cada mês.
- **FR-025**: Uma resposta servida de cópia guardada MUST ter a data de coleta original, e uma cópia fora da validade MUST vir marcada como desatualizada.
- **FR-026**: O contrato MUST registrar as condições de uso da fonte como verificadas na ficha. A especificação da API cita o Decreto nº 8.777/2016 (política de dados abertos).

#### Dados pessoais (Constituição VII)

- **FR-027**: O serviço MUST NOT consultar nem devolver dados de pessoas físicas: nome, CPF, NIS ou listas de beneficiários. Benefícios só em números agregados por município.
- **FR-028**: Quando um item de transferência tiver como favorecido uma pessoa física, o serviço MUST omitir a identificação dela e manter só o valor e o tipo, conforme documentado no contrato.

#### Erros

- **FR-029**: Todos os erros MUST seguir o formato padronizado da ADR 0001. Valem os tipos entrada inválida, não encontrado, fonte indisponível, fonte lenta e resposta inesperada da fonte, e o E6 acrescenta três: serviço não configurado, credenciais recusadas pela fonte e serviço no limite de consultas à fonte.
- **FR-030**: Entradas inválidas MUST ser rejeitadas antes de qualquer consulta à fonte e antes de entrar na fila.
- **FR-031**: Mensagens de erro MUST explicar o problema sem expor detalhes internos, a chave nem o corpo bruto da resposta da fonte.

#### Resiliência (Constituição V)

- **FR-032**: Cada pedido de um mês MUST ter um prazo máximo configurável, que vale para a espera na fila, as consultas e as novas tentativas somadas. Cada mês consultado por uma tarefa segue o mesmo prazo, e a tarefa inteira segue o prazo do FR-009b.
- **FR-033**: O serviço MUST guardar uma cópia de cada mês obtido, com validade configurável, e atender pedidos pelo mesmo dado sem nova consulta enquanto ela for válida.
- **FR-034**: Quando a fonte falhar e houver cópia fora da validade, o serviço MUST devolver a cópia, marcada como desatualizada, em vez do erro.
- **FR-035**: Pedidos simultâneos pelo mesmo dado ainda não guardado MUST gerar uma única consulta à fonte, cujo resultado (inclusive o erro) é compartilhado.
- **FR-036**: Uma falha em qualquer consulta que compõe uma resposta MUST resultar no erro padronizado ou em cópias desatualizadas marcadas, e nunca numa resposta parcial sem aviso.

#### Contrato e operação (Constituição VI)

- **FR-037**: O serviço MUST ter um contrato publicado e versionado no repositório, legível por máquina, com rotas, parâmetros, respostas, erros e limites, e a conformidade com ele MUST ser verificada automaticamente.
- **FR-038**: O serviço MUST oferecer:
  - verificação de saúde, que não consulta a fonte e informa se a chave está configurada;
  - métricas: pedidos por rota, erros por tipo, uso da cópia guardada, consultas à fonte com resultado e tempo, espera na fila, novas tentativas por motivo e tarefas por estado e duração;
  - identificador de correlação, devolvido e registrado em cada pedido.
- **FR-039**: A chave, o prazo, a validade da cópia, o limite de consultas por minuto (e por horário), as novas tentativas, o tamanho máximo do período, os limites das tarefas (FR-009b) e o endereço de escuta MUST ser configuráveis sem alterar o código.

#### Testes (Constituição IV)

- **FR-040**: Os testes automatizados MUST rodar sem acesso à rede, com respostas da fonte gravadas ou simuladas, e MUST NOT precisar de uma chave real.

### Key Entities

- **Município**: código IBGE (7 dígitos), nome e UF, como a fonte publica.
- **Mês de transferências**: município, mês (ano e mês), total, totais por tipo, itens, indicação de mês sem dados publicados e procedência.
- **Tipo de transferência**: identificador e nome, como a fonte publica, com a marca de "não reconhecido" quando estiver fora do vocabulário documentado.
- **Item de transferência**: tipo, valor, órgão de origem e favorecido (sem identificação quando for pessoa física), como a fonte publica. Os campos exatos são confirmados na sondagem.
- **Tarefa de período**: identificador, município, período, dados pedidos (transferências ou benefícios), estado, meses obtidos e total de meses, datas de criação e de conclusão, e o resultado (a série) ou o erro.
- **Série do período**: município, mês inicial e final, os meses em ordem, o total do período.
- **Benefício no mês**: município, mês, programa, valor pago e quantidade de beneficiários.
- **Procedência**: fonte, endereço consultado sem a chave, documentação oficial, data e hora da coleta (UTC) e indicação de cópia desatualizada, como na ADR 0001.
- **Erro padronizado**: tipo, título, código de status, detalhe e identificador de correlação.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A pergunta "quanto este município recebeu em transferências e como evoluiu?" é respondida com um pedido para o mês e, para o período, com a criação de uma tarefa e o acompanhamento dela até a série, tudo com procedência.
- **SC-002**: Numa execução real com pelo menos 3 municípios de portes diferentes e pelo menos 3 meses cada, os totais por mês e por tipo são idênticos à soma das transferências publicadas pela fonte para o mesmo município e mês, em 100% dos itens comparados.
- **SC-003**: Contra uma fonte simulada que conta as requisições, com tarefas e pedidos de um mês simultâneos que exigem pelo menos o triplo do limite por minuto, a fonte nunca recebe mais que o limite configurado em nenhuma janela de um minuto. 100% dos pedidos de um mês terminam com o dado certo ou com um erro padronizado dentro do prazo mais uma margem de 2 segundos, e 100% das tarefas terminam concluídas com a série certa ou como "falhou" com um erro padronizado.
- **SC-003a**: Numa execução real, a tarefa de um período de pelo menos 5 anos (60 meses) de um município termina concluída sem nenhuma resposta de "limite excedido" da fonte, e o `RESULTS.md` registra a duração, as consultas feitas e a espera na fila.
- **SC-003b**: Um pedido de um mês feito enquanto uma tarefa de 60 meses ocupa a fila é respondido dentro do prazo de um pedido, sem esperar a tarefa terminar.
- **SC-004**: Numa busca automatizada em todas as respostas, erros, registros e métricas produzidos pela suíte de testes, a chave configurada aparece zero vezes.
- **SC-005**: 100% das respostas com dados trazem fonte, data de coleta e endereço consultado sem a chave, e nenhuma traz nome, CPF ou NIS de pessoa física.
- **SC-006**: Com o dado já guardado, 95% dos pedidos de um mês são respondidos em menos de meio segundo, medidos na máquina local, e pedidos repetidos dentro da validade geram zero consultas à fonte.
- **SC-007**: Com a fonte fora do ar, recusando a chave ou respondendo "limite excedido" sem parar, 100% dos pedidos recebem o erro padronizado correspondente ou a cópia desatualizada, dentro do prazo configurado mais uma margem de 2 segundos.
- **SC-008**: A suíte de testes passa inteira com a rede bloqueada e sem chave real.
- **SC-009**: Seguindo só a documentação do experimento, alguém com uma chave já emitida sai do repositório clonado e obtém a primeira resposta do serviço em menos de 5 minutos. O tempo de cadastro da chave no Portal não entra na conta.

## Assumptions

- **Fonte**: a API de dados do Portal da Transparência do Governo Federal (CGU). O que a especificação OpenAPI oficial, lida em 2026-12-13, diz:
  - a chave vai no cabeçalho `chave-api-dados` e é obtida pelo cadastro de e-mail no Portal;
  - as listas são paginadas pelo parâmetro `pagina`, sem tamanho de página declarado;
  - o mês é informado como AAAAMM na rota de transferências;
  - o município é filtrado pelo código IBGE.
- **A confirmar na ficha e na sondagem do plano**: a ficha `discovery/fichas/portal-transparencia.md` ainda não existe e é a primeira fase do plano.
  - **Limites de requisição:** o catálogo registra 400 por minuto no horário comum, 700 entre 0h e 6h e 180 nas APIs restritas, mas pede reconfirmação. A página da API não pôde ser lida em 2026-12-13, então os limites estão [não verificado].
  - **Nível da conta gov.br:** o catálogo pede nível Prata ou Ouro, e a especificação da API só fala em cadastro de e-mail.
  - **Comportamento da rota:** o tamanho da página, a resposta ao limite excedido (a especificação não lista o código 429) e os tipos de transferência, incluindo se as constitucionais aparecem.
  - **Dados:** os campos dos itens e a defasagem de publicação.
- **O que o total cobre**: as transferências que a rota de transferências do Poder Executivo federal publica para o município. Não é a receita total do município: tributos próprios, transferências estaduais e, possivelmente, as constitucionais ficam de fora. As premissas da resposta dizem isso.
- **Validade da cópia**: 24 horas por padrão, porque os dados são mensais e publicados com defasagem. Configurável.
- **Prazo por pedido**: 10 segundos para um mês, como no E1 a E5. Um período é uma tarefa, com prazo próprio (o plano define o padrão, por exemplo 15 minutos) e resultado guardado por 1 hora depois de concluída. Ambos configuráveis.
- **Tarefas no processo**: a fila e as tarefas vivem em memória, no processo do serviço, sem fila externa nem banco (Constituição X e ADR 0004). Um reinício as perde. Uma fila externa só entraria com necessidade comprovada, e essa necessidade é a do produto, não a do laboratório.
- **Catálogo de programas sociais**: os programas oferecidos e os períodos de cada um (Bolsa Família, Novo Bolsa Família, BPC, Auxílio Brasil, Auxílio Emergencial, Garantia-Safra, Seguro-Defeso, PETI, Pé-de-Meia e outros que a fonte publica por município) são confirmados na sondagem e documentados no contrato. Cada programa é uma consulta à fonte por mês, por isso os benefícios de um período pesam mais na cota que as transferências.
- **Limite próprio abaixo do da fonte**: por padrão, o serviço usa uma fração do limite publicado (o plano decide quanto), para deixar margem a outros usos da mesma chave.
- **Uma chave por instalação**: a do desenvolvedor do laboratório. O serviço não recebe chaves de consumidores.
- **Valores monetários**: em reais, sem perda de precisão, como no E5.
- **Município pelo código IBGE**: achar o código pelo nome fica com o serviço de localidades (E1), sem chamada entre serviços neste experimento.
- **Convenções**: procedência, erros, paginação, versionamento e observabilidade seguem a ADR 0001.
- **Código comum com o E1 a E3**: a ADR 0004 tirou peso da biblioteca comum Python, e a decisão fica para o plano (Constituição X).
- **Dependências**: nenhuma infraestrutura além do próprio serviço (Constituição X e ADR 0004). A fila e o limite vivem dentro do processo.
