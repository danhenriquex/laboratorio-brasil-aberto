# Resultados: R4 — Reranker sobre os 30 primeiros

- **Pergunta que o experimento respondia:** reordenar os 30 primeiros artigos da densa com um reranker sobe o recall com pouco texto entregue? Qual reranker, lendo o quê, e quanto ele custa em tempo e dinheiro?
- **Timebox previsto / usado:** 2 sessões curtas / specify, plan, tasks e implementação em 2026-12-27, com um PR por história (#603 da fundação e da US1, #604 da US2, #605 das opcionais, #606 da US3) e o do fechamento. As opcionais entraram as duas.
- **Linguagem e ferramentas:**
  - Python 3.13 via `uv`, o mesmo projeto `rag-trilha` do R0 ao S1;
  - **aberto, na máquina:** `BAAI/bge-reranker-v2-m3` (Apache-2.0, revisão `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e`) pelo `CrossEncoder` do sentence-transformers 6.3.0, com torch 2.16.0 em CPU, 4 threads e lotes de 8;
  - **comerciais, pelo `POST /api/v1/rerank` do OpenRouter:** `cohere/rerank-5-pro` (o provedor devolve `rerank-v5.0-pro`) e `mongodb/rerank-3` (Voyage), a US$ 0,05 por milhão de tokens, com `httpx` 0.29.0;
  - **ColBERT (opcional):** a camada `colbert_linear` do `BAAI/bge-m3` (MIT, revisão `5617a9f61b028005a4858fdac845db406aefb181`) pelo transformers 5.27.1;
  - testes com pytest, `respx` 0.23.1 e carregadores falsos.
- **Data de conclusão:** 2026-12-27.

## Resposta à pergunta

**Sim, e um reranker comercial lendo o artigo inteiro é o que mais sobe.**

- **A Voyage lendo o artigo sobe o recall com 2.000 caracteres de 0,754 para 0,842** (+0,088), sem perder nenhuma pergunta: ganhou 9, empatou 50 (p = 0,004). O MRR vai de 0,936 a 0,983, e o nDCG@10 de 0,564 a 0,609.
- **A Cohere sobe para 0,823** (10 a 2, p = 0,039), também além do acaso. Contra a Voyage, a diferença não passa do acaso (3 a 2, p = 1,000).
- **O aberto (bge) sobe para 0,792, sem passar do acaso** (9 a 3, p = 0,146), e derruba o MRR para 0,887. Às vezes ele põe em primeiro um artigo marcado como "não se aplica" (cc-07 e cc-09).
- **Ler o artigo ganha de ler o dispositivo nos três modelos.** Lendo o dispositivo sozinho, nenhum reranker ganha da densa, e o bge perde além do acaso com 4.000 caracteres. O dispositivo sem o caput do artigo não diz do que trata.
- **O ganho fica onde a hipótese previa:** nas várias normas (0,583 → 0,817) e no caso concreto (0,641 → 0,795). As literais ficam em 1,000.
- **O ColBERT fica abaixo da densa** (0,661), e não entre a densa e o cross-encoder. Ele perde no caso concreto (0,641 → 0,282), porque a comparação token a token não aproxima a linguagem do dia a dia da linguagem da lei.
- **Mais candidatos não ajudam:** com 50, a Voyage fica em 0,831 (0 a 1 contra a de 30). O recall@30 já é 1,000, então os 20 a mais só trazem artigos para o reranker pôr na frente por engano.

**Escolha de quem estuda (2026-12-27):** a **Voyage lendo o artigo, sobre os 30 primeiros**, fixa do R5 em diante. A Cohere fica como segunda opção, e o bge como opção para rodar na máquina.

## A tabela

Rodadas contra a densa do pequeno→grande (a tabela completa, com todas as colunas, está em [tabela.md](tabela.md)):

| Rodada | Leitura | Recall 2.000 / 4.000 | MRR | nDCG@10 | Reranker p50 | Por mil perguntas |
|---|---|---|---|---|---|---|
| densa (`124707-r2-pequeno-grande`) | — | 0,754 / 0,939 | 0,936 | 0,564 | — | — |
| `r4-bge-artigo` | artigo | 0,792 / 0,965 | 0,887 | 0,558 | 16,3 s | US$ 0 |
| `r4-bge-dispositivo` | dispositivo | 0,573 / 0,787 | 0,688 | 0,476 | 3,2 s | US$ 0 |
| `r4-cohere-artigo` | artigo | 0,823 / 0,959 | 0,977 | 0,603 | 812 ms | US$ 0,33 |
| `r4-cohere-dispositivo` | dispositivo | 0,751 / 0,886 | 0,864 | 0,547 | 731 ms | US$ 0,11 |
| **`r4-voyage-artigo`** | **artigo** | **0,842 / 0,982** | **0,983** | **0,609** | **884 ms** | **US$ 0,40** |
| `r4-voyage-dispositivo` | dispositivo | 0,742 / 0,931 | 0,882 | 0,558 | 658 ms | US$ 0,12 |
| `r4-colbert-artigo` (opcional) | artigo | 0,661 / 0,822 | 0,844 | 0,522 | 1,1 s¹ | US$ 0 |
| `r4-voyage-artigo-50` (opcional) | artigo, 50 candidatos | 0,831 / 0,977 | 0,978 | 0,607 | 1,0 s | US$ 0,65 |

¹ O ColBERT codifica cada artigo uma vez só: a pergunta que traz artigos novos leva até 28 s (p95), e a que só reaproveita, cerca de 0,1 s.

**Por tipo, com 2.000 caracteres, lendo o artigo:**

| | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| densa | 1,000 | 0,802 | 0,583 | 0,641 | 0,750 |
| bge | 1,000 | 0,672 | 0,800 | 0,769 | 0,800 |
| Cohere | 1,000 | 0,797 | 0,817 | 0,744 | 0,800 |
| **Voyage** | 1,000 | **0,823** | **0,817** | **0,795** | 0,800 |
| ColBERT | 0,900 | 0,760 | 0,667 | 0,282 | 0,750 |

**A comparação pareada com a densa, com 2.000 caracteres** (teste do sinal e bootstrap pareado, como no R3):

| Rodada | Ganhou / perdeu / empatou | p | Diferença média [IC 95%] |
|---|---|---|---|
| bge, artigo | 9 / 3 / 47 | 0,146 | +0,038 [−0,041; +0,116] |
| bge, dispositivo | 6 / 16 / 37 | 0,052 | −0,181 [−0,299; −0,071] |
| Cohere, artigo | 10 / 2 / 47 | **0,039** | +0,069 [+0,003; +0,138] |
| Cohere, dispositivo | 6 / 5 / 48 | 1,000 | −0,003 [−0,071; +0,059] |
| **Voyage, artigo** | **9 / 0 / 50** | **0,004** | **+0,088 [+0,034; +0,150]** |
| Voyage, dispositivo | 8 / 5 / 46 | 0,581 | −0,013 [−0,096; +0,062] |
| ColBERT, artigo | 5 / 9 / 45 | 0,424 | −0,093 [−0,198; +0,006] |
| Voyage, artigo, 50 | 9 / 1 / 49 | 0,021 | +0,076 [+0,017; +0,144] |

Entre os rerankers lendo o artigo: Voyage contra bge, 5 a 2 (p = 0,453); Voyage contra Cohere, 3 a 2 (p = 1,000); Cohere contra bge, 4 a 2 (p = 0,688); ColBERT contra bge, 4 a 15 (p = 0,019).

## A hipótese, item a item (SC-006)

| Item da hipótese (2026-12-27) | Número | Veredito |
|---|---|---|
| Sobe pouco, de +0,02 a +0,05 no recall com 2.000 caracteres, e com 59 perguntas o ganho não passa do acaso | bge +0,038 (p = 0,146); Cohere +0,069 (p = 0,039); Voyage +0,088 (p = 0,004) | **vale para o aberto; refutada para os comerciais,** que passam do acaso |
| O ganho fica no caso concreto e nas várias normas; as literais não mudam e podem piorar | com a Voyage, caso concreto 0,641 → 0,795 e várias normas 0,583 → 0,817; literais 1,000 nos três | **confirmou-se,** sem piora nas literais |
| O artigo entregue ganha do dispositivo achado, porque desempata os textos idênticos e leva o contexto da sanção | lendo o dispositivo, 0,573 (bge), 0,751 (Cohere) e 0,742 (Voyage), nenhum acima da densa | **confirmou-se o artigo.** O desempate dos gêmeos não se decide aqui (ver abaixo) |
| O artigo é cortado onde passar do limite do modelo | o bge (1.024 tokens) cortou 19 de 2.070 artigos; os comerciais (32 mil tokens), nenhum | **confirmou-se,** só no aberto |
| O aberto fica a menos de 0,02 do comercial | bge 0,792 contra Cohere 0,823 e Voyage 0,842; MRR 0,887 contra 0,977 e 0,983 | **refutada.** Pergunta a pergunta, a diferença ainda não passa do acaso (p = 0,453) |
| Na CPU, o aberto acrescenta segundos; o comercial fica abaixo de 500 ms | bge 16,3 s por pergunta; Cohere 812 ms e Voyage 884 ms (p50) | **em parte:** os segundos do aberto, sim; os 500 ms do comercial, não, pelo OpenRouter |

## As duas leituras e os gêmeos (FR-010)

- **Por que o dispositivo perde:** a leitura do dispositivo manda ao reranker os dispositivos achados até o 30º artigo entrar (47,1 pares por pergunta, de 33 a 80) e dá ao artigo a nota do melhor deles. Um inciso ou uma sanção sem o caput não dizem de que conduta tratam, e o reranker ordena trechos sem contexto. O artigo inteiro leva esse contexto. Num modelo forte (a Voyage), a leitura do dispositivo só empata com a densa; num fraco (o bge), perde além do acaso.
- **Os gêmeos de texto idêntico** (par-07, cc-10 e vs-03), que custaram recall no S1 pelo desempate do HNSW:

  | Pergunta | Essencial | densa | as seis rodadas obrigatórias | ColBERT | Voyage, 50 |
  |---|---|---|---|---|---|
  | par-07 | art162 | 1 | 1 | 1 | 1 |
  | cc-10 | art252 | 1 | 1 | 1 | 1 |
  | cc-10 | art259 | 15 | **2** | 13 | 2 |
  | vs-03 | art252 | 1 | 1 | 1 | 1 |

  Na densa exata, que é a base do R4, os gêmeos já vinham em primeiro: não havia empate para o reranker desfazer. A pergunta "o artigo desempata os gêmeos?" fica para quando o R4 rodar sobre o pgvector com HNSW. O que muda é o segundo essencial do cc-10, que sobe da 15ª para a 2ª posição com qualquer cross-encoder.

## O que cada reranker pediria no produto

| | bge-reranker-v2-m3 | Cohere rerank-5-pro | Voyage rerank-3 | ColBERT do BGE-M3 |
|---|---|---|---|---|
| Onde roda | no processo da API, ou num serviço à parte | chamada externa (OpenRouter) | chamada externa (OpenRouter) | no processo, e os artigos codificados na carga |
| Memória | o modelo (2,1 GB em disco) carregado em cada réplica | nenhuma | nenhuma | o modelo, mais os vetores por token de cada artigo |
| Tempo por pergunta | 16 s em CPU (precisaria de GPU) | 0,8 s | 0,9 s | 0,1 s com os artigos já codificados |
| Custo por mil perguntas | máquina ligada | US$ 0,33 | US$ 0,40 | máquina ligada |
| Se o provedor cair | não depende de provedor | segunda opção: a Voyage | segunda opção: a Cohere; sem as duas, a ordem da densa | não depende de provedor |
| Peça nova ligada | sim, com CPU ou GPU | não | não | sim |

**Para o produto, o reranker comercial é uma chamada externa sem peça ligada**, que cabe na regra de não ligar peça sem necessidade (ADR 0008 do produto). O que ele acrescenta é a dependência de um provedor e cerca de 0,9 s por pergunta, abaixo do tempo da resposta do modelo de linguagem. Se a chamada falhar, a busca continua com a ordem da densa, que é a régua (0,754), e a resposta segue. O aberto só faria sentido com GPU, que o produto não tem.

## Custo e orçamento

| Lançamento | Custo | Fonte |
|---|---|---|
| verificação da T002 (Cohere e Voyage, uma chamada cada) | US$ 0,000058 | provedor |
| `r4-cohere-artigo` | US$ 0,0226 | provedor |
| `r4-cohere-dispositivo` | US$ 0,0074 | provedor |
| `r4-voyage-artigo` | US$ 0,0278 | provedor |
| `r4-voyage-dispositivo` | US$ 0,0086 | provedor |
| `r4-voyage-artigo-50` (opcional) | US$ 0,0447 | provedor |
| **R4** | **US$ 0,1111** | |

A estimativa pessimista (3 caracteres por token, com a pergunta contada em cada par) ficou cerca de 40% acima do que o provedor cobrou: os tokens cobrados foram de 71% a 73% dos estimados. Cada rodada paga foi aprovada por quem estuda antes, com a estimativa. A trilha está em US$ 0,368781 de US$ 2,00. O aberto e o ColBERT rodaram na máquina, sem custo.

## Critérios de sucesso

| Critério | Resultado |
|---|---|
| SC-001: os mesmos 30 candidatos, nas 59 perguntas com essenciais, recall@30 igual ao da densa | ✅ recall@30 1,000 em todas as rodadas; a rodada confere que os candidatos das notas são os 30 primeiros da densa |
| SC-002: a rodada sem reranker reproduz 0,754, 0,939, 0,936 e 0,564 | ✅ reproduzida na T005 e de novo na T019. O 0,565 de nDCG@10 que a spec trazia antes era o do pgvector do S1; corrigido |
| SC-003: repetir uma rodada das notas guardadas dá as mesmas métricas, sem chamar o modelo | ✅ teste de integração e repetição real na T019 (`r4-cohere-artigo`: 0,823 e 0,959 de novo) |
| SC-004: o R4 abaixo de US$ 0,50, e a trilha abaixo de US$ 2,00 | ✅ US$ 0,1111; trilha US$ 0,37 |
| SC-005: a comparação com a densa em menos de 1 minuto | ✅ alguns segundos, a partir das rodadas guardadas |
| SC-006: o veredito de cada item da hipótese com o número | ✅ a tabela acima |
| SC-007: nenhum teste chama a rede ou carrega modelo real | ✅ 628 testes, com a rede bloqueada e a trava de import |
| SC-008: nada ligado ao fim | ✅ nenhum processo do experimento; nenhum contêiner (o R4 não sobe banco) |

## Como executar localmente

Em `experiments/python/rag-trilha`, como no [quickstart](quickstart.md), conferido em 2026-12-27:

```bash
uv run rag-trilha rodar r2-pequeno-grande --so-busca              # a régua
uv run rag-trilha reranquear r4-voyage-artigo --estimar           # quanto custaria, sem chamar
uv run rag-trilha reranquear r4-voyage-artigo                     # com as notas versionadas, não chama nada
uv run rag-trilha rodar r4-voyage-artigo --so-busca
uv run rag-trilha comparar rodadas/2026-12-27-124707-r2-pequeno-grande rodadas/<a nova>
uv run rag-trilha posicao rodadas/2026-12-27-124707-r2-pequeno-grande rodadas/<a nova> --perguntas par-07,cc-10,vs-03
```

As notas de todas as rodadas estão versionadas em `notas/`, e as rodadas em `rodadas/`: reproduzir o R4 não custa nada.

## Fontes e documentação

- Cartão do `BAAI/bge-reranker-v2-m3` e a [recomendação de `max_length` 1.024](https://huggingface.co/BAAI/bge-reranker-v2-m3/discussions/9), conferidos em 2026-12-27.
- Cartão do `BAAI/bge-m3` (licença MIT e a `colbert_linear.pt` no repositório), e as licenças dos ColBERT descartados pela API do Hugging Face, conferidos em 2026-12-27.
- Catálogo de rerankers do OpenRouter (`/api/v1/rerank/models`): preço, contexto e modelos, conferido em 2026-12-27. O formato da resposta (`index`, `relevance_score`, `usage.cost`) foi conferido na chamada real da T002 ([verificação real](verificacao-real-2026-12-27.md)).

## O que funcionou

- **Notas guardadas separadas da rodada:** cada reranker foi pago ou calculado uma vez, e as rodadas, as comparações e a tabela leem só as notas. Repetir não custa nada, e o resumo da trilha sai igual.
- **Estimativa e teto antes de cada chamada:** cada rodada paga foi aprovada com a estimativa, e nenhuma passou dela.
- **Gravar a cada pergunta, com retomada:** o aberto rodou em partes, com pausas, sem perder o que já tinha feito.
- **O `posicao`:** respondeu à pergunta dos gêmeos lendo só as rodadas.

## O que falhou ou surpreendeu

- **O comercial passou do acaso,** contra a hipótese e contra o que o R1 já tinha sugerido: lá o comercial também ganhou com folga.
- **O bge derruba o MRR enquanto sobe o recall.** Ele junta mais essenciais nos 2.000 caracteres, mas às vezes põe em primeiro um artigo "não se aplica".
- **O ColBERT ficou abaixo da densa.** A suposição da spec, de que o *late interaction* ficaria entre a densa e o cross-encoder, não vale para perguntas que não usam as palavras da lei.
- **Os gêmeos não eram problema na densa exata:** a perda do S1 era do HNSW, e o R4 roda sobre a exata.
- **Na fundação, a regra dos candidatos da leitura do dispositivo estava errada** (47,9 pares em vez de 47,1). O teste pegou antes de qualquer rodada.

## Limitações

- **59 perguntas** não separam os três rerankers entre si: Voyage, Cohere e bge empatam dentro do acaso, pergunta a pergunta. A escolha entre eles usou o MRR, a falta de perdas e o custo.
- **O R4 rodou sobre a densa exata em NumPy, e não sobre o pgvector com HNSW escolhido no S1.** Com `ef_search` 100, os dois dão a mesma régua, mas o desempate dos gêmeos no HNSW não foi medido com reranker.
- **A latência dos comerciais é a do OpenRouter, a partir desta máquina,** e inclui a ida ao provedor. Chamando a Voyage ou a Cohere direto, ou de outra região, o tempo muda.
- **O aberto rodou em CPU.** Em GPU, o tempo seria outro, mas o produto não tem GPU.
- **Nenhum parâmetro foi ajustado olhando o conjunto:** os limites de tokens vêm dos cartões e do catálogo, e os 30 candidatos vêm da trilha. Os 50 candidatos foram uma variante, não um ajuste.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (os modelos, as revisões, o catálogo do OpenRouter e as licenças)
- [x] As condições de acesso foram verificadas (a chave do OpenRouter só no `.env` da raiz; o aberto e o ColBERT na máquina)
- [x] O dado foi consumido ou baixado (as notas das oito configurações e as rodadas)
- [x] A estrutura dos dados foi inspecionada (o formato da resposta do rerank, a ordem pelo `index`, o `usage.cost`)
- [x] Os casos de erro foram testados (429 e 5xx com nova tentativa, erro do pedido, teto, orçamento, chave ausente, notas incompletas ou de outra versão, modelo Qwen)
- [x] O resultado pode ser reproduzido (notas e rodadas versionadas; quickstart conferido em 2026-12-27, sem chamada paga)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada (a Voyage lendo o artigo segue do R5 em diante)

## Conceito de system design exercitado

- **Busca em duas etapas (*retrieve-then-rerank*):** uma busca barata traz candidatos com recall alto, e um modelo caro ordena poucos com precisão. Aqui a primeira etapa já trazia todos os essenciais nos 30, e a segunda fez a diferença no que cabe em 2.000 caracteres.
- **Bi-encoder, *late interaction* e cross-encoder:** quanto mais a pergunta e o texto se leem juntos, melhor a ordem e maior o custo. O ColBERT corta o custo codificando o documento uma vez, mas perde onde a pergunta e a lei usam palavras diferentes.
- **Degradação graciosa:** uma dependência externa no caminho da busca precisa de um plano para quando cair. Aqui o plano é simples: sem reranker, a ordem da densa, que já é a régua.

## Decisões e próximos passos

- **Reranker escolhido para os passos seguintes: a Voyage (`mongodb/rerank-3`) lendo o artigo, sobre os 30 primeiros,** escolhida por quem estuda em 2026-12-27.
  - **Motivo:** maior recall com 2.000 e 4.000 caracteres e maior MRR; a única que ganhou da densa sem perder nenhuma pergunta; US$ 0,40 por mil perguntas.
  - **Segunda opção:** a Cohere (`rerank-5-pro`), que empata dentro do acaso e custa um pouco menos. Trocar é só mudar a configuração, sem medir de novo.
  - **Para rodar na máquina:** o `bge-reranker-v2-m3`, se um dia o produto não puder chamar um provedor. Ele pede GPU para ter tempo de produto.
- **Gatilho para revisitar o reranker** (qualquer um deles):
  - a busca mudar e o recall@30 deixar de ser 1,000: aí os 50 candidatos voltam a fazer sentido;
  - o conjunto crescer a ponto de separar a Voyage da Cohere, ou um reranker novo aparecer no catálogo;
  - o tempo do reranker passar a pesar na resposta do chat.
- **ADR:** o reranker no caminho da busca do chat é uma dependência externa nova do produto. Ele vale como revisão da ADR 0010 do produto (RAG no Postgres), com a degradação para a ordem da densa, a fazer com aprovação de quem estuda. No laboratório, nenhuma ADR nova.
- **Merecem medição depois:**
  - o reranker sobre o pgvector com HNSW, para fechar a pergunta dos gêmeos;
  - a chamada direta à Voyage, sem o OpenRouter, para a latência.
- **Próximo passo da trilha: R5, transformar a pergunta,** com a densa do pequeno→grande e a Voyage lendo o artigo fixas.
