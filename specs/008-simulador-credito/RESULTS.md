# Resultados: E5 — Simulador de crédito (SAC e Price)

- **Pergunta que o experimento respondia:** como modelar um domínio de cálculo financeiro com precisão decimal exata e regras trocáveis, exposto como serviço com o contrato da ADR 0001? A meta era que cada centavo da tabela fosse explicável e que os totais fechassem sem ajuste escondido. E, como lição do roteiro: o que a modelagem de domínio custa e o que devolve quando as regras se combinam?
- **Timebox previsto / usado:** quatro sessões curtas. Foi usado: specify, plan (com sondagem real do SGS) e tasks em 2026-12-13, e a implementação das 7 histórias, com verificação real, no mesmo dia. Nada saiu do escopo.
- **Linguagem e ferramentas:**
  - Java 25 (Temurin 25.0.1 via SDKMAN), Spring Boot 4.1, Jackson 3, Micrometer com Prometheus e `java.net.http.HttpClient`;
  - testes com JUnit 5, AssertJ, WireMock e json-schema-validator;
  - gerador de casos de referência em Python com `decimal`, só a biblioteca padrão.
- **Data de conclusão:** 2026-12-13.

## Resposta à pergunta

**O domínio puro, sem Spring, com um motor que pergunta a cada regra só o que é dela.** Funcionou como pedido:

- Cada centavo de 47 casos de referência bate com uma implementação independente em Python.
- Os totais fecham sem ajuste em 2.000 entradas aleatórias.
- Cada resposta lista as premissas que explicam o número.

**Como o domínio ficou dividido:**

- **O sistema de amortização** (`Sac`, `Price`, 18 e 25 linhas) só responde duas perguntas: o valor de referência de um trecho e a amortização de uma parcela.
- **O `MotorCronograma`** (77 linhas) percorre os meses e corta o cronograma em trechos. Um trecho termina no fim da carência ou num pagamento extra com redução de parcela.
- **Seguro, IOF, tarifas e CET** ficam fora do motor.
- **O `Simulador`** junta tudo: IOF incorporado por ponto fixo, valor liberado, economia de juros e premissas.

Um teste confere por reflexão que `Sac` e `Price` não conhecem carência nem pagamentos extras (FR-008).

**O custo da modelagem:**

- **A orquestração é o maior arquivo do domínio.** São 206 linhas no `Simulador`, contra 43 nos dois sistemas somados. As regras são simples isoladas. O trabalho está nas combinações:
  - o IOF incorporado depende do cronograma, que depende do valor financiado, que depende do IOF;
  - a base do IOF com juros incorporados na carência precisa da proporção de principal;
  - o IOF usa o cronograma sem extras, e o CET usa o fluxo efetivo;
  - a economia de juros roda o motor duas vezes.
- **Uma segunda implementação inteira.** O gerador de casos tem 418 linhas de Python que refazem tudo de outro jeito. Sem ele, "o centavo está certo" seria uma opinião.
- **Os números sem atalho.** `BigDecimal` não tem raiz n-ésima, logaritmo nem exponencial. Foram escritos Newton, `ln` por raízes sucessivas e série, e `exp` por metades e Taylor. Isso só se compara de verdade com outra implementação (a do Python usa a potência fracionária do `decimal`).

**O que a modelagem devolveu quando as regras se combinaram:**

- **As histórias 5 e 6 custaram quase nada.** A carência e os pagamentos extras já cabiam no motor desde a fundação. Nas duas, o gerador ganhou casos e o Java passou de primeira: 8 casos de carência e 10 de extras, centavo a centavo, sem mudar uma linha de código de produção.
- **A US4 (taxas de referência) também não mexeu no motor.** Só entrou uma implementação da interface `TaxasReferencia`.
- **As combinações viraram premissas explícitas.** Exemplos são `iof-carencia`, `iof-pagamentos-extras` e `prazo-encurtado`. Assim a combinação não fica escondida no código.

## O que foi feito

- **Serviço `experiments/java/simulador-credito/`** com 7 rotas:
  - `POST /v1/simulacoes` e `POST /v1/simulacoes/comparacao`;
  - `GET /v1/modalidades` e `GET /v1/iof/aliquotas`;
  - `GET /health`, `GET /metrics` e o 404 padronizado.
- **Contrato OpenAPI 3.1** escrito à mão em `contracts/simulador-credito/openapi.yaml`. Toda resposta dos testes de API é validada contra ele.
- **47 casos de referência** em `contracts/simulador-credito/casos-referencia/`:
  - 22 básicos, nos dois sistemas;
  - 7 com custos;
  - 8 com carência;
  - 10 com pagamentos extras.

  Saem de `gerar_casos.py`. Regenerar não muda nenhum arquivo.
- **Mudança compatível no E2** (ADR 0003, regra 4): 6 séries de taxa média entraram no catálogo, com nome, início e licença conferidos no portal de dados abertos do BCB. O contrato e o README foram atualizados, e há 2 fixtures e 4 testes novos (192 testes no E2).
- **394 testes no E5**, todos sem rede: a resolução de nomes é bloqueada na JVM de teste, e só `localhost` resolve. O E2 é simulado com WireMock.
- **Sondagem do SGS** antes do plano, em [`sondagem-2026-12-13/`](sondagem-2026-12-13/README.md).
- **Verificação real** em [`verificacao-real-2026-12-13.md`](verificacao-real-2026-12-13.md).

## Fontes e documentação oficial

- **Calculadora do Cidadão (BCB):** `www3.bcb.gov.br/CALCIDADAO`, formulário "Financiamento com prestações fixas", consultada em 2026-12-13.
- **IOF:** Decreto nº 6.306/2007, art. 7º, com as redações dos Decretos 8.392/2015, 12.466/2025 e 12.499/2025, o Decreto Legislativo 176/2025 e a ADC 96 (STF). Lidos no Planalto em 2026-12-13.
- **CET:** Resolução CMN nº 4.881/2020, em vigor desde 2021-02-01. Ela revogou a 3.517/2007. Lida no portal de normativos do BCB em 2026-12-13.
- **Taxas de referência:** SGS 432 (meta Selic) e as taxas médias de juros 20749, 20772, 20773, 20742, 20746 e 20723 (% a.a., mensais, ODbL), servidas pelo E2. A ficha é a [`bcb-sgs`](../../discovery/fichas/bcb-sgs.md), verificada em 2026-12-13.

## Como executar localmente

```bash
cd experiments/java/simulador-credito
./mvnw verify                         # 394 testes, rede bloqueada; depois, ./mvnw -o verify
java -jar target/simulador-credito.jar   # http://127.0.0.1:8005
# opcional, para Selic e taxas médias: (cd experiments/python/series-bcb && uv run series-bcb)
```

Do clone limpo à primeira simulação: 21 s com o JDK instalado, incluindo o download das dependências.

## Exemplos de requisição e resposta

Coletados em 2026-12-13, às 21:07 UTC.

```bash
curl -s -X POST localhost:8005/v1/simulacoes -H 'Content-Type: application/json' \
  -d '{"valor":"30000.00","prazo_meses":36,"sistema":"price","taxa":{"forma":"media_mercado","modalidade":"veiculos-pf"}}'
```

Trecho da resposta:

```json
"taxa": {"forma": "media_mercado", "mensal": "1.966147", "anual": "26.320000", "spread": "0.000000",
  "referencia": {"tipo": "media_mercado", "modalidade": {"id": "veiculos-pf", "nome": "Aquisição de veículos (pessoa física, recursos livres)"},
    "serie": "20749", "nome_serie": "Taxa média de juros das operações de crédito com recursos livres - Pessoas físicas - Aquisição de veículos",
    "valor": "26.320000", "data_referencia": "2026-10-01"}}
"meta": {"taxa_referencia": {"fonte": "Banco Central do Brasil — SGS", "coletado_em": "2026-12-13T21:06:33.520Z",
  "desatualizado": false, "consultas": [{"url": "http://127.0.0.1:8002/v1/series/20749/observacoes", ...}], ...}}
```

O exemplo de 4 parcelas da Calculadora do Cidadão (1.290,00 a 1,99% a.m.) dá as prestações `338.70`, `338.70`, `338.70` e `338.71`. A última absorve os centavos.

## Critérios de sucesso

| Critério | Resultado |
|---|---|
| SC-001 (10 casos por sistema contra um cálculo independente) | 11 por sistema, centavo a centavo, saldo final zero em todos |
| SC-002 (5 Price contra a Calculadora do Cidadão) | **5 de 5 iguais ao centavo** (verificação real, seção 3) |
| SC-003 (5 casos com custos) | 7 casos, com IOF, valor liberado e CET idênticos ao gerador; norma e vigência em todas as respostas com IOF |
| SC-004 (somas sem diferença) | invariantes conferidas em todo teste de simulação e em 2.000 entradas aleatórias (semente 20261213) |
| SC-005 (3 de carência e 3 de extras por sistema) | 4 de carência e 5 de extras por sistema, com prazo final e economia de juros |
| SC-006 (p95 < 500 ms no pior caso) | **p95 25,4 ms** em 200 simulações de 660 linhas, com todos os custos e 120 extras |
| SC-007 (E2 fora do ar) | taxa informada: 200; sem cópia: 502 em 57 ms; com cópia vencida: 200 com `desatualizado: true` |
| SC-008 (premissas, versão, data e aviso; nenhuma recomendação) | conferido em todos os testes de API pelo contrato; teste com termos de recomendação proibidos |
| SC-009 (suíte com a rede bloqueada) | 394 no E5 (`./mvnw -o verify`) e 192 no E2 |
| SC-010 (primeira simulação em < 5 min) | 21 s do clone à primeira simulação, com repositório Maven vazio |
| SC-011 (taxas de referência iguais às do SGS) | **7 de 7 idênticas** em valor e período (a Selic e as 6 modalidades) |

## O que funcionou

- **O gerador independente como juiz.** Duas implementações que não compartilham nada fizeram cada divergência virar uma pergunta sobre a regra, e não sobre o código. Dois exemplos:
  - o fim antecipado da tabela quando a amortização arredondada alcança o saldo;
  - o limite do FR-017.
- **Validar tudo antes de calcular, e antes de consultar o E2** (FR-029). Os erros chegam juntos em `erros`, com o campo de cada um. Um pedido com a Selic e prazo zero não gera tráfego.
- **A cópia guardada com consulta única por chave**, adaptada do E4. No ensaio com o E2 parado, a Selic saiu da cópia vencida, marcada, com o `coletado_em` original.
- **A interface `ResolvedorTaxa.TaxasReferencia`** manteve o domínio sem HTTP. Os testes do motor rodam sem Spring e sem rede.

## O que falhou ou surpreendeu

- **O IOF de pessoa jurídica em 2025.**
  - Entre maio e julho as alíquotas mudaram três vezes: os Decretos 12.466 e 12.499, a suspensão pelo Decreto Legislativo 176 e o restabelecimento parcial pelo STF na ADC 96.
  - As datas exatas dos limites não foram confirmadas. O serviço **recusa** datas de PJ entre 2025-05-23 e 2025-07-15 e diz por quê, em vez de escolher uma versão.
- **A norma do CET mudou.** A Resolução CMN 4.881/2020 revogou a 3.517/2007, que é a citada na maior parte do material de terceiros.
- **A norma não diz como incorporar o IOF ao financiamento.** O serviço usa a prática de mercado (ponto fixo em centavos) e declara isso como interpretação.
- **O FR-017 precisou de um número medido.** Sem custos, o CET só difere da taxa anual pelo calendário: a norma conta dias, e a simulação conta meses. O plano estimava 0,10 p.p. a.a. O pior caso medido foi 0,234 p.p. (SAC, 12 meses, 3% a.m., início em 1º de janeiro), e o limite documentado passou a 0,24 p.p.
- **O SGS na sondagem:**
  - recusa com **status 200 e uma página HTML** em parte das chamadas seguidas;
  - `ultimos/N` **sem ordem garantida**;
  - um 503 depois de várias rodadas.

  Na verificação real, com 3 s entre consultas, nenhuma recusa.
- **A meta Selic com data futura.** O SGS publica a meta até a próxima reunião do Copom (27/01/2027). O E5 repassa a data como a fonte publica.

## Limitações e pendências

- **O mérito da ADC 96 está pendente [parcial].** O período de PJ desde 2025-07-16 usa a validade restabelecida pela decisão cautelar.
- **O indexador no imobiliário [não verificado].** A nota metodológica não diz se a TR ou o IPCA entram na taxa média. O serviço trata a taxa como juros prefixados, e a premissa `sem-correcao-monetaria` diz isso.
- **O IOF incorporado e a base do IOF com juros incorporados na carência** são interpretações do serviço, declaradas nas premissas.
- **Fora do escopo:** o Simples Nacional e as demais alíquotas especiais de IOF. O tipo `pessoa_juridica` é o regime geral.
- **Fixo no código:** o catálogo de alíquotas do IOF. Uma mudança de norma pede uma versão nova (`versao_regras`). Os limites de entrada, incluindo as casas decimais aceitas, são configuráveis (`SIMULADOR_CREDITO_*`), com os padrões do R13.
- **A comparação com a Calculadora do Cidadão cobre só a prestação da Price.** A calculadora não dá a tabela nem o SAC.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (SGS pelo E2, Calculadora do Cidadão, normas do IOF e do CET)
- [x] As condições de acesso foram verificadas (SGS e portal de dados abertos sem chave; ODbL)
- [x] O dado foi consumido ou baixado (as 7 séries, pela execução real)
- [x] A estrutura dos dados foi inspecionada (sondagem e contrato do E2)
- [x] Os casos de erro foram testados (entrada inválida, E2 lento, fora do ar, fora do formato, cópia vencida)
- [x] O resultado pode ser reproduzido (testes sem rede, casos regeneráveis, verificação real descrita)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada (abaixo)

## Conceito de system design exercitado

- **Primeira comunicação entre serviços do laboratório (E5 → E2).** O E5 não fala com o Banco Central. Ele pergunta ao E2, que é o dono desses dados (ADR 0003):
  - quando faltou uma série, o E2 mudou de forma compatível, só acrescentando ao catálogo;
  - o E5 se protege do E2 como de qualquer fonte externa: prazo, cópia guardada, consulta única por chave, nenhuma nova tentativa e a correlação repassada;
  - a procedência atravessa os dois serviços: o `meta` do E5 repete a do E2 e acrescenta a consulta do E5 ao E2.
- **Modelagem de domínio com regras trocáveis.** O domínio não conhece o Spring, e a borda (HTTP, métricas e cache) chega por interfaces e callbacks. Isso deixou o motor testável à parte e fez as histórias P3 caberem sem mudar o código existente. A lição é que o custo de um domínio bem cortado está na orquestração das combinações, não nas regras.

## Decisões e próximos passos

- A ADR 0001 ganhou a seção "Uso no E5": POST sem estado, dinheiro e taxas como texto, `erros` na entrada inválida e procedência repassada de outro serviço.
- A pendência da ADR 0003 se confirma: o E5 é o primeiro cliente interno, e o padrão de cliente com cópia guardada já existe em três versões (E1, E4 e E5). Se um sexto serviço precisar dele, vale extrair.
- **Utilidade:** o serviço responde "quanto vou pagar e por quê" com números conferíveis. Ele não serve para decidir crédito, porque não recomenda nada (Constituição VIII).
- **Pendente no E4:** a mesma descoberta de links do actuator que o E5 desligou (`management.endpoints.web.discovery.enabled=false`) existe lá sem teste.
