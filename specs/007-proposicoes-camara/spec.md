# Feature Specification: E3 — Proposições da Câmara dos Deputados

**Feature Branch**: `007-proposicoes-camara`

**Created**: 2026-12-13

**Status**: Draft (ajustada no plano em 2026-12-13: SC-001, US1, US2, US3, FR-001, FR-005, FR-006 e Autor, a partir da sondagem; ver research R4, R5, R7 e R8)

**Input**: User description: "E3 — Proposições da Câmara dos Deputados. Pergunta-guia (pergunta 3 do roteiro): 'em que fase está este projeto de lei e como cada partido votou?'. Um serviço que permite buscar proposições por tipo, número, ano, palavra-chave na ementa e autor, com paginação previsível; consultar a situação atual e o histórico de tramitação; e listar as votações, com o resultado, um resumo por partido (votos e orientação da bancada) e os votos individuais. Dados normalizados, fonte e data de coleta em toda resposta, limites da fonte escondidos, falhas previsíveis e dados pessoais mínimos (nome, partido, UF), respeitando o Ato da Mesa 45/2012." (escrito a partir de `docs/roteiro.md`, da ficha `discovery/fichas/camara-dados-abertos.md` e da ADR 0001)

**Pergunta do experimento**: O que é preciso para expor as proposições da Câmara dos Deputados como um serviço próprio, que responda "em que fase está este projeto de lei e como cada partido votou?" com procedência, escondendo a paginação, os filtros e os formatos da fonte, e se comportando de forma previsível quando ela falha? E, como lição do roteiro para o E3, o que custa normalizar dados que chegam paginados, com filtros próprios e com nomes e siglas que mudam ao longo do tempo?

**Timebox**: 3 sessões curtas, como o E2. A história de votos individuais (P3) é a primeira a sair se o prazo apertar; nesse caso, ela fica registrada no `RESULTS.md` como não feita.

**Implementação**: uma só, sem comparação entre linguagens, conforme o roteiro (a escolha fica para o plano). As convenções da ADR 0001 valem como no E1 e no E2, incluindo a de paginação, que o E2 não usou.

## User Scenarios & Testing *(mandatory)*

Os consumidores do serviço são o desenvolvedor do laboratório e, mais tarde, outros serviços e um agente de IA, que vai usar este serviço para responder à pergunta-guia nº 3 do roteiro. Todos falam com o serviço pela rede, seguindo o contrato publicado.

### User Story 1 - Saber em que fase está uma proposição (Priority: P1)

Como consumidor, encontro uma proposição pela sua identificação usual (tipo, número e ano, como "PL 2630/2020"), usando a busca da história 3, e com o identificador dela recebo os dados (ementa, data de apresentação, autores) e a situação atual: a fase em que está, o órgão onde se encontra e o último andamento, com a data. Também posso pedir o histórico de tramitação em ordem cronológica.

**Why this priority**: É a primeira metade da pergunta-guia nº 3 e a consulta mais comum. Sozinha, já é um serviço útil para um agente de IA.

**Independent Test**: Com respostas simuladas da Câmara, pedir uma proposição pelo tipo, número e ano e conferir os dados, a situação atual, o histórico em ordem e a procedência.

**Acceptance Scenarios**:

1. **Given** uma proposição existente, **When** o consumidor busca pelo tipo, número e ano e depois pede a proposição pelo identificador devolvido, **Then** recebe a identificação oficial dela (incluindo o identificador da fonte), a ementa, a data de apresentação, os autores e a situação atual (descrição da fase, órgão com sigla e nome, último andamento e a data dele), com a procedência.
2. **Given** uma proposição existente, **When** o consumidor pede o histórico de tramitação, **Then** recebe todos os andamentos em ordem cronológica, cada um com data, órgão e descrição, sem repetições.
3. **Given** uma identificação que não corresponde a nenhuma proposição, **When** o consumidor a busca, **Then** recebe uma lista vazia; e um identificador inexistente recebe um erro padronizado de "não encontrado".
5. **Given** uma identificação usual que corresponde a mais de uma proposição na fonte (como a PEC 45/2019, com dois registros), **When** o consumidor a busca, **Then** recebe todas as candidatas, cada uma com identificador, ementa e data de apresentação, e o serviço não escolhe uma em silêncio.
4. **Given** uma proposição já arquivada ou transformada em norma, **When** o consumidor a pede, **Then** a situação atual diz isso como a fonte publica, sem interpretação.

---

### User Story 2 - Saber como cada partido votou (Priority: P1)

Como consumidor, peço as votações de uma proposição e, para cada uma, recebo a data, o órgão (plenário ou comissão), o que foi votado e o resultado. Para uma votação escolhida, recebo também um resumo por partido: quantos deputados votaram sim, não, abstenção e obstrução, quantos estavam ausentes quando a fonte informa, e a orientação da bancada quando houver.

**Why this priority**: É a segunda metade da pergunta-guia nº 3. Junto com a história 1, responde à pergunta inteira.

**Independent Test**: Com respostas simuladas de uma proposição com votações nominais e simbólicas, pedir as votações e conferir o resultado, as contagens por partido (que somam o total de votos), as orientações e a procedência.

**Acceptance Scenarios**:

1. **Given** uma proposição com votações nominais, **When** o consumidor pede as votações, **Then** recebe cada votação com data, órgão, descrição do que foi votado e resultado, em ordem cronológica; **and When** pede uma delas, **Then** recebe, por partido, as contagens de cada tipo de voto e a orientação da bancada quando a fonte a publica para o partido.
2. **Given** uma votação nominal, **When** o consumidor soma as contagens de todos os partidos, **Then** o total é igual ao número de votos registrados pela fonte para aquela votação.
3. **Given** uma votação simbólica (sem registro de votos individuais), **When** o consumidor pede essa votação, **Then** recebe a votação com o resultado e a indicação explícita de que não há votos por partido, em vez de contagens zeradas.
4. **Given** uma proposição sem nenhuma votação, **When** o consumidor pede as votações, **Then** recebe uma lista vazia, e não um erro.
5. **Given** uma votação em que a fonte não publica a orientação de um partido (por exemplo, porque ele orientou dentro de um bloco ou federação), **When** o consumidor pede essa votação, **Then** a orientação daquele partido vem ausente, e não inventada.

---

### User Story 3 - Buscar proposições (Priority: P2)

Como consumidor, busco proposições por tipo, ano, palavra-chave na ementa e autor, combinando os filtros, e recebo uma lista paginada com o identificador, a identificação usual, a ementa e a data de apresentação de cada uma. A situação atual fica no pedido da proposição (história 1). A paginação segue a convenção do laboratório, seja qual for a da fonte.

**Why this priority**: É como o consumidor chega a uma proposição quando não sabe o número. É P2 porque as histórias 1 e 2 já respondem à pergunta-guia para quem sabe o que procura.

**Independent Test**: Com respostas simuladas, buscar por ano, por palavra-chave e por autor, pedir páginas de tamanhos diferentes dos da fonte e conferir os resultados, a ordem estável e os dados de paginação.

**Acceptance Scenarios**:

1. **Given** filtros válidos, **When** o consumidor busca, **Then** recebe as proposições que atendem a todos os filtros, numa ordem estável documentada no contrato, com a página atual, o tamanho da página, o total de resultados e o total de páginas.
2. **Given** um tamanho de página diferente do máximo da fonte, **When** o consumidor pede páginas seguidas, **Then** nenhuma proposição se repete e nenhuma falta entre elas, como se a fonte paginasse do mesmo jeito.
3. **Given** uma página além do fim, **When** o consumidor a pede, **Then** recebe uma lista vazia, sem erro.
4. **Given** uma busca sem nenhum filtro, **When** o consumidor a faz, **Then** recebe "entrada inválida", com a explicação de que pelo menos um filtro é exigido.
5. **Given** uma palavra-chave com acentos ou maiúsculas, **When** o consumidor busca, **Then** o resultado não depende de acento nem de maiúsculas.

---

### User Story 4 - Comportamento previsível quando a Câmara falha (Priority: P2)

Como consumidor, quero saber exatamente o que aconteceu quando o serviço não consegue me dar o dado: se o erro foi meu, se a fonte está fora do ar, se demorou demais ou se respondeu algo inesperado. Quando o serviço já tem uma cópia do dado, prefiro recebê-la, sabendo de quando ela é.

**Why this priority**: É o mesmo comportamento do E1 e do E2 (Constituição V), agora numa fonte que exige várias consultas para uma resposta (páginas, tramitação, votos).

**Independent Test**: Simular a Câmara fora do ar, lenta e respondendo conteúdo inesperado, inclusive no meio de uma sequência de páginas, com e sem cópia guardada, e verificar o tipo de erro, o tempo até a resposta e a indicação de cópia desatualizada.

**Acceptance Scenarios**:

1. **Given** um dado consultado há pouco e ainda dentro da validade, **When** o consumidor o pede de novo, **Then** recebe a mesma resposta sem nova consulta à fonte, com a data de coleta da consulta original.
2. **Given** a fonte fora do ar ou sem responder dentro do prazo, e nenhuma cópia guardada, **When** o consumidor pede um dado, **Then** recebe um erro padronizado de "fonte indisponível" ou "fonte lenta".
3. **Given** a fonte fora do ar e uma cópia guardada já fora da validade, **When** o consumidor pede o dado, **Then** recebe a cópia, marcada como desatualizada e com a data de coleta original.
4. **Given** uma resposta que exige várias consultas à fonte e uma delas falha, **When** o consumidor pede o dado, **Then** recebe o erro padronizado (ou a cópia desatualizada inteira), e nunca uma resposta parcial sem aviso.
5. **Given** a fonte respondendo algo fora do formato esperado, **When** o consumidor pede o dado, **Then** recebe um erro padronizado de "resposta inesperada da fonte", sem valor parcial ou adivinhado.

---

### User Story 5 - Ver os votos individuais de uma votação (Priority: P3)

Como consumidor, peço os votos de uma votação nominal e recebo, para cada deputado, o nome parlamentar, o partido e a UF na data da votação e o voto registrado.

**Why this priority**: Permite conferir o resumo por partido e responder "como votou a bancada do meu estado". É P3 porque o resumo da história 2 já responde à pergunta-guia, e porque envolve dados de pessoas (Constituição VII).

**Independent Test**: Com respostas simuladas, pedir os votos de uma votação e conferir que cada deputado aparece uma vez, com os campos mínimos, e que a contagem por partido bate com a da história 2.

**Acceptance Scenarios**:

1. **Given** uma votação nominal, **When** o consumidor pede os votos, **Then** recebe cada deputado uma vez, com o identificador da fonte, o nome parlamentar, o partido e a UF na data da votação e o voto, e nenhum outro dado pessoal.
2. **Given** uma votação simbólica, **When** o consumidor pede os votos, **Then** recebe a indicação de que a votação não tem votos individuais, e não uma lista vazia sem explicação.
3. **Given** a lista de votos de uma votação, **When** o consumidor conta os votos por partido, **Then** o resultado é igual ao resumo por partido da mesma votação.

---

### User Story 6 - Saber se o serviço está saudável e como está sendo usado (Priority: P3)

Como desenvolvedor do laboratório, verifico se o serviço está no ar, acompanho os pedidos, os erros por tipo, o uso da cópia guardada e o tempo e o número de consultas à Câmara por pedido, e sigo um pedido pelo identificador de correlação.

**Why this priority**: Atende os padrões de serviço da constituição (saúde, métricas e correlação). Não muda o que o consumidor recebe.

**Independent Test**: Fazer alguns pedidos simulados (com acerto e falta da cópia e um erro da fonte), consultar as métricas e conferir as contagens; enviar um identificador de correlação e encontrá-lo na resposta e no registro.

**Acceptance Scenarios**:

1. **Given** o serviço no ar, **When** se verifica a saúde, **Then** a resposta é imediata e não depende da Câmara.
2. **Given** pedidos já atendidos, **When** se consultam as métricas, **Then** elas mostram os pedidos por rota, os erros por tipo, os acertos e as faltas da cópia guardada e o tempo e o número de consultas à fonte.
3. **Given** um pedido com identificador de correlação, **When** o serviço responde, **Then** devolve o mesmo identificador e o registra junto com o pedido. Sem identificador, o serviço gera um.

---

### Edge Cases

- **Identificação mal formada** (tipo desconhecido, número não numérico, ano com dois dígitos ou no futuro): "entrada inválida", sem consultar a fonte.
- **Mesma identificação para mais de uma proposição na fonte** (a PEC 45/2019 tem dois registros): o serviço não escolhe uma em silêncio; a busca devolve todas as candidatas, e a proposição é pedida pelo identificador da fonte (research R4).
- **Proposição apensada a outra**: a situação atual informa o apensamento, como a fonte publica, com a identificação da proposição principal quando disponível.
- **Tipos com siglas diferentes ao longo do tempo** (por exemplo, a mesma espécie com sigla antiga e nova): o serviço aceita a sigla atual e documenta no contrato os tipos oferecidos.
- **Partido que mudou de nome, se fundiu ou foi extinto**: o resumo por partido usa a sigla registrada na votação, na data da votação, e não a sigla atual do deputado.
- **Deputado que trocou de partido depois da votação**: entra na contagem do partido em que estava na votação.
- **Orientação de bloco ou de liderança** (governo, oposição, maioria, minoria) em vez de partido: vem separada das orientações de partido, com o nome como a fonte publica, e não entra no resumo por partido.
- **Votação com o mesmo deputado registrado duas vezes** ou com contagens da fonte que não fecham com os votos individuais: é "resposta inesperada da fonte", com o caso registrado para revisão, e não um número ajustado em silêncio.
- **Tipos de voto além de sim, não, abstenção e obstrução** (por exemplo, "Art. 17", que registra o presidente da sessão): aparecem com o nome normalizado, sem serem descartados nem somados a outro tipo.
- **Histórico de tramitação muito longo** (centenas de andamentos): vem inteiro, em ordem, sem lacunas entre as páginas da fonte.
- **Busca com muitos resultados**: o tamanho máximo de página documentado no contrato limita as consultas à fonte por pedido, seja qual for o total de resultados; o consumidor percorre as páginas (research R5).
- **Dados alterados na fonte entre duas páginas de uma busca** (uma proposição nova muda a ordem): a ordem estável documentada minimiza o efeito, e o contrato registra que a paginação reflete a fonte no momento da coleta.
- **Datas com e sem hora** (andamentos têm hora; apresentação, só data): devolvidas em formato padrão, sem inventar hora nem fuso que a fonte não informa.
- **Vários pedidos ao mesmo tempo pelo mesmo dado ainda não guardado**: uma consulta à fonte, compartilhada, inclusive na falha (a lição do E1).
- **Temas politicamente contestados**: o serviço apresenta os dados da fonte (resultado, votos e orientações) e não qualifica proposições, votos nem partidos (Constituição VIII).

## Requirements *(mandatory)*

### Functional Requirements

#### Proposições e tramitação

- **FR-001**: O serviço MUST devolver uma proposição a partir do identificador da fonte, encontrado pela busca por tipo, número e ano (FR-011), com o identificador da fonte, a ementa, a data de apresentação, os autores e a situação atual (fase, órgão com sigla e nome, último andamento e a data dele).
- **FR-002**: O serviço MUST devolver o histórico de tramitação de uma proposição, completo e em ordem cronológica, cada andamento com data, órgão e descrição.
- **FR-003**: O serviço MUST oferecer um conjunto de tipos de proposição documentado no contrato, com no mínimo projeto de lei, projeto de lei complementar, proposta de emenda à Constituição, medida provisória e projeto de decreto legislativo.
- **FR-004**: O serviço MUST NOT interpretar a situação de uma proposição (por exemplo, dizer que ela "vai ser aprovada" ou "está parada"); devolve a fase e os andamentos como a fonte publica, normalizados.

#### Votações

- **FR-005**: O serviço MUST devolver as votações de uma proposição em ordem cronológica, cada uma com identificador, data, órgão, descrição do que foi votado e resultado, e MUST devolver uma votação pelo seu identificador.
- **FR-006**: Para uma votação nominal pedida pelo identificador, o serviço MUST devolver um resumo por partido com a contagem de cada tipo de voto e a orientação da bancada, quando a fonte a publicar. As contagens MUST somar o total de votos registrados na votação.
- **FR-007**: O resumo por partido MUST usar o partido do deputado na data da votação, como registrado pela fonte.
- **FR-008**: Orientações de blocos, governo, oposição, maioria e minoria MUST vir separadas das orientações de partido.
- **FR-009**: Uma votação sem votos individuais (simbólica) MUST vir marcada como tal, sem contagens inventadas ou zeradas.
- **FR-010**: O serviço MUST devolver os votos individuais de uma votação nominal, com o identificador do deputado na fonte, o nome parlamentar, o partido e a UF na data da votação e o voto, e nenhum outro dado pessoal (User Story 5).

#### Busca e paginação

- **FR-011**: O serviço MUST buscar proposições por tipo, ano, palavra-chave na ementa e autor, combinando os filtros, e MUST exigir pelo menos um filtro.
- **FR-012**: A busca MUST seguir a paginação da ADR 0001 (página, itens, total e páginas; página além do fim devolve lista vazia), com o tamanho máximo de página documentado no contrato, independentemente da paginação da fonte.
- **FR-013**: A busca MUST devolver os resultados numa ordem estável documentada no contrato, sem repetições nem lacunas entre páginas consecutivas de uma mesma coleta.
- **FR-014**: A busca por palavra-chave MUST NOT depender de acentos nem de maiúsculas.
- **FR-015**: Um limite documentado no contrato MUST impedir que um único pedido gere um número excessivo de consultas à fonte.

#### Normalização

- **FR-016**: Datas MUST sair em formato padrão (data, ou data e hora quando a fonte informa a hora), sem fuso inventado. Siglas de tipo, partido, UF e órgão MUST sair num formato estável documentado no contrato. Tipos de voto MUST sair num vocabulário fechado, documentado, com um valor para os tipos que a fonte publicar fora dele.
- **FR-017**: O serviço MUST NOT descartar nem reclassificar em silêncio um valor que não reconhece; um valor fora do formato esperado é "resposta inesperada da fonte" ou sai marcado como não reconhecido, conforme documentado no contrato.

#### Procedência (Constituição II)

- **FR-018**: Toda resposta com dados MUST trazer a procedência (fonte, endereço consultado, documentação oficial e data e hora da coleta em UTC), conforme a ADR 0001, e o identificador da fonte de cada proposição e votação.
- **FR-019**: Uma resposta montada a partir de várias consultas à fonte MUST informar a data de coleta de forma que o consumidor saiba de quando é cada parte, ou a mais antiga delas, conforme documentado no contrato.
- **FR-020**: Uma resposta servida de cópia guardada MUST ter a data de coleta da consulta original, e uma cópia fora da validade MUST vir marcada como desatualizada.
- **FR-021**: O contrato MUST registrar as condições de uso da fonte como verificadas na ficha (sem licença formal; dados públicos e gratuitos; restrições a informações pessoais pelo Ato da Mesa 45/2012).

#### Dados pessoais (Constituição VII)

- **FR-022**: O serviço MUST expor, sobre deputados, apenas o identificador da fonte, o nome parlamentar, o partido e a UF. E-mail, foto, telefone, endereço e quaisquer outros dados pessoais MUST NOT ser devolvidos nem registrados.

#### Erros

- **FR-023**: Todos os erros MUST seguir o formato padronizado da ADR 0001, com os tipos entrada inválida, não encontrado, fonte indisponível, fonte lenta e resposta inesperada da fonte.
- **FR-024**: Entradas inválidas MUST ser rejeitadas antes de qualquer consulta à fonte.
- **FR-025**: Mensagens de erro MUST explicar o problema sem expor detalhes internos nem o corpo bruto da resposta da fonte.

#### Resiliência (Constituição V)

- **FR-026**: Cada pedido MUST ter um prazo máximo configurável, que vale para o conjunto das consultas à fonte que ele exigir.
- **FR-027**: O serviço MUST guardar uma cópia de cada dado obtido, com validade configurável, e atender pedidos pelo mesmo dado sem nova consulta enquanto ela for válida.
- **FR-028**: Quando a fonte falhar e houver cópia fora da validade, o serviço MUST devolver a cópia, marcada como desatualizada, em vez do erro.
- **FR-029**: Pedidos simultâneos pelo mesmo dado ainda não guardado MUST gerar uma única consulta à fonte, cujo resultado (inclusive o erro) é compartilhado.
- **FR-030**: Uma falha em qualquer uma das consultas que compõem uma resposta MUST resultar no erro padronizado ou na cópia desatualizada inteira, e nunca numa resposta parcial sem aviso.
- **FR-031**: O serviço MUST respeitar os limites de requisição da fonte, sem tentativas agressivas, e MUST NOT disparar consultas paralelas além de um limite configurável.

#### Contrato e operação (Constituição VI)

- **FR-032**: O serviço MUST ter um contrato publicado e versionado no repositório, legível por máquina, com rotas, parâmetros, respostas, erros e limites, e a conformidade com ele MUST ser verificada automaticamente.
- **FR-033**: O serviço MUST oferecer verificação de saúde que não consulta a fonte, métricas (pedidos por rota, erros por tipo, uso da cópia guardada, tempo e número de consultas à fonte) e identificador de correlação devolvido e registrado em cada pedido.
- **FR-034**: Prazo, validade da cópia, limites de busca e de consultas paralelas e endereço de escuta MUST ser configuráveis sem alterar o código. O serviço não precisa de credenciais.

#### Testes (Constituição IV)

- **FR-035**: Os testes automatizados MUST rodar sem acesso à rede, com respostas da fonte gravadas ou simuladas.

### Key Entities

- **Proposição**: identificador da fonte, tipo (sigla e nome), número, ano, ementa, data de apresentação, autores e situação atual.
- **Situação atual**: descrição da fase, órgão (sigla e nome), último andamento e a data dele, e apensamento quando houver.
- **Andamento (tramitação)**: data (com hora quando a fonte informa), órgão, descrição e sequência.
- **Autor**: nome e tipo (deputado, comissão, Poder Executivo, Senado e outros), como a fonte publica; quando deputado, também o identificador. A fonte não informa partido e UF na autoria (research R8).
- **Votação**: identificador da fonte, data, órgão, descrição do que foi votado, resultado, indicação de nominal ou simbólica, resumos por partido e orientações.
- **Resumo por partido**: sigla do partido na data da votação, contagem de cada tipo de voto e orientação da bancada (quando houver).
- **Orientação**: partido, bloco ou liderança, como a fonte publica, e a orientação dada.
- **Voto individual**: identificador do deputado, nome parlamentar, partido e UF na data da votação, e o voto.
- **Procedência**: fonte, endereço consultado, documentação oficial, data e hora da coleta (UTC) e indicação de cópia desatualizada, como na ADR 0001.
- **Erro padronizado**: tipo, título, código de status, detalhe e identificador de correlação.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A pergunta "em que fase está este projeto de lei e como cada partido votou?" é respondida com no máximo quatro pedidos ao serviço, cada um usando um identificador da resposta anterior (identificar a proposição, a situação, as votações e uma votação), todos com procedência. (Eram dois na primeira versão; a identificação não única e o custo dos votos levaram a quatro, ver research R4 e R7.)
- **SC-002**: Numa execução real com pelo menos 3 proposições conhecidas (incluindo uma com votação nominal em plenário), a situação atual, os andamentos e os resultados são idênticos aos publicados pela Câmara, em 100% dos itens comparados.
- **SC-003**: Numa execução real, as contagens por partido de pelo menos uma votação nominal são idênticas às obtidas contando os votos individuais publicados pela fonte, e somam o total de votos da votação.
- **SC-004**: Percorrendo todas as páginas de uma busca com tamanho de página diferente do da fonte, o consumidor recebe exatamente o mesmo conjunto de proposições da fonte, sem repetições nem faltas, conferido contra respostas gravadas.
- **SC-005**: 100% das respostas com dados trazem fonte, identificador da fonte e data de coleta, e nenhuma resposta traz e-mail, foto ou outro dado pessoal além dos permitidos.
- **SC-006**: Com o dado já guardado, 95% dos pedidos são respondidos em menos de meio segundo, medidos na máquina local, e pedidos repetidos dentro da validade geram zero consultas adicionais à fonte.
- **SC-007**: Com a fonte fora do ar ou sem responder, 100% dos pedidos recebem um erro padronizado ou a cópia desatualizada dentro do prazo configurado mais uma margem de 2 segundos.
- **SC-008**: A suíte de testes passa inteira com a rede bloqueada.
- **SC-009**: Seguindo só a documentação do experimento, alguém sai do repositório clonado e obtém a primeira resposta do serviço em menos de 5 minutos.

## Assumptions

- **Fonte**: a API de dados abertos da Câmara dos Deputados, conforme a ficha `discovery/fichas/camara-dados-abertos.md`: sem autenticação, JSON, paginada, sem licença formal, com dados públicos e gratuitos e restrições a informações pessoais pelo Ato da Mesa 45/2012.
- **A confirmar no plano**: os endereços e filtros de proposições, tramitações, votações, orientações e votos, o máximo atual de itens por página (100 segundo um tutorial de 2017, [parcial]) e se a fonte informa o total de resultados de uma busca. A ficha deixou essa leitura para o plano do E3. Se a fonte não informar o total, o plano decide como cumprir o FR-012 (por exemplo, a partir dos links de navegação) e registra a escolha.
- **Arquivos em lote**: a ficha cita arquivos anuais completos de proposições, votações e votos. O E3 consulta a API sob demanda; os arquivos ficam como alternativa registrada no `RESULTS.md` se a API se mostrar insuficiente, e como candidatos à ingestão agendada do roteiro.
- **Alcance no tempo**: as proposições que a fonte publica de forma completa (desde 2001, segundo a ficha). Proposições anteriores são servidas se a fonte as tiver, sem garantia de completude.
- **Votações**: as que a fonte associa à proposição, em plenário e em comissões, com o órgão identificado.
- **Validade da cópia**: 1 hora por padrão para situação, tramitação e votações recentes, porque a tramitação muda durante as sessões. Configurável. O plano pode adotar validade maior para dados que não mudam (votações encerradas).
- **Prazo da fonte**: 10 segundos por pedido por padrão, como no E1 e no E2, para o conjunto das consultas que o pedido exigir.
- **Autores**: devolvidos como a fonte publica (nome e tipo), com o identificador quando o autor for deputado.
- **Sem interpretação política**: o serviço apresenta dados e não qualifica proposições, votos, partidos nem deputados (Constituição VIII). Nada de "fiel ao governo", "traiu a bancada" ou "polêmico".
- **Dados pessoais**: nome parlamentar, partido e UF de deputados são dados de agentes públicos no exercício do mandato. O serviço não guarda dados pessoais além da cópia temporária das respostas e não registra nomes no log de pedidos.
- **Convenções**: procedência, erros, paginação, versionamento e observabilidade seguem a ADR 0001.
- **Código comum com o E1 e o E2**: o `RESULTS.md` do E2 registrou que cache, correlação, registro, métricas e erros foram copiados do E1 e são candidatos a uma biblioteca comum no terceiro serviço Python. Decidir se ela entra no E3 fica para o plano (Constituição X).
- **Dependências**: nenhuma infraestrutura além do próprio serviço (Constituição X).
