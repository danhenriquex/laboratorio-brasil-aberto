# Feature Specification: R2 — Divisão do texto na busca da trilha de RAG

**Feature Branch**: `016-rag-divisao`

**Created**: 2026-12-24

**Status**: Draft

**Input**: User description: "R2 da trilha de RAG (docs/trilha-rag.md), divisão do texto, conforme a hipótese registrada. Trocar só a divisão do corpus em trechos, mantendo fixos o Gemini Embedding 2 escolhido no R1 e a busca densa exata. Medir no conjunto do R0 a busca por tipo e pergunta a pergunta contra o trecho por dispositivo, também com o mesmo volume de contexto entregue, a precisão da citação e o custo, e conferir a hipótese de quem estuda."

**Pergunta do experimento**: a forma de dividir o CTB em trechos muda a busca, e onde? O ganho de um trecho maior sobrevive quando o volume de contexto entregue é o mesmo? Quanto se perde na precisão da citação? A hipótese de quem estuda se confirma?

**A hipótese de quem estuda** (registrada em `docs/trilha-rag.md` antes da medição):
- o artigo inteiro ganha do dispositivo nas sanções e no caso concreto;
- o artigo inteiro perde nas literais, porque o vetor de um artigo grande fica diluído;
- com o mesmo volume de contexto entregue, o artigo inteiro empata ou perde um pouco no total;
- o corte por tamanho fixo fica abaixo do corte por dispositivo: a estrutura da lei importa;
- a divisão recupera menos da metade do caminho de 0,753 até o teto de 0,860, e a maior parte fica para o contexto dentro do trecho (R6).

**Timebox**: 2 sessões curtas. Se o prazo apertar, sai primeiro a divisão semântica, e depois a variante "busca no pequeno, entrega o grande". O corte fica registrado no `RESULTS.md`.

**Natureza**: experimento de medição para estudo. Usa o conjunto, o corpus, o medidor do R0 e o índice guardado do R1 (`experiments/python/rag-trilha`), sem mudar as perguntas aprovadas. Só a busca é medida. O embedding é comercial, chamado por API pelo OpenRouter, dentro do orçamento da trilha.

## User Scenarios & Testing *(mandatory)*

O ator é quem estuda RAG no laboratório: a pessoa que registrou a hipótese do R2 e decide o que vai para o produto.

### User Story 1 - Divisões comparadas na busca (Priority: P1)

Como quem estuda, quero indexar o corpus com cada divisão escolhida, rodar a busca do conjunto do R0 com o mesmo modelo e a mesma busca do R1, e comparar cada divisão com o trecho por dispositivo, por tipo e pergunta a pergunta, para saber se a divisão muda a busca e em que tipo de pergunta.

**Why this priority**: é a pergunta do experimento. Sem ela, o R2 não tem resultado.

**Independent Test**: indexar o corpus por artigo inteiro, rodar a busca e comparar com a rodada do Gemini Embedding 2 por dispositivo do R1. A comparação mostra, por tipo, quantas perguntas ganharam, perderam e empataram, e se a diferença passa do acaso.

**Acceptance Scenarios**:

1. **Given** uma divisão na configuração, **When** o corpus é indexado, **Then** cada trecho registra os dispositivos que cobre, inteiros ou em parte, e o índice registra a divisão e os seus parâmetros.
2. **Given** um trecho que cobre vários dispositivos, **When** ele aparece entre os k primeiros, **Then** todo essencial que ele cobre conta como encontrado naquela posição, e as métricas do R0 (recall em k = 5, 10 e 30, MRR, nDCG@10) são calculadas sobre os dispositivos.
3. **Given** as rodadas de duas divisões, **When** são comparadas, **Then** a comparação mostra, por tipo, ganhou, perdeu e empatou, o teste do sinal e o bootstrap pareado do R1, e as sanções separadas.
4. **Given** a divisão por dispositivo, **When** ela é a referência, **Then** a rodada usa o índice do Gemini Embedding 2 já guardado no R1, sem indexar de novo, e reproduz o recall@30 de 0,753.
5. **Given** a mesma configuração e os vetores guardados, **When** a rodada é repetida, **Then** as métricas são as mesmas.

---

### User Story 2 - Contexto igualado e citação (Priority: P1)

Como quem estuda, quero comparar as divisões com o mesmo volume de texto entregue e saber quão exata fica a citação de cada uma, para não confundir "achou mais" com "entregou mais texto" e para pesar o ganho na busca contra a perda na citação.

**Why this priority**: 30 artigos entregam cerca de 5 vezes mais texto que 30 dispositivos. Sem igualar o contexto, o artigo inteiro ganha só por entregar mais, e a hipótese de quem estuda depende dessa comparação.

**Independent Test**: ler, para cada divisão, o recall dos essenciais com orçamentos de contexto fixos, o texto médio entregue nos 30 primeiros e a precisão da citação.

**Acceptance Scenarios**:

1. **Given** uma rodada, **When** termina, **Then** ficam registrados, no total e por tipo, o recall dos essenciais com orçamentos de 2.000, 4.000 e 8.000 caracteres, tomando os trechos na ordem até o orçamento acabar, sem cortar o trecho que passa dele.
2. **Given** uma rodada, **When** termina, **Then** ficam registrados o texto médio entregue nos 30 primeiros, em caracteres, e o número médio de trechos que cabem em cada orçamento.
3. **Given** um essencial encontrado nos 30 primeiros, **When** a rodada é medida, **Then** fica registrado quantos dispositivos tem o trecho que o trouxe, e a rodada registra a fração dos essenciais encontrados com citação exata (trecho que é só o dispositivo).
4. **Given** a comparação de duas divisões, **When** ela é mostrada, **Then** traz lado a lado o recall@30 e o recall com 4.000 caracteres, com o teste pareado nos dois.

---

### User Story 3 - Hipótese conferida (Priority: P2)

Como quem estuda, quero que o resultado responda, item a item, à hipótese que registrei antes da medição, para aprender onde minha intuição sobre divisão acertou e onde errou.

**Why this priority**: é o método da trilha. A hipótese só ensina se for conferida com número.

**Independent Test**: ler no `RESULTS.md` cada item da hipótese com "confirmada", "refutada" ou "inconclusiva", e o número que decide.

**Acceptance Scenarios**:

1. **Given** as rodadas de todas as divisões, **When** o `RESULTS.md` é escrito, **Then** cada item da hipótese tem o veredito e o número.
2. **Given** o item do caminho até 0,860, **When** as rodadas são medidas, **Then** o resultado diz que fração do caminho de 0,753 a 0,860 a melhor divisão recuperou, com o contexto livre e com o contexto igualado, e quantas das 22 sanções de texto repetido passaram a ser encontradas.
3. **Given** o R2 fechado, **When** a trilha é retomada, **Then** o `docs/trilha-rag.md` traz os números, a divisão escolhida para os passos seguintes, com o motivo, e abre a discussão do R3.

### Edge Cases

- **Trecho que cobre parte de um dispositivo** (corte por tamanho fixo). Ele conta como cobrindo o dispositivo. A citação dele não é exata, e o resultado diz quantos essenciais só foram achados por um pedaço.
- **O mesmo dispositivo em dois trechos** (sobreposição). O essencial conta uma vez, na posição do primeiro trecho que o cobre.
- **Artigo maior do que o modelo aceita.** Nenhum artigo do CTB passa de 8.192 tokens (o maior, o art. 19, tem 6.226 caracteres). Se um passar, o índice registra o corte, como no R1.
- **Dispositivo revogado ou vetado.** Não tem texto e não entra em trecho nenhum, como no R0.
- **Trecho que passa do orçamento de contexto.** Ele não entra: o orçamento só conta trechos inteiros, e uma divisão com trechos grandes pode entregar menos trechos.
- **Texto repetido.** Na divisão por dispositivo, textos iguais ganham o mesmo vetor e desempatam pela ordem (R1). Nas outras divisões, o mesmo vale para trechos de texto igual.
- **Provedor fora do ar ou sem cota.** A indexação fica incompleta, e a rodada recusa o índice, como no R1.

## Requirements *(mandatory)*

### Functional Requirements

**Divisões**
- **FR-001**: O R2 MUST medir pelo menos três divisões: por dispositivo (a referência do R1), por artigo inteiro e por tamanho fixo com sobreposição, ignorando a estrutura da lei. O plano fixou o tamanho em palavras, porque o tokenizador do Gemini não roda local (research R2), e escolheu os parâmetros.
- **FR-002**: O R2 SHOULD medir também a divisão semântica (corte onde o assunto muda) e a variante "busca no pequeno, entrega o grande" (busca pelo dispositivo e entrega do artigo), se couberem no timebox.
- **FR-003**: Cada trecho MUST registrar os ids dos dispositivos que cobre, inteiros ou em parte, e o texto do trecho MUST ser o texto da compilação, sem reescrita. O trecho por artigo começa pelo rótulo do artigo, como o caput no R0.
- **FR-004**: O modelo (Gemini Embedding 2 pelo OpenRouter, com o formato do R1), a busca (densa, exata, por cosseno, desempate pela ordem) e o conjunto (versão 1) MUST ser os do R1. Os vetores das perguntas SHOULD ser reaproveitados do índice do R1, porque não dependem da divisão.

**Índices e rodadas**
- **FR-005**: O índice MUST ser guardado por modelo, divisão, parâmetros da divisão e versão do corpus, com o estado completo ou incompleto, como no R1. Mudar a divisão ou os parâmetros MUST exigir um índice novo.
- **FR-006**: Cada indexação MUST registrar, além do que o R1 registra, o número de trechos e o tamanho médio, a mediana e o máximo dos trechos em caracteres.
- **FR-007**: Cada rodada MUST registrar, além do que o R1 registra, o recall dos essenciais com orçamentos de 2.000, 4.000 e 8.000 caracteres, no total e por tipo, o texto médio entregue nos 30 primeiros e a fração dos essenciais encontrados com citação exata.
- **FR-008**: As métricas de busca MUST ser calculadas sobre os dispositivos: um trecho entre os k primeiros conta todos os dispositivos que cobre, e cada dispositivo conta uma vez, na primeira posição em que aparece.

**Comparação**
- **FR-009**: A comparação de duas rodadas MUST usar o teste do sinal e o bootstrap pareado do R1 no recall@30 e no recall com 4.000 caracteres, e trazer as sanções separadas.
- **FR-010**: O resultado MUST trazer uma tabela com uma linha por divisão, com a busca por tipo, o recall com contexto igualado, a citação exata, o tamanho dos trechos e o custo.

**Orçamento e segredos**
- **FR-011**: O gasto MUST entrar no orçamento da trilha (`orcamento.json`), com o teto de US$ 0,10 por indexação do R1 e o teto total de US$ 2,00. O gasto do R2 MUST ficar abaixo de US$ 0,20.
- **FR-012**: A chave do OpenRouter MUST ficar no `.env` da raiz do laboratório, fora do repositório, dos argumentos, dos índices, das rodadas e das mensagens de erro (Constituição IX).
- **FR-013**: Os testes automatizados MUST rodar sem rede e sem carregar modelos reais (Constituição IV).

**Resultados**
- **FR-014**: O `RESULTS.md` MUST responder a cada item da hipótese de quem estuda com o veredito e o número, e trazer as limitações.
- **FR-015**: O `docs/trilha-rag.md` MUST ser atualizado com os números do R2, a divisão escolhida para os passos seguintes, com o motivo, e a discussão do R3 aberta.

### Key Entities

- **Divisão:** o nome (dispositivo, artigo, tamanho fixo, semântica), os parâmetros (por exemplo, tamanho e sobreposição em tokens) e a regra que transforma o corpus em trechos.
- **Trecho:** um id, o texto, a ordem no corpus e os ids dos dispositivos que cobre, com a marca de inteiro ou em parte.
- **Índice:** o do R1, com a divisão e os seus parâmetros, o número de trechos e o tamanho deles.
- **Rodada de busca:** a do R1, com o recall por orçamento de contexto, o texto entregue e a citação exata.
- **Comparação:** a do R1, com o teste pareado também no recall com contexto igualado.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Pelo menos três divisões são medidas sobre as 59 perguntas com essenciais do conjunto aprovado, na mesma versão do corpus do R0.
- **SC-002**: A rodada da divisão por dispositivo, pelo índice guardado do R1, reproduz o recall@30 de 0,753 até a terceira casa decimal.
- **SC-003**: Repetir a rodada de qualquer divisão, com os vetores guardados, dá as mesmas métricas até a terceira casa decimal.
- **SC-004**: O gasto do R2 fica abaixo de US$ 0,20, e o orçamento acumulado da trilha, abaixo de US$ 2,00.
- **SC-005**: A comparação de qualquer divisão com a do dispositivo sai em menos de 1 minuto, a partir das rodadas guardadas, sem chamar o modelo, com o teste pareado no recall@30 e no recall com 4.000 caracteres.
- **SC-006**: O `RESULTS.md` dá o veredito de cada item da hipótese com o número que o decide.
- **SC-007**: Nenhum teste automatizado chama um modelo, uma API ou a rede.

## Assumptions

- **Conjunto e corpus:** os do R0, sem mudança: 69 perguntas aprovadas (versão 1), 59 com essenciais, e o corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`, com 1.910 dispositivos com texto em 364 artigos.
- **Tamanhos medidos antes da spec:** o dispositivo tem em média 129 caracteres (mediana 105, máximo 627); o artigo inteiro tem em média 680 (mediana 362, máximo 6.226, no art. 19). Nenhum artigo passa do limite de 8.192 tokens do Gemini.
- **Custo esperado:** indexar o corpus com o Gemini Embedding 2 custou US$ 0,0117 no R1. O artigo inteiro tem o mesmo texto, e o tamanho fixo com sobreposição tem um pouco mais, então cada indexação deve custar perto de US$ 0,01 a 0,02. A divisão semântica pede vetorizar as frases antes de cortar e custa cerca do dobro. O número sai do plano, com o preço da data.
- **Orçamentos de contexto:** 2.000, 4.000 e 8.000 caracteres equivalem a cerca de 15, 30 e 60 dispositivos médios. A métrica com 4.000 caracteres é a principal da comparação com contexto igualado, porque se aproxima do que 30 dispositivos entregam hoje.
- **Citação exata:** o trecho que é só o dispositivo. Um trecho por artigo cita o artigo, e cabe à resposta apontar o inciso. Medir se o redator acerta o inciso dentro de um artigo fica para quando o RAG for usado.
- **Só a busca:** o R2 não roda o redator nem o juiz, como o R1.
- **Fora de escopo:** mudar o modelo (R1), a busca (R3), o armazenamento (S1), a pergunta (R5) ou escrever contexto dentro do trecho (R6). A variante "busca no pequeno, entrega o grande" não escreve contexto no trecho: só troca o que é entregue.
