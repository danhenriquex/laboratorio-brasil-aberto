# Feature Specification: R3 — Busca densa, esparsa e híbrida na trilha de RAG

**Feature Branch**: `017-rag-busca-hibrida`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description: "R3 da trilha de RAG (docs/trilha-rag.md), busca densa, esparsa e híbrida, conforme a hipótese registrada. Trocar só a busca, mantendo fixos o Gemini Embedding 2 do R1 e o pequeno→grande do R2 (busca no dispositivo, entrega o artigo). Medir as três abordagens no conjunto do R0, a esparsa sobre o dispositivo e sobre o artigo, com o recall com 2.000 caracteres entregues como medida principal, e conferir a hipótese de quem estuda."

**Pergunta do experimento**: a busca por palavras (esparsa) acha o que a busca por significado (densa) perde? Juntar as duas pela posição (RRF) melhora a busca, e onde? Sobre que unidade a esparsa deve buscar? A hipótese de quem estuda se confirma?

**A hipótese de quem estuda** (registrada em `docs/trilha-rag.md` antes da medição):
- a esparsa sozinha perde da densa no total, sobretudo na paráfrase e no caso concreto, e empata nas literais;
- a híbrida com RRF ganha pouco da densa: com 2.000 caracteres a diferença passa do acaso, com 4.000 não;
- a esparsa sobre o artigo ganha da esparsa sobre o dispositivo, por causa do texto repetido.

**Timebox**: 2 sessões curtas. Se o prazo apertar, saem primeiro as variantes opcionais (FR-004). O corte fica registrado no `RESULTS.md`.

**Natureza**: experimento de medição para estudo. Usa o conjunto, o corpus e o medidor do R0, o índice guardado do R1 e as divisões do R2 (`experiments/python/rag-trilha`), sem mudar as perguntas aprovadas. Só a busca é medida. A esparsa roda local, sem modelo e sem rede, e a densa lê os vetores guardados: o R3 não deve gastar nada.

## User Scenarios & Testing *(mandatory)*

O ator é quem estuda RAG no laboratório: a pessoa que registrou a hipótese do R3 e decide o que vai para o produto.

### User Story 1 - Esparsa contra densa (Priority: P1)

Como quem estuda, quero rodar a busca esparsa (BM25) sobre o dispositivo e sobre o artigo, entregando o artigo como no pequeno→grande, e comparar cada uma com a busca densa, por tipo e pergunta a pergunta, para saber onde a busca por palavras ganha e onde perde da busca por significado.

**Why this priority**: é a primeira metade da pergunta. Sem saber o que a esparsa acha sozinha, não se entende o que ela traz para a híbrida.

**Independent Test**: indexar o corpus para a esparsa, rodar a busca do conjunto e comparar com a rodada densa do pequeno→grande. A comparação mostra, por tipo, ganhou, perdeu e empatou, e se a diferença passa do acaso, com 2.000 e com 4.000 caracteres.

**Acceptance Scenarios**:

1. **Given** uma configuração com a busca esparsa e a unidade (dispositivo ou artigo), **When** o corpus é indexado, **Then** o índice esparso registra a unidade, o preparo do texto (o que se faz com maiúsculas, acentos, palavras vazias e radicais), os parâmetros do BM25, o número de termos e o tamanho em disco, sem chamar modelo nem rede.
2. **Given** a esparsa sobre o dispositivo, **When** a rodada termina, **Then** os artigos são entregues na ordem do primeiro dispositivo achado de cada um, como no pequeno→grande do R2, e as métricas contam os dispositivos cobertos pelos artigos entregues.
3. **Given** a esparsa sobre o artigo, **When** a rodada termina, **Then** os artigos são entregues na ordem da esparsa, e as métricas são as mesmas.
4. **Given** a rodada densa do pequeno→grande, **When** ela é a referência, **Then** ela usa o índice do R1, sem indexar de novo, e reproduz o recall de 0,754 com 2.000 caracteres e de 0,939 com 4.000.
5. **Given** a mesma configuração e o índice guardado, **When** a rodada é repetida, **Then** as métricas são as mesmas.

---

### User Story 2 - Híbrida com RRF (Priority: P1)

Como quem estuda, quero juntar a densa e a esparsa pela posição (RRF) e comparar a híbrida com a densa, por tipo e pergunta a pergunta, para saber se juntar as duas buscas vale a peça a mais.

**Why this priority**: é a segunda metade da pergunta, e a que decide o que vai para o S1: uma híbrida que ganha pede um banco que faça as duas buscas.

**Independent Test**: rodar a híbrida com a densa e a melhor esparsa da US1, e compará-la com a densa e com a esparsa sozinha.

**Acceptance Scenarios**:

1. **Given** duas listas, uma densa e uma esparsa, **When** são fundidas, **Then** a nota de cada artigo é a soma de 1/(k + posição) nas listas em que ele aparece, com o k registrado, e o empate vai para a ordem do artigo no corpus.
2. **Given** a densa e a esparsa com unidades diferentes, **When** são fundidas, **Then** a fusão acontece sobre o artigo entregue: cada lista vira antes a lista de artigos na ordem do primeiro achado.
3. **Given** a rodada da híbrida, **When** termina, **Then** ela registra as duas buscas que fundiu, a unidade de cada uma e o k, e as mesmas métricas da densa.
4. **Given** a híbrida e a densa, **When** são comparadas, **Then** a comparação mostra o teste do sinal e o bootstrap pareado no recall com 2.000 caracteres, ao lado do recall com 4.000 e do recall@30.

---

### User Story 3 - Hipótese conferida (Priority: P2)

Como quem estuda, quero que o resultado responda, item a item, à hipótese que registrei antes da medição, para aprender onde minha intuição sobre busca acertou e onde errou.

**Why this priority**: é o método da trilha. A hipótese só ensina se for conferida com número.

**Independent Test**: ler no `RESULTS.md` cada item da hipótese com "confirmada", "refutada" ou "inconclusiva", e o número que decide.

**Acceptance Scenarios**:

1. **Given** as rodadas de todas as buscas, **When** o `RESULTS.md` é escrito, **Then** cada item da hipótese tem o veredito e o número.
2. **Given** as rodadas, **When** a tabela é gerada, **Then** ela tem uma linha por busca, com a busca e a unidade, o recall com 2.000 e com 4.000 caracteres por tipo, o recall@30, as sanções e o tempo de cada consulta.
3. **Given** o R3 fechado, **When** a trilha é retomada, **Then** o `docs/trilha-rag.md` traz os números, a busca escolhida para os passos seguintes, com o motivo, e abre a discussão do S1.

### Edge Cases

- **Pergunta sem nenhuma palavra do corpus**, depois do preparo do texto. A esparsa dá nota zero a todos, a lista sai na ordem do corpus, e a rodada registra quantas perguntas ficaram assim. Na híbrida, só a densa decide.
- **Empate de nota na esparsa.** Textos iguais, como as 75 "Penalidade - multa.", têm a mesma nota no dispositivo. O empate vai para a ordem no corpus, como na densa (R1).
- **Artigo que aparece só numa das listas.** Na RRF, ele soma só a parte da lista em que aparece.
- **Número de artigo na pergunta** ("art. 165"). O preparo do texto não pode descartar números, e o resultado diz se a esparsa achou o artigo citado.
- **Dispositivo revogado ou vetado.** Não tem texto e não entra em índice nenhum, como no R0.
- **Pergunta sem essenciais** (as de abstenção). Fica fora das métricas de busca, como no R0.

## Requirements *(mandatory)*

### Functional Requirements

**Buscas**
- **FR-001**: O R3 MUST medir três buscas, todas entregando o artigo e com o mesmo conjunto (versão 1) e o mesmo corpus:
  - a densa do pequeno→grande do R2 (Gemini Embedding 2, exata, por cosseno), a referência;
  - a esparsa BM25, sobre o dispositivo e sobre o artigo;
  - a híbrida com RRF, da densa com a melhor das duas esparsas no recall com 2.000 caracteres.
- **FR-002**: A esparsa MUST rodar local, sem modelo e sem rede. O preparo do texto (maiúsculas, acentos, palavras vazias, radicais) e os parâmetros do BM25 MUST ser escolhidos no plano e registrados no índice. A mesma regra de preparo MUST valer para o corpus e para a pergunta.
- **FR-003**: A RRF MUST somar 1/(k + posição) de cada lista, sobre o artigo entregue, com o k escolhido no plano e registrado na rodada. O plano MUST dizer quantas posições de cada lista entram na fusão.
- **FR-004**: O R3 SHOULD medir também, se couberem no timebox:
  - a híbrida com a outra esparsa, para ver se a unidade da esparsa muda a fusão;
  - a sensibilidade da RRF ao k (por exemplo, 10, 60 e 100), sem escolher o k pelo resultado.

**Índices e rodadas**
- **FR-005**: O índice esparso MUST ser guardado por unidade, preparo do texto, parâmetros e versão do corpus, ao lado do índice denso, e mudar qualquer um deles MUST exigir um índice novo.
- **FR-006**: Cada rodada MUST registrar, além do que o R2 registra, a busca (densa, esparsa ou híbrida), a unidade de cada busca, o tempo de cada consulta (p50 e p95) e, na esparsa, quantas perguntas ficaram sem nenhuma palavra do corpus.
- **FR-007**: As métricas MUST ser as do R2, calculadas sobre os dispositivos cobertos pelos artigos entregues: recall em k = 5, 10 e 30, MRR, nDCG@10, o recall com 2.000, 4.000 e 8.000 caracteres, o texto entregue e as sanções.

**Comparação**
- **FR-008**: A comparação de duas rodadas MUST usar o teste do sinal e o bootstrap pareado do R1 no recall com 2.000 caracteres, a medida principal, e manter o de 4.000 e o recall@30 ao lado, com as sanções separadas.
- **FR-009**: O resultado MUST trazer uma tabela com uma linha por busca, com a busca, a unidade, o recall por tipo com 2.000 e 4.000 caracteres, o recall@30, as sanções, o tempo de consulta e o tamanho do índice.

**Orçamento e segredos**
- **FR-010**: O R3 MUST não chamar nenhum modelo pago. Se o plano precisar de uma chamada, ela entra no orçamento da trilha (`orcamento.json`) com o teto total de US$ 2,00, e o gasto do R3 MUST ficar abaixo de US$ 0,05.
- **FR-011**: A chave do OpenRouter MUST ficar no `.env` da raiz do laboratório, fora do repositório, dos argumentos, dos índices, das rodadas e das mensagens de erro (Constituição IX).
- **FR-012**: Os testes automatizados MUST rodar sem rede e sem carregar modelos reais (Constituição IV).

**Resultados**
- **FR-013**: O `RESULTS.md` MUST responder a cada item da hipótese de quem estuda com o veredito e o número, e trazer as limitações.
- **FR-014**: O `docs/trilha-rag.md` MUST ser atualizado com os números do R3, a busca escolhida para os passos seguintes, com o motivo, e a discussão do S1 aberta.

### Key Entities

- **Índice esparso:** a unidade (dispositivo ou artigo), o preparo do texto, os parâmetros do BM25, o vocabulário, os termos de cada trecho e o tamanho.
- **Busca:** densa, esparsa ou híbrida; a unidade em que busca; na híbrida, as duas buscas que funde e o k da RRF.
- **Rodada de busca:** a do R2, com a busca, a unidade, o tempo de consulta e as perguntas sem palavra do corpus.
- **Comparação:** a do R2, com o teste pareado no recall com 2.000 caracteres como principal.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: As três buscas (densa, esparsa sobre o dispositivo e sobre o artigo, e híbrida) são medidas sobre as 59 perguntas com essenciais do conjunto aprovado, na mesma versão do corpus do R0.
- **SC-002**: A rodada densa do pequeno→grande, pelo índice guardado do R1, reproduz o recall de 0,754 com 2.000 caracteres e de 0,939 com 4.000, até a terceira casa decimal.
- **SC-003**: Repetir a rodada de qualquer busca, com os índices guardados, dá as mesmas métricas até a terceira casa decimal.
- **SC-004**: O R3 não gasta nada do orçamento da trilha. Se gastar, fica abaixo de US$ 0,05, e o total abaixo de US$ 2,00.
- **SC-005**: A comparação de qualquer busca com a densa sai em menos de 1 minuto, a partir das rodadas guardadas, sem chamar o modelo, com o teste pareado no recall com 2.000 caracteres.
- **SC-006**: O `RESULTS.md` dá o veredito de cada item da hipótese com o número que o decide.
- **SC-007**: Nenhum teste automatizado chama um modelo, uma API ou a rede.

## Assumptions

- **Conjunto e corpus:** os do R0, sem mudança: 69 perguntas aprovadas (versão 1), 59 com essenciais, e o corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`, com 1.910 dispositivos com texto em 364 artigos.
- **Ponto de partida:** a densa do pequeno→grande do R2, com recall de 0,754 com 2.000 caracteres e 0,939 com 4.000. Por tipo, com 4.000: literal 1,000, paráfrase 0,969, várias normas 0,850, caso concreto 0,974 e vários saltos 0,875.
- **Medida principal:** o recall com 2.000 caracteres, escolhido por quem estuda porque o de 4.000 já está em 0,939 e deixa pouco espaço para ganho. O de 4.000 continua ao lado, para comparar com o R2.
- **Entrega:** todas as buscas entregam o artigo, como o pequeno→grande escolhido no R2. Assim, o que muda entre as rodadas é só a ordem dos artigos.
- **Custo esperado:** nenhum. Os vetores das perguntas e do corpus já estão guardados, e o BM25 roda local.
- **Os vetores esparsos aprendidos** (SPLADE), citados na trilha como meio-termo, ficam fora: pedem um modelo novo, e o R3 mede primeiro o BM25 clássico, que é o que o `tsvector` do Postgres oferece.
- **Só a busca:** o R3 não roda o redator nem o juiz, como o R1 e o R2.
- **Fora de escopo:** mudar o modelo (R1), a divisão (R2), o banco (S1), o reranker (R4) ou a pergunta (R5). O R3 mede a busca em memória; como o banco faz a mesma busca é o S1.
