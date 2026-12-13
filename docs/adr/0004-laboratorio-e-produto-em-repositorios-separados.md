# ADR 0004: Laboratório e produto em repositórios separados

- **Status:** aceita
- **Data:** 2026-12-13
- **Experimento de origem:** nenhum em particular. A decisão veio da revisão da arquitetura do produto depois do E5, comparando o que o laboratório virou com o que o produto precisa ser.

## Contexto
O objetivo final é um produto em produção no GCP: dados públicos ingeridos, guardados e servidos com fonte, com chatbot e RAG por cima. A arquitetura desse produto já foi discutida fora do repositório, num board ([arquitetura do Brasil Aberto Lab](https://claude.ai/artifact/Nb6SQw3u3FY1xBXQoDp7V3)). Ela prevê:
- um **monólito modular** ("split a module into a service only when you can name the reason");
- **ingestão** agendada para Postgres e Parquet, com o backend servindo do que foi guardado ("ingest public data once, answer with sources");
- uma escada de infraestrutura que vai do Docker Compose local até o GCP gerenciado.

O laboratório seguiu outro caminho, e por boas razões (ADR 0003):
- serviços independentes, um por experimento;
- quatro linguagens, de propósito, para comparar;
- consulta na hora à fonte, com cópia guardada.

O laboratório serve para **responder perguntas**: como cada fonte se comporta, que linguagem e que padrões servem a cada problema. Ele não serve para **rodar em produção**. Até aqui os dois objetivos conviviam porque nada ia para produção. Com o produto à vista, eles passam a pedir regras diferentes:

| | Laboratório | Produto |
|---|---|---|
| Objetivo | responder perguntas: fonte, linguagem, padrão | rodar em produção |
| Código | com timebox e `RESULTS.md`; pode ser descartado | mantido, com CI/CD, infraestrutura como código e deploy |
| Linguagens | várias, de propósito | uma stack |
| Arquitetura | um serviço por experimento (ADR 0003) | monólito modular |

Até agora, a passagem de um para o outro era "graduar" o experimento para `services/`, neste repositório. Essa passagem nunca aconteceu: a pasta só tem um `.gitkeep`, e a escolha de qual implementação de localidades se graduaria ficou em aberto desde o E4.

## Decisão
1. **Este repositório é só o laboratório.** Ele continua com os experimentos do roteiro, as fichas das fontes, os contratos, as ADRs e o material de system design.
2. **O produto terá um repositório próprio.** Ele será pensado desde o início em system design e arquitetura de software: monólito modular, com deploy no GCP.
3. **Nenhum experimento se gradua dentro deste repositório.** A pasta `services/` deixa de existir. O que passa para o produto é **conhecimento, não código**:
   - as fichas das fontes (limites, comportamentos, licenças);
   - os contratos e as fixtures, como referência dos módulos;
   - os casos de referência, que provam que uma reimplementação dá o mesmo resultado (como os 47 casos do E5);
   - as ADRs de padrão (convenções de API, resiliência).
4. **A stack do produto é o ecossistema Python.** A ingestão (Dagster, pandas, dbt e DuckDB), o RAG (LangChain, Ragas) e a avaliação (MLflow, Langfuse) já são Python, e um backend em outra linguagem obrigaria o produto a manter duas stacks. O simulador de crédito (E5, em Java) entra no produto como módulo Python, validado pelos casos de referência. O gerador desses casos já é Python, com `decimal`, e bate centavo a centavo com o Java.
5. **A ordem é: pesquisas, arquitetura, código.** Primeiro terminam os experimentos que faltam no roteiro (E6, E9 e E10). Depois vem uma fase de arquitetura, com requisitos não funcionais, estimativas, diagramas e as ADRs do produto. Só então nasce o repositório do produto, começando por um módulo de ponta a ponta.
6. **Infraestrutura de produção não entra aqui.** Isso inclui deploy, nuvem, imagens para implantação e infraestrutura como código, mesmo para um experimento. Se um experimento passar a precisar de deploy, é sinal de que ele pertence ao produto.

## Alternativas consideradas
- **O produto numa pasta deste repositório** (`app/` ou `services/`): mantém tudo num lugar só e num PR. Descartada porque a constituição teria de ter dois conjuntos de regras (timebox e várias linguagens de um lado, uma stack e deploy do outro). O histórico, o CI e as issues também misturariam experimentos com produção.
- **Graduar os serviços do laboratório como estão:** reaproveita código pronto e testado. Descartada porque o produto tem outra arquitetura (monólito modular, servir do que foi ingerido), e os serviços foram escritos para responder perguntas de experimento, em quatro linguagens.
- **Transformar este repositório no produto:** aproveita o histórico. Descartada porque o laboratório ainda tem experimentos pela frente, e o valor dele é justamente poder testar sem compromisso com produção.
- **Stack em Java ou em Go no produto:** as medidas do E4 e do E7 mostraram vantagens de operação (artefato único; no E7, também partida e memória). Descartadas porque o restante do produto (dados e IA) é Python, e o argumento de desempenho não se aplica: as rotas que consultam fontes são dominadas pela rede, e o cálculo pesado fica com pandas ou DuckDB.

## Consequências
- **Fica mais fácil:**
  - experimentar aqui sem pensar em produção;
  - desenhar o produto do zero, com as lições já medidas;
  - manter no produto uma stack só.
- **Fica mais difícil:**
  - **dois repositórios para manter.** Uma lição do laboratório que muda o produto precisa ser levada até lá à mão;
  - **reescrever o que já funciona.** O simulador de crédito e os clientes das fontes serão reescritos em Python no produto. Os casos de referência e as fixtures reduzem esse custo.
- **A revisitar:**
  - **A biblioteca comum Python (pendência da ADR 0003).** Ela perde peso: o código que vai durar está no produto, e no laboratório a cópia continua aceitável. A decisão fica para o specify do E6.
  - **Ingestão agendada, MCP e RAG.** Falta decidir se os experimentos do roteiro rodam aqui, como experimentos, ou já no produto. A decisão é da fase de arquitetura.
  - **A comunicação entre o E5 e o E2 (ADR 0003, regra 5).** Ela continua valendo no laboratório. No monólito modular, a mesma dependência vira uma chamada entre módulos, e a fase de arquitetura decide como.

A ADR 0003 continua valendo para o laboratório, exceto a menção a `services/` na regra 2, que esta ADR substitui.
