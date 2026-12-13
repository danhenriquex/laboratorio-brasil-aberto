# Research: E5 — Simulador de crédito (SAC e Price)

**Data**: 2026-12-13 | **Plano**: [plan.md](plan.md)

O E5 é cálculo puro, com uma única dependência externa: o serviço de séries do E2, para as taxas de referência. As verificações em fontes oficiais (IOF, CET, séries do SGS) foram feitas em 2026-12-13 e estão em R8 a R11, com o grau de verificação de cada item (Constituição III). As respostas reais do SGS ficam em [sondagem-2026-12-13/](sondagem-2026-12-13/).

## R1. Linguagem e pilha

- **Decisão:** Java 25 (LTS) com Spring Boot 4.1.3 (`spring-boot-starter-webmvc`, `spring-boot-starter-validation`, actuator só para o Micrometer e `micrometer-registry-prometheus`), `java.net.http.HttpClient` para falar com o E2 e Jackson para JSON. Build com o Maven Wrapper (Maven 3.10.2). É a pilha do E4, conferida em 2026-11-27.
- **Razão:** o roteiro põe o E5 em Java. Repetir a pilha do E4 isola a lição do E5, que é modelagem de domínio e precisão decimal, e não o framework.
- **Ambiente:** em 2026-12-13 a máquina local **não tem JDK instalado** (`java -version`: "Unable to locate a Java Runtime"). A primeira tarefa instala o Temurin 25 (`brew install --cask temurin@25`) e confirma a versão; as versões do Spring Boot e das bibliotecas de teste são reconferidas no Maven Central nessa hora e registradas aqui se mudarem.
- **Alternativas:** Java sem framework (`com.sun.net.httpserver`): menos dependências, mas reescreveria problem+json, métricas e validação que o E4 já resolveu com o Spring; Quarkus ou Micronaut: um ecossistema novo, que seria outra lição.

## R2. Projeto separado e código comum

- **Decisão:** projeto Maven próprio em `experiments/java/simulador-credito/`, contrato em `contracts/simulador-credito/`. Correlação, problem+json, registro, métricas e configuração são **copiados e adaptados do E4** (`experiments/java/localidades/`), nunca importados (ADR 0003, regra 3).
- **Razão:** é a regra do laboratório. A biblioteca comum em discussão é só para Python (ADR 0003, regra 6).

## R3. Precisão decimal e arredondamento

- **Decisão:**
  - **Dinheiro:** `BigDecimal` com escala 2 (centavos). Todo valor monetário é arredondado para centavos **no momento em que nasce** (juros de uma parcela, amortização, seguro, IOF, tarifa), com `RoundingMode.HALF_UP` ("arredondamento comercial": 0,005 vira 0,01).
  - **Taxas e fatores:** `BigDecimal` com `MathContext` de 34 dígitos significativos (`DECIMAL128`) e `HALF_EVEN`. Raízes e potências fracionárias (taxa anual para mensal) usam método de Newton em `BigDecimal` até a precisão do contexto; nada passa por `double`.
  - **Fechamento:** a diferença de centavos vai **só para a última parcela** de cada trecho calculado (FR-005, FR-006). Nenhuma outra linha é ajustada.
  - **Entrada:** valores e taxas são aceitos como texto decimal (`"100000.00"`) ou número JSON, lidos sempre pelo texto original (Jackson com `USE_BIG_DECIMAL_FOR_FLOATS`), nunca por `double`. Dinheiro aceita até 2 casas; taxas, até 6 casas em percentual. Mais casas: `entrada-invalida` (caso de borda da spec).
  - **Saída:** dinheiro e taxas saem como **texto decimal com casas fixas** (`"1234.50"`; taxas com 6 casas em percentual, `"1.000000"`). Ver R12.
- **Razão:** `HALF_UP` é o arredondamento usado em cálculos financeiros de varejo e o mais provável de coincidir com a Calculadora do Cidadão (SC-002). Arredondar no nascimento torna cada linha explicável: a soma das colunas fecha por construção, e só a última parcela absorve a diferença. O SC-002 confere a escolha na verificação real; se a Calculadora divergir por arredondamento, a divergência fica registrada no `RESULTS.md`.
- **Alternativas:**
  - `HALF_EVEN` (ABNT NBR 5891) para dinheiro: correto em estatística, menos comum em contratos e na Calculadora;
  - arredondar só no fim (carregar juros com 34 dígitos): a tabela mostraria valores que não somam aos totais;
  - `double`: proibido pelo FR-005.

## R4. Modelagem do domínio: um motor, regras trocáveis

A pergunta do experimento é como combinar sistemas de amortização, custos, carência e pagamentos extras sem que uma regra conheça as outras (FR-008).

- **Decisão:** o cronograma é produzido por um **motor** que percorre os meses e pergunta a cada regra só o que é dela:
  - **`SistemaAmortizacao`** (Strategy; `Sac` e `Price`): dado o saldo, a taxa mensal e as parcelas restantes, devolve o **valor de referência** do trecho (a amortização constante no SAC; a prestação constante no Price) e, para cada parcela, a amortização a partir dos juros. É a única peça que difere entre SAC e Price.
  - **`Carencia`**: diz se o mês é de carência e o que acontece com os juros (pagos ou incorporados ao saldo).
  - **`PagamentosExtras`**: diz se há pagamento extra depois de uma parcela e se ele reduz o prazo (mantém o valor de referência e recalcula as parcelas restantes até o saldo zerar) ou reduz a parcela (mantém o número de parcelas restantes e recalcula o valor de referência sobre o novo saldo).
  - **`Seguro`** (Strategy; `SeguroFixo`, `SeguroPercentualSaldo`, `SemSeguro`): o seguro de cada parcela, a partir do saldo antes dela.
  - **`Iof`**, **`Tarifas`** e **`Cet`**: calculados sobre o cronograma pronto ou sobre a operação (R8 a R10), fora do motor.
- **Fórmulas** (taxa mensal `i`, saldo `S`, parcelas restantes `n`):
  - **Price:** prestação `P = round(S·i / (1 − (1+i)^−n))`; juros `J = round(S·i)`; amortização `A = P − J`; com `i = 0`, `P = round(S/n)`.
  - **SAC:** amortização `A = round(S/n)`; juros `J = round(S·i)`; parcela `P = A + J`.
  - **Última parcela de um trecho:** `A = S` (o saldo restante), e `P = A + J`.
  - Um **trecho** começa na contratação, no fim da carência e a cada pagamento extra com redução de parcela; o valor de referência é calculado no início de cada trecho.
- **Razão:** os dois sistemas cabem na mesma pergunta ("qual o valor de referência e qual a amortização desta parcela?"). Com isso, carência e pagamentos extras são escritos uma vez e valem para os dois, e um sistema novo (por exemplo, o SAM) seria só uma classe a mais. A comparação (US2) é rodar o motor duas vezes com a mesma entrada (FR-010).
- **Alternativas:**
  - uma classe por combinação (SAC com carência, Price com extras…): explosão de combinações;
  - herança (`PriceComCarencia extends Price`): a mesma explosão, escondida;
  - decorators em volta do sistema: possíveis, mas a ordem dos decorators passaria a importar sem estar no domínio.

## R5. Datas e juros

- **Decisão:**
  - parcelas **mensais**; o vencimento `k` é a data de contratação mais `k` meses (`LocalDate.plusMonths`), que usa o último dia do mês quando o dia não existe (31 de janeiro + 1 mês = 28 ou 29 de fevereiro). Sempre a partir da contratação, nunca do vencimento anterior, para que o dia não "escorregue";
  - os **juros de cada parcela são de um mês** (`S·i`), sem pró-rata por dias corridos. Os dias corridos entram só no IOF (R8) e no CET (R9);
  - a carência ocupa os primeiros `c` meses; a amortização vai do mês `c+1` ao `c+n`.
- **Razão:** é a convenção da tabela Price e do SAC em simulação, e a da Calculadora do Cidadão (prestações mensais). Juros por dias corridos mudariam a parcela a cada mês e afastariam o Price da prestação constante.
- **Consequência:** sem custos, o CET (calculado por dias corridos, R9) fica muito perto da taxa de juros, mas não idêntico, porque os meses têm 28 a 31 dias. A tolerância está em R9.

## R6. Conversão de taxa

- **Decisão:** taxa anual para mensal pela **equivalência composta**: `i_m = (1 + i_a)^(1/12) − 1`, calculada com 34 dígitos (R3) e usada sem arredondar; a resposta mostra a taxa mensal com 6 casas em percentual. Vale para a taxa informada ao ano, para a Selic e para as taxas médias publicadas ao ano. O spread é somado **na taxa anual** quando a referência é anual (Selic + 0,5 p.p. a.a.) e na mensal quando a referência é mensal.
- **Razão:** é a regra de taxas equivalentes, a mesma que a Calculadora do Cidadão usa para converter períodos. A Selic é uma taxa anual sobre 252 dias úteis; convertê-la para mês por 12 meses é uma convenção, escrita nas premissas.
- **Alternativa:** taxa proporcional (`i_a / 12`): usada em alguns contratos, mas não é equivalente e superestimaria o custo anual.

## R7. Comunicação com o E2

- **Decisão:**
  - **Selic:** `GET /v1/indicadores/atuais` do E2 (a meta Selic, série 432, com data de referência e procedência).
  - **Taxas médias:** `GET /v1/series/{codigo}/observacoes` do E2, sem período (padrão do E2: do dia 1º do mesmo mês do ano anterior até hoje); o E5 usa a **última observação** e a data de referência dela.
  - **O E2 muda:** o catálogo fixo (`experiments/python/series-bcb/src/series_bcb/catalogo.py`) ganha as séries de taxa média de R11, com nome, unidade e periodicidade conferidos, e o contrato do E2 passa a listá-las. É uma mudança **compatível** (só acrescenta) e entra no escopo do E5, com testes no E2 (ADR 0003, regra 4).
  - **Resiliência** (ADR 0003, regra 5): prazo de **12 s** por consulta ao E2; cópia guardada por série com validade de 1 h; cópia vencida servida, marcada, quando o E2 falha; consulta única por chave (pedidos simultâneos pela mesma série esperam a mesma consulta, inclusive na falha); `X-Correlation-Id` repassado; nenhuma nova tentativa automática.
  - **Erros do E2 → erros do E5:** conexão recusada, 5xx e os 502 do E2 (`fonte-indisponivel`) → `fonte-indisponivel`; prazo estourado e 504 do E2 → `fonte-lenta`; 404 do E2 (série fora do catálogo, ou seja, configuração errada), JSON inválido ou campo ausente → `resposta-inesperada-da-fonte`. O `detail` diz que a falha foi no serviço de séries, sem repassar o corpo.
  - **Números do E2:** o E2 publica a Selic e as observações como número JSON exato (ADR 0001, "Uso no E2"); o E5 os lê como `BigDecimal` pelo texto (R3).
  - **Procedência:** o `meta` do E5 repete a do E2 (fonte, `url_fonte`, `coletado_em` da consulta original à fonte, `desatualizado`) e acrescenta a URL do E2 consultada. Se o E5 servir a própria cópia vencida, `desatualizado` é verdadeiro mesmo que o E2 tenha dito o contrário.
- **Razão do prazo de 12 s:** o E2 espera até 10 s pelo Banco Central. Com um prazo menor no E5, o E5 desistiria antes de o E2 responder com o próprio erro (ou com a cópia vencida dele). 12 s dá ao E2 o tempo dele mais uma margem, e o SC-007 continua valendo (prazo + 2 s).
- **Alternativas:**
  - o E5 consultar o SGS direto: duplicaria um cliente do Banco Central em Java e tiraria do E2 o papel de dono desses dados (ADR 0003);
  - uma rota nova no E2 só para "última observação": mais simples para o E5, mas a rota de observações já serve e não muda o contrato do E2 além do catálogo.

## R8. IOF

**Norma:** Decreto nº 6.306/2007 (Regulamento do IOF), art. 7º, texto compilado no planalto.gov.br, lido em 2026-12-13 **[confirmado]**.

- **Como incide numa operação parcelada [confirmado]:**
  - **parcela diária:** a alíquota diária sobre "o valor do principal de cada uma das parcelas" (art. 7º, I, "b"), multiplicada pelos dias corridos entre a liberação e o vencimento de cada parcela, **com teto de 365 dias** por parcela (§ 1º);
  - **adicional:** 0,38% sobre o valor da operação, "independentemente do prazo" (§ 15).
- **Alíquotas por período** (o serviço guarda esta tabela, com a norma de cada linha; FR-011, FR-019):

| Tomador | Vigência | Diária | Adicional | Norma | Grau |
|---|---|---|---|---|---|
| Pessoa física | de 2022-01-01 em diante | 0,0082% | 0,38% | art. 7º, I, "b", 2 (Decreto 8.392/2015) e § 15 | confirmado |
| Pessoa jurídica | de 2022-01-01 a 2025-05-22 | 0,0041% | 0,38% | art. 7º, I, "b", 1 e § 15 (redação anterior a 2025) | confirmado |
| Pessoa jurídica | de 2025-05-23 a 2025-07-15 | — | — | Decretos 12.466 e 12.499/2025, Decreto Legislativo 176/2025 e ADC 96 (STF) | **não oferecido** |
| Pessoa jurídica | de 2025-07-16 em diante | 0,0082% | 0,38% | art. 7º, I, "b", 1 (Decreto 12.499/2025), validade restabelecida na ADC 96 | confirmado, com o mérito da ADC 96 pendente **[parcial]** |

- **Por que um período "não oferecido":** entre 23/05 e cerca de 16/07/2025, as alíquotas de pessoa jurídica mudaram três vezes (Decreto 12.466, Decreto 12.499, suspensão pelo Decreto Legislativo 176 e restabelecimento parcial pelo STF), e as datas exatas dos limites não foram confirmadas. Em vez de escolher uma versão, o serviço recusa a data com `entrada-invalida` e explica o motivo (Constituição III e VIII: dizer "não encontrei" em vez de adivinhar).
- **Antes de 2022:** a redução temporária de 2021 (§ 22) e as alíquotas anteriores não foram verificadas. O serviço só calcula IOF para contratações a partir de 2022-01-01 (FR-019).
- **Fora do escopo:** o Simples Nacional (inciso VI, 0,00274% ao dia em operações de até R$ 30.000,00) e as demais alíquotas especiais. O tipo `pessoa_juridica` é o regime geral, e as premissas dizem isso.
- **Isenções [confirmado]:** a habitação é isenta (art. 9º, I); há alíquota zero, por exemplo, para a compra de motocicleta por pessoa física (art. 8º, XXVI). O serviço não decide a isenção: o consumidor a declara (FR-012), e a resposta cita os dois artigos como exemplos.
- **Cálculo do serviço:**
  - **diária:** `Σ_k A_k × alíquota diária × min(dias_k, 365)`, com 34 dígitos, e o total arredondado para centavos (`HALF_UP`) uma vez só. `A_k` é a parte de principal da amortização `k`, e `dias_k` são os dias corridos da contratação ao vencimento `k`;
  - **adicional:** `round(valor financiado × 0,38%)`;
  - **carência com juros incorporados:** as amortizações passam a incluir juros capitalizados, que não são principal. O serviço usa como base só a parte de principal de cada amortização, na proporção `principal / saldo no fim da carência`. É uma **interpretação do serviço**, e a premissa diz isso;
  - **pagamentos extras:** o IOF é calculado na contratação, sobre o cronograma original, e não é recalculado nem restituído. Também é uma premissa.
- **IOF incorporado ao financiamento [não verificado na norma]:** o decreto não trata o caso. O serviço adota a prática de mercado, em que o valor financiado `F` é o valor desejado mais as tarifas incorporadas mais o IOF calculado sobre o próprio `F`, resolvido por **iteração de ponto fixo em centavos**: começa com `F = V + tarifas`, recalcula o IOF sobre o cronograma de `F` e para quando `F` não muda (no máximo 50 iterações; não convergir é `erro-interno`). O resultado é reprodutível, e a premissa diz que é uma interpretação, não um texto da norma.

## R9. CET

**Norma:** Resolução CMN nº 4.881/2020, em vigor desde 2021-02-01, que revogou a 3.517/2007 **[confirmado]** (texto no portal de normativos do BCB, lido em 2026-12-13).

- **Fórmula (art. 4º) [confirmado]:** `Σ_{j=1..N} FC_j / (1+CET)^((d_j − d_0)/365) − FC_0 = 0`, com os prazos em dias corridos.
  - **`FC_0`:** o valor liberado ao cliente, ou seja, o crédito menos as despesas e tarifas pagas antecipadamente (inclusive o IOF à vista).
  - **`FC_j`:** cada pagamento, com tributos e seguro.
- **Apresentação [confirmado]:** taxa percentual **anual**, com **duas casas decimais**, arredondada pela NBR 5891, ou seja, `HALF_EVEN` (diferente do dinheiro, R3).
- **A quem se aplica [confirmado]:** pessoas naturais, empresários individuais, microempresas e empresas de pequeno porte (art. 1º). Para os demais tomadores, o serviço calcula o CET pela mesma fórmula, como referência, e a premissa diz isso.
- **Exclusões [confirmado]:** a variação de indexadores flutuantes fica fora do CET (art. 5º). Isso coincide com a simulação, que é prefixada.
- **Cálculo do serviço:**
  - `CET` resolvido por **bisseção** em `BigDecimal` (34 dígitos), com potências fracionárias por `exp` e `ln` em série, no intervalo de 0 a 100.000% a.a., até a diferença ficar abaixo de 10⁻¹⁴;
  - o fluxo inclui as parcelas da carência e os pagamentos extras (FR-025, US6);
  - também se mostra o **CET mensal equivalente** (`(1+CET)^(1/12) − 1`), com a nota de que ele é derivado e não é o número da norma.
- **Unicidade (FR-018):** o fluxo tem uma entrada (`FC_0 > 0`) seguida só de saídas, então tem exatamente uma raiz positiva (regra de sinais de Descartes). O único caso sem solução é `FC_0 ≤ 0` (tarifas e IOF à vista que consomem todo o crédito). Ele é recusado antes do cálculo como `entrada-invalida`, e o FR-018 fica como guarda: se a bisseção não achar a raiz, o CET sai `null` com o motivo.
- **FR-017 (sem custos, CET = taxa):** a norma conta os dias corridos, e a simulação conta meses (R5). Sem custos, o CET anual difere de `(1+i)^12 − 1` só pelo calendário. A diferença é pequena em prazos longos e grande num prazo de 1 mês que começa em fevereiro. A "precisão documentada" do FR-017 fica assim: com prazos múltiplos de 12 meses e taxas de até 3% a.m., a diferença é de no máximo **0,24 ponto percentual ao ano**, o valor medido na implementação (o plano estimava 0,10; ver "Decisões da implementação"). Os testes verificam esse limite.

## R10. Calculadora do Cidadão

- **Existe [confirmado, testada em 2026-12-13]:** "Financiamento com prestações fixas", em `https://www3.bcb.gov.br/CALCIDADAO/publico/exibirFormFinanciamentoPrestacoesFixas.do?method=exibirFormFinanciamentoPrestacoesFixas`.
- **O que ela faz:** juros compostos com capitalização mensal; entradas de nº de meses, taxa mensal (%), prestação e valor financiado, e calcula o campo que faltar. A 1ª prestação não é no ato, o que coincide com R5.
- **Arredondamento:** valores com 2 casas e taxa com 6 casas. Teste: 4 meses, 1,99% a.m. e R$ 1.290,00 deram prestação de R$ 338,70 (o valor exato é 338,7024). O resultado é o mesmo de `round(P)` do R4, e o caso entra nos casos de referência.
- **Uso:** só o Price (SC-002). Os 5 casos do SC-002 são conferidos à mão na verificação real.

## R11. Taxas médias do Banco Central e o catálogo de modalidades

**Fonte:** séries do SGS, com nome, unidade e periodicidade conferidos no portal de dados abertos do BCB (`dadosabertos.bcb.gov.br/dataset/<código>-...`) e na nota metodológica das estatísticas de crédito **[confirmado]**. Valores reais em [sondagem-2026-12-13/](sondagem-2026-12-13/README.md).

- **Catálogo de modalidades do E5** (FR-020; no mínimo veículos e imobiliário de pessoa física):

| Modalidade (`id`) | Série SGS (% a.a.) | Nome oficial (abreviado) | Tomador |
|---|---|---|---|
| `veiculos-pf` | 20749 | Recursos livres - PF - Aquisição de veículos | PF |
| `imobiliario-mercado-pf` | 20772 | Recursos direcionados - PF - Financiamento imobiliário com taxas de mercado | PF |
| `imobiliario-regulado-pf` | 20773 | Recursos direcionados - PF - Financiamento imobiliário com taxas reguladas | PF |
| `pessoal-nao-consignado-pf` | 20742 | Recursos livres - PF - Crédito pessoal não consignado | PF |
| `consignado-inss-pf` | 20746 | Recursos livres - PF - Crédito pessoal consignado para aposentados e pensionistas do INSS | PF |
| `capital-giro-pj` | 20723 | Recursos livres - PJ - Capital de giro com prazo superior a 365 dias | PJ |

- **Por que as séries ao ano:** as versões ao mês (por exemplo, 25497) saem com 2 casas (1,10% a.m.), e as anuais também (14,05% a.a.). Com o mesmo número de casas, a anual dá uma taxa mensal mais precisa pela conversão de R6.
- **O que a taxa é [confirmado]:** a média das **novas operações** contratadas no mês, ponderada pelas concessões, com juros, encargos fiscais e operacionais. É **mensal** e sai cerca de 30 a 35 dias depois do fim do mês; em 2026-12-13, o último ponto é 01/10/2026. Há revisão anual em junho.
- **Indexador no imobiliário [não verificado]:** a nota metodológica não diz se a variação da TR ou do IPCA entra na taxa. Indícios de terceiros sugerem que não ("8,09% a.a. + TR"). O serviço trata a taxa como juros sem indexador e diz isso nas premissas (FR-023).
- **Tomador:** uma modalidade de PF com tomador PJ (e vice-versa) é `entrada-invalida`, para não aplicar a média de um público ao outro.
- **Comportamentos do SGS observados na sondagem** (para a ficha `bcb-sgs` e para o E2):
  - recusa com **status 200 e HTML** ("Requisição inválida!") em parte das chamadas seguidas (com o User-Agent padrão do curl), sem padrão claro; a causa é **[não verificada]**; o E2 já trata corpo não JSON como `resposta-inesperada-da-fonte`, o que precisa ser conferido nos testes do E2;
  - `ultimos/N` sem ordem garantida (25497 e 25498 em ordem decrescente). O E5 ordena as observações por data antes de pegar a última;
  - 503 e consultas sem resposta depois de várias rodadas, o que reforça a cópia guardada e o prazo (R7).
- **Mudança no E2 (R7):** as 6 séries entram no catálogo fixo do E2 com `periodicidade = mensal`, `unidade = % a.a.` e `verificacao = confirmado`, com a URL da página do portal de dados abertos. O contrato do E2 passa a listar as 9 séries. Os testes do E2 ganham uma fixture com uma das séries novas.

## R12. Contrato e formato

- **Decisão:**
  - **OpenAPI 3.1 escrito à mão** em `contracts/simulador-credito/openapi.yaml`, com os geradores automáticos do Spring desligados, como no E4.
  - **Rotas:** `POST /v1/simulacoes` (uma simulação), `POST /v1/simulacoes/comparacao` (SAC e Price), `GET /v1/modalidades` (o catálogo de modalidades e as taxas de referência oferecidas, sem consultar o E2), `GET /v1/iof/aliquotas` (os períodos de alíquota conhecidos, sem consulta), `GET /health` e `GET /metrics`.
  - **POST para calcular:** a entrada tem listas (tarifas, pagamentos extras) e objetos (seguro, carência), que não cabem bem numa *query*. O POST não guarda nada nem muda estado: é um cálculo, e duas chamadas iguais dão a mesma resposta, salvo a taxa de referência e a data do cálculo. É a primeira rota POST do laboratório; a ADR 0001 ganha a seção "Uso no E5".
  - **Resposta:** `{dados, meta}` como na ADR 0001. `meta` traz `premissas` (lista de regras com texto), `versao_regras` (por exemplo, `"2026-12-13"`), `calculado_em` (UTC, ISO 8601 com milissegundos), o `aviso` de simulação (FR-033) e, quando houver taxa de referência, a procedência dela (`fonte`, `url_fonte`, `coletado_em`, `desatualizado`, `consultas`).
  - **Dinheiro e taxas como texto** com casas fixas (`^-?\d+\.\d{2}$` para dinheiro; `^\d+\.\d{6}$` para taxas em %). Diferente do E2, que publica número JSON: aqui o valor é **calculado**, e os zeros à direita fazem parte da leitura ("1500.10", não 1500.1). O consumidor que precisar somar converte com o tipo decimal da linguagem dele. Fica registrado na ADR 0001.
- **Alternativas:** `GET` com *query* (`?valor=&taxa=&prazo=&tarifas[0].nome=`): cabe a US1, não as US3 a US6; número JSON na saída: perde zeros à direita e convida o consumidor a somar em ponto flutuante.

## R13. Limites de entrada

- **Decisão** (padrões configuráveis, `SIMULADOR_CREDITO_*`):

| Campo | Padrão |
|---|---|
| valor desejado | de R$ 100,00 a R$ 100.000.000,00 |
| prazo de amortização | de 1 a 600 meses |
| taxa mensal (informada, ou resultante de referência + spread) | de 0% a 30% ao mês; ao ano, o equivalente (até cerca de 2.230% a.a.) |
| casas decimais | dinheiro: 2; taxas e percentuais: 6 |
| carência | de 0 a 60 meses, e menor que o prazo |
| tarifas | até 10, nome de 1 a 60 caracteres, valor de R$ 0,01 a R$ 1.000.000,00 |
| pagamentos extras | até 120, mês entre a primeira e a última parcela de amortização, valor ≥ R$ 0,01 |
| seguro | fixo de R$ 0,01 a R$ 100.000,00 por mês, ou percentual de 0,000001% a 5% do saldo ao mês |
| data de contratação | de 2000-01-01 até hoje + 1 ano, e dentro de um período de alíquota de IOF conhecido quando houver IOF (R8) |

- **Razão:** os limites cobrem do crédito pessoal ao imobiliário (até 50 anos), e 30% ao mês cobre o rotativo do cartão. A maior resposta (600 parcelas, carência de 60 meses) tem 660 linhas: algumas centenas de KB, sem paginação (spec, Assumptions).
- **Pagamentos extras no mesmo mês:** são **recusados** (`entrada-invalida`), em vez de somados em silêncio: o consumidor soma, se quiser.

## R14. Configuração

| Variável | Padrão | Uso |
|---|---|---|
| `SIMULADOR_CREDITO_HOST` | `127.0.0.1` | endereço de escuta |
| `SIMULADOR_CREDITO_PORTA` | `8005` | porta (E1: 8000; E2: 8002; E3: 8003) |
| `SIMULADOR_CREDITO_SERIES_URL` | `http://127.0.0.1:8002` | base do serviço de séries do E2 |
| `SIMULADOR_CREDITO_PRAZO_SERIES_S` | `12` | prazo por consulta ao E2 (R7) |
| `SIMULADOR_CREDITO_VALIDADE_S` | `3600` | validade da cópia das taxas de referência |
| `SIMULADOR_CREDITO_*_MAX` / `_MIN` | ver R13 | limites de entrada |

Números não finitos (`inf`, `NaN`) são recusados, a regra da ADR 0001. "Hoje" é a data em `America/Sao_Paulo`.

## R15. Testes e conferência

- **Decisão:**
  - JUnit 5, AssertJ e `MockMvc` (Spring Boot Test); **WireMock 3.13.2** simula o E2, como no E4 simulava o IBGE; rede externa bloqueada nos testes (Constituição IV).
  - **Casos de referência independentes:** `contracts/simulador-credito/casos-referencia/` com um gerador em **Python** (`gerar_casos.py`, `decimal` da biblioteca padrão), que calcula as tabelas pelas fórmulas de R4 a R10 sem compartilhar código com o Java. Os casos (JSON) são versionados, e os testes Java comparam cada linha, centavo a centavo (SC-001, SC-003, SC-005). Duas implementações independentes da mesma regra são a melhor defesa contra um erro de fórmula que os dois lados não compartilham.
  - **Calculadora do Cidadão:** conferida à mão na verificação real, com 5 casos de Price (SC-002), registrados em `verificacao-real-AAAA-MM-DD.md`.
  - **Contrato verificado nos testes:** cada resposta dos testes de integração é validada contra o `openapi.yaml` (como no E2 e no E3), com `json-schema-validator` (networknt, Draft 2020-12) e `jackson-dataformat-yaml`; as versões são conferidas no Maven Central na implementação.
  - **Propriedades:** para entradas geradas (valores, taxas, prazos e combinações de regras dentro dos limites), a soma das amortizações é o valor financiado, o saldo final é zero e cada coluna soma o total (SC-004). Geração com `java.util.random` e semente fixa, sem biblioteca nova.
- **Alternativas:** jqwik para testes de propriedade: uma dependência a mais para o que um laço com semente fixa resolve.

## Decisões da implementação

Registradas durante o `/speckit-implement`, em 2026-12-13.

- **JDK (T002):** Temurin 25.0.1 (build 25.0.1+8-LTS), instalado pelo SDKMAN em `~/.sdkman/candidates/java/current`. O `brew install --cask temurin@25` do E4 pede a senha de administrador; o SDKMAN não pede. Quem roda os comandos fora de um terminal com o `.zshrc` carregado precisa de `JAVA_HOME=$HOME/.sdkman/candidates/java/current`.
- **Validação do contrato (T003, T006):** `com.networknt:json-schema-validator` 3.0.9, conferido no Maven Central em 2026-12-13. A série 3.x usa o Jackson 3 (`tools.jackson`), o mesmo do Spring Boot 4, e tem uma API nova (`SchemaRegistry`, `Schema.validate` devolvendo `List<Error>`). O `jackson-dataformat-yaml` vem do Jackson 3 gerenciado pelo Spring Boot.
- **Rede bloqueada nos testes (T006):** em vez de um `ProxySelector`, um resolvedor de nomes de teste (`InetAddressResolverProvider`, Java 18+, registrado em `META-INF/services`) que só resolve `localhost`. O `HttpClient` da JDK não consulta o `ProxySelector` padrão, mas toda conexão a um nome passa pelo resolvedor. Endereços IP literais não passam por ele; os testes só usam `127.0.0.1` (o WireMock), e a base dos testes de API aponta o E2 para o WireMock. O `SemRedeTest` prova o bloqueio contando as recusas.
- **Método não suportado (T016):** `404 nao-encontrado`, como no E1, no E2, no E3 e no E4, e não `405`. O `405` continua na lista de status do contrato, mas nenhuma rota o devolve.
- **Página de links do actuator:** com todos os endpoints desligados, o Spring ainda servia `GET /actuator` com a lista de links (vazia). O E5 desliga essa página (`management.endpoints.web.discovery.enabled=false`), e o teste de rotas inexistentes cobre o caminho. O E4 tem o mesmo comportamento e não o testa; fica como pendência do E4.
- **Limites de entrada (R13):** a primeira implementação os deixou fixos no código, alegando configuração sem necessidade (Constituição X). O `/speckit-converge` apontou a contradição com o FR-030, o FR-039 e o R14, e a T062 os tornou configuráveis: `SIMULADOR_CREDITO_VALOR_MIN`, `_VALOR_MAX`, `_PRAZO_MAX`, `_TAXA_MENSAL_MAX` (% ao mês), `_CARENCIA_MAX`, `_TARIFAS_MAX` e `_EXTRAS_MAX`, com os padrões do R13 e validação na partida (`Configuracao.LimitesEntrada`). As faixas aceitas cabem no formato do contrato: dinheiro até 12 dígitos inteiros, prazo até 1200 meses, taxa até 100% a.m. com 6 casas. A T062 deixou de fora as casas decimais, que o FR-030 também cita; o converge seguinte apontou, e a T063 as tornou configuráveis (`SIMULADOR_CREDITO_CASAS_DINHEIRO`, de 0 a 2, e `_CASAS_TAXA`, de 0 a 6). Elas só podem diminuir: aceitar mais casas do que a resposta mostra mudaria o arredondamento do R3 e os formatos do R12. Os limites que o FR-030 não cita (valores de tarifa e de seguro, nome da tarifa e data) continuam fixos em `Limites.java`.
- **Páginas das séries no portal de dados abertos:** o nome de cada página é o título da série cortado em 100 caracteres (por exemplo, `20749-taxa-media-de-juros-das-operacoes-de-credito-com-recursos-livres---pessoas-fisicas---aquisica`). Os nomes foram conferidos com uma consulta à API de busca do portal (`dadosabertos.bcb.gov.br/api/3/action/package_search`) em 2026-12-13, e não montados à mão.
- **Precisão do FR-017 (T029):** o limite estimado de 0,10 p.p. não se confirmou. Sem custos, com R$ 100.000,00, prazos de 12, 24, 60, 120 e 360 meses, taxas de 0,5%, 1%, 2% e 3% a.m., contratação nos dias 1, 15 e 28 de janeiro de 2026 e os dois sistemas, a maior diferença entre o CET anual e `(1+i)^12 − 1` foi:

  | Prazo | 0,5% a.m. | 1% a.m. | 2% a.m. | 3% a.m. |
  |---|---|---|---|---|
  | 12 meses | 0,022 | 0,057 | 0,136 | 0,234 |
  | 24 meses | 0,012 | 0,027 | 0,076 | 0,134 |
  | 60 meses | 0,002 | 0,007 | 0,026 | 0,054 |
  | 120 meses | 0,002 | 0,003 | 0,006 | 0,024 |
  | 360 meses | 0,008 | 0,003 | 0,004 | 0,014 |

  A diferença cresce com a taxa e cai com o prazo: num prazo curto, o fevereiro de 28 dias pesa mais, e quanto maior a taxa, mais um dia a menos muda o desconto. O pior caso (SAC de 12 meses a 3% a.m., começando em 1º de janeiro) deu 0,234 p.p., e o limite documentado passou a ser **0,24 p.p. a.a.** (R9 e `CetTest`).
