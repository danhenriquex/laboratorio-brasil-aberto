# Roteiro de experimentos

Cada experimento é um ciclo do Spec Kit (specify, plan, tasks, implement) com um timebox curto e um `RESULTS.md`. Os prompts prontos ficam em `docs/prompts/`; os demais são escritos quando chegar a vez de cada um.

| # | Experimento | Linguagem | O que ensina |
|---|---|---|---|
| E0 | Inventário e conectividade das fontes | Python | Quais fontes respondem, com que autenticação e formato |
| E1 | Serviço de localidades (IBGE) | Python | Contrato HTTP, cache, tratamento de erro, testes |
| E4 | Serviço de localidades (IBGE), de novo | Java | Ergonomia: setup, testes e contratos, lado a lado com o E1 |
| E7 | Serviço de localidades (IBGE), em Go | Go | Binário único e biblioteca padrão, com a mesma régua do E1 e do E4 |
| E8 | Serviço de localidades (IBGE), em Rust | Rust | Eficiência e garantias em tempo de compilação contra o custo de construir |
| E2 | Séries do BCB e expectativas Focus | Python | Séries temporais, OData (expectativas Focus), estabilidade da API |
| E3 | Proposições da Câmara | Python | Paginação, filtros, normalização |
| E5 | Simulador de crédito (SAC e Price) | Java | Modelagem de domínio, precisão decimal, Strategy |
| E6 | Portal da Transparência | Python | Chave, limite de requisições, fila e backoff |
| E9 | Indicadores de empresas abertas (CVM) | Python | Arquivos grandes, demonstrações financeiras, cálculo de indicadores com premissas explícitas |
| E10 | Normas de trânsito (Planalto e LexML) | Python | Texto legal, vigência e alterações de uma norma, citação da fonte e "não encontrei" |

O E4 foi antecipado para logo depois do E1 (2026-11-27), para comparar a ergonomia com o E1 ainda fresco. O E7 e o E8 entraram com a constituição 1.1.0 ([ADR 0002](adr/0002-go-e-rust-como-linguagens.md)) e vêm logo depois do E4, pelo mesmo motivo. O E7 foi concluído em 2026-11-28 ([RESULTS](../specs/004-localidades-go/RESULTS.md)): passou nos 82 cenários, com respostas idênticas às do E1 e do E4. O E8 foi concluído no mesmo dia ([RESULTS](../specs/005-localidades-rust/RESULTS.md)): passou nos 82 cenários, com respostas idênticas às das outras três. Em 2026-12-04 entraram o E9 e o E10. O E9 compara os indicadores das empresas com a Selic e o IPCA do E2, então depende dele. Mostra dados e premissas, sem recomendar investimentos (Constituição VIII). O E10 cobre a pergunta 4, que nenhum experimento respondia, e vem antes do RAG, porque temas jurídicos pedem a norma e a vigência (Constituição VIII). As duas fontes ainda não têm ficha em `discovery/fichas/`, e a ficha é a primeira fase de cada um. A ordem de execução é a da tabela. O E2 foi concluído em 2026-12-13 ([RESULTS](../specs/006-series-bcb/RESULTS.md)): a Selic e o IPCA em 12 meses num pedido, 25 anos da meta Selic idênticos ao SGS, e as medianas da Focus idênticas às publicadas. A lição de OData veio das expectativas Focus: `$top` conta linhas, os erros vêm em `/* */` e o `@odata.context` aponta para um host interno. O E3 foi concluído em 2026-12-13 ([RESULTS](../specs/007-proposicoes-camara/RESULTS.md)): a pergunta 3 ("em que fase está este projeto de lei e como cada partido votou?") é respondida em quatro pedidos, com o resumo por partido idêntico à contagem dos votos publicados. A lição de paginação e normalização: o limite silencioso de 100 itens, o total que some além do fim, a identificação não única ("PEC 45/2019" são dois registros) e as orientações por bloco que não dizem como cada partido orientou. O E5 foi concluído em 2026-12-13 ([RESULTS](../specs/008-simulador-credito/RESULTS.md)): SAC e Price com IOF, seguro, tarifas, CET, carência, pagamentos extras e taxa informada, da Selic ou da taxa média de mercado (pelo E2). Cada centavo de 47 casos bate com uma implementação independente em Python, 5 prestações batem com a Calculadora do Cidadão, e as 7 taxas de referência batem com o SGS. A lição de modelagem de domínio: as regras isoladas são simples, e o custo está na orquestração das combinações. Com o motor bem cortado, a carência e os pagamentos extras entraram sem mudar o código existente. O E6 foi concluído em 2026-12-14 ([RESULTS](../specs/009-portal-transparencia/RESULTS.md)): a pergunta 5 ("quanto este município recebeu em transferências e como evoluiu?") é respondida com um pedido por mês e uma tarefa por período. Os totais de 9 meses de três municípios são idênticos à soma feita direto na API, e 60 meses de João Pessoa saíram em 4 min 7 s, sem nenhum "limite excedido". A lição de chave, limite, fila e backoff: o desenho começa pela cota, e não pela rede. Um mês de São Paulo usa quase metade da cota de um minuto, e a execução real achou dois formatos que a sondagem não mostrou (o negativo com espaço e o mês corrente publicado aos poucos).

Depois, com os serviços estabelecidos: ingestão agendada, MCP, RAG e chatbot.

**Laboratório e produto ([ADR 0004](adr/0004-laboratorio-e-produto-em-repositorios-separados.md), 2026-12-13).** Este repositório é o laboratório. O produto, em produção no GCP, terá repositório próprio, em Python e como monólito modular. A ordem é: terminar os experimentos que faltam (E9 e E10; o E6 foi concluído em 2026-12-14), fazer uma fase de arquitetura (requisitos não funcionais, estimativas, diagramas e as ADRs do produto) e só então criar o repositório do produto. Ainda falta decidir, na fase de arquitetura, se a ingestão agendada, o MCP e o RAG são experimentados aqui ou já nascem no produto.

**Ideia em aberto: dbt com DuckDB (anotada em 2026-12-05).** Usar o dbt para a etapa de transformação (o T da ETL), sobre o DuckDB, um banco num arquivo local, sem servidor, para não criar infraestrutura (Constituição X). O dbt não extrai nem agenda: a extração continua em Python. Em troca, traz testes nos dados, linhagem, documentação gerada e checagem de dado velho (*source freshness*), que reforça a regra de fonte e data de coleta. O E2 não precisa disso, porque as séries são consultadas na hora e são pequenas. Os candidatos são o E9, em que cada indicador vira um modelo SQL com a premissa, o teste e a documentação juntos, e a ingestão agendada. A ideia entra como um experimento com pergunta, timebox e `RESULTS.md`, por exemplo: "dbt + DuckDB compensam, contra pandas puro, para transformar os dados da CVM em indicadores?". Pode ser o próprio E9 ou um experimento de ingestão logo antes dele. Decide-se no specify do E9.

## Regras
- E1, E4, E7 e E8 usam a mesma especificação e o mesmo contrato OpenAPI (`contracts/`), com planos diferentes, e passam pela mesma suíte de caixa-preta.
- Num serviço que só repassa chamadas externas, a rede domina o tempo. Compare ergonomia no E1, no E4, no E7 e no E8, e design de domínio no E5.
- O desempenho só é comparado em tarefas onde ele pode diferir (cálculo, processamento de arquivos).
- Decisões de arquitetura viram ADR em `docs/adr/`.

## Perguntas que orientam os serviços
Anote aqui as perguntas reais que você quer responder. Mais tarde elas viram o conjunto de avaliação do RAG.

1. Qual é a Selic atual e a inflação em 12 meses?
2. Quais municípios existem neste estado?
3. Em que fase está este projeto de lei e como cada partido votou?
4. Sofri um acidente de trânsito: o que fazer e quais normas se aplicam?
5. Quanto este município recebeu em transferências e como evoluiu?
