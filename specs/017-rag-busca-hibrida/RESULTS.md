# Resultados: R3 — Busca densa, esparsa e híbrida da trilha de RAG

- **Pergunta que o experimento respondia:** a busca por palavras (esparsa) acha o que a busca por significado (densa) perde? Juntar as duas pela posição (RRF) melhora a busca, e onde? Sobre que unidade a esparsa deve buscar? A hipótese de quem estuda se confirma?
- **Timebox previsto / usado:** 2 sessões curtas / specify, plan e tasks em 2026-12-24 e implementação de 2026-12-24 a 2026-12-26, com um PR por história (#533, #534, #535 das opcionais, #536) e o do fechamento. Nada foi cortado: as três opcionais (a outra esparsa, k 10 e k 100) entraram.
- **Linguagem e ferramentas:**
  - Python 3.13 via `uv`, o mesmo projeto `rag-trilha` do R0 ao R2;
  - BM25 Okapi escrito em NumPy sobre listas invertidas, sem biblioteca de busca;
  - `snowballstemmer` 3.2.1 (BSD-3) para o radical em português, e a lista de palavras vazias `portuguese.stop` do PostgreSQL;
  - testes com pytest e jsonschema.
- **Data de conclusão:** 2026-12-26.

## Resposta à pergunta

**Não. Neste conjunto, a busca por palavras não acha o que a densa perde, e juntar as duas piora.**

- **A esparsa sozinha perde da densa com folga.** Com 2.000 caracteres entregues, a densa do pequeno→grande acha 0,754 dos essenciais. A esparsa acha 0,483 sobre o artigo e 0,399 sobre o dispositivo, e as duas diferenças passam do acaso (p < 0,001). A perda está onde a pergunta não usa as palavras da lei: paráfrase (0,802 → 0,292) e caso concreto (0,641 → 0,154). Nas literais, quase empata (1,000 → 0,900).
- **A híbrida (RRF, k 60) fica entre as duas, e abaixo da densa.** Com 2.000 caracteres, o recall vai de 0,754 para 0,633: perde em 9 perguntas e ganha em 2. O sinal não passa do acaso (p = 0,065), mas o intervalo da diferença fica todo abaixo de zero. Com 4.000, perde por 13 a 2 (p = 0,007).
- **O porquê:** a RRF dá o mesmo peso às duas listas, e isso só ajuda quando as duas acertam perto e erram em perguntas diferentes. Aqui a esparsa quase nunca acerta onde a densa erra: ganhou dela em 2 perguntas e perdeu em 19. O que ela traz para o topo empurra para baixo artigos bons da densa.
- **Sobre que unidade:** o artigo, que ganha do dispositivo com 4.000 caracteres por 12 a 0 (p < 0,001). Com 2.000 caracteres, ganha por 10 a 3 (p = 0,092), sem passar do acaso.
- **O artigo citado na pergunta** ("art. 305"), onde a esparsa deveria brilhar, também não muda nada. A densa já põe o artigo citado em 1º em todas as literais.

**A busca escolhida para os passos seguintes é a densa** (pequeno→grande, como desde o R2), por escolha de quem estuda (ver "Decisões").

## A tabela

Detalhes em [tabela.md](tabela.md) e na [verificação real](verificacao-real-2026-12-24.md). Todas as buscas entregam o artigo, sobre as mesmas 59 perguntas.

| Busca | recall com 2.000 | recall com 4.000 | recall@30 | sanções nos 30 | busca p50 |
|---|---|---|---|---|---|
| **densa** (pequeno→grande) | **0,754** | **0,939** | **1,000** | **39/39** | 1,5 ms |
| esparsa no dispositivo | 0,399 | 0,468 | 0,802 | 26/39 | 0,8 ms |
| esparsa no artigo | 0,483 | 0,645 | 0,825 | 28/39 | 0,3 ms |
| híbrida, esparsa no artigo, k 60 | 0,633 | 0,781 | 0,962 | 37/39 | 2,6 ms |
| híbrida, esparsa no dispositivo, k 60 (opcional) | 0,556 | 0,694 | 0,962 | 37/39 | 4,1 ms |
| híbrida, esparsa no artigo, k 10 (opcional) | 0,658 | 0,871 | 0,996 | 39/39 | 3,2 ms |
| híbrida, esparsa no artigo, k 100 (opcional) | 0,633 | 0,781 | 0,951 | 36/39 | 3,0 ms |

Com 2.000 caracteres, por tipo de pergunta:

| Busca | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| densa | 1,000 | 0,802 | 0,583 | 0,641 | 0,750 |
| esparsa no artigo | 0,900 | 0,292 | 0,533 | 0,154 | 0,750 |
| híbrida, k 60 | 1,000 | 0,615 | 0,533 | 0,359 | 0,750 |

Contra a densa, com 2.000 caracteres (teste do sinal e bootstrap pareado com 10.000 reamostragens, semente 14):

| Busca (B) | ganhou / perdeu / empatou | p | diferença [IC 95%] |
|---|---|---|---|
| esparsa no dispositivo | 0 / 26 / 33 | < 0,001 | −0,355 [−0,469; −0,245] |
| esparsa no artigo | 2 / 19 / 38 | < 0,001 | −0,271 [−0,390; −0,161] |
| híbrida, k 60 | 2 / 9 / 48 | 0,065 | −0,121 [−0,223; −0,028] |
| híbrida, k 10 | 3 / 8 / 48 | 0,227 | −0,096 [−0,195; −0,006] |

**O k da RRF.** Com k 100, nada muda com 2.000 caracteres. Com k 10, a híbrida melhora (0,781 → 0,871 com 4.000), porque o 1º de uma lista volta a valer mais que um artigo mediano nas duas. Ainda assim, perde da densa (1 a 8 com 4.000, p = 0,039). A principal ficou com k 60, como a spec mandava: escolher o k olhando o mesmo conjunto deixaria o número otimista.

## A hipótese, item a item (FR-013, SC-006)

Registrada por quem estuda em 2026-12-24, antes de qualquer medição, em `docs/trilha-rag.md`.

| Item | Número que decide | Veredito |
|---|---|---|
| A esparsa sozinha perde da densa no total, sobretudo na paráfrase e no caso concreto, e empata nas literais | com 2.000 caracteres, 0,754 → 0,483 (artigo) e 0,399 (dispositivo), p < 0,001; paráfrase 0,802 → 0,292, caso concreto 0,641 → 0,154; literal 1,000 → 0,900 (1,000 com 4.000) | **confirmou-se** |
| A híbrida com RRF ganha pouco da densa: passa do acaso com 2.000 caracteres, não com 4.000 | 0,754 → 0,633, 2 a 9, p = 0,065; com 4.000, 0,939 → 0,781, 2 a 13, p = 0,007 | **não se confirmou**: a híbrida perde, e com 4.000 a perda passa do acaso |
| A esparsa sobre o artigo ganha da esparsa sobre o dispositivo, por causa do texto repetido | com 2.000, 0,399 → 0,483, 10 a 3, p = 0,092; com 4.000, 0,468 → 0,645, 12 a 0, p < 0,001; sanções 26/39 → 28/39 | **em parte**: ganha, mas só passa do acaso com 4.000; as sanções de texto repetido sobem pouco |

## O artigo citado na pergunta (research R8)

São 17 perguntas que citam "art. N": as 10 literais e 7 de vários saltos. Ao todo, são 23 citações. A conta mede se o artigo citado está entre os artigos que cabem em 2.000 caracteres.

| Busca | Citações entregues | Perguntas com todos os citados |
|---|---|---|
| densa | **20/23** | **15/17** |
| híbrida (k 10, 60 e 100, e com a outra esparsa) | **20/23** | **15/17** |
| esparsa no artigo | 19/23 | 14/17 |
| esparsa no dispositivo | 18/23 | 13/17 |

A esparsa fica abaixo da densa até aqui. As duas citações que ninguém entrega não são falha de busca:
- **o art. 261** tem 3.143 caracteres e não cabe em 2.000;
- **o art. 293** é citado de passagem e fica em 8º lugar ou pior em todas. O número está no texto dele ("Art. 293."), mas aparece uma vez só, e as palavras comuns da pergunta pesam mais nos artigos longos.

## Tempo e tamanho de cada busca, para o S1

| Busca | Índice | Tamanho | Montagem | Busca p50 / p95 | Fora da busca |
|---|---|---|---|---|---|
| densa | vetores do Gemini Embedding 2 por dispositivo (3.072 dimensões) | 24,2 MB | 111 s, US$ 0,0117 (no R1) | 1,5 / 1,6 ms | vetorizar a pergunta, ≈ 630 ms no OpenRouter |
| esparsa no dispositivo | BM25, 1.910 trechos, 2.724 palavras distintas | 1.229 KB | 0,41 s, na máquina | 0,8 ms | nada |
| esparsa no artigo | BM25, 364 trechos, 2.724 palavras distintas | 557 KB | 0,41 s, na máquina | 0,3 / 0,4 ms | nada |
| híbrida | os dois | 24,2 MB + 557 KB | os dois | 2,6 / 2,9 ms | vetorizar a pergunta |

Com 2.453 dispositivos, as três buscas são exatas e cabem na memória. O tempo que importa é o da chamada do embedding, e não o da busca.

## Custo e orçamento

| Lançamento | Custo |
|---|---|
| índices esparsos (2) | US$ 0, montados na máquina |
| rodadas (todas com `--so-busca`, sobre vetores e índices guardados) | US$ 0 |
| **R3** | **US$ 0** (limite do R3: US$ 0,05) |
| **Orçamento da trilha** | **US$ 0,26 de US$ 2,00** (US$ 0,257681), igual ao fim do R2 |

O `orcamento.json` ficou igual, byte a byte, em todas as verificações.

## Critérios de sucesso

| Critério | Situação | Evidência |
|---|---|---|
| SC-001: as três buscas sobre as 59 perguntas, no mesmo corpus do R0 | cumprido | sete rodadas na `tabela.md`, todas no corpus `1bc08fd5…` |
| SC-002: a densa reproduz 0,754 com 2.000 e 0,939 com 4.000 | cumprido | T004, a rodada `195147` igual à `143222` do R2; de novo em 2026-12-26, no quickstart (T020) |
| SC-003: repetir dá as mesmas métricas | cumprido | cada busca rodada duas vezes, com as listas idênticas nas 69 perguntas; só a latência muda |
| SC-004: o R3 não gasta nada | cumprido | US$ 0; `orcamento.json` igual |
| SC-005: comparar com a densa em menos de 1 minuto, sem modelo | cumprido | o `comparar` lê só as rodadas e sai em menos de 1 s |
| SC-006: veredito de cada item da hipótese com o número | cumprido | a seção acima |
| SC-007: nenhum teste chama modelo, API ou rede | cumprido | T021: 415 testes, a trava de rede recusou o OpenRouter, e nenhum adaptador real foi carregado |

## Como executar localmente

Em `experiments/python/rag-trilha` (passo a passo em [quickstart.md](quickstart.md)):

```bash
uv run rag-trilha indexar r3-esparsa-artigo           # local, menos de 1 s
uv run rag-trilha rodar r2-pequeno-grande --so-busca  # a densa, a régua
uv run rag-trilha rodar r3-esparsa-artigo --so-busca
uv run rag-trilha indexar r3-hibrida && uv run rag-trilha rodar r3-hibrida --so-busca
uv run rag-trilha comparar <rodada-densa> <rodada-hibrida>
uv run rag-trilha resumo                              # docs/dados/trilha-rag.json, para o site
```

A densa e a híbrida leem o índice do Gemini Embedding 2 montado no R1. Nada no R3 chama a rede.

## Fontes e documentação

Conferidas em 2026-12-24:
- **BM25:** Robertson e Zaragoza, *The Probabilistic Relevance Framework: BM25 and Beyond* (2009). O IDF segue o do Lucene, `ln(1 + (N − df + 0,5) / (df + 0,5))`, que nunca fica negativo.
- **RRF:** Cormack, Clarke e Büttcher, *Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods* (SIGIR 2009), de onde vem o k = 60.
- **Palavras vazias:** `src/backend/snowball/stopwords/portuguese.stop` do PostgreSQL (203 palavras). A origem e o SHA-256 estão no cabeçalho de `src/rag_trilha/dados/portugues.stop`.
- **Radical:** `snowballstemmer` 3.2.1 no PyPI, o algoritmo Snowball para o português.

## O que funcionou

- **Medir antes de ligar uma peça.** A híbrida é a recomendação comum de RAG, e aqui ela piora. Sem a medição, o produto ganharia um índice a mais, sempre atualizado, para perder recall.
- **A esparsa sem modelo e sem rede.** O índice monta em 0,4 s, cabe em 557 KB e não gasta nada. Deu para medir sete variações sem custo.
- **Escolher a esparsa da híbrida antes de rodar a híbrida.** A T009 fixou a esparsa no artigo pelo recall dela sozinha. Assim, a híbrida principal não foi escolhida pelo resultado dela.
- **O contrato do JSON da trilha.** O resumo vira um arquivo estável e validado, e o site pode ser feito sem depender do código Python.

## O que falhou ou surpreendeu

- **A híbrida perdeu da densa.** A hipótese era um ganho pequeno, e veio uma perda que, com 4.000 caracteres, passa do acaso.
- **A esparsa não brilhou nem no artigo citado.** Com o Gemini Embedding 2, "art. 305" já leva ao art. 305: o embedding aprendeu o número.
- **O vocabulário do CTB cobre todas as perguntas.** Nenhuma ficou sem palavra do corpus, nem as de caso concreto. A esparsa perde por ordenar mal, e não por não achar palavra.
- **O k mexe mais do que parecia.** Entre 10 e 60, o recall com 4.000 caracteres vai de 0,871 a 0,781. Sem um conjunto de validação separado, não dá para escolher o k sem viés.

## Limitações

- **"Não" e "sem" são palavras vazias.** A lista do PostgreSQL as remove, e a esparsa perde a negação ("sem habilitação" vira "habilitação"). A densa não tem essa perda.
- **O radical não junta singular e plural em -ção.** "Infração" vira "infraçã" e "infrações" vira "infraçõ". O Snowball trata o "-ções" à parte. "Multa" e "multas", "penalidade" e "penalidades" se juntam.
- **A esparsa da híbrida e o k foram decididos com o mesmo conjunto.** A esparsa no artigo foi escolhida pelo recall dela sozinha nas mesmas 59 perguntas. O k 10 foi medido no mesmo conjunto. As duas escolhas não têm validação separada.
- **Peso igual na fusão.** A RRF com pesos diferentes para cada lista, e a fusão pela nota normalizada, ficaram fora. Uma híbrida com a esparsa de peso menor pode empatar com a densa, mas pediria ajustar o peso no conjunto.
- **Poucas perguntas literais.** Das 59, só 10 são literais e 17 citam um artigo, que é onde a esparsa tem chance. Um conjunto com mais códigos e números exatos (placas, valores, siglas) pode mudar o placar.
- **O BM25 daqui não é o do Postgres.** O `ts_rank` não usa o IDF. O S1 precisa conferir se o banco escolhido reproduz a ordem deste BM25 (research R9).
- **A esparsa aprendida (SPLADE) ficou fora:** pede um modelo novo.
- **Só a busca foi medida.** A resposta (redator e juiz) com a esparsa ou a híbrida não foi medida, e as rodadas esparsas só rodam com `--so-busca`.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (o corpus do E10, o índice do R1 e as referências do BM25 e da RRF)
- [x] As condições de acesso foram verificadas (nada de rede no R3; a lista de palavras vazias com o SHA-256)
- [x] O dado foi consumido ou baixado (dois índices esparsos, sete rodadas e as repetições)
- [x] A estrutura dos dados foi inspecionada (palavras distintas, tamanho do índice, perguntas sem palavra do corpus)
- [x] Os casos de erro foram testados (busca desconhecida, esparsa sem preparo, k inválido, híbrida sem o índice denso, esparsa sem `--so-busca`, índice esparso de outros trechos)
- [x] O resultado pode ser reproduzido (índices e rodadas versionados; repetições idênticas; quickstart percorrido em 2026-12-26)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada (a densa fica para o S1 e o R4 em diante)

## Conceito de system design exercitado

- **Fusão de listas e complementaridade.** Juntar dois sistemas só ajuda se eles erram em lugares diferentes. Quando um é bem mais fraco e erra junto com o forte, a fusão com peso igual puxa o resultado para baixo. Vale para buscas, para réplicas que votam e para ensembles de modelos. Antes de fundir, meça quanto um acerta onde o outro erra.
- **Peça nova só com necessidade comprovada.** A híbrida pediria um segundo índice, sempre em dia com o corpus, e uma segunda consulta por pergunta. A medição mostrou que ela não paga esse custo aqui. É o mesmo critério da ADR 0008 do produto: o que fica ligado precisa de motivo medido.

## Decisões e próximos passos

- **Busca escolhida para o S1 e o R4 em diante: a densa** (pequeno→grande: índice por dispositivo do R1, entrega o artigo), escolhida por quem estuda em 2026-12-26.
  - **Motivo:** ficou à frente de todas as buscas, com 2.000 e 4.000 caracteres. Contra as esparsas e a híbrida principal com 4.000, a diferença passa do acaso. Contra a híbrida com k 10 e 2.000 caracteres, não passa (p = 0,227), mas o intervalo fica abaixo de zero. É a mais simples: um índice só e uma consulta.
  - **O que se aceita:** cada pergunta depende da chamada do embedding (≈ 630 ms), e não há caminho por palavra exata para quando o embedding falhar.
  - **A esparsa no artigo** fica documentada como a alternativa sem rede e sem custo, com 0,483 com 2.000 caracteres.
- **Sem ADR:** a escolha vale para a trilha do laboratório e não muda o produto. Levar a busca ao produto vai pedir uma ADR, junto com a do embedding e a da divisão.
- **S1 (onde guardar os vetores):** é o próximo passo. O R3 deixa para ele:
  - os tamanhos e tempos acima;
  - a pergunta se o banco reproduz a ordem deste BM25, caso a esparsa volte;
  - a híbrida nativa (o Qdrant e o `pg_search`), que agora não é requisito.
- **Merecem medição depois:**
  - a híbrida com peso menor para a esparsa, ou com o k escolhido num conjunto de validação separado;
  - a esparsa num conjunto com mais códigos e números exatos;
  - o reranker do R4 sobre a densa, que reordena o topo sem um segundo índice.
