# Resultados: R5, transformar a pergunta

- **Pergunta que o experimento respondia:** transformar a pergunta com um modelo antes de buscar sobe o recall com pouco texto entregue? A pergunta é feita com e sem o reranker, e também: o que o reranker deve ler, a pergunta da pessoa ou o texto transformado? E quanto a chamada a mais custa em tempo e em dinheiro?
- **Timebox previsto / usado:** 2 sessões curtas / specify, plan e tasks em 2026-12-27, implementação em 2026-12-27 e 2026-12-28. Houve um PR por história: #637 (fundação e US1), #638 (US2) e #639 (US3), mais o do fechamento. Os opcionais não foram medidos, por decisão de quem estuda.
- **Linguagem e ferramentas:**
  - Python 3.13 via `uv`, no mesmo projeto `rag-trilha` do R0 ao R4;
  - **modelo que transforma:** `google/gemini-3.5-flash-lite`, pelo OpenRouter, via LiteLLM 1.115.0, com temperatura 0 e `reasoning: {effort: minimal}` (o provedor não deixa desligar o raciocínio). O preço é US$ 0,30 por milhão de tokens de entrada e US$ 2,50 por milhão de saída;
  - **embedding do texto transformado:** o `google/gemini-embedding-2` do R1, pelo OpenRouter, com `httpx` 0.29.0;
  - **reranker:** a Voyage (`mongodb/rerank-3`) do R4, lendo o artigo, sobre os 30 primeiros;
  - busca em NumPy 2.5.5; testes com pytest 9.2.0, `respx` 0.23.1 e modelo, embedding e reranker falsos.
- **Data de conclusão:** 2026-12-28.

## Resposta à pergunta

**Não. Nenhuma das três técnicas melhora a busca, nem com o reranker nem sem ele, e todas custam de 1,2 a 3,7 s a mais por pergunta.**

- **Com o reranker lendo a pergunta original, a transformação quase não muda nada.** A reescrita fica em 0,831, as múltiplas consultas em 0,842 e o HyDE em 0,816, contra 0,842 da configuração de hoje. O recall@30 já é 1,000 no R4: não há essencial novo para trazer aos 30, e a nota de cada par não depende de quem o trouxe.
- **Com o reranker lendo o texto transformado, a reescrita empata** (0,852, +0,010, 2 a 1, p = 1,000), as múltiplas empatam (0,835) e o HyDE perde (0,818, −0,024).
- **Sem reranker, a transformação piora a densa.** As múltiplas consultas, a aposta da hipótese, foram as piores: 0,694 contra 0,754 (−0,061, intervalo de −0,131 a +0,001). Na RRF, a pergunta original pesa um quarto da fusão, e as três versões trazem artigos vizinhos que empurram o essencial para fora dos primeiros 2.000 caracteres. O MRR cai de 0,936 para 0,856. A reescrita empata (0,757), e o HyDE cai (0,711).
- **Nenhuma pergunta caiu para a original:** o formato pedido saiu certo nas 59 perguntas, nas três técnicas.
- **O modelo escreve número de artigo de memória.** Isso aconteceu em 17 reescritas, em 18 perguntas das múltiplas e em 6 do HyDE. O único ganho grande, na `vs-08` (0 → 0,75), vem daí: a primeira versão das múltiplas foi "Art. 162, inciso II, c/c art. 261, § 9º", que são justamente os dois essenciais. O ganho é do que o modelo sabe do CTB, e não da busca.

**Escolha de quem estuda (2026-12-28):** **nenhuma transformação.** Segue a configuração do R4: o Gemini Embedding 2, o pequeno→grande, a densa e a Voyage lendo o artigo sobre os 30 primeiros, sem a chamada a mais ao modelo.

## A tabela

Rodadas contra as duas referências (a tabela completa, com todas as colunas, está em [tabela.md](tabela.md)). Recall com 2.000 caracteres, a medida principal desde o R3:

| Rodada | Reranker lê | Recall 2.000 / 4.000 | Recall@30 | MRR | nDCG@10 | Transformação p50 | Por mil perguntas (total) |
|---|---|---|---|---|---|---|---|
| densa (`192715-r2-pequeno-grande`) | — | 0,754 / 0,939 | 1,000 | 0,936 | 0,564 | — | — |
| `r5-reescrita` | — | 0,757 / 0,922 | 1,000 | 0,928 | 0,559 | 1,5 s | US$ 0,128 |
| `r5-multiplas` | — | 0,694 / 0,900 | 1,000 | 0,856 | 0,529 | 1,5 s | US$ 0,184 |
| `r5-hyde` | — | 0,711 / 0,952 | 0,986 | 0,862 | 0,552 | 1,7 s | US$ 0,299 |
| **R4 (`192715-r4-voyage-artigo`)** | **original** | **0,842 / 0,982** | **1,000** | **0,983** | **0,609** | **—** | **US$ 0,402** |
| `r5-reescrita-original` | original | 0,831 / 0,977 | 1,000 | 0,980 | 0,610 | 1,5 s | US$ 0,543 |
| `r5-multiplas-original` | original | 0,842 / 0,977 | 1,000 | 0,983 | 0,609 | 1,5 s | US$ 0,595 |
| `r5-hyde-original` | original | 0,816 / 0,963 | 0,986 | 0,979 | 0,602 | 1,7 s | US$ 0,733 |
| `r5-reescrita-transformada` | transformada | 0,852 / 0,975 | 1,000 | 0,975 | 0,607 | 1,5 s | US$ 0,574 |
| `r5-multiplas-transformada` | cada versão | 0,835 / 0,992 | 1,000 | 0,966 | 0,600 | 1,5 s | US$ 1,593 |
| `r5-hyde-transformada` | transformada | 0,818 / 0,968 | 0,986 | 0,989 | 0,604 | 1,7 s | US$ 0,856 |

**A comparação pareada, com 2.000 caracteres** (teste do sinal e bootstrap pareado, como no R3 e no R4):

| Rodada | Contra | Ganhou / perdeu / empatou | p | Diferença média [IC 95%] |
|---|---|---|---|---|
| reescrita | densa | 4 / 5 / 50 | 1,000 | +0,003 [−0,047; +0,055] |
| múltiplas | densa | 3 / 7 / 49 | 0,344 | −0,061 [−0,131; +0,001] |
| HyDE | densa | 7 / 10 / 42 | 0,629 | −0,043 [−0,139; +0,046] |
| reescrita, original | R4 | 0 / 1 / 58 | 1,000 | −0,011 [−0,034; +0,000] |
| múltiplas, original | R4 | 0 / 0 / 59 | 1,000 | +0,000 |
| HyDE, original | R4 | 0 / 3 / 56 | 0,250 | −0,025 [−0,059; +0,000] |
| reescrita, transformada | R4 | 2 / 1 / 56 | 1,000 | +0,010 [−0,020; +0,044] |
| múltiplas, transformada | R4 | 2 / 3 / 54 | 1,000 | −0,007 [−0,048; +0,032] |
| HyDE, transformada | R4 | 2 / 5 / 52 | 0,453 | −0,024 [−0,071; +0,023] |

**Por tipo, com 2.000 caracteres:**

| | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| densa | 1,000 | 0,802 | 0,583 | 0,641 | 0,750 |
| reescrita, sem reranker | 1,000 | 0,714 | 0,700 | 0,615 | 0,825 |
| múltiplas, sem reranker | 0,900 | 0,714 | 0,517 | 0,641 | 0,700 |
| HyDE, sem reranker | 0,800 | 0,807 | 0,717 | 0,590 | 0,620 |
| **R4** | 1,000 | 0,823 | 0,817 | 0,795 | 0,800 |
| reescrita, transformada | 1,000 | 0,823 | 0,800 | 0,795 | 0,875 |
| múltiplas, transformada | 1,000 | 0,823 | 0,800 | 0,718 | 0,875 |
| HyDE, transformada | 1,000 | 0,792 | 0,800 | 0,718 | 0,825 |

Sem reranker, o ganho aparece onde a hipótese esperava (várias normas: +0,117 na reescrita e +0,133 no HyDE). Mas ele vem pago com perda em outro tipo, e com 10 a 16 perguntas por tipo não se separa do acaso.

## A hipótese, item a item (SC-006)

| Item da hipótese (2026-12-27) | Número | Veredito |
|---|---|---|
| Com o reranker lendo a pergunta original, a transformação fica a menos de 0,01 de 0,842 em qualquer técnica | reescrita 0,831 (−0,011), múltiplas 0,842 (0), HyDE 0,816 (−0,025, com dois essenciais fora dos 30) | **em parte:** vale para as múltiplas e quase para a reescrita; o HyDE troca os candidatos e perde |
| Com o reranker lendo a pergunta transformada, a reescrita empata (a menos de 0,02, sem passar do acaso) e o HyDE perde de 0,02 a 0,05; as literais não sobem e podem cair | reescrita 0,852 (+0,010, p = 1,000), HyDE 0,818 (−0,024), múltiplas 0,835; literais 1,000 nas três | **confirmou-se,** e as literais não caíram |
| Sem reranker, as múltiplas consultas sobem de +0,03 a +0,06 sobre 0,754 e passam do acaso; o HyDE vem em segundo e a reescrita ganha pouco | múltiplas 0,694 (−0,061), HyDE 0,711 (−0,043), reescrita 0,757 (+0,003) | **refutada:** as múltiplas foram as piores |
| A chamada a mais custa menos de US$ 0,30 por mil perguntas e acrescenta de 1 a 2 s por pergunta (p50) | transformação e embedding de US$ 0,128 (reescrita) a US$ 0,299 (HyDE) por mil; 1,5 a 1,7 s no p50 | **confirmou-se,** com o HyDE no limite |
| Só vai para o produto se passar de +0,03 sobre a configuração de hoje e do acaso; se o ganho vier só sem reranker, vira reforço do modo degradado | nenhuma técnica passa de +0,03 nem do acaso, com ou sem reranker | **não atingido:** a transformação não vai para o produto, nem para o modo degradado |

## As três formas e as perguntas que mais mudaram

- **Por que o reranker lendo a original quase não muda:** a transformação só troca os candidatos que entram nos 30, e o recall@30 já era 1,000. Dos 2.070 pares de cada forma, de 1.312 (HyDE) a 1.700 (múltiplas) eram os mesmos do R4 e foram reaproveitados sem chamada. A nota de um par (pergunta, artigo) é a mesma, venha o artigo de onde vier.
- **Por que o HyDE perde:** o texto inventado tem a forma de um artigo da lei e puxa artigos vizinhos de forma parecida. Duas perguntas ficam com um essencial fora dos 30, e o reranker, lendo o texto inventado, põe na frente o artigo que o modelo imaginou.
- **Por que as múltiplas pesam tanto no tempo e no custo com a pergunta transformada:** o reranker lê quatro vezes (a original e as três versões), e o artigo fica com a maior nota. São 7.380 pares, contra 2.070 nas outras formas. O custo vai a US$ 1,59 por mil perguntas, e o tempo do reranker a 3,1 s.
- **As perguntas que mudaram** (pelo `posicao`). São trocas entre a 1ª e a 5ª posição, que bastam para tirar ou pôr um artigo nos 2.000 caracteres (cerca de três artigos):
  - **`vs-08`** (0 → 0,75 nas três formas transformadas): a reescrita escreve "inciso II do art. 162", e a primeira versão das múltiplas, "Art. 162, inciso II, c/c art. 261, § 9º". O modelo cita de memória os dois essenciais.
  - **`par-10`** (0,667 → 0 na reescrita e no HyDE com a original): a busca transformada troca os candidatos, e o art. 308 cai da 2ª para a 3ª posição.
  - **`vn-10` e `cc-07`** (perdem nas formas transformadas): o reranker, lendo o texto transformado, põe o segundo essencial atrás de um artigo vizinho.

## O que cada técnica pediria no produto

| | Reescrita | Múltiplas consultas | HyDE |
|---|---|---|---|
| Chamada a mais | uma ao modelo, antes da busca | uma ao modelo, e três vetores em vez de um | uma ao modelo |
| Tempo antes da busca (p50) | 1,5 s | 1,5 s, mais as quatro buscas (alguns ms) | 1,7 s |
| Tempo total a mais que o R4, com o reranker lendo a original | ≈ 1,5 s | ≈ 1,5 s | ≈ 1,7 s |
| Com o reranker lendo a transformada | ≈ 1,5 s | ≈ 3,7 s (quatro leituras do reranker) | ≈ 1,7 s |
| Custo a mais por mil perguntas | US$ 0,13 a 0,17 | US$ 0,18 a 1,19 | US$ 0,30 a 0,45 |
| Se o modelo cair | a busca segue com a pergunta original (a queda já existe no código) | a mesma | a mesma |
| Caminho em que valeria | nenhum | nenhum | nenhum |

**Para o produto, a transformação seria mais uma chamada a um modelo de linguagem no caminho de cada pergunta,** antes da busca, com 1,5 s ou mais de espera e mais um provedor para cair. Ela não pede peça ligada, mas não ganha nada que pague esse tempo. O modo degradado (reranker fora) também não ganha: sem o reranker, a transformação piora a densa.

## Custo e orçamento

| Lançamento | Custo | Fonte |
|---|---|---|
| verificação da T002 (uma chamada por técnica) | US$ 0,0004 | provedor |
| transformações e vetores da reescrita | US$ 0,0075 | provedor |
| transformações e vetores das múltiplas | US$ 0,0108 | provedor |
| transformações e vetores do HyDE | US$ 0,0176 | provedor |
| notas da Voyage, três formas com a original (com 4.629 pares reaproveitados) | US$ 0,0233 | provedor |
| notas da Voyage, três formas com a transformada (com 1.700 pares reaproveitados) | US$ 0,1433 | provedor |
| **R5** | **US$ 0,2031** | |

A estimativa pessimista das transformações contava o `max_tokens` (300) inteiro na saída e ficou de 3 a 7 vezes acima do que o provedor cobrou. A do reranker (3 caracteres por token) ficou cerca de 15% acima. O teto de `r5-multiplas` subiu de US$ 0,05 para US$ 0,08, com aprovação, porque a estimativa pessimista com as três versões vetorizadas passava dele. Cada chamada paga foi aprovada por quem estuda antes, com a estimativa. A trilha está em US$ 0,5719 de US$ 2,00.

## Critérios de sucesso

| Critério | Resultado |
|---|---|
| SC-001: as três técnicas nas 59 perguntas com essenciais, na mesma versão do corpus, nas três formas | ✅ nove rodadas obrigatórias, sem queda para a original |
| SC-002: as referências reproduzem 0,754, 0,939, 0,936 e 0,564, e 0,842, 0,982, 0,983 e 0,609 | ✅ na T005 e de novo na T019 |
| SC-003: repetir uma rodada das transformações, dos vetores e das notas dá as mesmas métricas, sem chamar modelo | ✅ as 11 rodadas repetidas na T019, todas iguais |
| SC-004: o R5 abaixo de US$ 0,50, e a trilha abaixo de US$ 2,00 | ✅ US$ 0,2031; trilha US$ 0,5719 |
| SC-005: a comparação em menos de 1 minuto | ✅ alguns segundos, a partir das rodadas guardadas |
| SC-006: o veredito de cada item da hipótese com o número | ✅ a tabela acima |
| SC-007: nenhum teste chama a rede ou carrega modelo real | ✅ 732 testes, com a rede bloqueada e a trava de import |
| SC-008: nada ligado ao fim | ✅ nenhum processo do experimento e nenhum contêiner |

## Como executar localmente

Em `experiments/python/rag-trilha`, com a chave do OpenRouter no `.env` da raiz do laboratório (só para refazer as chamadas pagas):

```bash
uv run rag-trilha transformar r5-hyde --estimar          # estimativa, sem chamar
uv run rag-trilha rodar r5-hyde --so-busca               # das transformações guardadas, sem custo
uv run rag-trilha reranquear r5-hyde-transformada --estimar
uv run rag-trilha rodar r5-hyde-transformada --so-busca  # das notas guardadas, sem custo
uv run rag-trilha comparar 2026-12-27-192715-r4-voyage-artigo 2026-12-27-201952-r5-hyde-transformada
uv run pytest -p no:cacheprovider
```

O passo a passo completo está no [quickstart](quickstart.md).

## Fontes e documentação

- Catálogo de modelos do OpenRouter (`/api/v1/models`): preço e parâmetros do `google/gemini-3.5-flash-lite`, conferidos em 2026-12-27. O raciocínio obrigatório (400 "Reasoning is mandatory") e o `effort: minimal` com 0 token de raciocínio foram conferidos na chamada real da T002 ([verificação real](verificacao-real-2026-12-27.md)).
- Catálogo de rerankers do OpenRouter (`/api/v1/rerank/models`), conferido em 2026-12-27, o mesmo do R4.
- Gao et al., *Precise Zero-Shot Dense Retrieval without Relevance Labels* (2022), o artigo do HyDE; e a fusão RRF de Cormack, Clarke e Büttcher (2009), a mesma do R3.

## O que funcionou

- **Transformar uma vez e guardar:** as três formas de cada técnica dividiram a mesma transformação e os mesmos vetores. As rodadas só leem arquivos, e repetir não custa nada.
- **Reaproveitar as notas do R4:** 6.329 pares vieram sem chamada, e só os novos foram pagos. As formas com a pergunta original custaram de US$ 0,005 a US$ 0,012 cada.
- **O custo da rodada igual ao do produto:** os pares reaproveitados entram pelo que custaram no R4. Assim, o custo por mil perguntas é o que o produto pagaria, e não o que o laboratório pagou.
- **Medir as três formas:** separou o efeito da transformação na busca do efeito no que o reranker lê.

## O que falhou ou surpreendeu

- **As múltiplas consultas foram as piores sem reranker,** quando a hipótese as dava como a melhor. A RRF dá o mesmo peso às três versões e à original, e as versões puxam vizinhos.
- **O modelo cita artigo de memória,** mesmo com o prompt do HyDE pedindo para não inventar número. É vazamento de conhecimento do modelo: no CTB ele acerta, numa norma menos citada talvez não.
- **O raciocínio do modelo não desliga:** o provedor recusa `reasoning: none`. Com `effort: minimal`, sai sem token de raciocínio.
- **A estimativa pessimista das transformações foi muito acima do real** (de 3 a 7 vezes), porque a saída real tem de 22 a 93 tokens, e não os 300 do `max_tokens`.

## Limitações

- **59 perguntas** não separam ganhos de 0,01 a 0,03 do acaso. Com 10 a 16 perguntas por tipo, o efeito por tipo também não se separa.
- **Um modelo só transforma** (o `gemini-3.5-flash-lite`), com um prompt só (`r5-v1`), fixado antes de medir. O segundo modelo (opcional T015) não foi medido. Outro modelo ou outro prompt poderiam dar outro número, mas não mudam o limite: os essenciais já estão nos 30.
- **O conjunto é do CTB,** uma lei que o modelo conhece bem. O ganho de citar artigo de memória não vale para normas que o modelo não decorou. O efeito contrário (citar errado) não apareceu aqui, mas pode aparecer.
- **O tempo do reranker nas formas com a original saiu menor** (de 640 a 805 ms), porque a chamada nova leva só os pares que faltavam. No produto, ele leria os 30 pares numa chamada só, como no R4 (≈ 884 ms). As contas de tempo acima já usam o do R4.
- **As chamadas são feitas uma a uma,** como seria no chat. Nas múltiplas, as quatro leituras do reranker poderiam ir em paralelo, mas o custo não muda.
- **Nenhum parâmetro foi ajustado olhando o conjunto:** os prompts, o k da RRF (60, o do R3) e o modelo foram fixados antes de medir.
- **O teto do R5 (US$ 0,50) não tem trava própria no código.** Ele foi garantido pelo teto de cada configuração, pela trava do orçamento da trilha (o que resta dos US$ 2,00) e pela aprovação de cada etapa paga, com a estimativa antes. A soma dos tetos das configurações dá US$ 0,53, um pouco acima do teto do passo; o gasto real ficou em US$ 0,2031.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (o modelo, o preço e o raciocínio obrigatório, o embedding e o reranker do R1 e do R4)
- [x] As condições de acesso foram verificadas (a chave do OpenRouter só no `.env` da raiz; nenhuma chave nos arquivos gravados)
- [x] O dado foi consumido ou baixado (as transformações, os vetores, as notas e as rodadas)
- [x] A estrutura dos dados foi inspecionada (o formato das respostas, o Markdown retirado no código, a queda para a original)
- [x] Os casos de erro foram testados (erro passageiro com nova tentativa, erro do pedido, teto, orçamento, formato errado, transformações incompletas, vetores mexidos, notas de outro reranker, modelo Qwen)
- [x] O resultado pode ser reproduzido (transformações, notas e rodadas versionadas; quickstart conferido em 2026-12-28, sem chamada paga)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada (nenhuma transformação vai para o produto)

## Conceito de system design exercitado

- **Teto da primeira etapa:** quando a busca já traz todos os essenciais nos candidatos e um reranker forte os ordena, mexer na consulta só pode mudar a ordem, e o reranker já faz isso melhor. O ganho de uma técnica depende do que as camadas anteriores deixaram para ela.
- **Cache por chave de conteúdo:** a nota de um par (pergunta, documento) depende só do par, da versão do modelo e do texto. Guardada com essa chave, ela vale para qualquer configuração que gere o mesmo par, e o custo de testar variantes cai.
- **Latência no caminho crítico:** uma chamada a um modelo de linguagem antes da busca soma segundos a cada pergunta, e só se paga com um ganho de qualidade que o usuário perceba.

## Decisões e próximos passos

- **Para os passos seguintes, sem transformação da pergunta,** por escolha de quem estuda em 2026-12-28.
  - **Motivo:** nenhuma técnica passa de +0,03 nem do acaso, com ou sem reranker, e todas somam de 1,5 a 3,7 s e de US$ 0,13 a US$ 1,19 por mil perguntas.
  - **Para o modo degradado** (reranker fora), também não: sem reranker, a transformação piora a densa.
- **Gatilho para revisitar a transformação** (qualquer um deles):
  - a busca deixar de trazer os essenciais nos 30 (recall@30 abaixo de 1,000), por exemplo com um corpus maior ou com várias leis;
  - as perguntas reais do chat mostrarem muita conversa (pronomes, "e no caso anterior?"), em que reescrever com o histórico é outro problema, que o R5 não mediu;
  - um modelo de transformação bem mais rápido (abaixo de 300 ms).
- **ADR:** nenhuma, nem no produto nem no laboratório. Nada muda na configuração escolhida no R4.
- **Não medidos, por decisão de quem estuda:** os opcionais T014 (o HyDE dentro das múltiplas) e T015 (a reescrita com um segundo modelo). Somar técnicas ou trocar o modelo não muda o limite que os essenciais nos 30 impõem.
- **A trilha encurtou (decisão de 2026-12-27):**
  - **R7 a seguir:** o gate de abstenção, porque o produto precisa dizer "não encontrei" quando a fonte não cobre;
  - **R6 não será medido:** o pequeno→grande do R2 já resolveu as sanções repetidas, e o recall@30 já é 1,000;
  - **R8 e R9 com S2 ficam para depois de o chat existir,** se as perguntas reais pedirem;
  - **ao fim do R7,** a nota para o produto (ADR 0012).
