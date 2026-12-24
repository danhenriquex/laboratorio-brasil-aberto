# Research: R2 — Divisão do texto

Conferido em 2026-12-24, sobre o corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1` (1.910 dispositivos com texto, 364 artigos, 39.203 palavras, 245.439 caracteres).

## R1. As divisões

- **Decisão:**

  | Divisão | Regra | Trechos | Tamanho médio | Índice novo? | Papel |
  |---|---|---|---|---|---|
  | `dispositivo` | um trecho por dispositivo com texto (o R0 e o R1) | 1.910 | 129 caracteres | não: o do Gemini do R1 | referência |
  | `artigo` | um trecho por artigo: os dispositivos com texto, na ordem, separados por quebra de linha; começa pelo caput, que já traz "Art. N." | 364 | 680 caracteres (mediana 362, máximo 6.226) | sim | estrutura, grande |
  | `tamanho_fixo` | janelas de 110 palavras com 22 de sobreposição sobre o texto corrido do corpus, sem olhar a estrutura | cerca de 450 **[a conferir na indexação]** | cerca de 690 caracteres | sim | sem estrutura, mesmo tamanho do artigo |
  | `semantica` (opcional) | dispositivos vizinhos juntos, cortando nas 363 fronteiras de menor semelhança entre vetores vizinhos do R1 | 364 | variável | sim | corte pelo assunto, mesmo número de trechos do artigo |
  | `dispositivo` → `artigo` (opcional) | busca pelo índice do dispositivo e entrega o artigo de cada achado, na ordem do primeiro achado | 364 entregáveis | 680 caracteres | não | "busca no pequeno, entrega o grande" |

- **Motivo:**
  - O **tamanho fixo** tem o tamanho médio do artigo (108 palavras): a diferença entre os dois mede a estrutura, e não o tamanho. Os 20% de sobreposição são o padrão comum dos divisores por tamanho.
  - A **semântica** tem o mesmo número de trechos do artigo: a diferença entre os dois mede onde cortar, e não quantos cortes. Cortar nas menores semelhanças vizinhas é a regra mais simples do *semantic chunking*, e usa os vetores do dispositivo que o R1 já guardou, então o corte não custa nada; só a indexação dos trechos novos custa.
  - A variante **busca no pequeno, entrega o grande** não indexa nada: troca só o que é entregue. Ela separa o efeito do vetor (que fica o do dispositivo) do efeito do contexto (que vira o do artigo).
- **Descartados:** janelas menores que o dispositivo (128 tokens ou menos): o dispositivo médio já tem 21 palavras, e cortar mais quebra a frase da lei; artigo com o título ou capítulo da lei junto: é escrever contexto no trecho, o R6.

## R2. Palavras em vez de tokens no tamanho fixo

- **Decisão:** o tamanho fixo é contado em palavras (texto separado por espaço), e não em tokens.
- **Motivo:** o tokenizador do Gemini não é público nem roda local, e um tokenizador de outro modelo mediria outra coisa. Palavras são determinísticas, não dependem do modelo e não pedem dependência nova. No corpus, uma palavra tem em média 6,3 caracteres, cerca de 1,5 token no pior caso de 3 caracteres por token: 110 palavras ficam perto de 170 tokens, muito abaixo do limite de 8.192.
- **Alternativa descartada:** o tokenizador do BGE-M3, que está no lock: carregá-lo puxa o `transformers` nos testes, que a trava do R0 proíbe.

## R3. Como um trecho conta para as métricas

- **Decisão:**
  - cada trecho guarda os dispositivos que cobre, com a marca `inteiro` ou `parte`;
  - a busca devolve trechos; a lista de dispositivos é a expansão dos trechos na ordem, cada dispositivo na primeira posição (em trechos) em que aparece;
  - **recall@k:** essenciais cobertos pelos k primeiros trechos ÷ essenciais;
  - **MRR:** 1 ÷ posição, em trechos, do primeiro trecho que cobre um essencial;
  - **nDCG@10:** o ganho de um trecho é o maior nível entre os dispositivos relevantes que ele cobre pela primeira vez, com o ideal dos níveis marcados, um por posição, como no R0. Somar os níveis passaria de 1: um artigo na primeira posição com três relevantes somaria mais do que o ideal, que os espalha por três posições. Com o maior nível, o valor fica entre 0 e 1, e na divisão por dispositivo dá exatamente o nDCG do R0.
- **Motivo:** o essencial é um dispositivo, e é ele que a resposta cita. Contar pelo trecho favoreceria trechos grandes, e por isso o contexto igualado (R4) acompanha toda comparação.
- **Prova da régua:** com a divisão por dispositivo, as três métricas têm de dar o mesmo que a rodada do Gemini do R1 (recall@30 0,753), o SC-002.

## R4. Orçamento de contexto

- **Decisão:** para cada pergunta, os trechos entram na ordem da busca enquanto a soma dos caracteres couber no orçamento (2.000, 4.000 e 8.000). O primeiro trecho que não cabe encerra a entrega: não se pula para um menor. O recall com orçamento conta os essenciais cobertos pelo que entrou.
- **Motivo:** é como um prompt com limite é montado. Pular para um trecho menor daria aos trechos grandes uma segunda chance que o produto não daria. Um trecho maior que o orçamento inteiro na primeira posição entrega nada, e isso é o custo real de trechos grandes.
- **Consequência para a busca:** 30 dispositivos dão cerca de 3.900 caracteres, menos que o orçamento de 8.000. Para o orçamento, a busca ordena todos os trechos (busca exata, em memória, menos de 2.000 produtos por pergunta), e não só os 30 primeiros.
- **Por que 4.000 é o principal:** é o que 30 dispositivos entregam hoje, a configuração do R1.

## R5. Citação exata

- **Decisão:** um essencial encontrado nos 30 primeiros tem citação exata quando o primeiro trecho que o cobre cobre só ele, inteiro. A rodada registra a fração dos essenciais encontrados com citação exata e o número médio de dispositivos dos trechos que os trouxeram.
- **Motivo:** mede o que a busca entrega para a citação. Se o redator acerta o inciso dentro de um artigo é outra pergunta, que fica para quando o RAG for usado (spec, Assumptions).

## R6. Custo

- **Preço:** Gemini Embedding 2 pelo OpenRouter, US$ 0,20 por milhão de tokens de entrada (catálogo conferido em 2026-12-24, na configuração do R1). Indexar o corpus por dispositivo custou US$ 0,0117 no R1.
- **Estimativa:**

  | Divisão | Texto enviado | Estimativa |
  |---|---|---|
  | artigo | o mesmo do corpus | cerca de US$ 0,012 |
  | tamanho fixo | 1,25 vez, por causa da sobreposição | cerca de US$ 0,015 |
  | semântica | o mesmo do corpus; o corte usa os vetores do R1 | cerca de US$ 0,012 |
  | busca no pequeno, entrega o grande | nada | zero |
  | perguntas | reaproveitadas do índice do R1 | zero |

  Pior caso, com 3 caracteres por token: cerca de US$ 0,06 somados. Abaixo do teto de US$ 0,20 do R2 (FR-011) e do de US$ 0,10 por indexação. O total da trilha está em US$ 0,22 de US$ 2,00.

## R7. Onde guardar os índices novos

- **Decisão:** a divisão por dispositivo continua em `dados/vetores/<modelo>/<versao>/`, para o índice do R1 servir sem reindexar. As outras ficam em `dados/vetores/<modelo>/<versao>/divisoes/<nome-da-divisao>/`, com o mesmo `trechos.npz`, `perguntas.npz` e `indice.json`. O `indice.json` é copiado para `indices/<modelo>--<nome-da-divisao>.json`.
- **Nome da divisão:** `artigo`, `tamanho_fixo-110-22`, `semantica-364`. Mudar um parâmetro muda o nome, e o índice novo não sobrescreve o antigo (FR-005).
- **Validade:** como no R1, o índice só vale se os ids e os resumos (SHA-256) dos textos dos trechos baterem com os gerados agora pela divisão. A cobertura dos dispositivos é recalculada pela divisão a cada rodada, e não guardada: ela é determinística, e o resumo do texto garante que é a mesma.

## R8. As perguntas

- **Decisão:** a indexação de uma divisão nova copia o `perguntas.npz` do índice por dispositivo do mesmo modelo quando ele está completo e tem o mesmo formato; senão, vetoriza as 69 perguntas, como no R1.
- **Motivo:** o vetor da pergunta não depende da divisão. Reaproveitá-lo poupa a chamada e tira uma fonte de variação do provedor (edge case do R1).
