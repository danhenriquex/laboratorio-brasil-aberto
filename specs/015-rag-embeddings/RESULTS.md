# Resultados: R1 — Embeddings da trilha de RAG

- **Pergunta que o experimento respondia:** trocar só o modelo de embedding, com o mesmo trecho, a mesma busca e o mesmo conjunto do R0, muda quanto a busca acha os dispositivos essenciais do CTB? Com que custo de máquina, de dinheiro e de dependência?
- **Timebox previsto / usado:** 3 sessões curtas / specify, plan, tasks e implementação em 2026-12-23 e 2026-12-24, com um PR por história (#466, #467, #468) e o do fechamento. Nada foi cortado: o opcional, a Voyage 4 large, entrou.
- **Linguagem e ferramentas:**
  - Python 3.13 via `uv`, o mesmo projeto `rag-trilha` do R0;
  - sentence-transformers 6.3 na CPU para os abertos;
  - `httpx` direto no endpoint de embeddings do OpenRouter para os comerciais;
  - NumPy para a busca exata, o teste do sinal (`math.comb`) e o bootstrap;
  - testes com pytest, respx e jsonschema.
- **Data de conclusão:** 2026-12-24.

## Resposta à pergunta

**Muda muito, e mais do que quem estuda esperava.** Com tudo o mais igual ao R0, o recall@30 vai de 0,474 (BGE-M3) para:

- 0,753 com o Gemini Embedding 2;
- 0,737 com a Voyage 4 large.

O caso concreto, que se esperava resolver só no R5, vai de 0,205 a 0,55 e 0,58. Entre os abertos, o Arctic Embed L v2.0 ganha do BGE-M3 (0,557), e o multilingual-e5-large empata no recall, mas ordena melhor.

O custo de dinheiro é pequeno:

- indexar o corpus custa cerca de um centavo de dólar;
- vetorizar as perguntas custa cerca de US$ 0,003 a US$ 0,005 por mil.

Cada consulta passa a depender de uma chamada externa, de cerca de 0,6 s, a um modelo que o provedor pode mudar.

**O embedding escolhido para os passos seguintes é o Gemini Embedding 2**, por escolha de quem estuda (ver "Decisões").

## A tabela

As rodadas de referência, sobre as 59 perguntas com essenciais do conjunto versão 1, no corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`. A tabela foi gerada pelo `rag-trilha tabela`. A versão completa, com os nomes das rodadas, está em [tabela.md](tabela.md).

| Modelo | recall@30 | literal | paráfrase | várias normas | caso concreto | vários saltos | nDCG@10 | MRR | sanções nos 30 |
|---|---|---|---|---|---|---|---|---|---|
| BAAI/bge-m3 (referência) | 0,474 | 0,600 | 0,542 | 0,517 | 0,205 | 0,545 | 0,314 | 0,402 | 6/39 |
| intfloat/multilingual-e5-large | 0,468 | 0,483 | 0,505 | 0,508 | 0,244 | 0,645 | 0,371 | 0,501 | 4/39 |
| Snowflake/snowflake-arctic-embed-l-v2.0 | 0,557 | 0,583 | 0,688 | 0,550 | 0,256 | 0,720 | 0,399 | 0,523 | 4/39 |
| openai/text-embedding-3-large | 0,607 | 0,600 | 0,833 | 0,630 | 0,385 | 0,520 | 0,406 | 0,537 | 12/39 |
| **google/gemini-embedding-2** | **0,753** | 0,750 | 0,839 | **0,817** | 0,551 | **0,820** | **0,566** | **0,722** | **12/39** |
| mongodb/voyage-4-large | 0,737 | **0,833** | **0,885** | 0,605 | **0,577** | 0,745 | 0,514 | 0,665 | 9/39 |

| Modelo | Dimensão | Vetores dos trechos | Indexação | Vetorizar uma pergunta (p50) | Custo de indexar | Por mil perguntas |
|---|---|---|---|---|---|---|
| BGE-M3 | 1024 | 8,5 MB | 108 s | 119 ms (local) | nenhum | — |
| e5-large | 1024 | 8,5 MB | 98 s | 124 ms (local) | nenhum | — |
| Arctic L v2.0 | 1024 | 8,5 MB | 205 s | 139 ms (local) | nenhum | — |
| OpenAI 3-large | 3072 | 24,2 MB | 87 s | 593 ms (rede) | US$ 0,0091 | US$ 0,0033 |
| Gemini 2 | 3072 | 24,2 MB | 111 s | 629 ms (rede) | US$ 0,0117 | US$ 0,0045 |
| Voyage 4 large | 1024 | 8,5 MB | 76 s | 574 ms (rede) | US$ 0,0083 | US$ 0,0031 |

Os abertos rodaram na CPU de um Apple M1 com 8 GB. O tempo de indexação é com o modelo já baixado. A busca em si leva menos de 1 ms em todos.

**Pergunta a pergunta** (recall@30, B − A; teste do sinal exato e bilateral; intervalo de 95% por bootstrap pareado, 10.000 reamostragens, semente 14):

| A → B | ganhou / perdeu / empatou | p | diferença média [IC 95%] |
|---|---|---|---|
| BGE-M3 → e5 | 13 / 11 / 35 | 0,839 | −0,006 [−0,099, +0,085] |
| BGE-M3 → Arctic | 13 / 2 / 44 | 0,007 | +0,083 [+0,028, +0,143] |
| BGE-M3 → OpenAI | 15 / 4 / 40 | 0,019 | +0,134 [+0,052, +0,219] |
| BGE-M3 → Gemini | 30 / 0 / 29 | < 0,001 | +0,280 [+0,198, +0,364] |
| BGE-M3 → Voyage | 28 / 1 / 30 | < 0,001 | +0,264 [+0,182, +0,348] |
| Arctic → OpenAI | 13 / 7 / 39 | 0,263 | +0,050 [−0,034, +0,134] |
| Arctic → Gemini | 21 / 1 / 37 | < 0,001 | +0,196 [+0,116, +0,282] |
| Arctic → Voyage | 19 / 1 / 39 | < 0,001 | +0,180 [+0,107, +0,258] |
| e5 → Arctic | 13 / 6 / 40 | 0,167 | +0,089 [+0,013, +0,174] |

Na última linha, os dois testes discordam: o sinal não passa do acaso, mas o intervalo não chega a zero. O sinal só conta quem ganhou, e o bootstrap pesa quanto mudou. Com 59 perguntas, a leitura é "provavelmente melhor, sem prova forte".

## A hipótese, item a item (FR-014, SC-006)

Registrada por quem estuda em 2026-12-23, antes de qualquer medição, em `docs/trilha-rag.md`. A primeira hipótese foi mantida em 2026-12-24, já com o resultado do Arctic à vista.

| Item | Número que decide | Veredito |
|---|---|---|
| O comercial ganha pouco do BGE-M3 | Gemini +0,280 [+0,198, +0,364], 30 a 0; Voyage +0,264; mesmo contra o Arctic, +0,196 e +0,180 | **não se confirmou.** Só a OpenAI ganha pouco do Arctic (+0,050, sem passar do acaso) |
| O caso concreto só melhora no R5 | caso concreto 0,205 → 0,551 (Gemini) e 0,577 (Voyage) | **não se confirmou** |
| Melhor modelo com recall@30 entre 0,49 e 0,53 | Gemini 0,753 | **não se confirmou**: muito acima da faixa |
| Nenhum modelo passa de 0,60 | OpenAI 0,607, Voyage 0,737, Gemini 0,753 | **não se confirmou**: três passaram |
| Caso concreto abaixo de 0,25 | 0,551 e 0,577 nos melhores; 0,256 no Arctic | **não se confirmou** |
| O ganho maior fica na paráfrase e nas várias normas | Gemini contra o BGE-M3: caso concreto +0,346, paráfrase +0,297, várias normas +0,300, vários saltos +0,275, literal +0,150 | **em parte**: paráfrase e várias normas ganham muito, mas o caso concreto ganha mais |
| Teto teórico de 0,781, com as sanções como estão (6 de 39) | Gemini 0,753 com 12 de 39 sanções | **a premissa mudou**: as sanções de texto único são alcançáveis com um modelo melhor, então o teto é mais alto (abaixo) |
| Arctic ganha um pouco do BGE-M3 (antes da T009) | +0,083 [+0,028, +0,143], 13 a 2 | **confirmou-se**, com mais folga do que "um pouco" |
| O desempate pela ordem faz as sanções subirem (antes da T005) | sanções 6/39 antes e depois | **não se confirmou**: os essenciais de sanção estão longe da posição 30, e o desempate só mexe na borda |

**O que a própria hipótese dizia de um resultado "muito acima da faixa":** "o embedding importa mais do que o esperado, e o R5 perde parte da razão de existir". É esse o caso. O R5, que transforma a pergunta, agora parte de 0,551 no caso concreto, não de 0,205.

## As sanções e o teto

Das 39 sanções essenciais (`_dpg` no id), 22 têm texto repetido no corpus, como "Penalidade - multa.", que aparece 75 vezes. As outras 17 têm texto único.

| | BGE-M3 | Arctic | OpenAI | Gemini | Voyage |
|---|---|---|---|---|---|
| sanções de texto único nos 30 (de 17) | 6 | 3 | 11 | 10 | 8 |
| sanções de texto repetido nos 30 (de 22) | 0 | 1 | 1 | 2 | 1 |
| demais essenciais nos 30 (de 112) | 57 | 71 | 73 | 93 | 93 |

- **As sanções de texto repetido ficam fora do alcance com qualquer modelo.** Texto igual dá vetor igual, então nenhum embedding distingue a multa do art. 182 da do art. 220. No BGE-M3, 15 delas estão além da posição 300. Isso pede um trecho que carregue o artigo: no R2, se o trecho passar a ser o artigo inteiro, ou no R6, com o contexto do artigo dentro do trecho.
- **O teto de 0,781 supunha as sanções fixas em 6 de 39.** Recalculado com as mesmas perguntas, esse teto dá 0,781, como quem estuda tinha calculado. Contando também as 17 sanções de texto único e supondo que as 22 repetidas sigam inalcançáveis, como medido, o teto deste trecho sobe para 0,860. O Gemini, com 0,753, está a cerca de 0,11 dele.

## Custo e orçamento

| Lançamento | Custo (provedor) | Tokens de entrada | Pior caso estimado |
|---|---|---|---|
| Prova da trava (`r1-prova-da-trava`) | US$ 0 | — | parou antes do primeiro lote |
| `indexacao:openai/text-embedding-3-large` | US$ 0,0091 | 69.946 | US$ 0,0105 |
| `indexacao:google/gemini-embedding-2` | US$ 0,0117 | 58.508 | US$ 0,0162 |
| `indexacao:mongodb/voyage-4-large` | US$ 0,0083 | 69.576 | US$ 0,0097 |
| **R1** | **US$ 0,029** | | limite do R1: US$ 0,50 |
| **Orçamento da trilha** | **US$ 0,22 de US$ 2,00** | | |

O `usage.cost` veio nos três comerciais. As rodadas não custam nada, porque leem os vetores guardados.

## Critérios de sucesso

| Critério | Situação | Evidência |
|---|---|---|
| SC-001: ≥ 3 abertos e ≥ 1 comercial nas 59 perguntas, no corpus do R0 | cumprido | 3 abertos e 3 comerciais, todos no mesmo corpus e conjunto |
| SC-002: repetir a rodada dá as mesmas métricas até a 3ª casa | cumprido | as duas rodadas de cada modelo têm listas idênticas; o e5 e o Arctic, reindexados com `--refazer`, também |
| SC-003: cada aberto indexa em < 30 min, ou é registrado como inviável | cumprido | 98 a 205 s; pico de 1,5 a 1,6 GB; nenhum inviável |
| SC-004: gasto do R1 < US$ 0,50 e total < US$ 2,00 | cumprido | US$ 0,029; total US$ 0,22 |
| SC-005: comparação em < 1 min, sem modelo, dizendo se passa do acaso | cumprido | `comparar` e `tabela` em menos de 1 s, com o teste do sinal e o bootstrap |
| SC-006: veredito de cada item da hipótese com o número | cumprido | a seção acima |
| SC-007: nenhum teste chama modelo, API ou rede | cumprido | 246 testes em 1,5 s, com a rede bloqueada; a sessão falha se carregar LiteLLM, sentence-transformers ou torch |

## Como executar localmente

Roteiro completo no [quickstart](quickstart.md). Em resumo, em `experiments/python/rag-trilha`:

```bash
uv run pytest
uv run rag-trilha indexar r1-arctic-l-v2              # aberto: baixa o modelo, sem custo
uv run rag-trilha indexar r1-gemini-2                 # comercial: OPENROUTER_API_KEY; cerca de US$ 0,012
uv run rag-trilha rodar r1-gemini-2 --so-busca        # lê o índice, sem chamada
uv run rag-trilha comparar <rodada-bge-m3> <rodada-gemini>
uv run rag-trilha tabela <rodada>... --saida tabela.md
uv run rag-trilha orcamento
```

## O que funcionou

- **Guardar os vetores das perguntas junto com os do corpus.** A rodada não vetoriza nada, então todos os modelos são comparados com a mesma busca, sem a rede na conta, e repetir uma rodada comercial não custa nada.
- **A régua provada antes dos modelos novos.** O BGE-M3 pelo índice novo empatou com o R0 nas 59 perguntas antes de qualquer outro modelo entrar (T005). Sem isso, não daria para separar o que é do modelo e o que é do código novo.
- **O teste pareado ao lado do ganhou e perdeu.** Ele separou o ganho real do Arctic (p = 0,007) do empate do e5 (p = 0,839), que tinha 13 ganhos e 11 perdas. Mostrou também a OpenAI contra o Arctic: +0,050, sem passar do acaso.
- **A trava do orçamento aplicada à indexação.** O teto é conferido com o pior caso antes de cada lote. A prova com teto mínimo parou sem chamada e sem lançamento. O gasto real ficou abaixo do pior caso nos três comerciais.
- **Registrar a hipótese antes de medir.** As três hipóteses que não se confirmaram ensinaram mais do que a que se confirmou.

## O que falhou ou surpreendeu

- **O tamanho do salto dos comerciais.** Ninguém esperava +0,28. O ganho é maior justamente onde a pergunta não usa as palavras da lei: caso concreto, paráfrase e vários saltos.
- **O texto repetido decidia o desempate pelo ruído.** Os vetores de textos iguais variavam cerca de 1e-6 conforme o lote, e esse ruído escolhia qual das 75 "Penalidade - multa." entrava nos 30. A correção foi vetorizar cada texto distinto uma vez só (1573 de 1910 trechos). Isso tornou a medida repetível. A economia nos comerciais é pequena, 3,6% dos caracteres, porque os textos repetidos são curtos.
- **Uma conclusão precisou de correção.** Na T009, com só os abertos, este registro disse que "as sanções não melhoram com modelo nenhum". Os comerciais mostraram que isso vale só para as de texto repetido. A correção está na [verificação](verificacao-real-2026-12-23.md).
- **Duas medidas pediram cuidado:**
  - o tamanho do modelo saía 0 MB porque o cache novo do Hugging Face guarda os pesos por links;
  - o pico de memória (RSS) ficou abaixo do tamanho dos pesos em fp32, sem causa verificada.

  Um terceiro erro foi meu, de registro: atribuí o ruído à GPU, mas os modelos rodam na CPU.
- **A latência da pergunta é sensível à carga da máquina.** O p95 do BGE-M3 deu 2,2 s numa indexação e 145 ms na seguinte. O p50 é a medida estável.

## Limitações

- **59 perguntas num corpus só, o CTB.** Com isso, diferenças de alguns pontos não passam do acaso. O resultado vale para português jurídico com estas perguntas e não foi testado em outras normas.
- **Os comerciais foram sem o tipo de entrada.** Pelo OpenRouter, nenhum dos três recebeu a marca de pergunta ou documento, que a Voyage e o Gemini suportam na API própria. Eles lideram mesmo assim, mas quanto a falta custou não foi medido.
- **O modelo comercial pode mudar por trás da API.** O índice guardado reproduz a medição de hoje. Indexar de novo amanhã pode dar outro vetor, e não há como fixar a versão pelo OpenRouter.
- **A dimensão não foi variada.** O Gemini e a OpenAI geram 3072 dimensões. A OpenAI aceita um vetor menor (parâmetro `dimensions`). Não conferi se o Gemini aceita o mesmo pelo OpenRouter, e nenhum dos dois cortes foi medido.
- **Uma máquina só** (Apple M1, 8 GB, CPU), e uma medição de latência por modelo.
- **A comparação usa o recall dos essenciais.** Se a resposta melhora junto, só se saberá rodando o redator e o juiz com o novo embedding, o que fica para depois do R2.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (cartões dos modelos e catálogo do OpenRouter, em `research.md`)
- [x] As condições de acesso foram verificadas (pesos abertos sem portão nem código remoto; comerciais pela chave do OpenRouter)
- [x] O dado foi consumido ou baixado (6 índices completos)
- [x] A estrutura dos dados foi inspecionada (dimensão, `usage.cost`, ordem por `index`)
- [x] Os casos de erro foram testados (4xx, 5xx, prazo, resposta sem vetores, teto, orçamento, chave ausente)
- [x] O resultado pode ser reproduzido (índices e rodadas versionados; rodadas repetidas idênticas)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada (o embedding escolhido para o R2 em diante)

## Conceito de system design exercitado

- **Pré-computar e guardar contra calcular na hora.** O corpus é vetorizado uma vez, mas a pergunta precisa ser vetorizada a cada consulta, pelo mesmo modelo. Por isso a escolha do embedding é também uma escolha de dependência em tempo de execução: com o Gemini, cada consulta do produto faz uma chamada externa de cerca de 0,6 s e custa US$ 0,0045 por mil. Trocar de modelo exige reindexar o corpus inteiro, porque vetores de modelos diferentes não se comparam.
- **Medir a régua antes do que se mede com ela.** A régua precisa ser provada igual antes de qualquer comparação. Aqui, uma mudança de código (o índice guardado) poderia ter mudado a medição, e a T005 provou que não mudou. Com a deduplicação, ela também ficou repetível.

## Decisões e próximos passos

- **Embedding escolhido para o R2 em diante: Gemini Embedding 2** (`google/gemini-embedding-2`, pelo OpenRouter), escolhido por quem estuda em 2026-12-24.
  - **Motivo:** o melhor recall@30 (0,753), nDCG@10 (0,566) e MRR (0,722). O ganho sobre o melhor aberto (+0,196) passa do acaso, e o custo é de centavos.
  - **O que se aceita:** uma chamada externa por consulta e um modelo que pode mudar por trás da API.
  - **A Voyage 4 large** é a alternativa próxima, com vetores de 1024 dimensões e o melhor caso concreto. **O Arctic L v2.0** é a referência aberta, se a dependência externa pesar.
- **Sem ADR:** a escolha vale para a trilha do laboratório, não para o produto. Levar um embedding comercial ao produto vai pedir uma ADR própria, que pese dependência, custo e privacidade das perguntas, com o resultado do R1 como evidência.
- **R2, divisão do texto:** é o próximo passo. Um trecho por artigo inteiro junta a sanção ao caput e pode alcançar as 22 sanções de texto repetido, que nenhum modelo acha, ao preço de trechos maiores e de uma citação menos precisa. O contexto dentro do trecho, sem mudar a divisão, é o R6.
- **Merecem medição depois:**
  - um vetor menor do Gemini antes do S1, se o OpenRouter permitir, porque a dimensão pesa no banco;
  - o tipo de entrada pela API própria de cada provedor;
  - a resposta (redator e juiz) com o novo embedding.
