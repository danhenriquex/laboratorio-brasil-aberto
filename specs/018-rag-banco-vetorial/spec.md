# Feature Specification: S1 — Onde guardar os vetores na trilha de RAG: pgvector, ChromaDB e Qdrant

**Feature Branch**: `018-rag-banco-vetorial`

**Created**: 2026-12-26

**Status**: Draft

**Input**: User description: "S1 da trilha de RAG (docs/trilha-rag.md), onde guardar os vetores: pgvector, ChromaDB e Qdrant, conforme a hipótese registrada. Manter fixos o Gemini Embedding 2 do R1, o pequeno→grande do R2 e a busca densa do R3. Pôr os mesmos vetores nos três bancos e medir o recall do índice aproximado contra a busca exata, a latência, a indexação, o espaço, o que cabe numa consulta e o que cada um pede para operar."

**Pergunta do experimento**: com os mesmos vetores, quanto cada banco perde de recall com o índice aproximado (HNSW), quanto tempo leva cada consulta, o que cada um expressa numa consulta (filtro, junção) e o que cada um pediria para operar no produto? A hipótese de quem estuda se confirma?

**A hipótese de quem estuda** (registrada em `docs/trilha-rag.md` antes da medição):
- com 1.910 vetores, o HNSW nos parâmetros padrão acha quase os mesmos vizinhos da busca exata: pelo menos 99% dos 30 primeiros iguais nos três bancos, e o recall com 2.000 caracteres a menos de 0,01 de 0,754; se algum perder mais, é o ChromaDB;
- nenhum banco fica mais rápido que a busca exata em NumPy (1,5 ms); a diferença vem do caminho até o banco, e some perto da chamada do embedding (≈ 630 ms);
- o HNSW do pgvector não aceita as 3.072 dimensões no tipo `vector`, e o `halfvec` resolve sem perda de recall acima de 0,005;
- para o produto, o pgvector ganha: já está no Postgres, faz o filtro e a junção em SQL e não liga peça nova.

**Timebox**: 2 sessões curtas. Se o prazo apertar, saem primeiro as variantes opcionais (FR-005). O corte fica registrado no `RESULTS.md`.

**Natureza**: experimento de medição para estudo. Usa o conjunto, o corpus e o medidor do R0, os vetores guardados do R1 e a entrega do R2 (`experiments/python/rag-trilha`), sem mudar as perguntas aprovadas. Só muda onde os vetores ficam e como são buscados. Os bancos rodam na máquina, em contêiner ou no processo, e são desligados no fim. O S1 não deve gastar nada.

## User Scenarios & Testing *(mandatory)*

O ator é quem estuda RAG no laboratório: a pessoa que registrou a hipótese do S1 e decide o que vai para o produto.

### User Story 1 - Os mesmos vizinhos em cada banco (Priority: P1)

Como quem estuda, quero carregar os vetores do R1 em cada banco, buscar as perguntas do conjunto com o índice aproximado e com a busca exata, e comparar com a busca em memória do R3, para saber quanto recall cada banco perde e onde.

**Why this priority**: é a pergunta de qualidade. Se um banco devolve vizinhos diferentes, o recall da trilha muda e as outras medidas não importam.

**Independent Test**: carregar os vetores num banco, rodar a busca do conjunto por ele e comparar a rodada com a densa do R3: os vizinhos em comum entre os primeiros, e o recall com 2.000 e 4.000 caracteres, pergunta a pergunta.

**Acceptance Scenarios**:

1. **Given** os vetores do Gemini Embedding 2 por dispositivo, guardados no R1, **When** são carregados num banco, **Then** o banco recebe os mesmos 1.910 vetores, com o id e os atributos do dispositivo, sem chamar o modelo, e a carga registra o tempo e o espaço ocupado.
2. **Given** um banco com busca exata (sem índice aproximado), **When** a rodada termina, **Then** ela reproduz a densa do R3: os mesmos vizinhos e o recall de 0,754 com 2.000 caracteres e 0,939 com 4.000.
3. **Given** um banco com o índice aproximado nos parâmetros padrão, **When** a rodada termina, **Then** ela registra o banco, a versão, o índice e os parâmetros, quantos dos primeiros vizinhos coincidem com os da busca exata, e as mesmas métricas da densa.
4. **Given** a rodada de um banco e a densa do R3, **When** são comparadas, **Then** a comparação mostra o teste do sinal e o bootstrap pareado no recall com 2.000 caracteres, ao lado do de 4.000 e do recall@30, como no R3.
5. **Given** o mesmo índice já montado, **When** a rodada é repetida, **Then** os vizinhos são os mesmos.

---

### User Story 2 - Tempo, espaço e consulta (Priority: P1)

Como quem estuda, quero medir quanto cada banco leva por consulta, quanto ocupa e o que ele expressa numa consulta, para saber o que cada um custa além do recall.

**Why this priority**: com recall parecido, é isso que decide entre os bancos.

**Independent Test**: para cada banco, a latência p50 e p95 das consultas do conjunto, separando o tempo dentro do banco do tempo do caminho até ele; o tempo de indexação; o espaço; e uma consulta com filtro por atributo do dispositivo.

**Acceptance Scenarios**:

1. **Given** um banco carregado, **When** as perguntas do conjunto são buscadas, **Then** a rodada registra a latência p50 e p95 de cada consulta vista pelo cliente, ao lado da busca exata em NumPy do R3.
2. **Given** um banco, **When** os vetores são carregados e o índice montado, **Then** o resultado traz o tempo de carga, o tempo de montar o índice e o espaço em disco ou em memória.
3. **Given** um atributo do dispositivo (as leis que o alteraram, no lugar da vigência, que o corpus não traz), **When** uma consulta pede os vizinhos só entre os dispositivos com aquele atributo, **Then** cada banco devolve só dispositivos com o atributo, e o resultado registra como a consulta se escreve e se o filtro reduz o recall do índice aproximado.
4. **Given** o pgvector, **When** a consulta precisa de outro dado do produto (por exemplo, a versão da fonte), **Then** o resultado mostra a junção na mesma consulta SQL; nos outros bancos, registra o que seria preciso fazer fora deles.

---

### User Story 3 - Hipótese conferida e o que operar (Priority: P2)

Como quem estuda, quero que o resultado responda, item a item, à hipótese que registrei, e diga o que cada banco pediria para operar no produto, para escolher onde os vetores ficam.

**Why this priority**: é o método da trilha. A hipótese só ensina se for conferida com número, e a escolha do banco é o que vai para o produto.

**Independent Test**: ler no `RESULTS.md` cada item da hipótese com o veredito e o número, e uma tabela por banco com o recall, a latência, a indexação, o espaço, a consulta com filtro e o que fica ligado.

**Acceptance Scenarios**:

1. **Given** as rodadas de todos os bancos, **When** o `RESULTS.md` é escrito, **Then** cada item da hipótese tem o veredito e o número.
2. **Given** os bancos medidos, **When** o resultado é escrito, **Then** ele diz, para cada um, o que ficaria ligado no produto (processo, memória em repouso, backup, atualização da versão) e como isso se compara com o Postgres que o produto já tem (ADR 0012).
3. **Given** o S1 fechado, **When** a trilha é retomada, **Then** o `docs/trilha-rag.md` traz os números, o banco escolhido para os passos seguintes, com o motivo, e abre a discussão do R4.

### Edge Cases

- **3.072 dimensões no pgvector.** O índice HNSW do tipo `vector` tem limite de dimensões. Se o limite estiver abaixo de 3.072, o pgvector usa o tipo de meia precisão (`halfvec`) no índice, e o resultado mede a perda dessa troca contra a busca exata em precisão cheia.
- **Banco sem busca exata.** Se um banco não oferecer busca exata, a referência dele é a densa do R3, em memória, e o resultado registra isso.
- **Índice que muda a cada montagem.** O HNSW pode sair diferente a cada montagem. A repetição vale sobre o mesmo índice; montar de novo e obter outros vizinhos é registrado como achado, não como erro.
- **Filtro que deixa poucos candidatos.** Com um filtro muito seletivo, o índice aproximado pode devolver menos vizinhos que o pedido. O resultado registra quantos vieram.
- **Pergunta com vizinhos empatados.** Na busca exata, o empate vai para a ordem no corpus, como no R1. Num banco que não garanta essa ordem, a comparação é feita pelos conjuntos de vizinhos, e a diferença de ordem só no empate não conta como perda.
- **Contêiner ligado no fim.** Todo banco em contêiner é desligado ao fim de cada medição; nenhum fica ligado sem necessidade (ADR 0008).

## Requirements *(mandatory)*

### Functional Requirements

**Bancos**
- **FR-001**: O S1 MUST medir três bancos com os mesmos vetores do Gemini Embedding 2 por dispositivo (R1), o mesmo conjunto (versão 1) e o mesmo corpus:
  - o pgvector, extensão do PostgreSQL;
  - o ChromaDB;
  - o Qdrant.
- **FR-002**: Cada banco MUST ser medido com busca exata, quando ele a oferecer, e com o índice aproximado (HNSW) nos parâmetros padrão da versão usada. A versão de cada banco e os parâmetros MUST ser registrados na rodada.
- **FR-003**: A carga MUST ler os vetores guardados do R1, sem chamar o modelo. As perguntas MUST usar os vetores das perguntas guardados no R1.
- **FR-004**: A busca no banco MUST devolver dispositivos vizinhos em número suficiente para a entrega do pequeno→grande encher os 30 artigos, e a entrega MUST ser a do R2: os artigos na ordem do primeiro dispositivo achado.
- **FR-005**: O S1 SHOULD medir também, se couberem no timebox:
  - o índice aproximado com um ajuste que olhe mais candidatos (por exemplo, `ef_search` maior), para ver quanto do recall perdido volta e quanto tempo custa;
  - os mesmos bancos com um corpus sintético maior (vetores aleatórios na mesma dimensão), só para tempo e espaço, para ver a partir de que tamanho o índice aproximado passa a valer.

**Rodadas e medidas**
- **FR-006**: Cada rodada MUST registrar, além do que o R3 registra, o banco, a versão, o tipo do índice (exato ou HNSW, e a precisão do vetor), os parâmetros, quantos dos primeiros vizinhos coincidem com os da busca exata em memória, e a latência de cada consulta vista pelo cliente (p50 e p95).
- **FR-007**: As métricas MUST ser as do R3: recall em k = 5, 10 e 30, MRR, nDCG@10, o recall com 2.000, 4.000 e 8.000 caracteres, o texto entregue e as sanções.
- **FR-008**: A comparação de duas rodadas MUST ser a do R3: teste do sinal e bootstrap pareado no recall com 2.000 caracteres, com o de 4.000 e o recall@30 ao lado.
- **FR-009**: O resultado MUST trazer, por banco, o tempo de carga, o tempo de montar o índice, o espaço ocupado e a memória do processo ou do contêiner em repouso.
- **FR-010**: Cada banco MUST ser medido numa consulta com filtro por um atributo do dispositivo (as leis que o alteraram). O resultado MUST registrar o texto da consulta em cada banco, se ela devolveu só o que o filtro pede, e quantos vizinhos vieram.
- **FR-011**: O resultado MUST mostrar, no pgvector, a junção da busca com outro dado numa consulta SQL e, nos outros bancos, o que seria preciso fazer fora deles.

**Operação, orçamento e segredos**
- **FR-012**: Os bancos MUST rodar na máquina, em contêiner ou no processo, sem serviço gerenciado e sem rede externa durante a medição. Todo contêiner MUST ser desligado no fim de cada medição.
- **FR-013**: O S1 MUST não chamar nenhum modelo pago. O gasto do S1 MUST ser zero; se alguma chamada for inevitável, ela entra no orçamento da trilha (`orcamento.json`) e fica abaixo de US$ 0,05.
- **FR-014**: Senha ou chave de banco local MUST ficar no `.env` da raiz do laboratório ou ser gerada no contêiner, fora do repositório, dos argumentos, das rodadas e das mensagens de erro (Constituição IX).
- **FR-015**: Os testes automatizados MUST rodar sem rede, sem contêiner e sem banco real, com o acesso aos bancos atrás de uma interface que os testes substituem (Constituição IV).

**Resultados**
- **FR-016**: O `RESULTS.md` MUST responder a cada item da hipótese de quem estuda com o veredito e o número, trazer as limitações e dizer o que cada banco pediria para operar no produto.
- **FR-017**: O `docs/trilha-rag.md` MUST ser atualizado com os números do S1, o banco escolhido para os passos seguintes, com o motivo, e a discussão do R4 aberta.
- **FR-018**: O resumo da trilha (`docs/dados/trilha-rag.json`) MUST ganhar o passo S1, com as rodadas de referência e a hipótese conferida.

### Key Entities

- **Banco:** o nome, a versão, onde roda (contêiner ou processo) e o que guarda de cada dispositivo (vetor, id, atributos).
- **Índice:** exato ou aproximado; no aproximado, o algoritmo (HNSW), os parâmetros e a precisão do vetor.
- **Carga:** os vetores enviados, o tempo de carga e de montar o índice, o espaço e a memória em repouso.
- **Rodada de busca:** a do R3, com o banco, o índice, os vizinhos em comum com a busca exata e a latência vista pelo cliente.
- **Consulta com filtro:** o atributo, o texto da consulta em cada banco, o que veio e quantos vieram.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Os três bancos são medidos com os mesmos 1.910 vetores sobre as 59 perguntas com essenciais do conjunto aprovado, na mesma versão do corpus do R0.
- **SC-002**: A busca exata em pelo menos um banco reproduz a densa do R3: o recall de 0,754 com 2.000 caracteres e de 0,939 com 4.000, até a terceira casa decimal.
- **SC-003**: Repetir a rodada sobre o mesmo índice dá os mesmos vizinhos e as mesmas métricas até a terceira casa decimal.
- **SC-004**: O S1 não gasta nada do orçamento da trilha.
- **SC-005**: A comparação de qualquer banco com a densa do R3 sai em menos de 1 minuto, a partir das rodadas guardadas, sem o banco ligado.
- **SC-006**: O `RESULTS.md` dá o veredito de cada item da hipótese com o número que o decide.
- **SC-007**: Nenhum teste automatizado chama a rede, sobe contêiner ou abre conexão com banco real.
- **SC-008**: Ao fim do S1, nenhum contêiner do experimento fica ligado.

## Assumptions

- **Conjunto e corpus:** os do R0, sem mudança: 69 perguntas aprovadas (versão 1), 59 com essenciais, e o corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`, com 1.910 dispositivos com texto em 364 artigos.
- **Ponto de partida:** a densa do R3 (o pequeno→grande do R2), com recall de 0,754 com 2.000 caracteres e 0,939 com 4.000, e busca exata em NumPy de 1,5 ms no p50.
- **Medida principal:** os vizinhos em comum com a busca exata e o recall com 2.000 caracteres, como no R3. O de 4.000 continua ao lado.
- **Busca:** só a densa, escolhida no R3. A busca híbrida nativa (vetores esparsos no Qdrant, `tsvector` no Postgres) fica fora da medição, porque a híbrida perdeu da densa no R3; o resultado só registra se cada banco a oferece.
- **Filtro:** o corpus não traz a vigência de cada dispositivo. O filtro usa as leis que alteraram o dispositivo, que o corpus traz, no papel do filtro por vigência que o produto vai pedir.
- **Ambiente:** a máquina de quem estuda, com Docker e Docker Compose. O pgvector e o Qdrant rodam em contêiner; o ChromaDB pode rodar no processo Python. As versões e as imagens são escolhidas no plano.
- **Custo esperado:** nenhum. Os vetores das perguntas e do corpus já estão guardados, e os bancos rodam na máquina.
- **Só a busca:** o S1 não roda o redator nem o juiz, como do R1 ao R3.
- **Fora de escopo:** mudar o modelo (R1), a divisão (R2), a busca (R3), o reranker (R4) ou a pergunta (R5); bancos gerenciados na nuvem; o grafo (S2). Escala real de produção não é o caso: com 1.910 vetores tudo cabe na memória, e o corpus sintético da FR-005 só mostra a tendência.
