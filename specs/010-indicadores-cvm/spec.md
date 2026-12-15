# Feature Specification: E9 — Indicadores de empresas abertas (CVM)

**Feature Branch**: `010-indicadores-cvm`

**Created**: 2026-12-14

**Status**: Draft (esclarecida em 2026-12-14: a comparação entre duas formas de transformar os dados entra no E9; o escopo cobre só as demonstrações anuais. Ajustada no plano pela sondagem de 2026-12-15: comparativo do mesmo documento, dados pessoais do cadastro e anos dos arquivos)

**Input**: User description: nenhuma além do comando. Decisões do usuário em 2026-12-14:
1. A ideia do roteiro de transformar os dados com dbt sobre DuckDB entra no próprio E9, como comparação: os mesmos indicadores calculados de duas formas e conferidos contra os mesmos casos de referência.
2. O escopo cobre só as demonstrações financeiras anuais (DFP). As trimestrais (ITR) ficam de fora.

A spec foi escrita a partir de `docs/roteiro.md` e de duas outras fontes:
- **Do roteiro:** o E9 é "Indicadores de empresas abertas (CVM)", em Python, e ensina "arquivos grandes, demonstrações financeiras, cálculo de indicadores com premissas explícitas". Ele compara os indicadores com a Selic e o IPCA do E2 e mostra dados e premissas, sem recomendar investimentos (Constituição VIII). A ideia em aberto do dbt com DuckDB pergunta: "dbt + DuckDB compensam, contra pandas puro, para transformar os dados da CVM em indicadores?".
- **Do catálogo** (`discovery/sources.json`, `cvm-dados-abertos`): sem autenticação, acesso "trabalhoso" (hipótese), verificação parcial. O caminho é baixar arquivos periódicos. A fonte **ainda não tem ficha** em `discovery/fichas/`.
- **Da listagem pública do portal de dados da CVM** (lida em 2026-12-14, não verificada como documentação): há um arquivo compactado de DFP por ano, de 2010 a 2026, com cerca de 8 a 13 MB cada. Os arquivos de anos passados foram regravados em datas recentes, o que indica que a CVM os atualiza quando uma empresa reapresenta as demonstrações.

**Pergunta do experimento**: O que é preciso para transformar os arquivos anuais de demonstrações financeiras da CVM num serviço próprio? Ele precisa responder "como esta empresa aberta se saiu nos últimos anos, comparada com a Selic e a inflação?", com cada indicador acompanhado da fórmula, das contas usadas, da versão do documento e da procedência. Também precisa lidar com arquivos grandes, reapresentações e empresas cujas demonstrações não seguem o mesmo formato. E, como segunda lição, a do roteiro: uma ferramenta de transformação declarativa com testes nos dados, sobre um banco local em arquivo, compensa contra código de propósito geral para calcular esses indicadores? A resposta vem de medição, com os mesmos casos de referência, e não de impressão.

**Timebox**: 5 sessões curtas, uma a mais que o E6, pela comparação entre as duas formas de transformar (decisão 1). Se o prazo apertar, sai primeiro a busca de empresas por nome (US4): o consumidor continua pedindo pelo código da empresa. O corte fica registrado no `RESULTS.md`.

**Implementação**: um serviço só. As duas formas de transformar alimentam a mesma base e as mesmas respostas, e só uma delas fica ligada de cada vez. As convenções da ADR 0001 valem como nos experimentos anteriores.

## User Scenarios & Testing *(mandatory)*

Os consumidores do serviço são o desenvolvedor do laboratório e, mais tarde, outros serviços e um agente de IA. O agente vai usar o serviço para responder a uma nova pergunta-guia: "Como esta empresa aberta se saiu nos últimos anos, comparada com a Selic e a inflação?". Todos falam com o serviço pela rede, seguindo o contrato publicado. O operador é o desenvolvedor, que carrega e atualiza os anos.

### User Story 1 - Indicadores anuais de uma empresa (Priority: P1)

Como consumidor, informo uma empresa aberta e um intervalo de anos e recebo, para cada ano, os valores das demonstrações (receita, lucro, patrimônio, ativo, dívida e caixa) e os indicadores calculados a partir deles (margem, retorno sobre o patrimônio, endividamento e liquidez). Cada indicador vem com a fórmula, as contas usadas, a versão do documento de origem e a procedência.

**Why this priority**: É o centro do experimento e o que a pergunta-guia precisa. Sozinha, já responde "como esta empresa se saiu?".

**Independent Test**: Com uma base carregada a partir de arquivos gravados (fixtures) com poucas empresas, pedir os indicadores de uma empresa num intervalo e conferir cada valor contra o cálculo à mão, a fórmula, as contas, a versão e a procedência.

**Acceptance Scenarios**:

1. **Given** uma empresa com demonstrações em todos os anos pedidos, **When** o consumidor pede os indicadores, **Then** recebe um item por ano, em ordem cronológica, com os valores-base em reais, os indicadores, a fórmula de cada um, as contas usadas, a versão do documento e a procedência (arquivo de origem, data de publicação da versão e data da coleta).
2. **Given** uma empresa que publica demonstrações consolidadas, **When** o consumidor pede os indicadores, **Then** os números vêm das consolidadas, e a resposta diz isso. Se a empresa só publica a individual num ano, aquele ano usa a individual e diz isso no próprio item.
3. **Given** um ano em que um indicador não pode ser calculado (patrimônio negativo ou zero, receita zero, conta ausente), **When** o consumidor pede os indicadores, **Then** aquele indicador vem vazio, com o motivo, e os outros indicadores do ano continuam presentes.
4. **Given** uma instituição financeira (banco ou seguradora), cujas demonstrações têm outro formato, **When** o consumidor pede os indicadores, **Then** os indicadores que não se aplicam a esse formato vêm vazios com o motivo "não se aplica a instituições financeiras", e nada é calculado com contas de significado diferente.
5. **Given** um ano sem demonstração entregue pela empresa, **When** o consumidor pede os indicadores, **Then** o ano aparece como não entregue, sem valores, e não é omitido nem estimado.

---

### User Story 2 - Carregar e atualizar os anos da CVM (Priority: P1)

Como operador, carrego um ou mais anos de demonstrações anuais a partir dos arquivos da CVM e sei, a qualquer momento, quais anos a base tem, de quando é cada um e se a CVM publicou uma versão mais nova. Quando uma empresa reapresenta as demonstrações, a base passa a usar a versão mais recente, sem duplicar números.

**Why this priority**: Sem a base, não há indicador. É também a lição de "arquivos grandes" do roteiro: os arquivos não são consultados a cada pedido, e o custo da carga é medido.

**Independent Test**: Com arquivos gravados de dois anos (um deles com uma reapresentação), carregar os anos, consultar o estado da base, carregar de novo uma versão mais nova de um ano e conferir que os números mudaram só onde houve reapresentação e que nada foi duplicado.

**Acceptance Scenarios**:

1. **Given** uma base vazia, **When** o operador carrega um ano, **Then** a base passa a responder por aquele ano, e o estado mostra o ano, a data da coleta, a data do arquivo na CVM, a quantidade de empresas e o tempo da carga.
2. **Given** um ano já carregado e uma versão mais nova do arquivo na CVM, **When** o operador carrega o ano de novo, **Then** os documentos reapresentados passam a valer na versão mais recente, os demais continuam iguais, e nenhum número aparece duas vezes.
3. **Given** um ano já carregado e o mesmo arquivo na CVM, **When** o operador carrega o ano de novo, **Then** a carga termina sem mudar nada e diz que o arquivo não mudou.
4. **Given** uma carga interrompida no meio (arquivo corrompido, queda da fonte, falta de espaço), **When** o operador consulta a base, **Then** ela continua respondendo com os dados de antes da carga, e o estado mostra a falha e o motivo.
5. **Given** o ano corrente, cujo arquivo ainda está sendo preenchido pela CVM, **When** o operador o carrega, **Then** a base aceita o ano, e o estado e as respostas desse ano avisam que ele pode estar incompleto.

---

### User Story 3 - Comparar com a Selic e o IPCA (Priority: P2)

Como consumidor, junto aos indicadores de cada ano quero ver a Selic e o IPCA daquele ano e o crescimento da receita e do lucro descontada a inflação. Os números aparecem lado a lado, com as premissas, e o serviço não diz se o resultado foi bom ou ruim.

**Why this priority**: É a comparação que o roteiro pede para o E9 e que torna os números legíveis (um crescimento nominal de 8% num ano de IPCA de 10% é uma queda real). É P2 porque depende do serviço do E2 e porque a história 1 já responde à pergunta sem ela.

**Independent Test**: Com respostas simuladas do serviço do E2, pedir os indicadores com a comparação e conferir a Selic e o IPCA de cada ano, o crescimento real calculado à mão e as premissas.

**Acceptance Scenarios**:

1. **Given** uma empresa com dois ou mais anos seguidos, **When** o consumidor pede os indicadores com a comparação, **Then** cada ano traz a Selic acumulada no ano, o IPCA do ano e o crescimento nominal e real da receita e do lucro em relação ao ano anterior, com a fórmula do crescimento real e a procedência das séries do E2.
2. **Given** um ano em que a Selic ou o IPCA ainda não fecharam (o ano corrente), **When** o consumidor pede a comparação, **Then** aquele ano vem sem a comparação, com o motivo, e não com um valor parcial apresentado como do ano todo.
3. **Given** o serviço do E2 fora do ar, **When** o consumidor pede os indicadores com a comparação, **Then** recebe os indicadores da empresa normalmente, e a parte da comparação vem ausente com o motivo, ou a cópia desatualizada marcada como tal.
4. **Given** qualquer resposta com comparação, **When** o consumidor a lê, **Then** ela não traz palavras de juízo (como "bom", "ruim", "atrativo", "acima do esperado") nem sugestão de compra ou venda.

---

### User Story 4 - Encontrar a empresa (Priority: P2)

Como consumidor, procuro uma empresa pelo nome ou pelo CNPJ e recebo as empresas que combinam, com o código na CVM, o nome, o CNPJ, a situação do registro e os anos com demonstração na base.

**Why this priority**: Um agente de IA recebe o nome da empresa, e não o código na CVM. É P2 porque, sem ela, o consumidor ainda pede pelo código. É a primeira a sair se o prazo apertar.

**Independent Test**: Com a base de fixtures, procurar por parte do nome (com e sem acento e com maiúsculas diferentes) e por CNPJ, com e sem pontuação, e conferir os resultados.

**Acceptance Scenarios**:

1. **Given** a base carregada, **When** o consumidor procura por parte do nome, **Then** recebe as empresas que combinam, sem diferenciar maiúsculas nem acentos, com código, nome, CNPJ, situação do registro e anos disponíveis.
2. **Given** um CNPJ com ou sem pontuação, **When** o consumidor procura por ele, **Then** recebe a empresa correspondente, ou uma lista vazia se não houver.
3. **Given** uma empresa que mudou de nome ao longo dos anos, **When** o consumidor procura pelo nome antigo ou pelo atual, **Then** encontra a mesma empresa, com o nome mais recente na resposta.

---

### User Story 5 - Comparar as duas formas de transformar (Priority: P2)

Como desenvolvedor do laboratório, calculo os mesmos indicadores de duas formas: com uma ferramenta de transformação declarativa, com testes nos dados, sobre um banco local em arquivo, e com código de propósito geral. Confiro que as duas produzem exatamente os mesmos números nos casos de referência e meço o que cada uma custa.

**Why this priority**: É a segunda pergunta do experimento (decisão 1) e alimenta uma decisão do produto (ADR 0004): como fazer a etapa de transformação. É P2 porque a história 1 entrega o serviço com qualquer uma das duas.

**Independent Test**: Carregar a mesma base de fixtures com cada forma, comparar todos os valores e indicadores de todas as empresas e anos, e conferir que são idênticos. Registrar as medições.

**Acceptance Scenarios**:

1. **Given** os mesmos arquivos de entrada, **When** a base é carregada com cada uma das formas, **Then** todos os valores-base e indicadores de todas as empresas e anos são idênticos, até o centavo e até a última casa decimal publicada.
2. **Given** as duas formas prontas, **When** o desenvolvedor mede, **Then** o `RESULTS.md` registra, para cada uma: o tempo de carga de um ano e de todos os anos, a memória máxima, o tamanho do código e das regras de negócio, o que os testes nos dados pegaram que os testes de código não pegam (e o contrário), e o esforço para adicionar um indicador novo.
3. **Given** um indicador novo adicionado às duas formas, **When** as duas recalculam, **Then** os resultados continuam idênticos, e o esforço de cada uma fica registrado.
4. **Given** as medições, **When** o experimento fecha, **Then** a conclusão diz qual forma o produto deve usar e por quê, sem declarar vencedor antes de medir (Constituição, fluxo de trabalho).

---

### User Story 6 - Comportamento previsível quando algo falha (Priority: P2)

Como consumidor, quero saber exatamente o que aconteceu quando o serviço não consegue me dar o dado: se a empresa não existe, se o ano não está carregado, se a demonstração tem algo fora do padrão ou se o serviço do E2 não respondeu.

**Why this priority**: Os arquivos da CVM são publicados pelas empresas e podem ter contas faltando, valores em escalas diferentes e reapresentações. Tratar isso é parte da lição (Constituição III e V).

**Independent Test**: Com fixtures de casos fora do padrão (conta ausente, escala em milhares, linha duplicada, ano não carregado, empresa inexistente) e com o E2 simulado fora do ar, conferir o tipo de erro ou o aviso em cada caso.

**Acceptance Scenarios**:

1. **Given** um código de empresa que não existe na base, **When** o consumidor pede os indicadores, **Then** recebe "não encontrado".
2. **Given** um intervalo com anos que a base ainda não tem, **When** o consumidor pede os indicadores, **Then** recebe os anos que existem e a lista dos anos não carregados, e não um erro, desde que ao menos um ano esteja carregado. Sem nenhum ano carregado, recebe um erro que diz quais anos faltam.
3. **Given** uma demonstração com valores em milhares de reais, **When** o consumidor pede os indicadores, **Then** os valores vêm convertidos para reais, sem perda de precisão, e a escala original fica registrada na procedência.
4. **Given** uma demonstração com algo que o serviço não sabe interpretar (moeda diferente do real, conta repetida com valores diferentes, data de fim de exercício fora do ano), **When** o consumidor pede os indicadores, **Then** aquele ano da empresa vem marcado como fora do padrão, com o motivo, sem número adivinhado.

---

### User Story 7 - Saber se o serviço está saudável e como está sendo usado (Priority: P3)

Como desenvolvedor do laboratório, verifico se o serviço está no ar, acompanho os pedidos, os erros por tipo, o tempo de resposta e o estado da base, e sigo um pedido pelo identificador de correlação.

**Why this priority**: Atende os padrões de serviço da constituição (saúde, métricas e correlação). Não muda o que o consumidor recebe.

**Independent Test**: Fazer alguns pedidos com a base de fixtures (com acerto e um erro), consultar as métricas e conferir as contagens; enviar um identificador de correlação e encontrá-lo na resposta e no registro.

**Acceptance Scenarios**:

1. **Given** o serviço no ar, **When** se verifica a saúde, **Then** a resposta é imediata e não depende da CVM nem do E2.
2. **Given** pedidos e cargas já feitos, **When** se consultam as métricas, **Then** elas mostram os pedidos por rota, os erros por tipo, o tempo de resposta, os anos carregados e o tempo e o resultado da última carga de cada ano.
3. **Given** um pedido com identificador de correlação, **When** o serviço responde, **Then** devolve o mesmo identificador e o registra junto com o pedido. Sem identificador, o serviço gera um.

---

### Edge Cases

- **Reapresentação:** a mesma empresa e o mesmo ano aparecem em mais de uma versão do documento. Vale a versão mais recente, e a resposta traz o número da versão e a data em que foi entregue.
- **Ano comparativo dentro do arquivo:** a demonstração de um ano traz também os números do ano anterior, como comparação. Os números de cada ano vêm da demonstração daquele ano. O patrimônio do início do ano e os números do ano anterior usados nos crescimentos vêm do comparativo do **mesmo documento**, e não do documento do ano anterior, porque a empresa pode tê-lo reapresentado ali (na sondagem, cerca de 5% dos números de um ano mudam no comparativo do ano seguinte). Isso fica registrado como premissa, e o serviço não mistura as duas fontes num mesmo cálculo.
- **Escala da moeda:** a mesma conta pode vir em reais ou em milhares de reais conforme a empresa. Tudo é devolvido em reais.
- **Patrimônio líquido negativo ou zero:** o retorno sobre o patrimônio e o endividamento sobre o patrimônio não são calculados, com o motivo. Não se devolve um percentual sem sentido.
- **Indicadores com média do ano:** quando a fórmula usa a média entre o início e o fim do ano (por exemplo, o patrimônio médio) e falta o ano anterior, o indicador usa só o fim do ano e diz isso, ou vem vazio, conforme a premissa publicada no contrato.
- **Instituições financeiras e seguradoras:** formato próprio de demonstração. Os indicadores que dependem de contas sem equivalente vêm como "não se aplica".
- **Empresa com mais de um código na CVM ou CNPJ repetido:** a busca mostra todos, e cada código tem os seus anos. O serviço não junta empresas diferentes.
- **Empresa com registro cancelado:** os anos já publicados continuam disponíveis, e a situação do registro aparece na resposta.
- **Exercício que não termina em 31 de dezembro:** o ano do item é o do fim do exercício, e a data de fim vem na resposta. Uma data inválida é "fora do padrão".
- **Lucro atribuído aos controladores e aos não controladores:** o retorno sobre o patrimônio usa o lucro e o patrimônio dos controladores, quando a demonstração os separa, e a fórmula diz isso.
- **Intervalo de anos invertido, ano antes do primeiro arquivo ou intervalo longo demais:** "entrada inválida", com o limite no detalhe, sem tocar na base.
- **Ano corrente:** o arquivo ainda está sendo preenchido, e o ano pode estar incompleto. A comparação com a Selic e o IPCA não é feita para ele.
- **Arquivo da CVM indisponível ou corrompido durante a carga:** a carga falha com o motivo, e a base continua como estava.
- **Dois pedidos de carga do mesmo ano ao mesmo tempo:** só um roda. O outro recebe o estado da carga em curso.
- **Pedidos de consulta durante uma carga:** continuam sendo atendidos com os dados de antes, até a carga terminar.
- **Dados pessoais:** as demonstrações anuais não trazem dados de pessoas físicas, mas o cadastro de companhias traz o nome, o endereço, o telefone e o e-mail do responsável pela empresa, e os pareceres dos auditores podem trazer nomes. O serviço lê do cadastro só as colunas da empresa e não lê os pareceres. Outros documentos com dados de pessoas (como os formulários de referência) ficam fora do escopo (Constituição VII).

## Requirements *(mandatory)*

### Functional Requirements

#### Base e carga

- **FR-001**: O serviço MUST carregar as demonstrações anuais de um ano a partir do arquivo oficial da CVM, a pedido do operador, e responder às consultas a partir da base carregada, sem baixar nem ler os arquivos a cada pedido.
- **FR-002**: Uma carga MUST ser atômica por ano: ou o ano passa inteiro para a nova versão, ou a base continua como estava. As consultas MUST continuar sendo atendidas durante a carga.
- **FR-003**: Quando houver mais de uma versão de um documento (reapresentação), MUST valer a versão mais recente. A base MUST NOT ter números duplicados de uma mesma empresa, ano e conta.
- **FR-004**: Uma nova carga de um arquivo que não mudou MUST terminar sem alterar a base e dizer isso.
- **FR-005**: O serviço MUST mostrar o estado da base: os anos carregados e, para cada um, a data da coleta, a data do arquivo na CVM, a quantidade de empresas, o tempo e o resultado da última carga, e o aviso de ano possivelmente incompleto.
- **FR-006**: Duas cargas do mesmo ano MUST NOT rodar ao mesmo tempo.

#### Indicadores

- **FR-007**: O serviço MUST devolver, para uma empresa e um intervalo de anos, um item por ano em ordem cronológica, com os valores-base (receita líquida, lucro líquido, lucro atribuído aos controladores, patrimônio líquido, patrimônio dos controladores, ativo total, ativo e passivo circulantes, dívida bruta e caixa) e os indicadores: margem líquida, retorno sobre o patrimônio, dívida líquida sobre o patrimônio e liquidez corrente.
- **FR-008**: Cada indicador MUST vir com a fórmula, as contas da demonstração usadas e a premissa (por exemplo, consolidada ou individual, patrimônio do fim do ano ou médio). Um catálogo de indicadores MUST descrever cada um, sem consultar a base.
- **FR-009**: Um indicador que não pode ser calculado MUST vir vazio, com o motivo (conta ausente, denominador zero ou negativo, não se aplica ao formato da empresa). O serviço MUST NOT estimar, interpolar nem preencher valores.
- **FR-010**: Os números MUST vir das demonstrações consolidadas quando existirem, e das individuais quando não, com a escolha indicada em cada ano.
- **FR-011**: Valores monetários MUST ser devolvidos em reais, convertidos da escala publicada sem perda de precisão. Percentuais e razões MUST usar uma regra de arredondamento única, documentada no contrato, aplicada só na resposta, nunca no meio do cálculo.
- **FR-012**: Um ano sem demonstração entregue MUST aparecer como não entregue, e um ano com dado fora do padrão MUST aparecer como fora do padrão, com o motivo.
- **FR-013**: Os indicadores que dependem de contas sem equivalente nas demonstrações de instituições financeiras e seguradoras MUST vir como "não se aplica".

#### Comparação com a Selic e o IPCA (User Story 3)

- **FR-014**: A pedido do consumidor, cada ano MUST trazer a Selic acumulada no ano e o IPCA do ano, obtidos do serviço do E2, e o crescimento nominal e real da receita e do lucro em relação ao ano anterior, com a fórmula do crescimento real.
- **FR-015**: A comparação MUST NOT ser feita para um ano em que a Selic ou o IPCA ainda não fecharam, e MUST dizer o motivo.
- **FR-016**: Uma falha do serviço do E2 MUST NOT impedir a resposta dos indicadores. A comparação vem ausente com o motivo, ou como cópia desatualizada, marcada.
- **FR-017**: Respostas MUST NOT trazer juízo de valor, classificação ou recomendação (comprar, vender, bom, ruim, atrativo). O serviço apresenta números, fórmulas e premissas (Constituição VIII).

#### Busca (User Story 4)

- **FR-018**: O serviço MUST encontrar empresas por parte do nome, sem diferenciar maiúsculas nem acentos, incluindo nomes antigos, e por CNPJ, com ou sem pontuação. Cada resultado traz o código na CVM, o nome mais recente, o CNPJ, a situação do registro e os anos disponíveis.

#### Procedência (Constituição II)

- **FR-019**: Toda resposta com dados MUST trazer a procedência conforme a ADR 0001: a fonte, o arquivo de origem, a data do arquivo na CVM, a data da coleta e, para cada ano, a versão do documento e a data em que a empresa o entregou.
- **FR-020**: O serviço MUST informar a licença e os termos de uso dos dados da CVM na documentação do contrato, conforme a ficha da fonte.

#### Duas formas de transformar (User Story 5)

- **FR-021**: Os indicadores MUST poder ser calculados por duas formas de transformação, escolhidas por configuração, que produzem a mesma base e as mesmas respostas.
- **FR-022**: Um teste automatizado MUST conferir que as duas formas produzem valores idênticos para todas as empresas e anos dos casos de referência.
- **FR-023**: As regras de cada indicador MUST ter testes nos dados (por exemplo, unicidade por empresa, ano e conta; contas obrigatórias presentes; indicadores dentro de faixas plausíveis), e as violações MUST aparecer no estado da carga, sem derrubar a carga inteira.

#### Erros

- **FR-024**: Todos os erros MUST seguir o formato padronizado da ADR 0001, com os tipos entrada inválida, não encontrado, ano não carregado, fonte indisponível e resposta inesperada da fonte.
- **FR-025**: Entradas inválidas (código mal formado, ano fora da faixa, intervalo invertido ou acima do limite) MUST ser rejeitadas antes de tocar na base.
- **FR-026**: Mensagens de erro MUST explicar o problema sem expor detalhes internos.

#### Resiliência (Constituição V)

- **FR-027**: O download dos arquivos da CVM e as consultas ao E2 MUST ter prazo máximo configurável. A queda da CVM MUST afetar só as cargas, e a do E2 só a comparação.
- **FR-028**: As consultas ao E2 MUST usar uma cópia guardada com validade, para não consultar o E2 a cada pedido pela mesma série e ano.

#### Contrato e operação (Constituição VI)

- **FR-029**: O serviço MUST ter um contrato publicado e versionado no repositório, legível por máquina, com rotas, parâmetros, respostas, erros e limites, e a conformidade com ele MUST ser verificada automaticamente.
- **FR-030**: O serviço MUST oferecer verificação de saúde que não depende da CVM nem do E2, métricas (pedidos por rota, erros por tipo, tempo de resposta, anos carregados, tempo e resultado das cargas) e identificador de correlação devolvido e registrado em cada pedido.
- **FR-031**: Prazos, local da base, endereço do E2, forma de transformação, limite de intervalo e endereço de escuta MUST ser configuráveis sem alterar o código. O serviço não precisa de credenciais.

#### Testes (Constituição IV)

- **FR-032**: Os testes automatizados MUST rodar sem acesso à rede, com arquivos da CVM gravados (recortes pequenos dos arquivos reais) e respostas do E2 simuladas.

### Key Entities

- **Empresa**: código na CVM, CNPJ, nome mais recente e nomes anteriores, situação do registro e formato das demonstrações (geral, instituição financeira ou seguradora).
- **Documento anual**: empresa, ano, data de fim do exercício, versão, data de entrega, tipo (consolidada ou individual), escala da moeda e arquivo de origem.
- **Conta**: código e descrição da conta na demonstração e o valor em reais, ligada a um documento anual.
- **Indicador**: nome, fórmula, contas usadas, premissa e regra de arredondamento, descritos num catálogo.
- **Resultado anual**: valores-base e indicadores de uma empresa num ano, com o motivo de cada valor vazio e a situação do ano (entregue, não entregue, fora do padrão, possivelmente incompleto).
- **Comparação macro**: Selic acumulada e IPCA de um ano, crescimento nominal e real, e a procedência das séries do E2.
- **Carga**: ano, data da coleta, data do arquivo na CVM, resultado, tempo, quantidade de empresas, violações dos testes nos dados e forma de transformação usada.
- **Procedência**: fonte, arquivo, datas, versão do documento e indicação de cópia desatualizada, como na ADR 0001.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A pergunta "como esta empresa aberta se saiu nos últimos anos, comparada com a Selic e a inflação?" é respondida por um único pedido, com os indicadores de cada ano, a Selic e o IPCA, as fórmulas, as premissas e a procedência.
- **SC-002**: Numa execução real, para ao menos 5 empresas não financeiras de setores diferentes e 3 anos cada, a receita, o lucro e o patrimônio devolvidos são idênticos aos publicados pela empresa na demonstração entregue à CVM, em 100% dos valores comparados.
- **SC-003**: Para todos os casos de referência, os indicadores devolvidos são idênticos a um cálculo independente feito à parte, em 100% dos valores.
- **SC-004**: As duas formas de transformar produzem valores idênticos em 100% das empresas, anos e indicadores dos casos de referência, e também na carga real de ao menos 3 anos completos.
- **SC-005**: A carga de todos os anos disponíveis termina na máquina local, e o tempo e a memória máxima de cada forma de transformar ficam registrados. Uma nova carga de um ano sem mudança termina em menos de 10 segundos.
- **SC-006**: 95% das consultas de indicadores de uma empresa em 10 anos respondem em menos de meio segundo, medidas na máquina local, sem o E2.
- **SC-007**: 100% das respostas com dados trazem a fonte, o arquivo, a versão do documento e a data da coleta, e nenhuma resposta traz juízo de valor ou recomendação.
- **SC-008**: Com o E2 fora do ar, 100% dos pedidos de indicadores com comparação recebem os indicadores, com a comparação ausente e o motivo ou com a cópia desatualizada marcada.
- **SC-009**: A suíte de testes passa inteira com a rede bloqueada.
- **SC-010**: Seguindo só a documentação do experimento, alguém sai do repositório clonado e obtém a primeira resposta do serviço, com a base de exemplo, em menos de 5 minutos.

## Assumptions

- **Fonte**: o portal de dados abertos da CVM, conjunto "Companhias Abertas: Documentos: Demonstrações Financeiras Padronizadas (DFP)". O catálogo registra sem autenticação e verificação parcial. A fonte **ainda não tem ficha**, e a ficha (acesso, formato, licença, termos de uso, frequência de atualização e estabilidade) é a primeira fase do experimento. As classificações dela são não verificadas até conferidas na documentação oficial. Se a ficha mostrar um impedimento (licença incompatível, formato instável), o motivo vai para o `RESULTS.md`, e o escopo é revisto.
- **Cadastro das empresas**: o nome, o CNPJ e a situação do registro vêm do cadastro de companhias abertas que a CVM publica no mesmo portal, a confirmar na ficha.
- **Anos**: de 2010, o primeiro arquivo da listagem, até o ano corrente. O arquivo de um ano traz os exercícios **terminados** naquele ano (o de 2026 já tem exercícios terminados em março e junho). O ano é marcado como possivelmente incompleto enquanto as empresas ainda podem estar entregando. O catálogo oficial fala em demonstrações "dos últimos cinco anos", embora os arquivos comecem em 2010: os anos antigos ficam como parcialmente verificados.
- **Indicadores**: o catálogo inicial é o do FR-007. As fórmulas exatas, as contas usadas e a escolha entre patrimônio do fim do ano e médio são decididas no plano, a partir das contas padronizadas da CVM, e publicadas no contrato. Indicadores que dependem de dados fora das demonstrações (como cotação e valor de mercado) ficam fora do escopo.
- **Selic e IPCA do ano**: vêm do serviço do E2, que já é a fonte desses números no laboratório. A Selic do ano é a acumulada no ano, e o IPCA do ano é o acumulado de janeiro a dezembro. As séries exatas são escolhidas no plano, entre as do catálogo do E2, ou acrescentadas a ele se faltarem.
- **Crescimento real**: deflacionado pelo IPCA do ano, com a fórmula publicada no contrato. É um cálculo com premissa explícita, e não uma avaliação.
- **Duas formas de transformar**: a declarativa é a da ideia em aberto do roteiro (decisão 1), e a de propósito geral é código na linguagem do serviço. A escolha exata das ferramentas e das versões fica para o plano. A extração (download e leitura dos arquivos) é a mesma para as duas: só a transformação muda.
- **Base local**: um arquivo local, sem servidor de banco (Constituição X). Não há infraestrutura nova.
- **Escrita**: a base só é alterada pelas cargas do operador. As consultas são só leitura.
- **Sem recomendação**: o serviço apresenta dados, fórmulas e premissas, e não interpreta nem recomenda investimentos (Constituição VIII).
- **Dados pessoais**: nenhum nas demonstrações anuais. Documentos com dados de pessoas físicas ficam fora (Constituição VII).
- **Convenções**: procedência, erros, versionamento e observabilidade seguem a ADR 0001. A paginação da ADR vale para a busca de empresas.
- **Dependências**: o serviço do E2, só para a comparação (US3). Nenhuma infraestrutura além do próprio serviço e do arquivo da base.
