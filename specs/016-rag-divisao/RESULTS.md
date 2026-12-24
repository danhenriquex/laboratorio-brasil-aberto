# Resultados: R2 — Divisão do texto da trilha de RAG

- **Pergunta que o experimento respondia:** com o embedding do R1 (Gemini Embedding 2), a mesma busca e o mesmo conjunto, mudar só a divisão do corpus em trechos muda quanto a busca acha os essenciais? E com o mesmo volume de texto entregue ao modelo, para que trecho grande não ganhe só por entregar mais?
- **Timebox previsto / usado:** 3 sessões curtas / specify, plan, tasks e implementação em 2026-12-24, com um PR por história (#499, #500, #501, #502) e o do fechamento. Nada foi cortado: as duas opcionais, semântica e pequeno→grande, entraram.
- **Linguagem e ferramentas:**
  - Python 3.13 via `uv`, o mesmo projeto `rag-trilha` do R0 e do R1;
  - `httpx` direto no endpoint de embeddings do OpenRouter;
  - NumPy para a busca exata, os cortes da divisão semântica, o teste do sinal e o bootstrap;
  - testes com pytest, respx e jsonschema.
- **Data de conclusão:** 2026-12-24.

## Resposta à pergunta

**Muda muito, e a favor do trecho grande, mesmo com o contexto igualado.**

Com 4.000 caracteres entregues, o recall vai de 0,797 com um trecho por dispositivo para:
- 0,945 com um trecho por artigo;
- 0,931 com janelas de tamanho fixo;
- 0,939 buscando pelo dispositivo e entregando o artigo dele (pequeno→grande).

As três diferenças contra o dispositivo passam do acaso (p ≤ 0,007), e entre as três não há diferença que passe do acaso. A divisão semântica fica abaixo do dispositivo (0,709).

O ganho vem do contexto que o trecho grande carrega, e não do volume. Com 2.000 caracteres, menos texto que os 3.240 dos 30 primeiros dispositivos, o artigo já acha 0,836, contra 0,753. As 22 sanções de texto repetido ("Penalidade - multa."), que nenhum embedding achava no R1, passam a ser achadas, porque viajam junto com o caput.

O preço é a citação. Só 3,3% dos essenciais achados vêm num trecho que é só ele, contra 100% no dispositivo. Em média, o trecho que traz um essencial tem 10,8 dispositivos.

**A divisão escolhida para os passos seguintes é o pequeno→grande** (busca no índice por dispositivo, entrega o artigo), por escolha de quem estuda (ver "Decisões").

## A tabela

As rodadas de referência, sobre as 59 perguntas com essenciais do conjunto versão 1, no corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`, com o Gemini Embedding 2. A versão completa, gerada pelo `rag-trilha tabela`, está em [tabela.md](tabela.md).

| Divisão | Trechos | Tamanho médio | recall@30 | recall com 2.000 | recall com **4.000** | recall com 8.000 | Entregue nos 30 | Citação exata | Sanções nos 30 |
|---|---|---|---|---|---|---|---|---|---|
| dispositivo (R1) | 1.910 | 129 | 0,753 | 0,742 | 0,797 | 0,856 | 3.240 | 100% | 12/39 |
| artigo | 364 | 679 | 1,000 | **0,836** | **0,945** | **1,000** | 16.191 | 3,3% | 39/39 |
| tamanho fixo (110 palavras, 22 de sobreposição) | 446 | 692 | 1,000 | 0,818 | 0,931 | 0,969 | 20.454 | 0% | 39/39 |
| semântica (364 trechos) | 364 | 679 | 0,781 | 0,530 | 0,709 | 0,778 | 10.279 | 4,3% | 29/39 |
| **pequeno→grande** | 1.910 (entrega 364) | 129 (entrega 679) | 1,000 | 0,754 | 0,939 | 0,973 | 23.634 | 3,3% | 39/39 |

Os tamanhos estão em caracteres. Para o artigo, o tamanho fixo e a semântica, o recall conta os dispositivos cobertos pelos trechos: um trecho entre os k primeiros conta todos os que cobre, mesmo que só em parte.

**Essenciais achados só por um pedaço.** O tamanho fixo é a única divisão que corta dispositivos no meio. Dos 151 essenciais que ele acha nos 30, só 3 chegam apenas por um pedaço, sem nenhum trecho dos 30 que os cubra inteiros: 1 de paráfrase e 2 de várias normas. O artigo e a semântica juntam dispositivos inteiros e têm 0. O recall do tamanho fixo quase não depende de contar pedaços.

**Recall com 4.000 caracteres, por tipo de pergunta:**

| Divisão | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| dispositivo | 0,800 | 0,885 | 0,817 | 0,692 | 0,770 |
| artigo | 1,000 | 0,969 | 0,967 | 0,872 | 0,925 |
| tamanho fixo | 1,000 | 0,969 | 0,802 | 0,974 | 0,875 |
| semântica | 0,800 | 0,703 | 0,667 | 0,744 | 0,625 |
| pequeno→grande | 1,000 | 0,969 | 0,850 | 0,974 | 0,875 |

**Pergunta a pergunta** (recall com 4.000 caracteres, B − A; teste do sinal exato e bilateral; intervalo de 95% por bootstrap pareado, 10.000 reamostragens, semente 14):

| A → B | ganhou / perdeu / empatou | p | diferença média [IC 95%] |
|---|---|---|---|
| dispositivo → artigo | 20 / 5 / 34 | 0,004 | +0,148 [+0,066, +0,230] |
| dispositivo → tamanho fixo | 19 / 5 / 35 | 0,007 | +0,134 [+0,056, +0,212] |
| dispositivo → pequeno→grande | 21 / 4 / 34 | 0,001 | +0,142 [+0,059, +0,226] |
| dispositivo → semântica | 14 / 17 / 28 | 0,720 | −0,088 [−0,212, +0,032] |
| tamanho fixo → artigo | 5 / 2 / 52 | 0,453 | +0,014 [−0,040, +0,059] |
| artigo → pequeno→grande | 3 / 4 / 52 | 1,000 | −0,006 [−0,065, +0,056] |
| artigo → semântica | 2 / 19 / 38 | < 0,001 | −0,236 [−0,350, −0,124] |

No recall@30, o artigo, o tamanho fixo e o pequeno→grande ganham do dispositivo por 27 a 0 (+0,247 [+0,173, +0,323]). Isso só diz que 30 trechos grandes cobrem tudo, e por isso a comparação que decide é a do contexto igualado.

## A hipótese, item a item (FR-014, SC-006)

Registrada por quem estuda em 2026-12-24, antes de qualquer medição, em `docs/trilha-rag.md`.

| Item | Número que decide | Veredito |
|---|---|---|
| O artigo inteiro ganha do dispositivo nas sanções e no caso concreto | sanções nos 30: 12/39 → 39/39; caso concreto com 4.000 caracteres: 0,692 → 0,872 (recall@30: 0,551 → 1,000) | **confirmou-se** |
| O artigo inteiro perde nas literais, porque o vetor de um artigo grande fica diluído | literal com 4.000 caracteres: 0,800 → 1,000; recall@30: 0,750 → 1,000 | **não se confirmou**: o artigo acerta todas as literais |
| Com o mesmo volume de contexto, o artigo empata ou perde um pouco no total | 0,797 → 0,945, +0,148 [+0,066, +0,230], 20 a 5, p = 0,004 | **não se confirmou**: ganha, e a diferença passa do acaso |
| O tamanho fixo fica abaixo do dispositivo, porque corta o inciso e mistura artigos: a estrutura importa | tamanho fixo 0,931 contra dispositivo 0,797, +0,134, p = 0,007; contra o artigo, +0,014, p = 0,453 | **não se confirmou** no recall: o fixo empata com o artigo. **A estrutura importa para a citação** (0% exata no fixo) e contra a semântica, que perde de todos |
| A divisão recupera menos da metade do caminho de 0,753 ao teto de 0,860 | ver abaixo: 78% com 2.000 caracteres, 179% com 4.000 | **não se confirmou**: recupera o caminho todo e passa do teto |

**O caminho de 0,753 a 0,860.** O teto de 0,860 foi calculado no R1 para o trecho por dispositivo, supondo as 22 sanções de texto repetido inalcançáveis. O caminho tem 0,107.

| Divisão | Contexto livre (recall@30) | Igualado com 2.000 caracteres | Igualado com 4.000 caracteres |
|---|---|---|---|
| artigo | 1,000: 231% do caminho | 0,836: 78% | 0,945: 179% |
| tamanho fixo | 1,000: 231% | 0,818: 61% | 0,931: 166% |
| pequeno→grande | 1,000: 231% | 0,754: 1% | 0,939: 174% |

A coluna de 2.000 caracteres é a comparação mais dura, porque entrega menos texto que os 30 primeiros dispositivos (3.240). Mesmo assim, o artigo recupera três quartos do caminho.

**As sanções de texto repetido.** Das 39 sanções essenciais, 22 têm texto repetido no corpus. No R1, o Gemini achava 2 delas. Com o artigo, o tamanho fixo e o pequeno→grande, as 22 chegam aos 30, junto com as 17 de texto único (39/39). O texto repetido deixa de ser um problema quando o trecho carrega o caput ou quando a entrega é o artigo. O R6, que traria o contexto para dentro do trecho, perde a razão que o R1 lhe deu.

## Custo e orçamento

| Lançamento | Custo (provedor) | Tokens de entrada | Estimativa típica / pior caso |
|---|---|---|---|
| `indexacao:google/gemini-embedding-2:artigo` | US$ 0,0122 | 60.903 | US$ 0,0123 / 0,0165 |
| `indexacao:google/gemini-embedding-2:tamanho_fixo-110-22` | US$ 0,0153 | 76.666 | US$ 0,0154 / 0,0206 |
| `indexacao:google/gemini-embedding-2:semantica-364` | US$ 0,0121 | 60.456 | — / 0,0164 |
| pequeno→grande | US$ 0 | — | usa o índice do R1 |
| **R2** | **US$ 0,040** | | limite do R2: US$ 0,20 |
| **Orçamento da trilha** | **US$ 0,26 de US$ 2,00** | | |

- As perguntas foram copiadas do índice por dispositivo do R1, sem nenhuma chamada.
- As rodadas não custam nada, porque leem os vetores guardados.
- A estimativa típica (4 caracteres por token) acertou o custo real com erro de um décimo de centavo.

## Critérios de sucesso

| Critério | Situação | Evidência |
|---|---|---|
| SC-001: ≥ 3 divisões nas 59 perguntas, no corpus do R0 | cumprido | cinco: dispositivo, artigo, tamanho fixo, semântica e pequeno→grande, todas no mesmo corpus e conjunto |
| SC-002: o dispositivo pelo índice do R1 reproduz 0,753 | cumprido | T006: 0,753, com as 59 perguntas empatadas e nenhuma lista mudada |
| SC-003: repetir a rodada dá as mesmas métricas | cumprido | duas rodadas de cada divisão, 59 empates e nenhuma lista mudada em todas |
| SC-004: gasto do R2 < US$ 0,20 e total < US$ 2,00 | cumprido | US$ 0,040; total US$ 0,26 |
| SC-005: comparação em < 1 min, sem modelo, com o teste pareado no recall@30 e com 4.000 caracteres | cumprido | `comparar` em 0,22 s, com o sinal e o bootstrap nos dois |
| SC-006: veredito de cada item da hipótese com o número | cumprido | a seção acima |
| SC-007: nenhum teste chama modelo, API ou rede | cumprido | 345 testes em 2,1 s com a rede bloqueada (T021) |

## Como executar localmente

Roteiro completo no [quickstart](quickstart.md). Em resumo, em `experiments/python/rag-trilha`:

```bash
uv run pytest
uv run rag-trilha rodar r1-gemini-2 --so-busca          # a régua: 0,753, sem custo
uv run rag-trilha indexar r2-artigo                     # cerca de US$ 0,012
uv run rag-trilha rodar r2-artigo --so-busca
uv run rag-trilha rodar r2-pequeno-grande --so-busca    # sem indexar
uv run rag-trilha comparar rodadas/<dispositivo> rodadas/<artigo>
uv run rag-trilha tabela rodadas/<rodada>... --saida /tmp/tabela.md
```

## O que funcionou

- **Contar dispositivos cobertos, e não trechos.** Cada trecho sabe quais dispositivos cobre, e as métricas do R0 continuam valendo para qualquer divisão. No dispositivo, a conta dá exatamente a do R1 (T006), o que provou a régua antes de gastar.
- **Igualar o contexto.** Sem o orçamento de caracteres, o resultado seria "tudo que é grande dá 1,000". Com ele, a comparação ficou justa e mostrou um ganho que passa do acaso. Mostrou também que a semântica perde.
- **Um tamanho fixo com a média do artigo.** As janelas de 110 palavras dão 692 caracteres em média, contra 679 do artigo. Assim, a diferença entre os dois mede a estrutura, e não o tamanho, e a resposta foi que no recall a estrutura quase não pesa.
- **Copiar os vetores das perguntas.** Nenhuma divisão vetorizou pergunta, e todas foram comparadas com os mesmos vetores de consulta.
- **A estimativa antes do gasto.** As três indexações custaram o que a T009 estimou, sem rede.

## O que falhou ou surpreendeu

- **O trecho grande ganha das literais.** A ideia de que o vetor de um artigo grande se dilui e perde a pergunta literal não apareceu. Com perguntas sobre o CTB, o artigo inteiro é um bom alvo mesmo quando a pergunta cita um inciso.
- **A semântica é a pior.** Cortar onde a semelhança entre vizinhos cai gerou trechos muito desiguais: 103 de um dispositivo só e um de 8.808 caracteres. Os grandes gastam o orçamento sozinhos, e os pequenos perdem o contexto. A estrutura da lei corta melhor que o vetor.
- **Buscar no pequeno ordena tão bem quanto buscar no grande.** O vetor do dispositivo ordena os artigos como o vetor do artigo (p = 1,000), sem indexar nada.
- **O nDCG@10 quase não mudou** (0,566 → 0,581), porque usa o maior nível por trecho: um artigo com vários relevantes conta como um só. Ele deixou de comparar divisões.
- **Três correções no caminho:**
  - o nDCG somava os níveis dos dispositivos do trecho e podia passar de 1; passou a usar o maior nível;
  - o desempate da divisão semântica dependia do ruído do float32; as semelhanças passaram a ser arredondadas em 6 casas;
  - a saída do `comparar` trocava a vírgula da frase junto com a do milhar.
- **Uma medida pedida pela spec faltou até o converge:** quantos essenciais só foram achados por um pedaço. Ela entrou na T025 e confirmou que o tamanho fixo não ganha por contar pedaços (3 de 151).

## Limitações

- **59 perguntas num corpus só, o CTB.** Por tipo, com 10 a 13 perguntas, as diferenças entre o artigo e o tamanho fixo (várias normas, caso concreto) são sinal, não conclusão.
- **O CTB tem artigos curtos.** O artigo médio tem 679 caracteres, e o maior, 6.225. Em leis com artigos muito longos, entregar o artigo inteiro pode estourar o orçamento, e o resultado pode mudar.
- **A citação do pequeno→grande foi medida como a do trecho entregue (3,3%).** O sistema sabe qual dispositivo trouxe cada artigo, e essa informação poderia orientar a citação. Isso não foi medido.
- **Com 2.000 caracteres, o pequeno→grande fica abaixo do artigo** (0,754 contra 0,836). Um artigo grande de um dispositivo bem colocado gasta o orçamento pequeno sozinho. Se o produto tiver pouco contexto, a escolha pode mudar.
- **O teto de 0,860 era do trecho por dispositivo.** Com o artigo, o teto do recall@30 é 1,000 e foi atingido. O recall com o contexto igualado é agora a medida que sobra para os próximos passos.
- **Uma configuração de cada divisão.** Outros tamanhos de janela e outros números de trechos da semântica não foram medidos.
- **Só a busca foi medida.** Se a resposta melhora junto, só se saberá rodando o redator e o juiz com o artigo entregue.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (o corpus do E10 e o embedding do R1, em `research.md`)
- [x] As condições de acesso foram verificadas (a chave do OpenRouter, a mesma do R1)
- [x] O dado foi consumido ou baixado (três índices novos e o do R1 reaproveitado)
- [x] A estrutura dos dados foi inspecionada (tamanho dos trechos, cobertura, fronteiras da semântica)
- [x] Os casos de erro foram testados (divisão desconhecida, semântica sem os vetores, entrega fora do dispositivo, rodada sem `--so-busca`)
- [x] O resultado pode ser reproduzido (índices e rodadas versionados; rodadas repetidas idênticas)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada (a divisão escolhida para o R3 em diante)

## Conceito de system design exercitado

- **Separar o que se indexa do que se entrega.** O pequeno→grande busca numa unidade e entrega outra. O índice fica fino, por dispositivo, e preciso para ordenar. A entrega fica grossa, por artigo, e carrega o contexto que o modelo precisa. É a mesma ideia de um índice secundário que aponta para a linha inteira: o que serve para achar não precisa ser o que se devolve. Com isso, mudar a entrega não exige reindexar.
- **Igualar o custo antes de comparar.** Duas opções só se comparam pelo mesmo orçamento, aqui o de caracteres no contexto. Sem isso, a opção maior ganha por gastar mais. É o mesmo cuidado de comparar latência com a mesma carga ou custo com a mesma vazão.

## Decisões e próximos passos

- **Divisão escolhida para o R3 em diante: pequeno→grande** (busca no índice por dispositivo do R1, entrega o artigo de cada achado), escolhida por quem estuda em 2026-12-24.
  - **Motivo:** empata com o artigo com 4.000 caracteres (0,939 contra 0,945; p = 1,000) e ganha do dispositivo com folga (+0,142, p = 0,001). Reaproveita o índice do R1, sem indexar de novo, e guarda qual dispositivo trouxe cada artigo, o que pode orientar a citação.
  - **O que se aceita:** com orçamento pequeno (2.000 caracteres), fica abaixo do artigo; e a citação depende de usar a informação do dispositivo achado.
  - **O artigo inteiro** é a alternativa próxima, com o melhor número com 2.000 caracteres e um índice 5 vezes menor.
- **Sem ADR:** a escolha vale para a trilha do laboratório. Levar a divisão ao produto vai pedir uma ADR própria, junto com a do embedding.
- **R3, busca densa, esparsa e híbrida:** é o próximo passo, com o Gemini Embedding 2 e o pequeno→grande fixos. A medida principal passa a ser o recall com 4.000 caracteres, porque o recall@30 já chegou a 1,000.
- **Merecem medição depois:**
  - a citação orientada pelo dispositivo achado, no pequeno→grande;
  - a resposta (redator e juiz) com o artigo entregue;
  - o R6 (contexto dentro do trecho), que perdeu a razão das sanções de texto repetido e precisa de outra para existir.
