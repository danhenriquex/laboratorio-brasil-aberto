# Feature Specification: E5 — Simulador de crédito (SAC e Price)

**Feature Branch**: `008-simulador-credito`

**Created**: 2026-12-13

**Status**: Draft (ajustada no plano em 2026-12-13: premissas de IOF, CET e taxa média conferidas nas fontes oficiais; ver research R8, R9 e R11)

**Input**: User description: "E5 — Simulador de crédito (SAC e Price), em Java. Pergunta: como modelar um domínio de cálculo financeiro com precisão decimal exata e regras trocáveis, exposto como serviço com o contrato da ADR 0001? O serviço recebe valor financiado, taxa de juros (mensal ou anual), prazo em meses e sistema de amortização (SAC ou Price), e devolve a tabela de parcelas (número, parcela, juros, amortização e saldo devedor), os totais pagos e os juros totais, com arredondamento documentado e centavos que fecham no saldo zero. Também compara os dois sistemas para a mesma entrada. É cálculo puro. Não recomenda crédito nem investimento (Constituição VIII) e explica as premissas do cálculo." Decisões do usuário em 2026-12-13: (1) incluir IOF, seguro, tarifas e o CET; (2) a taxa pode ser informada pelo usuário ou tirada da Selic publicada pelo serviço do E2, à escolha do usuário; (3) incluir carência e amortização extraordinária; (4) oferecer também, como taxa de referência, a taxa média de mercado publicada pelo Banco Central por modalidade de crédito (por exemplo, veículos e imóveis). Implementação só em Java, sem comparação entre linguagens (escrito a partir de `docs/roteiro.md`).

**Pergunta do experimento**: Como modelar um domínio de cálculo financeiro com precisão decimal exata e regras trocáveis (sistema de amortização, custos, carência, amortização extraordinária), exposto como serviço com o contrato da ADR 0001, de modo que cada centavo da tabela seja explicável e os totais fechem sem ajuste escondido? E, como lição do roteiro para o E5, o que a modelagem de domínio custa e o que ela devolve quando as regras se combinam?

**Timebox**: 4 sessões curtas, uma a mais que o E2 e o E3, pelo escopo de custos, carência e amortização extraordinária. Se o prazo apertar, sai primeiro a amortização extraordinária (P3) e depois a carência (P3); o que sair fica registrado no `RESULTS.md` como não feito.

**Implementação**: uma só, em Java, conforme o roteiro. As convenções da ADR 0001 valem como no E1 a E3.

## User Scenarios & Testing *(mandatory)*

Os consumidores do serviço são o desenvolvedor do laboratório e, mais tarde, outros serviços e um agente de IA, que pode usá-lo para mostrar o custo de um financiamento. Todos falam com o serviço pela rede, seguindo o contrato publicado. O serviço calcula; ele não oferece crédito, não recomenda um sistema nem uma operação, e não coleta dados de quem simula.

### User Story 1 - Simular um financiamento em SAC ou Price (Priority: P1)

Como consumidor, informo o valor financiado, a taxa de juros (mensal ou anual), o prazo em meses e o sistema de amortização, e recebo a tabela completa de parcelas (número, data de vencimento, parcela, juros, amortização e saldo devedor depois do pagamento), o total pago, o total de juros e as premissas usadas no cálculo.

**Why this priority**: É o núcleo do experimento: o domínio, a precisão decimal e a regra de arredondamento. Sozinha, já é uma calculadora útil.

**Independent Test**: Simular casos de referência em SAC e em Price e conferir cada linha da tabela, os totais e o saldo final zero, contra valores calculados de forma independente.

**Acceptance Scenarios**:

1. **Given** valor de R$ 100.000,00, taxa de 1% ao mês, 12 meses e Price, **When** o consumidor simula, **Then** recebe 12 parcelas de mesmo valor (salvo o ajuste de centavos da última, se houver), juros decrescentes, amortização crescente e saldo final exatamente zero.
2. **Given** a mesma entrada em SAC, **When** o consumidor simula, **Then** recebe amortização constante (salvo o ajuste de centavos), juros e parcelas decrescentes e saldo final exatamente zero.
3. **Given** qualquer simulação válida, **When** o consumidor soma as amortizações da tabela, **Then** a soma é exatamente o valor financiado; **and** a soma das parcelas é exatamente o total pago; **and** a soma dos juros é exatamente o total de juros.
4. **Given** uma taxa anual, **When** o consumidor simula, **Then** a resposta informa a taxa mensal equivalente usada, com a regra de conversão nas premissas.
5. **Given** taxa de 0%, **When** o consumidor simula em Price ou em SAC, **Then** recebe parcelas sem juros que somam o valor financiado, e não um erro.
6. **Given** uma entrada inválida (valor ou prazo zero ou negativo, taxa negativa, sistema desconhecido, prazo acima do máximo), **When** o consumidor simula, **Then** recebe "entrada inválida" com a explicação de cada campo recusado.

---

### User Story 2 - Comparar SAC e Price para a mesma entrada (Priority: P2)

Como consumidor, informo uma vez os dados do financiamento e recebo as duas simulações lado a lado, com a primeira e a última parcela, a maior parcela, o total pago e o total de juros de cada uma, e as diferenças entre elas.

**Why this priority**: É a pergunta mais comum de quem simula ("qual a diferença entre SAC e Price?"). Depende da história 1 e não traz regra nova, por isso é P2.

**Independent Test**: Comparar um caso de referência e conferir que cada lado é idêntico à simulação isolada do mesmo sistema, e que as diferenças batem.

**Acceptance Scenarios**:

1. **Given** uma entrada válida, **When** o consumidor pede a comparação, **Then** recebe o resumo de SAC e de Price e as diferenças de total pago e de juros, e cada resumo é idêntico ao da simulação isolada do mesmo sistema.
2. **Given** a comparação, **When** o consumidor lê a resposta, **Then** ela apresenta os números e as premissas, sem dizer qual sistema é melhor nem recomendar um deles (Constituição VIII).
3. **Given** a comparação com custos, carência ou amortização extraordinária (histórias 3, 5 e 6), **When** o consumidor a pede, **Then** as mesmas condições valem para os dois sistemas.

---

### User Story 3 - Ver o custo total: IOF, seguro, tarifas e CET (Priority: P2)

Como consumidor, informo, além dos juros, o tipo de tomador (pessoa física ou jurídica), o seguro, as tarifas e se o IOF e as tarifas são pagos à vista ou incorporados ao financiamento, e recebo o IOF calculado, o seguro em cada parcela, as tarifas, o valor efetivamente liberado, o total pago com todos os custos e o Custo Efetivo Total (CET) mensal e anual.

**Why this priority**: Os juros sozinhos subestimam o custo de um financiamento; o CET é o número que permite comparar ofertas. É P2 porque a história 1 já responde à simulação básica.

**Independent Test**: Simular casos de referência com cada custo isolado e com todos juntos, e conferir o IOF, o valor liberado e o CET contra cálculos independentes, com a norma do IOF citada.

**Acceptance Scenarios**:

1. **Given** uma simulação de pessoa física sem outros custos, **When** o consumidor pede o IOF, **Then** recebe o IOF calculado pelas alíquotas vigentes na data da contratação, separado em parcela diária e parcela adicional, com a norma e a vigência citadas (Constituição VIII).
2. **Given** o IOF incorporado ao financiamento, **When** o consumidor simula, **Then** o valor financiado inclui o IOF e o valor liberado é o pedido; **and** com o IOF pago à vista, o valor liberado é o pedido menos o IOF.
3. **Given** um seguro informado como valor mensal fixo ou como percentual do saldo devedor, **When** o consumidor simula, **Then** cada parcela mostra o seguro em separado dos juros e da amortização.
4. **Given** tarifas informadas (por exemplo, tarifa de cadastro e de avaliação de bem), à vista ou incorporadas, **When** o consumidor simula, **Then** cada tarifa aparece com o nome informado e a forma de pagamento, e entra no CET.
5. **Given** qualquer simulação com custos, **When** o consumidor recebe o CET, **Then** ele é a taxa que iguala o valor liberado ao fluxo de pagamentos, informado ao mês e ao ano, com a regra de cálculo e a norma que define o CET nas premissas.
6. **Given** uma simulação sem nenhum custo além dos juros, **When** o consumidor pede o CET, **Then** o CET é igual à taxa de juros, dentro da precisão documentada.
7. **Given** uma data de contratação anterior à vigência das alíquotas conhecidas pelo serviço, **When** o consumidor pede o IOF, **Then** recebe "entrada inválida" com o período coberto, e não um IOF calculado com alíquotas de outra época.

---

### User Story 4 - Usar uma taxa de referência: a Selic ou a taxa média de mercado (Priority: P2)

Como consumidor, em vez de informar a taxa de juros, escolho uma taxa de referência publicada pelo Banco Central, com um acréscimo (spread) que eu informo:

- a meta Selic atual, já servida pelo serviço de séries do laboratório (E2); ou
- a taxa média de juros cobrada pelas instituições numa modalidade de crédito (por exemplo, aquisição de veículos ou financiamento imobiliário de pessoa física), no período mais recente publicado.

Recebo a simulação com a taxa usada e a procedência da taxa de referência (fonte, série, período de referência e data de coleta).

**Why this priority**: Liga a simulação a dados oficiais e testa a comunicação entre serviços de linguagens diferentes pelo contrato (Constituição VI). A taxa média da modalidade aproxima a simulação de um financiamento real de carro ou de casa, o que a Selic sozinha não faz. É P2 porque a taxa informada pelo usuário (história 1) continua sendo o caminho principal.

**Independent Test**: Com respostas simuladas das fontes de taxa, simular com a Selic e com a taxa média de cada modalidade oferecida, com e sem spread, e conferir a taxa usada, a procedência, as premissas e o comportamento quando a fonte falha.

**Acceptance Scenarios**:

1. **Given** a fonte da Selic respondendo, **When** o consumidor escolhe a Selic com um spread de 0,5 ponto percentual ao ano, **Then** a taxa anual usada é a meta Selic mais 0,5 ponto, a taxa mensal equivalente é informada, e a resposta traz a Selic usada com fonte, série, data de referência e data de coleta.
2. **Given** a fonte das taxas médias respondendo, **When** o consumidor escolhe a taxa média de aquisição de veículos de pessoa física, sem spread, **Then** a taxa usada é a do período mais recente publicado, e a resposta traz a modalidade, a série, o período de referência e a data de coleta.
3. **Given** uma modalidade fora do catálogo documentado, **When** o consumidor a escolhe, **Then** recebe "entrada inválida" com as modalidades oferecidas.
4. **Given** o consumidor informando mais de uma forma de taxa (taxa própria, Selic ou taxa média), **When** simula, **Then** recebe "entrada inválida", porque as formas são exclusivas.
5. **Given** um spread negativo que deixaria a taxa abaixo de zero, **When** o consumidor simula, **Then** recebe "entrada inválida".
6. **Given** a fonte das taxas de referência fora do ar ou lenta, e nenhuma cópia guardada, **When** o consumidor escolhe uma taxa de referência, **Then** recebe um erro padronizado de "fonte indisponível" ou "fonte lenta", e as simulações com taxa informada continuam funcionando.
7. **Given** a fonte fora do ar e uma taxa de referência guardada já fora da validade, **When** o consumidor a escolhe, **Then** a simulação usa a taxa guardada, marcada como desatualizada, com a data de coleta original.
8. **Given** a resposta com uma taxa de referência, **When** o consumidor a lê, **Then** as premissas dizem o que a taxa é: a Selic, uma taxa de referência da política monetária; a taxa média, a média das operações contratadas no período pelas instituições, publicada com defasagem. E dizem que nenhuma das duas é a taxa que o consumidor obteria numa operação real.

---

### User Story 5 - Simular com carência (Priority: P3)

Como consumidor, informo um período de carência em meses e se, durante ele, os juros são pagos ou incorporados ao saldo, e recebo a tabela com as parcelas da carência marcadas e o prazo de amortização começando depois dela.

**Why this priority**: É comum em crédito imobiliário, estudantil e para empresas, e exercita a combinação de regras. É P3 porque as histórias anteriores já cobrem a simulação sem carência.

**Independent Test**: Simular casos de referência com carência nas duas modalidades, em SAC e em Price, e conferir as parcelas da carência, o saldo ao fim dela e o saldo final zero.

**Acceptance Scenarios**:

1. **Given** 6 meses de carência com juros pagos, **When** o consumidor simula, **Then** as 6 primeiras parcelas trazem só os juros (e o seguro, se houver), o saldo continua igual ao valor financiado, e a amortização começa na sétima parcela, pelo prazo informado.
2. **Given** 6 meses de carência com juros incorporados, **When** o consumidor simula, **Then** as 6 primeiras linhas não têm pagamento de juros nem amortização, o saldo cresce com os juros de cada mês, e a amortização começa sobre o saldo corrigido.
3. **Given** carência maior ou igual ao máximo documentado, ou negativa, **When** o consumidor simula, **Then** recebe "entrada inválida".
4. **Given** uma simulação com carência e custos, **When** o consumidor recebe o CET, **Then** ele considera as parcelas da carência.

---

### User Story 6 - Simular amortizações extraordinárias (Priority: P3)

Como consumidor, informo um ou mais pagamentos extras, cada um com o mês e o valor, e escolho, para cada um, se ele reduz o prazo ou o valor das parcelas seguintes, e recebo a tabela recalculada, o prazo final, o total pago e a economia de juros em relação à simulação sem os pagamentos extras.

**Why this priority**: Responde "quanto economizo se adiantar parcelas?". É a primeira a sair se o prazo apertar, porque depende de todas as outras regras.

**Independent Test**: Simular casos de referência com um e com vários pagamentos extras, nas duas modalidades e nos dois sistemas, e conferir a tabela, o prazo final, o saldo final zero e a economia de juros.

**Acceptance Scenarios**:

1. **Given** um pagamento extra no mês 12 com redução de prazo, **When** o consumidor simula, **Then** o saldo cai pelo valor extra depois da parcela 12, as parcelas seguintes mantêm o cálculo do sistema escolhido, e o prazo final é menor que o informado.
2. **Given** o mesmo pagamento com redução de parcela, **When** o consumidor simula, **Then** o prazo final é o informado e as parcelas seguintes são recalculadas sobre o novo saldo.
3. **Given** um pagamento extra maior ou igual ao saldo devedor no mês, **When** o consumidor simula, **Then** a tabela termina naquele mês, com o valor efetivamente usado para quitar, e não um saldo negativo.
4. **Given** um pagamento extra num mês fora do prazo, num mês de carência ou com valor zero ou negativo, **When** o consumidor simula, **Then** recebe "entrada inválida".
5. **Given** a simulação com pagamentos extras, **When** o consumidor lê a resposta, **Then** recebe a economia de juros em relação à mesma simulação sem eles, e a resposta não diz se adiantar é vantajoso (Constituição VIII).
6. **Given** pagamentos extras com custos, **When** o consumidor simula, **Then** o IOF e o CET seguem as premissas documentadas para pagamentos antecipados.

---

### User Story 7 - Saber se o serviço está saudável e como está sendo usado (Priority: P3)

Como desenvolvedor do laboratório, verifico se o serviço está no ar, acompanho os pedidos por rota, os erros por tipo, o tempo de cálculo e o uso das taxas de referência guardadas, e sigo um pedido pelo identificador de correlação, inclusive até o serviço de séries.

**Why this priority**: Atende os padrões de serviço da constituição. Não muda o que o consumidor recebe.

**Independent Test**: Fazer simulações válidas e inválidas e uma com taxa de referência, consultar as métricas e conferir as contagens; enviar um identificador de correlação e encontrá-lo na resposta, no registro e na consulta ao serviço de séries.

**Acceptance Scenarios**:

1. **Given** o serviço no ar, **When** se verifica a saúde, **Then** a resposta é imediata e não depende do serviço de séries.
2. **Given** pedidos já atendidos, **When** se consultam as métricas, **Then** elas mostram os pedidos por rota, os erros por tipo, o tempo de cálculo, e os acertos e faltas das taxas de referência guardadas.
3. **Given** um pedido com identificador de correlação que usa uma taxa de referência, **When** o serviço responde, **Then** devolve o mesmo identificador, registra-o e o repassa na consulta ao serviço de séries. Sem identificador, o serviço gera um.

---

### Edge Cases

- **Centavos que não fecham**: com arredondamento por linha, a soma das amortizações pode diferir do valor financiado. A diferença vai para a última parcela, e a regra está documentada; nenhum centavo é ajustado em silêncio em outra linha.
- **Taxa zero**: Price e SAC degeneram em parcelas iguais de amortização pura; o serviço não divide por zero nem recusa a entrada.
- **Taxas muito altas** (por exemplo, rotativo de cartão, acima de 10% ao mês): aceitas até o máximo documentado; acima dele, "entrada inválida".
- **Prazo de 1 mês**: uma parcela, com juros de um mês, nos dois sistemas.
- **Valores muito pequenos** (próximos de 1 centavo por parcela) e **muito grandes** (no limite documentado): cálculo exato, sem estouro nem perda de centavos.
- **Taxa informada com mais casas decimais que o serviço aceita**: "entrada inválida", e não arredondada em silêncio.
- **Vencimento em dia inexistente** (contratação no dia 31, mês com 30 dias, fevereiro): a regra de vencimento é documentada e aplicada sempre do mesmo jeito.
- **IOF com prazo longo**: a parcela diária do IOF tem teto em dias definido na norma; o serviço aplica o teto e cita a norma.
- **IOF incorporado**: o IOF incide também sobre a parte financiada que o paga; a regra adotada (cálculo direto ou iterativo) é documentada, e o resultado é reprodutível.
- **Mudança de alíquota do IOF**: a alíquota é a vigente na data da contratação informada; o serviço conhece só os períodos documentados e recusa datas fora deles.
- **Operações isentas ou com alíquota zero de IOF** (por exemplo, financiamento habitacional): o consumidor pode informar que a operação é isenta; o serviço não decide a isenção por ele e registra que a isenção é declarada.
- **CET sem solução ou com mais de uma solução** (fluxos atípicos): o serviço informa que o CET não pôde ser calculado, com o motivo, em vez de devolver um número qualquer.
- **Seguro que zera ou excede a parcela**: aceito como informado; o serviço não julga o valor.
- **Carência com juros incorporados e Price**: a parcela é calculada sobre o saldo corrigido no fim da carência.
- **Pagamento extra que quita o saldo**: a tabela termina ali; a sobra não vira crédito nem saldo negativo.
- **Vários pagamentos extras no mesmo mês**: são somados e tratados como um só, ou recusados, conforme documentado no contrato.
- **Selic com data de referência futura** (o E2 mostrou que a meta é preenchida até a próxima reunião do Copom): a resposta mostra a data de referência como publicada, sem reinterpretar.
- **Taxa média do mês corrente ainda não publicada**: o serviço usa o período mais recente publicado e mostra qual é, sem estimar o mês que falta.
- **Taxa média de modalidade com contratos indexados** (por exemplo, financiamento imobiliário com correção pela TR ou pelo IPCA): o serviço simula só a taxa de juros, sem correção monetária do saldo; as premissas dizem isso e que o custo real pode ser maior.
- **Fonte das taxas de referência respondendo algo inesperado**: "resposta inesperada da fonte", sem taxa adivinhada.

## Requirements *(mandatory)*

### Functional Requirements

#### Simulação

- **FR-001**: O serviço MUST simular um financiamento a partir do valor financiado, da taxa de juros (mensal ou anual, ou uma taxa de referência com spread, ver FR-020), do prazo em meses, do sistema de amortização (SAC ou Price) e da data de contratação, devolvendo a tabela completa de parcelas.
- **FR-002**: Cada linha da tabela MUST trazer o número da parcela, a data de vencimento, o valor da parcela, os juros, a amortização, o seguro e o saldo devedor depois do pagamento, todos em reais com centavos.
- **FR-003**: A resposta MUST trazer o total pago, o total de juros, o total de seguro, o total de tarifas, o IOF, o valor liberado e o valor efetivamente financiado.
- **FR-004**: No Price, as parcelas de juros e amortização MUST ser iguais em todas as linhas, exceto pelo ajuste de centavos documentado na última. No SAC, a amortização MUST ser constante, exceto pelo mesmo ajuste.
- **FR-005**: A soma das amortizações MUST ser exatamente o valor financiado; o saldo final MUST ser exatamente zero; a soma de cada coluna MUST ser exatamente o total correspondente. Nenhum valor monetário é calculado de forma aproximada.
- **FR-006**: A regra de arredondamento (modo e momento) e o destino da diferença de centavos MUST estar documentados no contrato e nas premissas de cada resposta.
- **FR-007**: A conversão de taxa anual em mensal MUST ser a equivalente composta, documentada nas premissas, e a resposta MUST informar a taxa mensal usada.
- **FR-008**: Os sistemas de amortização e as regras de custo, carência e amortização extraordinária MUST ser trocáveis e combináveis sem que uma regra conheça as outras; um sistema novo entra sem mudar os existentes. (Esta é a pergunta de modelagem do experimento; o plano decide como.)

#### Comparação

- **FR-009**: O serviço MUST comparar SAC e Price para a mesma entrada, devolvendo de cada um a primeira, a última e a maior parcela, o total pago, o total de juros e o CET, além das diferenças entre eles.
- **FR-010**: Cada lado da comparação MUST ser idêntico à simulação isolada do mesmo sistema.

#### Custos e CET

- **FR-011**: O serviço MUST calcular o IOF de operações de crédito para pessoa física e jurídica, com a parcela diária (com o teto de dias da norma) e a parcela adicional, pelas alíquotas vigentes na data da contratação, citando a norma e a vigência (Constituição VIII).
- **FR-012**: O consumidor MUST poder declarar a operação isenta de IOF; a resposta MUST registrar que a isenção foi declarada pelo consumidor, e não verificada.
- **FR-013**: O IOF e cada tarifa MUST poder ser pagos à vista (descontados do valor liberado) ou incorporados ao valor financiado; a regra de cálculo do IOF incorporado MUST estar documentada.
- **FR-014**: O seguro MUST poder ser informado como valor mensal fixo ou como percentual mensal do saldo devedor, e MUST aparecer separado em cada parcela.
- **FR-015**: Cada tarifa MUST ter nome e valor informados pelo consumidor; o serviço MUST NOT inventar tarifas nem valores padrão.
- **FR-016**: O serviço MUST calcular o CET mensal e anual como a taxa que iguala o valor liberado ao fluxo de pagamentos, com a norma que o define e a regra de cálculo nas premissas, e com precisão documentada.
- **FR-017**: Sem custos além dos juros, o CET MUST coincidir com a taxa de juros, dentro da precisão documentada.
- **FR-018**: Quando o CET não tiver solução única, o serviço MUST informar que não pôde calculá-lo e por quê, sem devolver um número.
- **FR-019**: O serviço MUST recusar com "entrada inválida" uma data de contratação fora dos períodos de alíquota de IOF que ele conhece, e o contrato MUST listar esses períodos.

#### Taxa de referência

- **FR-020**: O consumidor MUST poder escolher uma de três formas de taxa, exclusivas entre si: a taxa informada; a meta Selic mais um spread; ou a taxa média de mercado de uma modalidade de crédito mais um spread. O catálogo de modalidades MUST estar documentado no contrato, com no mínimo aquisição de veículos e financiamento imobiliário de pessoa física. O spread pode ser negativo, desde que a taxa resultante não fique abaixo de zero.
- **FR-021**: A Selic e as taxas médias MUST vir de séries oficiais do Banco Central, obtidas pelo serviço de séries do laboratório (E2), pelo contrato publicado dele, e a resposta MUST trazer a procedência da taxa de referência (fonte, série, período de referência, data de coleta e indicação de desatualizada). A taxa média usada é a do período mais recente publicado.
- **FR-022**: Uma falha na obtenção das taxas de referência MUST afetar só as simulações que as pedem, com os erros padronizados da ADR 0001; com cópia vencida guardada, o serviço MUST usá-la, marcada como desatualizada.
- **FR-023**: As premissas MUST dizer o que é a taxa de referência usada (a Selic, uma taxa de referência da política monetária; a taxa média, a média das operações contratadas no período, publicada com defasagem), que nenhuma delas é a taxa que o consumidor obteria numa operação real, e que o serviço não simula correção monetária do saldo (TR, IPCA ou outro indexador).

#### Carência

- **FR-024**: O consumidor MUST poder informar uma carência em meses, com juros pagos ou incorporados ao saldo; a amortização começa depois da carência e dura o prazo informado.
- **FR-025**: As linhas da carência MUST vir marcadas como tal, e o CET MUST considerá-las.

#### Amortização extraordinária

- **FR-026**: O consumidor MUST poder informar um ou mais pagamentos extras, cada um com mês, valor e efeito (reduzir prazo ou reduzir parcela).
- **FR-027**: Um pagamento extra que quite o saldo MUST encerrar a tabela naquele mês com o valor efetivamente usado; o saldo MUST NOT ficar negativo.
- **FR-028**: A resposta MUST trazer o prazo final, o total pago e a economia de juros em relação à mesma simulação sem pagamentos extras.

#### Entradas e limites

- **FR-029**: Todas as entradas MUST ser validadas antes do cálculo e antes de qualquer consulta ao serviço de séries; os erros MUST explicar cada campo recusado.
- **FR-030**: Os limites de valor, taxa, prazo, carência, número de tarifas, número de pagamentos extras e casas decimais aceitas MUST estar documentados no contrato e ser configuráveis sem alterar o código.
- **FR-031**: Valores monetários e taxas MUST ser recebidos e devolvidos como números decimais exatos, num formato documentado no contrato que não sofra perda na leitura pelo consumidor.

#### Procedência e premissas (Constituições II e VIII)

- **FR-032**: Toda resposta de simulação MUST trazer as premissas do cálculo (regra de arredondamento, conversão de taxa, regra de vencimento, regra do IOF incorporado, regra do CET, tratamento de carência e de pagamentos extras), a versão das regras de cálculo, a data e hora do cálculo em UTC e, quando houver IOF, a norma e a vigência das alíquotas usadas.
- **FR-033**: Toda resposta de simulação MUST dizer que é uma simulação, que os valores de uma operação real dependem da instituição e do contrato, e que o serviço não recomenda crédito nem compara ofertas reais.
- **FR-034**: O serviço MUST NOT recomendar um sistema de amortização, um prazo, a contratação ou a antecipação de pagamentos, nem qualificar uma taxa como boa ou ruim.

#### Dados pessoais (Constituição VII)

- **FR-035**: O serviço MUST NOT pedir nem registrar dados que identifiquem quem simula (nome, CPF, CNPJ, renda, contato); o tipo de tomador (pessoa física ou jurídica) é o único dado sobre o tomador.

#### Erros, contrato e operação

- **FR-036**: Todos os erros MUST seguir o formato padronizado da ADR 0001, com os tipos entrada inválida, fonte indisponível, fonte lenta e resposta inesperada da fonte (estes três só para as taxas de referência).
- **FR-037**: O serviço MUST ter um contrato publicado e versionado no repositório, legível por máquina, com rotas, entradas, respostas, erros e limites, e a conformidade com ele MUST ser verificada automaticamente.
- **FR-038**: O serviço MUST oferecer verificação de saúde que não consulta o serviço de séries, métricas (pedidos por rota, erros por tipo, tempo de cálculo, uso das taxas de referência guardadas) e identificador de correlação devolvido, registrado e repassado ao serviço de séries.
- **FR-039**: Prazo e validade da consulta às taxas de referência, endereço do serviço de séries, limites de entrada e endereço de escuta MUST ser configuráveis sem alterar o código. O serviço não precisa de credenciais.
- **FR-040**: Os testes automatizados MUST rodar sem acesso à rede, com respostas do serviço de séries gravadas ou simuladas (Constituição IV).

### Key Entities

- **Pedido de simulação**: valor desejado, taxa (informada, ou Selic ou taxa média de uma modalidade, com spread), prazo, sistema, data de contratação, tipo de tomador, isenção de IOF declarada, seguro, tarifas, carência e pagamentos extras.
- **Simulação**: a tabela de parcelas, os totais, o IOF, o valor liberado, o valor financiado, o CET, o prazo final e as premissas.
- **Parcela**: número, vencimento, valor, juros, amortização, seguro, pagamento extra, saldo devedor e a marca de carência.
- **Sistema de amortização**: SAC ou Price; define como juros e amortização se repartem em cada parcela.
- **Custo**: IOF (diário e adicional), seguro (fixo ou percentual do saldo) e tarifa (nome, valor, à vista ou incorporada).
- **Alíquota de IOF**: tipo de tomador, alíquota diária, alíquota adicional, teto de dias, período de vigência e norma.
- **Carência**: meses e modalidade (juros pagos ou incorporados).
- **Pagamento extra**: mês, valor e efeito (reduzir prazo ou parcela).
- **Taxa de referência**: tipo (Selic ou taxa média), modalidade (para a taxa média), série, período de referência, spread, taxa resultante e procedência.
- **Modalidade de crédito**: nome, tipo de tomador e a série oficial da taxa média correspondente, num catálogo documentado.
- **Comparação**: os resumos de SAC e Price e as diferenças.
- **Premissas**: regras usadas no cálculo, versão das regras, normas citadas e o aviso de que é uma simulação.
- **Erro padronizado**: tipo, título, código de status, detalhe e identificador de correlação.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em pelo menos 10 casos de referência por sistema (incluindo taxa zero, prazo de 1 mês, prazo máximo, valores mínimo e máximo), todas as linhas da tabela, em centavos, são idênticas às de um cálculo independente, e o saldo final é zero em 100% dos casos.
- **SC-002**: Em pelo menos 5 casos de Price, a parcela é idêntica, ao centavo, à da Calculadora do Cidadão do Banco Central para a mesma entrada.
- **SC-003**: Em pelo menos 5 casos com custos, o IOF, o valor liberado e o CET coincidem com um cálculo independente (o CET dentro da precisão documentada), e o IOF cita a norma e a vigência em 100% das respostas.
- **SC-004**: Em 100% das simulações dos testes, a soma das amortizações é o valor financiado e a soma de cada coluna é o total correspondente, sem nenhum centavo de diferença.
- **SC-005**: Em pelo menos 3 casos com carência e 3 com pagamentos extras, em cada sistema, a tabela, o prazo final e a economia de juros coincidem com um cálculo independente.
- **SC-006**: 95% das simulações com o prazo máximo, todos os custos, carência e o número máximo de pagamentos extras respondem em menos de meio segundo, medidos na máquina local, sem contar o tempo do serviço de séries.
- **SC-007**: Com o serviço de séries fora do ar, 100% das simulações com taxa informada continuam respondendo normalmente, e 100% das que pedem uma taxa de referência recebem um erro padronizado ou a taxa guardada, dentro do prazo configurado mais 2 segundos.
- **SC-008**: 100% das respostas de simulação trazem as premissas, a versão das regras, a data do cálculo e o aviso de simulação; nenhuma resposta traz recomendação.
- **SC-009**: A suíte de testes passa inteira com a rede bloqueada.
- **SC-010**: Seguindo só a documentação do experimento, alguém sai do repositório clonado e obtém a primeira simulação em menos de 5 minutos.
- **SC-011**: Numa execução real, a Selic e a taxa média de cada modalidade do catálogo usadas numa simulação são idênticas ao valor mais recente publicado pelo Banco Central na série correspondente, com o mesmo período de referência.

## Assumptions

- **Cálculo puro**: a única dependência externa é o serviço de séries do E2, e só para as taxas de referência. Sem ele, todas as outras funções seguem disponíveis.
- **Parcelas mensais**: uma parcela por mês, com vencimento no mesmo dia da contratação nos meses seguintes (ou no último dia do mês, quando o dia não existir). Os juros de cada parcela são de um mês, sem contar dias corridos; os dias corridos só entram no IOF e no CET. A regra exata fica no plano e no contrato.
- **IOF**: as alíquotas vêm do regulamento do IOF (Decreto nº 6.306/2007, art. 7º), conferido em 2026-12-13 (research R8). O serviço conhece as alíquotas a partir de 2022-01-01. Para pessoa jurídica, o período de 2025-05-23 a 2025-07-15, em que as alíquotas mudaram por decreto, decreto legislativo e decisão do STF, não é oferecido: a data é recusada com o motivo. O tipo pessoa jurídica é o regime geral; o Simples Nacional e outras alíquotas especiais ficam fora. O serviço não decide isenções; elas são declaradas pelo consumidor.
- **CET**: definido pela Resolução CMN nº 4.881/2020, art. 4º, em vigor desde 2021-02-01 (research R9): dias corridos, base 365, taxa anual com duas casas. A norma se aplica a pessoas naturais, empresários individuais, microempresas e empresas de pequeno porte; para os demais tomadores, o CET é calculado pela mesma fórmula, como referência, e as premissas dizem isso. Como a norma conta dias e a simulação conta meses, o CET sem custos difere da taxa só pelo calendário; a precisão do FR-017 está no research R9.
- **Selic**: a meta Selic é a publicada pelo serviço de séries do E2, que já traz fonte e data. A meta é uma taxa anual; a conversão para mensal segue a regra de equivalência composta da FR-007, com a base de dias documentada.
- **Taxa média de mercado**: o Banco Central publica, em séries do SGS, a taxa média de juros das operações de crédito por modalidade (por exemplo, aquisição de veículos e financiamento imobiliário de pessoa física), mensal e com defasagem. Os códigos das séries, a unidade (ao mês ou ao ano), a defasagem e o que cada média inclui são **[não verificados]** e ficam para o plano, conferidos na fonte oficial. O catálogo do serviço de séries do E2 hoje tem só as séries 432, 433 e 13522: oferecer as taxas médias exige acrescentá-las a ele, uma mudança compatível no contrato do E2, que entra no escopo deste experimento. O plano confirma esse caminho ou registra outro (Constituição VI e X).
- **Sem correção monetária**: a simulação é prefixada; o serviço não aplica TR, IPCA nem outro indexador ao saldo, mesmo quando a modalidade costuma usá-los.
- **Validade das taxas de referência guardadas**: 1 hora por padrão, configurável, como nos outros serviços.
- **Limites padrão** (configuráveis, a confirmar no plano): valor financiado de R$ 100,00 a R$ 100.000.000,00; prazo de 1 a 600 meses; taxa de 0% a 30% ao mês; carência menor que o prazo e de até 60 meses; até 10 tarifas e até 120 pagamentos extras.
- **Tabela inteira numa resposta**: até 600 linhas, sem paginação. O plano confirma o tamanho da maior resposta.
- **Casos de referência**: a Calculadora do Cidadão do Banco Central serve de conferência para o Price; para SAC, custos, carência e pagamentos extras, os casos são calculados de forma independente (por exemplo, em planilha) e versionados com o cálculo.
- **Sem recomendação**: o serviço apresenta números e premissas, sem dizer qual sistema, prazo ou decisão é melhor (Constituição VIII).
- **Sem dados pessoais**: nada identifica quem simula; o registro de pedidos não guarda os valores informados.
- **Convenções**: procedência, erros, versionamento e observabilidade seguem a ADR 0001. A biblioteca comum em Python (pendência do E3) não se aplica a este serviço Java.
- **Dependências**: nenhuma infraestrutura além do próprio serviço e do serviço de séries do E2 rodando localmente quando uma taxa de referência for usada (Constituição X).
