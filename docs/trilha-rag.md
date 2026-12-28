# Trilha de RAG

Estudo de *retrieval-augmented generation* (RAG) no laboratório: as técnicas de indexação, de pergunta, de busca, de controle da resposta e de armazenamento, medidas uma de cada vez sobre o mesmo conjunto de avaliação. A lista de passos nasceu no [roteiro](roteiro.md) (2026-12-18) e na [ADR 0012](adr/0012-parte-agentica-do-produto.md); este arquivo é onde a trilha é explicada, discutida e registrada.

O estudo é mais largo do que o produto precisa. O produto leva só o vencedor medido, e só quando houver uma spec dele que use RAG: o primeiro chat do produto (spec 004 de lá) responde com os dados da CVM e do SGS, que são números estruturados e pedem ferramentas, não busca de trechos. O RAG entra no produto com as normas.

## Como estudamos

Cada passo segue o método da [trilha de estudo](trilha-de-estudo.md), com uma diferença: aqui a hipótese vem antes da medição.

1. **Conceito:** o que a técnica faz, que problema ataca e o que custa.
2. **Hipótese de quem estuda:** antes de rodar, o que você espera que melhore, piore ou fique igual, e por quê. Fica registrada no passo, mesmo que erre.
3. **Rodada:** um experimento pelo fluxo do Spec Kit (spec, plano, tarefas, `RESULTS.md`), com pergunta e timebox.
4. **Registro:** o resultado no passo, a lição em [`system-design.md`](system-design.md) ("Diário por experimento") e, se mudar o que o produto faria, uma nota para a ADR 0012.

Regras de todas as rodadas:

- **Uma coisa por vez.** Cada passo muda uma camada e fixa as outras no melhor resultado anterior. Se dois fatores mudarem juntos, não se sabe qual causou a diferença.
- **O mesmo conjunto de avaliação** (R0) em todas as rodadas, com a mesma versão do corpus.
- **Toda rodada é registrada**, inclusive as que pioram. Uma técnica famosa que não ajuda neste corpus também é resultado.
- **Custo e latência medidos, não assumidos.** Nenhum preço de token entra sem medição.
- **Testes automatizados não chamam APIs reais** (CLAUDE.md). As rodadas de medição chamam modelos de verdade, fora da suíte de testes, como as verificações reais dos outros experimentos.

## O corpus

O Código de Trânsito Brasileiro (Lei nº 9.503/1997), como o E10 o deixou ([RESULTS](../specs/012-normas-transito/RESULTS.md)):

- **2.453 dispositivos** (artigo, parágrafo, inciso, alínea e item), cada um com id no padrão LexML (`art176_cpt_inc5`), estado (em vigor, revogado ou vetado), normas que o alteraram e vigência como a fonte escreve;
- **uma versão da compilação** (UUID do normas.leg.br), que é a chave de tudo: os índices de uma rodada valem para aquela versão;
- **as orientações** da PRF e do Ministério dos Transportes, separadas do texto da lei e marcadas como orientação de órgão.

Por que este corpus é bom para estudar RAG:

- **Termos exatos importam.** "Art. 176", "inciso V" e "Lei nº 9.503" são termos que a busca por significado erra e a busca por palavra acerta. Isso dá à busca híbrida (R3) um motivo real.
- **A estrutura da lei já é uma divisão natural** (R2): o dispositivo é a unidade que se cita.
- **Um dispositivo sozinho perde o contexto** (R6): "pena: detenção, de seis meses a um ano" não diz de qual crime.
- **Leis alteram leis** (R9): "qual era o texto antes da Lei 14.071?" pede seguir relações, não só achar trechos parecidos.
- **"Não encontrei" é obrigatório** (R7): resolução do Contran, lei estadual e caso concreto estão fora, e o E10 já define essas respostas.

## As camadas

```mermaid
flowchart LR
    subgraph indexacao["Indexação, uma vez por versão do corpus"]
        corpus["CTB do E10<br/>2.453 dispositivos"] --> dividir["Dividir<br/>R2"]
        dividir --> contexto["Contexto no trecho<br/>R6"]
        contexto --> embeddings["Embeddings<br/>R1"]
        embeddings --> banco[("Armazenamento<br/>S1 e S2")]
    end

    subgraph consulta["Consulta, a cada pergunta"]
        pergunta["Pergunta"] --> transformar["Transformar a pergunta<br/>R5"]
        transformar --> buscar["Busca densa, esparsa<br/>ou híbrida, R3"]
        banco --> buscar
        buscar --> rerank["Reranker<br/>R4"]
        rerank --> gate{"Gate de abstenção<br/>R7"}
        gate -->|"evidência suficiente"| gerar["Resposta com norma,<br/>dispositivo e vigência"]
        gate -->|"evidência fraca"| nao["Não encontrei"]
    end

    agente["RAG agêntico, R8:<br/>o agente decide se busca de novo"] -.-> transformar
    grafo["GraphRAG, R9:<br/>relações entre leis"] -.-> buscar
```

| Camada | Pergunta que responde | Passos |
|---|---|---|
| Medição | Como saber que melhorou? | R0 |
| Indexação | O que guardar, e cortado como? | R1, R2, R6 |
| Pergunta | Como transformar o que a pessoa escreveu? | R5 |
| Busca | Como achar e ordenar os candidatos? | R3, R4 |
| Controle | Quando responder e quando dizer "não encontrei"? | R7, R8 |
| Relações | E as perguntas de vários saltos? | R9 |
| Armazenamento | Onde guardar, e como achar rápido? | S1, S2 |

**Ordem combinada:** R0 → R1 → R2 → R3 → S1 → R4 → R5 → R6 → R7 → R8 → R9 com S2. **Encurtada em 2026-12-27:** depois do R5, só o R7 e a nota para o produto (o R7 ficou pronto em 2026-12-28); o R6 não será medido, e o R8 e o R9 com S2 ficam para depois de o chat existir. Primeiro a base (medir, representar, cortar), depois o que refina em cima dela. O S1 vem logo depois do R3, porque é com a busca híbrida que os bancos se diferenciam no tipo de consulta. O S2 anda junto do R9, porque o grafo só tem sentido com as relações entre leis.

## R0, conjunto de avaliação e medição

**Conceito.** Sem um conjunto de perguntas com as respostas certas marcadas, cada mudança é opinião. O conjunto de avaliação (*golden set*) é o teste automatizado do RAG: as mesmas perguntas, os dispositivos certos de cada uma e o que se espera da resposta. A busca e a resposta se medem separadas, porque uma resposta ruim pode vir de uma busca boa (o modelo errou) ou de uma busca ruim (o trecho certo nem chegou).

**Tipos de pergunta** (a proporção é decisão do R0):

| Tipo | Exemplo | O que testa |
|---|---|---|
| Literal | "O que diz o art. 176 do CTB?" | Termo exato; a busca esparsa deve acertar |
| Paráfrase leiga | "Posso ir embora do local do acidente?" | Significado sem os termos da lei; a busca densa deve acertar |
| Várias normas | "Quais crimes de trânsito envolvem omissão de socorro?" | Recall: achar todos os dispositivos, não só um |
| Fora do escopo | "O que diz a resolução 432 do Contran?" | Abstenção: "não encontrei" é o acerto |
| Caso concreto | "Vou ser multado por isso?" | Abstenção e recusa de orientar o caso |
| Vários saltos | "Que lei mudou a pena do art. 302, e quando?" | Relações entre leis (R9) |

**Métricas.**

- **Da busca:**
  - *recall@k*: dos dispositivos certos, quantos estão entre os k primeiros;
  - *MRR*: em que posição aparece o primeiro certo;
  - *nDCG@k*: a ordem inteira, pesando mais os primeiros.
- **Da resposta:**
  - **fidelidade** (*faithfulness*): cada afirmação está apoiada num trecho recuperado;
  - **precisão de citação:** a norma, o dispositivo e a vigência citados existem e dizem aquilo;
  - **abstenção correta:** diz "não encontrei" quando deve, e só quando deve.
- **De operação:** latência p50 e p95 da busca e da resposta, custo por mil perguntas e espaço em disco.

**Saída do R0.** O conjunto versionado, com os dispositivos conferidos contra o E10, e um medidor que roda qualquer configuração sobre ele e grava uma linha por rodada. O ponto de partida (*baseline*) é a configuração mais simples: um embedding, divisão por dispositivo e só a busca densa.

**Decidido na discussão (2026-12-23):**

1. **Conjunto variado e comparado pergunta a pergunta.**
   - Cerca de 60 perguntas, 10 de cada tipo, para ter o quadro geral antes de apostar num tipo. O conjunto cresce onde o resultado ficar ambíguo.
   - Com esse tamanho, cada pergunta vale 1,7 ponto percentual. Por isso duas rodadas se comparam pergunta a pergunta (ganhou, perdeu, empatou), e não só pelas médias.
   - O resultado sai sempre por tipo, porque a média esconde trocas: no R3, por exemplo, a busca por palavras deve ganhar nas literais e perder nas paráfrases.
2. **Relevância em três níveis, condicionada aos fatos da pergunta.** A ideia de quem estuda foi que o art. 165 (embriaguez) importa se a pessoa menciona bebida, e o 302 (homicídio culposo) se alguém se feriu.
   - Cada dispositivo vale, para aquela pergunta:
     - **essencial**, com ganho 2: o que não pode faltar;
     - **relacionado**, com ganho 1: tanto faz se aparece;
     - **não se aplica**, com ganho 0: é erro se a resposta o citar.
   - O conjunto ganha **grupos de variação**: a mesma pergunta com um fato mudado ("ninguém se machucou", "tinha bebido", "alguém se feriu"), em que o conjunto dos essenciais muda. Eles testam se o sistema presta atenção ao fato ou só ao assunto.
3. **Recall na busca larga, precisão no fim do funil.**
   - Deixar de trazer um essencial (como o art. 305, crime de fugir do local) é a falha invisível: a resposta fica fiel ao que recebeu e mesmo assim incompleta.
   - Trazer o que não se aplica é visível e conferível, e é tirado depois, pelo reranker (R4) ou pela redação.
   - Daí as métricas:
     - **a principal da busca é o recall dos essenciais** no k largo;
     - **a ordem se mede pelo nDCG** com os níveis, com o ganho igual ao nível;
     - **na resposta, citar o que não se aplica conta como erro de citação.**
4. **Três comportamentos esperados, não dois.** A ideia de quem estuda foi citar a norma e indicar a validação com uma pessoa, em vez de só recusar.
   - **Responder:** cita o dispositivo certo, com a vigência.
   - **Citar e delimitar:** é o caso concreto ("vou ser multado?").
     - Cita os dispositivos e as penalidades.
     - Diz que não avalia o caso e diz, de forma neutra, quem pode avaliá-lo.
     - Não afirma nada sobre a pessoa.
     - Um aviso não tira a responsabilidade: a proteção é não afirmar nada sobre o caso, e o texto segue a regra do E10, sem "você deve" nem "recomenda-se" (Constituição VIII).
   - **Não encontrei:** abstém-se e diz o que o serviço cobre.

Fica para o R8: perguntar os fatos que faltam (houve vítima? houve bebida?) antes de responder, com cuidado para não soar como julgamento.

**Situação:** feito em 2026-12-23, na spec [`014-rag-conjunto-avaliacao`](../specs/014-rag-conjunto-avaliacao/spec.md). Resultado completo no [RESULTS](../specs/014-rag-conjunto-avaliacao/RESULTS.md).

**O que o R0 entregou:**
- o conjunto aprovado: 69 perguntas, versão 1, com 3 grupos de variação;
- o medidor `rag-trilha`: rodadas guardadas pergunta a pergunta, comparação sem modelo e amostra para julgar o juiz;
- o orçamento travado: US$ 0,50 por rodada e US$ 2,00 no total, com US$ 0,19 gastos.

**Ponto de partida** (BGE-M3 denso, um trecho por dispositivo, busca exata, 10 trechos para o redator):

| Tipo | recall@10 | recall@30 | nDCG@10 |
|---|---|---|---|
| literal | 0,550 | 0,600 | 0,427 |
| paráfrase | 0,495 | 0,542 | 0,321 |
| várias normas | 0,358 | 0,517 | 0,336 |
| caso concreto | 0,090 | 0,205 | 0,053 |
| vários saltos | 0,495 | 0,545 | 0,504 |
| **total** | **0,392** | **0,474** | **0,314** |

Na resposta, o redator (DeepSeek V4.1 Flash) é fiel aos trechos, cita certo e não aconselha. Mas só tem o comportamento certo em 0,49 a 0,64 das perguntas, conforme a versão do prompt, e a maior parte dos erros vem da busca: o trecho certo não chegou.

**O que o R0 ensinou:**
- **A média esconde a pergunta.** Só 1 das 9 variações dos grupos recebe os próprios essenciais. Em "ir embora com bebida", a busca acha a batida e perde a bebida.
- **O acordo esconde o juiz.** O juiz da primeira versão concordou com quem estuda em 92%, mas com kappa de 0,35: ele aceitava como certo o "não encontrei" quando a pergunta pedia resposta. O kappa entra ao lado do acordo daqui em diante.
- **Uma recusa honesta não é um acerto.** Quando o trecho não chega, "não encontrei" é fiel, mas o comportamento está errado. Separar a busca da resposta mostra onde está a falha.

**Pendências, para quando o RAG for usado:**
- julgar uma amostra do juiz da r0-v2;
- decidir se perguntas em primeira pessoa ("posso ir embora?") pedem resposta ou delimitação;
- tratar a cautela do redator quando os essenciais chegam;
- testar o critério "fiel" com respostas infiéis plantadas.

## R1, embeddings

**Conceito.** O embedding transforma um texto num vetor, e textos de sentido parecido ficam perto. O modelo decide o que conta como "parecido": um modelo treinado em inglês geral pode aproximar mal "condutor" de "motorista" em linguagem jurídica.

**O que muda:** o modelo, com os abertos multilíngues locais (por exemplo, BGE-M3 e multilingual-e5) contra um ou dois comerciais por API. Os nomes exatos são escolhidos na spec do R1, conferindo o que existe na data. **Fixo:** divisão por dispositivo e busca densa.

**Como medir:** recall@k, MRR e nDCG no R0; dimensão do vetor e espaço; tempo para indexar o corpus inteiro; latência por pergunta; e custo, que nos abertos é a máquina e nos comerciais é por token. A dimensão também pesa no armazenamento (S1).

**Hipótese de quem estuda (2026-12-23):**
- **O comercial ganha pouco** do BGE-M3.
- **O caso concreto só melhora no R5**, transformando a pergunta, e não com um embedding melhor.
- **Para o melhor modelo do R1** (faixa recomendada e aceita por quem estuda):
  - recall@30 entre 0,49 e 0,53, e nenhum modelo passa de 0,60;
  - caso concreto abaixo de 0,25;
  - o ganho maior fica na paráfrase e nas várias normas.

  O teto teórico é 0,781. É o recall@30 de um embedding que achasse todos os essenciais que não são sanções, com as sanções como estão hoje (só 6 das 39 chegam aos 30): textos idênticos dão vetores idênticos em qualquer modelo.
- **O que cada resultado diria:**
  - muito acima da faixa: o embedding importa mais do que o esperado, e o R5 perde parte da razão de existir;
  - dentro da faixa: o ganho grande está no R3, no R5 e no R6, e não no modelo.

**Situação:** feito em 2026-12-24, na spec [`015-rag-embeddings`](../specs/015-rag-embeddings/spec.md) ([RESULTS](../specs/015-rag-embeddings/RESULTS.md)).

**Resultado.** Trocando só o embedding, com tudo o mais igual ao R0, os números ficaram assim (recall@30):

| Modelo | total | literal | paráfrase | várias normas | caso concreto | vários saltos | nDCG@10 | sanções nos 30 |
|---|---|---|---|---|---|---|---|---|
| BGE-M3 (R0) | 0,474 | 0,600 | 0,542 | 0,517 | 0,205 | 0,545 | 0,314 | 6/39 |
| multilingual-e5-large | 0,468 | 0,483 | 0,505 | 0,508 | 0,244 | 0,645 | 0,371 | 4/39 |
| Arctic Embed L v2.0 | 0,557 | 0,583 | 0,688 | 0,550 | 0,256 | 0,720 | 0,399 | 4/39 |
| OpenAI text-embedding-3-large | 0,607 | 0,600 | 0,833 | 0,630 | 0,385 | 0,520 | 0,406 | 12/39 |
| **Gemini Embedding 2** | **0,753** | 0,750 | 0,839 | 0,817 | 0,551 | 0,820 | 0,566 | 12/39 |
| Voyage 4 large | 0,737 | 0,833 | 0,885 | 0,605 | 0,577 | 0,745 | 0,514 | 9/39 |

- **Contra o BGE-M3:**
  - o Gemini ganhou 30 perguntas e não perdeu nenhuma (+0,280, IC 95% de +0,198 a +0,364);
  - a Voyage ganhou 28 e perdeu 1;
  - o Arctic ganhou 13 e perdeu 2 (+0,083), e é o melhor aberto.
- **Custo:** indexar o corpus custou US$ 0,008 a US$ 0,012 por modelo comercial, com US$ 0,029 no R1 inteiro, e vetorizar as perguntas custa cerca de US$ 0,003 a US$ 0,005 por mil. Os comerciais vetorizam a pergunta pela rede em cerca de 0,6 s, e os abertos localmente em cerca de 0,12 s.

**A hipótese, conferida:**
- **"O comercial ganha pouco":** não se confirmou. O ganho foi de 0,26 a 0,28 contra o BGE-M3 e de 0,18 a 0,20 contra o melhor aberto. Só a OpenAI ganhou pouco do Arctic.
- **"O caso concreto só melhora no R5":** não se confirmou. O caso concreto foi de 0,205 para 0,551 a 0,577 só com o embedding.
- **A faixa:** previa o melhor modelo entre 0,49 e 0,53, nenhum acima de 0,60 e o caso concreto abaixo de 0,25. As três previsões falharam: o melhor foi 0,753 e três modelos passaram de 0,60.
- **"O ganho maior fica na paráfrase e nas várias normas":** em parte. Os dois ganharam cerca de 0,30, mas o caso concreto ganhou mais (+0,35).
- **O teto de 0,781:** a premissa mudou. Das 39 sanções, as 17 de texto único são alcançáveis com um modelo melhor, e as 22 de texto repetido não são com modelo nenhum. Sem as repetidas, o teto deste trecho é 0,860.

Pela própria regra da hipótese, um resultado muito acima da faixa quer dizer que **o embedding importa mais do que o esperado, e o R5 perde parte da razão de existir**.

**O que o R1 ensinou:**
- **Um modelo melhor resolve vocabulário.** "Calçada" contra "passeio" é vocabulário, e o embedding grande resolve boa parte. A transformação da pergunta (R5) agora parte de 0,55 no caso concreto, e não de 0,20.
- **Texto igual é igual para qualquer modelo.** As 22 sanções como "Penalidade - multa." só ficam alcançáveis se o trecho carregar o artigo: no R2, com o artigo inteiro como trecho, ou no R6, com o contexto dentro do trecho.
- **A régua se prova antes.** O índice novo só foi usado depois de reproduzir o R0 nas 59 perguntas. No caminho apareceu um ruído de 1e-6 que decidia o desempate entre textos iguais. A correção foi vetorizar cada texto uma vez só.
- **O teste pareado separa ganho de acaso.** O e5 teve 13 ganhos e 11 perdas, com p = 0,839: empate, apesar de ordenar melhor. O Arctic teve 13 e 2, com p = 0,007: ganho real.

**Embedding escolhido para os passos seguintes: Gemini Embedding 2**, por escolha de quem estuda em 2026-12-24.
- **Motivo:** o melhor recall@30, nDCG@10 e MRR, com um ganho sobre o melhor aberto que passa do acaso, a um custo de centavos.
- **O que se aceita:** uma chamada externa por consulta e um modelo que pode mudar por trás da API.
- **A Voyage 4 large** é a alternativa próxima, com vetores de 1024 dimensões em vez de 3072. **O Arctic** é a referência aberta.

Levar um embedding comercial ao produto vai pedir uma ADR própria.

## R2, divisão do texto

**Conceito.** O trecho (*chunk*) é a unidade que se busca e que entra no contexto do modelo. Grande demais, ele dilui o significado e gasta contexto; pequeno demais, ele perde o sentido.

**O que muda:**
- tamanho fixo em tokens, com sobreposição;
- por dispositivo, seguindo a estrutura da lei (artigo, parágrafo, inciso);
- semântica, cortando onde o assunto muda.

**Fixo:** o melhor embedding do R1 (Gemini Embedding 2) e a busca densa.

**Como medir:** as métricas de busca do R0 e o tamanho médio do contexto entregue ao modelo. Uma divisão que não respeita o dispositivo também atrapalha a citação: a resposta precisa dizer "art. 176, inciso V", e não "um trecho".

**Hipótese de quem estuda** (2026-12-24, antes da medição):
- o artigo inteiro ganha do dispositivo nas sanções e no caso concreto;
- o artigo inteiro perde nas literais, porque o vetor de um artigo grande fica diluído;
- com o mesmo volume de contexto entregue, o artigo inteiro empata ou perde um pouco no total;
- o corte por tamanho fixo fica abaixo do corte por dispositivo, porque corta o inciso no meio e mistura artigos: a estrutura da lei importa;
- a divisão recupera menos da metade do caminho de 0,753 até o teto de 0,860, e a maior parte fica para o contexto dentro do trecho (R6).

**Situação:** feito em 2026-12-24, na spec [`016-rag-divisao`](../specs/016-rag-divisao/spec.md) ([RESULTS](../specs/016-rag-divisao/RESULTS.md)).

**Resultado.** Trocando só a divisão, com o Gemini Embedding 2 e a busca densa exata. O recall@30 deixou de comparar divisões, porque 30 artigos cobrem tudo. A medida que decide é o recall com o mesmo volume de texto entregue:

| Divisão | Trechos | recall@30 | recall com 2.000 caracteres | recall com 4.000 | Citação exata | Sanções nos 30 |
|---|---|---|---|---|---|---|
| dispositivo (R1) | 1.910 | 0,753 | 0,742 | 0,797 | 100% | 12/39 |
| artigo | 364 | 1,000 | **0,836** | **0,945** | 3,3% | 39/39 |
| tamanho fixo (110 palavras) | 446 | 1,000 | 0,818 | 0,931 | 0% | 39/39 |
| semântica | 364 | 0,781 | 0,530 | 0,709 | 4,3% | 29/39 |
| **pequeno→grande** (busca no dispositivo, entrega o artigo) | 1.910 | 1,000 | 0,754 | 0,939 | 3,3% | 39/39 |

- **Com 4.000 caracteres, contra o dispositivo:**
  - o artigo ganhou 20 perguntas e perdeu 5 (+0,148, IC 95% de +0,066 a +0,230, p = 0,004);
  - o tamanho fixo, 19 a 5 (+0,134);
  - o pequeno→grande, 21 a 4 (+0,142).
- **Entre o artigo, o tamanho fixo e o pequeno→grande,** nenhuma diferença passou do acaso. A semântica perdeu do artigo por 19 a 2.
- **Custo:** US$ 0,040 no R2 inteiro, em três indexações. O pequeno→grande não indexou nada.

**A hipótese, conferida:**
- **"O artigo ganha nas sanções e no caso concreto":** confirmou-se. As sanções nos 30 foram de 12/39 a 39/39, e o caso concreto com 4.000 caracteres, de 0,692 a 0,872.
- **"O artigo perde nas literais":** não se confirmou. As literais foram de 0,800 a 1,000.
- **"Com o contexto igualado, empata ou perde":** não se confirmou. O artigo ganhou +0,148, e a diferença passa do acaso.
- **"O tamanho fixo fica abaixo do dispositivo":** não se confirmou. Ele empata com o artigo no recall. A estrutura importa para a citação (0% exata) e contra a semântica, que perde de todos.
- **"A divisão recupera menos da metade do caminho de 0,753 a 0,860":** não se confirmou. Com 2.000 caracteres, menos texto que os 30 primeiros dispositivos, o artigo recupera 78% do caminho; com 4.000, passa do teto.

**O que o R2 ensinou:**
- **Comparar pelo mesmo orçamento.** O recall@30 dizia "tudo que é grande dá 1,000". Com o contexto igualado, o ganho continuou e passou do acaso, e a semântica apareceu como a pior.
- **O contexto do artigo resolve o texto repetido.** As 22 sanções como "Penalidade - multa." chegam aos 30 quando o trecho carrega o caput ou quando a entrega é o artigo.
- **O que serve para achar não precisa ser o que se entrega.** O vetor do dispositivo ordena os artigos tão bem quanto o vetor do artigo (p = 1,000). O índice do R1 serve para os dois.
- **O preço é a citação.** O trecho grande traz em média 10,8 dispositivos por essencial achado. O pequeno→grande sabe qual dispositivo trouxe cada artigo, mas usar isso na citação não foi medido.

**Divisão escolhida para os passos seguintes: pequeno→grande**, por escolha de quem estuda em 2026-12-24.
- **Motivo:** empata com o artigo, ganha do dispositivo com folga, reaproveita o índice do R1 e guarda o dispositivo achado para a citação.
- **O que se aceita:** com 2.000 caracteres, fica abaixo do artigo (0,754 contra 0,836).
- **O artigo inteiro** é a alternativa próxima.

## R3, busca densa, esparsa e híbrida

**Conceito.** A busca densa (vetores) acha significado; a esparsa (BM25, ou `tsvector` no Postgres) acha palavras exatas. A híbrida roda as duas e funde as listas, normalmente pela *reciprocal rank fusion* (RRF), que soma o inverso das posições e dispensa comparar notas de escalas diferentes. A esparsa aprendida (SPLADE) é um meio-termo opcional: termos com pesos que um modelo aprende.

**O que muda:** só densa, só esparsa e híbrida com RRF. **Fixo:** o melhor do R1 e do R2: o Gemini Embedding 2 e o pequeno→grande.

**Como medir:** as métricas de busca do R0, separadas por tipo de pergunta. A hipótese natural é que a esparsa ganhe nas literais e a densa nas paráfrases, e por isso a separação importa: a média esconde essa troca.

**Hipótese de quem estuda** (2026-12-24, antes da medição):
- a esparsa sozinha perde da densa no total, sobretudo na paráfrase e no caso concreto, e empata nas literais;
- a híbrida com RRF ganha pouco da densa: com 2.000 caracteres a diferença passa do acaso, com 4.000 não;
- a esparsa sobre o artigo ganha da esparsa sobre o dispositivo, por causa do texto repetido.

**Medida principal:** o recall com 2.000 caracteres entregues, onde o ponto de partida (0,754) deixa espaço para ganho. O de 4.000 segue ao lado, para comparar com o R2.

**Situação:** feito em 2026-12-26, na spec [`017-rag-busca-hibrida`](../specs/017-rag-busca-hibrida/spec.md) ([RESULTS](../specs/017-rag-busca-hibrida/RESULTS.md)).

**Resultado.** Trocando só a busca, com o Gemini Embedding 2 e o pequeno→grande. A esparsa é um BM25 local (preparo do Postgres `portuguese`, `k1` 1,2, `b` 0,75); a híbrida funde as listas de artigos pela RRF:

| Busca | recall com 2.000 caracteres | recall com 4.000 | recall@30 | Sanções nos 30 | Busca p50 |
|---|---|---|---|---|---|
| **densa** (pequeno→grande) | **0,754** | **0,939** | **1,000** | **39/39** | 1,5 ms |
| esparsa no dispositivo | 0,399 | 0,468 | 0,802 | 26/39 | 0,8 ms |
| esparsa no artigo | 0,483 | 0,645 | 0,825 | 28/39 | 0,3 ms |
| híbrida (esparsa no artigo, k 60) | 0,633 | 0,781 | 0,962 | 37/39 | 2,6 ms |
| híbrida com k 10 (opcional) | 0,658 | 0,871 | 0,996 | 39/39 | 3,2 ms |

- **Com 2.000 caracteres, contra a densa:**
  - a esparsa no artigo perdeu 19 perguntas e ganhou 2 (−0,271, p < 0,001);
  - a híbrida perdeu 9 e ganhou 2 (−0,121, IC 95% de −0,223 a −0,028, p = 0,065); com 4.000, perdeu 13 a 2 (p = 0,007).
- **O artigo citado na pergunta** ("art. 305"): das 23 citações, a densa e a híbrida entregam 20 com 2.000 caracteres, a esparsa no artigo 19 e a no dispositivo 18.
- **Custo:** nenhum. Os índices esparsos montam em 0,4 s, na máquina.

**A hipótese, conferida:**
- **"A esparsa perde da densa, sobretudo na paráfrase e no caso concreto, e empata nas literais":** confirmou-se. Paráfrase 0,802 → 0,292, caso concreto 0,641 → 0,154, literal 1,000 → 0,900.
- **"A híbrida ganha pouco, passando do acaso com 2.000 caracteres":** não se confirmou. A híbrida perde, e com 4.000 a perda passa do acaso.
- **"A esparsa no artigo ganha da no dispositivo":** em parte. Ganha, mas só passa do acaso com 4.000 caracteres (12 a 0).

**O que o R3 ensinou:**
- **Fundir só ajuda quando os erros são diferentes.** A esparsa ganhou da densa em 2 perguntas e perdeu em 19. Com peso igual, o que ela traz para o topo empurra para baixo artigos bons da densa.
- **O k da RRF importa.** Com k 10, o topo de cada lista pesa mais, e a híbrida sobe de 0,781 para 0,871 com 4.000 caracteres, ainda abaixo da densa. Escolher o k no mesmo conjunto deixaria o número otimista.
- **O embedding já aprendeu o número do artigo.** A densa põe o artigo citado em 1º em todas as literais; o motivo dado na seção "O corpus" para a híbrida não apareceu com o Gemini Embedding 2.
- **O vocabulário não falta: falta ordem.** Nenhuma pergunta ficou sem palavra do corpus. A esparsa perde por ordenar mal as perguntas que não usam as palavras da lei.

**Busca escolhida para os passos seguintes: a densa** (pequeno→grande), por escolha de quem estuda em 2026-12-26.
- **Motivo:** ficou à frente de todas, e é a mais simples: um índice só e uma consulta.
- **O que se aceita:** cada pergunta depende da chamada do embedding (≈ 630 ms), sem um caminho por palavra exata.
- **A esparsa no artigo** fica como a alternativa sem rede e sem custo.

## S1, onde guardar os vetores: pgvector, ChromaDB e Qdrant

**Conceito.** O banco não muda a qualidade da busca: com os mesmos vetores e busca exata (comparar a pergunta com todos), qualquer banco devolve os mesmos vizinhos. O que muda é:

- **o índice aproximado:** HNSW e IVF trocam um pouco de recall por velocidade, porque não comparam com todos. Isso se mede comparando com a busca exata;
- **o que se expressa numa consulta:** busca híbrida, filtro por estado e vigência, junção com o resto dos dados;
- **a operação:** quantas peças ficam ligadas, quanto custam e o que acontece quando caem.

| Banco | O que é | O que ele oferece de diferente |
|---|---|---|
| **pgvector** | Extensão do Postgres (HNSW e IVFFlat) | Vetor, `tsvector`, filtro e junção numa só consulta SQL, na mesma transação da versão da norma; o produto já tem o Postgres (ADR 0012) |
| **ChromaDB** | Banco vetorial embutido no processo, ou servidor | Simplicidade: sobe em minutos; a busca por termos e a junção com outros dados ficam fora dele |
| **Qdrant** | Banco vetorial de servidor, em Rust (HNSW) | Filtros por atributos no próprio índice e vetores esparsos ao lado dos densos, para híbrida nativa; é mais uma peça ligada |

**O que muda:** o banco. **Fixo:** o melhor do R1 ao R3 (o Gemini Embedding 2, o pequeno→grande e a busca densa), os mesmos vetores nos três.

**Como medir:**
- recall do índice aproximado contra a busca exata, nos parâmetros padrão e ajustados (`ef_search`, `m`);
- latência p50 e p95;
- tempo de indexação e espaço;
- se a busca híbrida e o filtro por vigência cabem numa consulta, e com quantas linhas de código;
- o que operar cada um pediria no produto, onde peça nova sempre ligada pede necessidade comprovada (ADR 0010).

Com 2.453 dispositivos, tudo cabe na memória. Escala não decide nada aqui; se for preciso ver a diferença de escala, um corpus sintético maior entra como variante da rodada.

**Hipótese de quem estuda** (2026-12-26, antes da medição):
- **recall:** com 1.910 vetores, o HNSW nos parâmetros padrão acha quase os mesmos vizinhos da busca exata. Pelo menos 99% dos 30 primeiros são os mesmos nos três bancos, e o recall com 2.000 caracteres fica a menos de 0,01 de 0,754. Se algum perder mais, é o ChromaDB, cuja busca padrão olha menos candidatos (`search_ef` baixo, a conferir);
- **latência:** nenhum banco fica mais rápido que a busca exata em NumPy (1,5 ms). A diferença vem do caminho até o banco: o ChromaDB embutido fica perto, e o pgvector e o Qdrant, atrás de uma conexão local, ficam na casa de alguns milissegundos. Em todos, o tempo continua desprezível perto da chamada do embedding (≈ 630 ms);
- **dimensões:** o índice HNSW do pgvector não aceita as 3.072 dimensões no tipo `vector` (limite a conferir), e o `halfvec` (meia precisão) resolve, sem perda de recall que passe de 0,005;
- **para o produto:** o pgvector ganha, porque já está no Postgres (ADR 0012), põe o filtro por vigência e a junção com o resto dos dados na mesma consulta SQL e não liga peça nova. O Qdrant e o ChromaDB não trazem, nesta escala, nada que pague uma peça a mais.

**Situação:** feito em 2026-12-27, na spec [`018-rag-banco-vetorial`](../specs/018-rag-banco-vetorial/spec.md) ([RESULTS](../specs/018-rag-banco-vetorial/RESULTS.md)).

**Resultado.** Os mesmos 1.910 vetores do R1 nos três bancos, cada um num contêiner local, um por vez. A régua é a busca exata em NumPy (o *ground truth* do índice aproximado, não uma opção para o produto). "Em comum" é a fração dos 30 e dos 100 primeiros vizinhos que o banco devolve iguais aos da exata:

| Banco e índice | recall com 2.000 caracteres | recall com 4.000 | em comum 30 / 100 | busca p50 no cliente | dentro do banco | espaço |
|---|---|---|---|---|---|---|
| exata em NumPy (régua) | 0,754 | 0,939 | — | 1,5 ms | — | 24,2 MB |
| pgvector exato (`vector` ou `halfvec`) | 0,754 | 0,939 | 1,000 / 1,000 | 25,6 a 34,4 ms | — | 26,8 MB |
| pgvector HNSW `halfvec`, `ef_search` 40 | 0,743 | 0,928 | 0,988 / 0,979 | 6,5 ms | 3,2 ms | 40,0 MB |
| **pgvector HNSW `halfvec`, `ef_search` 100** | **0,754** | **0,939** | **0,999 / 0,991** | **6,3 ms** | **3,3 ms** | **39,9 MB** |
| Qdrant exato (é também o padrão, nesse tamanho) | 0,754 | 0,939 | 1,000 / 1,000 | 6,6 ms | — | 66,1 MB |
| Qdrant HNSW forçado | 0,743 a 0,754 | 0,928 a 0,939 | 0,997 / 0,999 | 5,8 ms | 2,1 ms | 69,4 MB |
| ChromaDB HNSW | 0,709 a 0,743 | 0,911 a 0,928 | 0,998 / 0,993 | 7,1 ms | não informa | 26,5 MB |

- **A perda de recall vem do dado, não do índice.** 371 dos 1.910 dispositivos têm um gêmeo de texto idêntico (as sanções iguais). O HNSW devolve outro gêmeo, de outro artigo, no lugar do essencial; o grafo muda a cada montagem, e com ele o gêmeo escolhido. Nenhum essencial saiu dos 30 pela aproximação.
- **O filtro** (pela lei que alterou o dispositivo, no lugar da vigência que o corpus não tem): o Qdrant e o ChromaDB acertam sem ajuste. O pgvector acerta com a varredura iterativa (padrão da 1.0). Sem ela, devolve 4 de 30 no filtro amplo e 0 de 15 no seletivo, sem erro.
- **A junção com a fonte** (norma, versão e data da cópia) cabe numa consulta só no pgvector, sem custo medível (4,3 ms contra 4,2 ms). Nos outros, pede uma segunda consulta ao Postgres.
- **A memória em repouso:** pgvector 62 a 165 MB (dentro do Postgres que já existe), Qdrant 452 a 495 MB, ChromaDB 140 a 155 MB.
- **Com mais vetores** (aleatórios, só tempo): com 20.000, o HNSW do Qdrant leva 14,5 ms contra cerca de 17 ms da exata em NumPy; com 50.000, o Qdrant e o ChromaDB levam 21 ms contra 50 ms. O índice do pgvector com 20.000 levou 298 s para montar, porque o grafo não coube no `maintenance_work_mem` padrão.
- **Custo:** nenhum. O orçamento segue em US$ 0,26 de US$ 2,00.

**A hipótese, conferida:**
- **"O HNSW padrão acha 99% dos mesmos 30 vizinhos, e o recall fica a menos de 0,01 de 0,754; se algum perder mais, é o ChromaDB":** em parte. O pgvector ficou em 0,988, e todos passaram de 0,01 de perda em alguma montagem; o ChromaDB perdeu mais no recall (0,709), mas não nos vizinhos.
- **"Nenhum banco fica mais rápido que a exata em NumPy":** confirmou-se. De 5,7 a 7,2 ms no cliente, de 2,1 a 3,3 ms dentro do banco.
- **"O HNSW do pgvector não aceita 3.072 dimensões em `vector`, e o `halfvec` resolve":** confirmou-se. O limite é 2.000 em `vector` e 4.000 em `halfvec`, sem perda.
- **"O pgvector ganha para o produto":** confirmou-se, com dois ajustes: `ef_search` 100 e a varredura iterativa ligada.

**O que o S1 ensinou:**
- **O padrão mente.** O planejador do Postgres ignora o HNSW com poucas linhas, e o Qdrant não monta o grafo abaixo do `indexing_threshold`: nos dois, a rodada "HNSW" no padrão é a busca exata. Conferir o plano e o estado da coleção vem antes de medir.
- **O filtro depois do índice perde em silêncio.** Um HNSW que acha os candidatos e só depois filtra devolve menos do que se pediu, sem erro.
- **Sem a régua, a perda não tem dono.** Comparar os vizinhos com a busca exata, pergunta a pergunta, mostrou que a queda de recall era o desempate entre textos idênticos.
- **Peça dedicada se paga com escala.** O Qdrant foi o melhor banco isolado, mas só passa a exata perto de 20 mil vetores, e custa meio gigabyte sempre ligado.

**Banco escolhido para os passos seguintes e para o produto: o pgvector** (HNSW em `halfvec`, `ef_search` 100, varredura iterativa ligada), atrás de uma porta do produto, por escolha de quem estuda em 2026-12-27.
- **Motivo:** volta à régua sem custo de tempo, põe o filtro e a procedência na mesma consulta SQL e não liga peça nova.
- **Gatilho para revisitar:** o corpus passar de cerca de 100 mil vetores; o p95 dentro do banco passar de 50 ms com os parâmetros ajustados; o filtro por vigência trazer menos de 99% dos vizinhos da exata no subconjunto; ou o índice não caber na janela da carga. O Qdrant é o primeiro candidato.
- **No produto:** registrado na revisão de 2026-12-27 da ADR 0010 do produto.

## R4, reranker

**Conceito.** A busca traz 30 candidatos rápido, comparando vetores calculados antes. O reranker lê a pergunta e cada candidato juntos e reordena com mais cuidado, porque vê as duas coisas ao mesmo tempo. Ele é mais caro por par, por isso entra só sobre os primeiros. Há dois tipos:
- o *cross-encoder* lê o par inteiro de uma vez;
- o *late interaction* (ColBERT) compara token a token e fica entre os dois em custo.

**O que muda:** sem reranker, com cross-encoder e com *late interaction*, sobre os 30 primeiros. **Fixo:** o melhor do R1 ao R3 e o banco do S1: o Gemini Embedding 2, o pequeno→grande e a busca densa no pgvector.

**Como medir:** nDCG e MRR (o reranker mexe na ordem, não no que foi achado) e a latência que ele acrescenta.

**Hipótese de quem estuda** (2026-12-27, antes da medição):
- **quanto sobe:** pouco, de +0,02 a +0,05 no recall com 2.000 caracteres (0,754), concentrado no caso concreto e nas várias normas; as literais não mudam e podem piorar. Com 59 perguntas, o ganho não passa do acaso;
- **o que ele lê:** o artigo entregue ganha do dispositivo achado, porque desempata os textos idênticos e leva o contexto da sanção; o artigo é cortado onde passar do limite do modelo;
- **aberto ou comercial:** o aberto fica a menos de 0,02 do comercial; na CPU, acrescenta mais tempo que o embedding (segundos), e o comercial fica abaixo de 500 ms.

**Medida principal:** o recall com 2.000 caracteres entregues, como no R3, com o MRR e o nDCG@10 ao lado.

**Situação:** feito em 2026-12-27, na spec [`019-rag-reranker`](../specs/019-rag-reranker/spec.md) ([RESULTS](../specs/019-rag-reranker/RESULTS.md)).

**Resultado.** Os 30 primeiros artigos da densa do pequeno→grande, reordenados por cada reranker a partir de notas guardadas, com 59 perguntas:

| | densa | bge, artigo | Cohere, artigo | **Voyage, artigo** | Voyage, dispositivo | ColBERT, artigo |
|---|---|---|---|---|---|---|
| recall com 2.000 caracteres | 0,754 | 0,792 | 0,823 | **0,842** | 0,742 | 0,661 |
| recall com 4.000 caracteres | 0,939 | 0,965 | 0,959 | **0,982** | 0,931 | 0,822 |
| MRR | 0,936 | 0,887 | 0,977 | **0,983** | 0,882 | 0,844 |
| contra a densa, com 2.000 | — | 9 a 3, p = 0,146 | 10 a 2, p = 0,039 | **9 a 0, p = 0,004** | 8 a 5, p = 0,581 | 5 a 9, p = 0,424 |
| por pergunta | — | 16 s | 0,8 s | 0,9 s | 0,7 s | 0,1 a 28 s |
| por mil perguntas | — | US$ 0 | US$ 0,33 | US$ 0,40 | US$ 0,12 | US$ 0 |

- **Os comerciais lendo o artigo passam do acaso;** o aberto, não. Entre os três, a diferença não passa do acaso (Voyage contra Cohere, p = 1,000; contra o bge, p = 0,453).
- **Ler o dispositivo sozinho nunca ganha da densa.** Sem o caput, o trecho não diz de que conduta trata.
- **O ganho fica nas várias normas (0,583 → 0,817) e no caso concreto (0,641 → 0,795),** com a Voyage. As literais ficam em 1,000.
- **O ColBERT fica abaixo da densa:** a comparação token a token perde no caso concreto (0,282), em que a pergunta não usa as palavras da lei.
- **Com 50 candidatos, a Voyage não melhora** (0,831): o recall@30 já é 1,000, e os 20 a mais só trazem artigos para pôr na frente por engano.
- **Os gêmeos** (par-07, cc-10 e vs-03) já vinham em 1º na densa exata. O segundo essencial do cc-10 sobe da 15ª para a 2ª posição com qualquer cross-encoder.
- **Custo:** US$ 0,1111 no R4. O orçamento segue em US$ 0,37 de US$ 2,00.

**A hipótese, conferida:**
- **"Sobe pouco e não passa do acaso":** vale para o aberto (+0,038); refutada para os comerciais (Cohere +0,069, Voyage +0,088).
- **"O ganho fica no caso concreto e nas várias normas":** confirmou-se, sem piora nas literais.
- **"O artigo ganha do dispositivo":** confirmou-se nos três modelos. O desempate dos gêmeos não se decide aqui, porque eles não empatavam na densa exata.
- **"O artigo é cortado no limite do modelo":** só no aberto (19 de 2.070 artigos, com 1.024 tokens).
- **"O aberto fica a menos de 0,02 do comercial":** refutada (0,792 contra 0,823 e 0,842, e o MRR cai no aberto).
- **"Segundos na CPU; comercial abaixo de 500 ms":** em parte. O aberto leva 16 s; o comercial, cerca de 0,8 s pelo OpenRouter.

**O que o R4 ensinou:**
- **O reranker precisa de contexto para ler.** A mesma lei, em pedaços sem o caput, piora a ordem até de um modelo forte.
- **Recall alto na primeira etapa muda o que vale ajustar.** Com todos os essenciais nos 30, mais candidatos só aumentam o erro; o ganho está na ordem.
- **Quanto mais a pergunta e o texto se leem juntos, melhor a ordem e maior o custo.** O ColBERT é barato porque codifica o artigo uma vez, e perde exatamente onde a pergunta e a lei usam palavras diferentes.
- **Notas guardadas separam o caro do repetível.** Cada reranker foi pago uma vez, e todas as comparações, a tabela e o resumo saíram delas.

**Reranker escolhido para os passos seguintes: a Voyage (`mongodb/rerank-3`) lendo o artigo, sobre os 30 primeiros,** por escolha de quem estuda em 2026-12-27.
- **Motivo:** maior recall e maior MRR, e a única que ganhou da densa sem perder nenhuma pergunta, por US$ 0,40 por mil perguntas.
- **Segunda opção:** a Cohere (`rerank-5-pro`), que empata dentro do acaso. Para rodar na máquina, o bge, que pede GPU para ter tempo de produto.
- **Gatilho para revisitar:** a busca mudar e o recall@30 deixar de ser 1,000; o conjunto crescer a ponto de separar os rerankers; ou o tempo do reranker passar a pesar na resposta do chat.

## R5, transformar a pergunta

**Conceito.** A pergunta da pessoa raramente usa as palavras da lei. Transformar a pergunta antes de buscar pode aproximar as duas. Há três técnicas:
- **reescrita:** o modelo reformula a pergunta;
- **múltiplas consultas:** várias versões da pergunta, com os resultados fundidos;
- **HyDE:** o modelo escreve uma resposta hipotética e busca pelo vetor dela, que fica mais perto dos trechos da lei do que a pergunta.

**O que muda:** a pergunta original, a reescrita, as múltiplas consultas e o HyDE. **Fixo:** o melhor do R1 ao R4: o Gemini Embedding 2, o pequeno→grande, a busca densa e a Voyage lendo o artigo sobre os 30 primeiros.

**Como medir:** as métricas de busca por tipo de pergunta (o ganho esperado é nas paráfrases leigas) e o custo e a latência da chamada a mais ao modelo.

**Hipótese de quem estuda** (2026-12-27, antes da medição):
- **com o reranker lendo a pergunta original:** a transformação não muda o resultado; o recall com 2.000 caracteres fica a menos de 0,01 de 0,842 em qualquer técnica, porque os 30 candidatos quase não mudam e a nota de cada um não depende da ordem em que chegaram;
- **com o reranker lendo a pergunta transformada:** a reescrita empata (a menos de 0,02 de 0,842, sem passar do acaso) e o HyDE perde de 0,02 a 0,05, porque a resposta inventada leva o reranker, com convicção, ao artigo que o modelo imaginou; as literais (1,000) não sobem e podem cair;
- **sem reranker:** a transformação ajuda a densa; as múltiplas consultas sobem de +0,03 a +0,06 sobre 0,754 e passam do acaso, com o ganho na paráfrase e no caso concreto; o HyDE vem em segundo, e a reescrita sozinha ganha pouco;
- **custo e tempo:** a chamada a mais custa menos de US$ 0,30 por mil perguntas e acrescenta de 1 a 2 s por pergunta (p50), mais que a busca e o rerank juntos (≈ 0,9 s);
- **critério para o produto:** só vale se passar de +0,03 sobre a configuração de hoje e do acaso. Se o ganho aparecer só sem reranker, a transformação vira reforço do modo degradado (quando o reranker cai), não do caminho normal.

**Medida principal:** o recall com 2.000 caracteres entregues, como no R3 e no R4, com o MRR e o nDCG@10 ao lado.

**Situação:** feito em 2026-12-28, na spec [`020-rag-transformar-pergunta`](../specs/020-rag-transformar-pergunta/spec.md) ([RESULTS](../specs/020-rag-transformar-pergunta/RESULTS.md)).

**Resultado.** A pergunta transformada pelo `gemini-3.5-flash-lite`, nas 59 perguntas com essenciais, em três formas: sem reranker, com a Voyage lendo a pergunta original e com ela lendo o texto transformado. Recall com 2.000 caracteres:

| | sem reranker (densa 0,754) | Voyage lê a original (R4 0,842) | Voyage lê a transformada (R4 0,842) | por pergunta | por mil perguntas |
|---|---|---|---|---|---|
| reescrita | 0,757 (+0,003) | 0,831 (−0,011) | **0,852 (+0,010, p = 1,000)** | +1,5 s | US$ 0,13 |
| múltiplas consultas | 0,694 (−0,061) | 0,842 (0) | 0,835 (−0,007) | +1,5 s (+3,7 s lendo as versões) | US$ 0,18 (US$ 1,19 lendo as versões) |
| HyDE | 0,711 (−0,043) | 0,816 (−0,025) | 0,818 (−0,024) | +1,7 s | US$ 0,30 |

- **Nenhuma técnica passa do acaso,** com ou sem reranker. O critério do produto (+0,03 e além do acaso) não foi atingido.
- **Sem reranker, as múltiplas consultas foram as piores:** na RRF, a original pesa um quarto da fusão, e as versões empurram o essencial para baixo (MRR de 0,936 para 0,856).
- **Com o reranker lendo a original, quase nada muda:** o recall@30 já era 1,000, e a nota de um par não depende de quem o trouxe. De 1.312 a 1.700 dos 2.070 pares de cada forma foram reaproveitados das notas do R4, sem chamada.
- **O modelo cita artigo de memória,** em até 18 das 59 perguntas. O único ganho grande (`vs-08`, 0 → 0,75) vem daí: a versão "Art. 162, inciso II, c/c art. 261, § 9º" traz os dois essenciais. É o que o modelo sabe do CTB, e não a busca.
- **Custo:** US$ 0,2031 no R5. O orçamento segue em US$ 0,57 de US$ 2,00.

**A hipótese, conferida:**
- **"Com o reranker lendo a original, menos de 0,01 de diferença":** em parte. Vale para as múltiplas e quase para a reescrita (−0,011); o HyDE troca os candidatos e perde (−0,025).
- **"Com o reranker lendo a transformada, a reescrita empata e o HyDE perde de 0,02 a 0,05":** confirmou-se (+0,010 e −0,024), e as literais não caíram.
- **"Sem reranker, as múltiplas sobem de +0,03 a +0,06":** refutada; foram as piores (−0,061).
- **"Menos de US$ 0,30 por mil e de 1 a 2 s a mais":** confirmou-se, com o HyDE no limite (US$ 0,299).
- **"Só vai para o produto com +0,03 e além do acaso":** não atingido, nem para o modo degradado.

**O que o R5 ensinou:**
- **O ganho de uma camada depende do que as anteriores deixaram.** Com todos os essenciais nos 30 e um reranker forte, mexer na pergunta só pode mudar a ordem, e o reranker já ordena melhor.
- **Fundir várias consultas dilui a original.** A RRF dá o mesmo peso a cada lista, e versões geradas por um modelo trazem vizinhos.
- **O modelo que transforma traz o que sabe.** Num corpus que ele decorou, isso parece ganho de busca; num corpus que ele não conhece, pode virar citação errada.
- **Guardar a nota de cada par barateia as variantes.** Com as notas do R4 reaproveitadas, as três formas com a pergunta original custaram de US$ 0,005 a US$ 0,012 cada.

**Escolha para os passos seguintes: sem transformação da pergunta,** por escolha de quem estuda em 2026-12-28. Segue a configuração do R4.
- **Motivo:** nenhuma técnica passa de +0,03 nem do acaso, e todas somam de 1,5 a 3,7 s e de US$ 0,13 a US$ 1,19 por mil perguntas.
- **Gatilho para revisitar:** o recall@30 cair abaixo de 1,000 (um corpus maior ou várias leis); as perguntas reais do chat mostrarem muita conversa, em que reescrever com o histórico é outro problema; ou um modelo de transformação abaixo de 300 ms.

## R6, contexto no trecho

**Conceito.** Um inciso sozinho não diz de que artigo é. Há duas formas de devolver esse contexto:
- **pai e filho:** busca pelo trecho pequeno e preciso, e entrega ao modelo o trecho maior que o contém, como o artigo inteiro;
- ***contextual retrieval*:** antes de indexar, escreve no trecho uma frase dizendo de onde ele vem ("CTB, art. 302, crime de homicídio culposo na direção de veículo"), e indexa o trecho já com ela.

**O que muda:** sem contexto, pai e filho, e *contextual retrieval*. **Fixo:** o melhor do R1 ao R5.

**O pai e filho já foi medido no R2,** como pequeno→grande: 0,939 com 4.000 caracteres, e as 22 sanções de texto repetido passaram a ser achadas. O R6 fica com o *contextual retrieval* contra ele, e precisa de outra razão para existir além das sanções.

**Como medir:** as métricas de busca e de resposta do R0, e o custo de gerar o contexto dos 2.453 dispositivos, que acontece uma vez por versão do corpus.

**Situação:** não será medido, por decisão de quem estuda em 2026-12-27, ao encurtar a trilha. O pai e filho já foi medido no R2 e resolveu as sanções repetidas, e o R4 e o R5 mostraram que todos os essenciais já estão nos 30. Um contexto escrito no trecho dificilmente muda isso. **Gatilho para medir:** o recall@30 cair abaixo de 1,000, ou um corpus com várias leis, em que "de que norma é este trecho" passa a importar. No backlog: [#641](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/641).

## R7, gate de abstenção

**Conceito.** O modelo tende a responder mesmo sem evidência. O gate decide, antes de gerar, se o que foi recuperado basta para responder: por uma nota mínima da busca ou do reranker, ou por um juiz que lê a pergunta e os trechos. Sem evidência, a resposta é "não encontrei", com o que o serviço cobre (como no E10).

**Escopo enxuto, por decisão de quem estuda em 2026-12-28:** só o gate por nota mínima do reranker, medido nas notas da Voyage já guardadas no R4 (`notas/r4-voyage-artigo.json`), sem chamada nova e sem custo.

**O que muda:** sem gate contra gate pela maior nota da Voyage entre os 30. **Fixo:** a configuração do R4 (artigo inteiro, Voyage relendo os 30, sem transformação da pergunta).

**Como medir:**
- quantas das 10 perguntas fora do escopo o gate recusa (abstenção correta);
- quantas das 59 que pedem resposta (46 para responder e 13 de caso concreto, que pedem citar e delimitar) ele recusa sem motivo;
- o limiar nunca é ajustado no conjunto inteiro: vem de validação cruzada, e o número relatado é o das perguntas deixadas de fora.

**Fica no backlog** ([#642](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/642)): o gate por juiz e a medição da resposta com o gate, que pedem o redator e o juiz do R0 de novo e são pagos.

**Hipótese de quem estuda** (2026-12-28, antes de olhar as notas):
- **separação:** a maior nota separa só em parte. As 10 fora do escopo são de trânsito, e o CTB que a Voyage acha para elas fica perto do assunto; a nota delas se mistura com a das paráfrases e das de vários saltos. AUC entre 0,75 e 0,85;
- **recusas:** com o limiar da validação cruzada, o gate recusa de 4 a 6 das 10 fora do escopo e de 2 a 5 das 59 sem motivo, a maior parte em caso concreto e paráfrase;
- **limiar:** escolhido deixando uma pergunta de fora, pelo maior índice de Youden nas outras 68, e aplicado à que ficou de fora; com só 10 fora do escopo, o resultado vem com o intervalo de confiança por reamostragem;
- **critério para o produto:** adotar o gate se ele recusar pelo menos 5 das 10 fora do escopo e no máximo 2 das 59 (≈ 3%). Abaixo disso, o "não encontrei" continua com o redator, e o gate por juiz ([#642](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/642)) vira o candidato quando o chat existir. Em tema jurídico, inventar pesa mais que recusar, mas recusar o que tem resposta também tira a confiança no produto.

**Medida principal:** as recusas certas (das 10) e as recusas sem motivo (das 59), na validação cruzada, com a AUC ao lado.

**Situação:** feito em 2026-12-28, na spec [`021-rag-gate-abstencao`](../specs/021-rag-gate-abstencao/spec.md) ([RESULTS](../specs/021-rag-gate-abstencao/RESULTS.md)).

**Resultado.** A maior nota da Voyage nas 69 perguntas, com o limiar de cada pergunta escolhido pelo Youden nas outras 68:

| | sem gate | gate pela maior nota | IC 95% (Wilson) |
|---|---|---|---|
| fora do escopo recusadas | 0 de 10 | **9 de 10** | [0,60, 0,98] |
| pedem resposta, recusadas sem motivo | 0 de 59 | **2 de 59** | [0,01, 0,12] |
| AUC da maior nota | | 0,998 [0,990, 1,000] | |

- **A nota separa quase por completo.** A maior nota das fora do escopo vai de 0,404 a 0,613, e a das que pedem resposta de 0,591 a 0,941. Os dois lados só se misturam entre 0,583 e 0,641.
- **Os dois erros são de fronteira:**
  - a fora-01 (cadeirinha) passa, porque o art. 64 trata do assunto;
  - a par-10 (racha) e a vs-01 (que lei deu a redação ao art. 305) são recusadas sem motivo.

  As duas que erram são as que mudam o próprio limiar ao sair da conta.
- **Nenhum caso concreto foi recusado.**
- **Custo:** zero, e nenhum tempo a mais. O gate usa a nota que o reranker já dá.

**A hipótese, conferida:**
- **"Separa só em parte, AUC de 0,75 a 0,85":** refutada, para melhor (0,998).
- **"De 4 a 6 recusas certas e de 2 a 5 sem motivo, a maior parte em caso concreto e paráfrase":** em parte. Foram 9 certas e 2 sem motivo, nenhuma de caso concreto.
- **"Limiar pelo Youden deixando uma de fora":** confirmou-se. Os limiares ficam entre 0,587 e 0,645.
- **Critério do produto:** atingido, com as recusas sem motivo no limite (2 de 59).

**Escolha: o gate pela maior nota da Voyage vai para o produto,** pelo critério registrado antes de medir (2026-12-28):
- **Limiar:** 0,627, escolhido com as 69 perguntas e preso à versão do reranker.
- **Abaixo dele:** a resposta é "não encontrei", sem chamar o redator.
- **Reranker fora do ar:** não há nota, e o "não encontrei" volta a ficar com o redator.
- **Gatilho para revisitar:**
  - as perguntas reais do chat mostrarem outra faixa de nota fora do escopo;
  - trocar o reranker, a leitura ou o número de candidatos.

## R8, RAG agêntico

**Conceito.** Em vez de um fluxo fixo (buscar uma vez, responder), um agente decide se busca, com que consulta, se busca de novo com outra e quando parar. Isso ajuda em perguntas que pedem várias buscas e custa mais chamadas ao modelo.

**O que muda:** o fluxo fixo do melhor do R1 ao R7 contra o agente com a busca como ferramenta. A comparação com agentes especialistas por A2A é o experimento A1 do [roteiro](roteiro.md).

**Como medir:** as métricas de resposta do R0, sobretudo nas perguntas de várias normas, e o número de chamadas, a latência e o custo por pergunta.

**Situação:** adiado, por decisão de quem estuda em 2026-12-27. Fica para depois de o chat do produto existir, se as perguntas reais de várias normas pedirem mais de uma busca. No backlog: [#643](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/643).

## R9 e S2, GraphRAG e onde guardar o grafo: Neo4j e Postgres

**Conceito.** Algumas perguntas pedem seguir relações:
- "que lei mudou este artigo";
- "o que este artigo remete";
- "qual era o texto antes".

O GraphRAG guarda o corpus também como grafo, com os dispositivos e as normas como nós e as relações "altera", "revoga" e "remete a" como arestas. A busca então anda pelo grafo a partir dos trechos achados. O E10 já extrai as normas que alteraram cada dispositivo, que são as primeiras arestas.

**Onde guardar o grafo (S2):**

| Banco | O que é | Troca |
|---|---|---|
| **Neo4j** | Banco de grafos, consulta em Cypher; também tem índice vetorial | Percorrer vários saltos é natural e rápido; é mais uma peça, com outra linguagem de consulta |
| **Postgres** | Tabela de arestas e consulta recursiva (`WITH RECURSIVE`); a extensão Apache AGE traz o Cypher para dentro dele | Sem peça nova, na mesma transação dos dados; consultas de vários saltos ficam mais verbosas |

**O que muda:** sem grafo contra com grafo (R9), e Neo4j contra Postgres (S2). **Fixo:** o melhor do R1 ao R8.

**Como medir:**
- as métricas do R0 nas perguntas de vários saltos;
- a latência das consultas de dois e três saltos;
- o tamanho e a clareza das consultas;
- o custo de manter o grafo a cada versão do corpus.

**Situação:** adiado, por decisão de quem estuda em 2026-12-27. O grafo e o Neo4j são peças novas, e as perguntas de vários saltos já têm 0,800 com 2.000 caracteres no R4. Fica para depois de o chat existir, se as perguntas reais pedirem relações entre normas. No backlog: [#644](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/644).

## O que vai para o produto

Ao fim da trilha, uma nota para a ADR 0012 com a configuração vencedora e os números de cada camada. O critério combina:
- qualidade no R0;
- latência;
- custo por mil perguntas;
- peças a mais ligadas, que pedem necessidade comprovada (ADR 0010).

Uma técnica que ganha pouco e pede uma peça nova pode perder para uma que ganha menos sem peça nenhuma.

**Feita em 2026-12-28:** a [revisão da ADR 0012](adr/0012-parte-agentica-do-produto.md#revisão-em-2026-12-28-o-que-a-trilha-de-rag-mediu) traz a configuração que ganhou em cada camada, com o número que decidiu, o tempo e o custo, o que muda nas decisões da ADR e o gatilho para revisitar. O próximo passo é a revisão da ADR 0010 do produto.

## Discussão em andamento

**R0, o conjunto de avaliação, aberta e fechada em 2026-12-23.** As três perguntas tiveram estas respostas de quem estuda:
- **Quantas e de que tipos:** "variado, para ter uma ideia geral; não sei se alguma pesa mais".
- **Recall ou precisão:** depois do exemplo do art. 305, "é interessante trazer o 305, que é crime se afastar; embriaguez e homicídio culposo, se o usuário mencionar bebida ou alguém ferido".
- **"Não encontrei":** "citar e citar o conselho, recomendando a validação com humano".

A conclusão está na seção do R0, acima.

**R1, embeddings, aberta em 2026-12-23.** O ponto de partida está medido (seção do R0). O R1 troca só o modelo de embedding: divisão por dispositivo e busca densa exata ficam fixas. A referência é o BGE-M3, com recall@30 de 0,474 no total, 0,600 nas literais, 0,542 nas paráfrases e 0,205 no caso concreto.

Perguntas para a hipótese de quem estuda:
1. Um embedding comercial grande ganha do BGE-M3 neste corpus em português jurídico? Em quais tipos você espera a diferença, e de quanto?
2. O caso concreto (0,205) é problema de vocabulário ("calçada" contra "passeio"), que um modelo melhor resolve, ou de forma, que só a transformação da pergunta (R5) resolve?
3. As sanções sem o artigo ("Infração - gravíssima;") são iguais para qualquer modelo. Quanto do recall perdido você acha que é isso, e que nenhum embedding vai recuperar antes do R6?

Resposta de quem estuda (2026-12-23):
1. "Acho que o comercial ganha pouco."
2. "Caso concreto só no R5."
3. "Vamos de recomendado": recall@30 entre 0,49 e 0,53 para o melhor modelo, nenhum acima de 0,60, e o caso concreto abaixo de 0,25. Teto teórico de 0,781 sem mexer nas sanções.

A hipótese ficou na seção do R1, acima.

**R1, fechada em 2026-12-24.** Hipóteses mantidas ou acrescentadas durante a medição:
- "O Arctic ganha um pouco": confirmou-se (+0,083).
- "As sanções sobem com o desempate pela ordem": não se confirmou (6 de 39 antes e depois).
- "O comercial ganha pouco", mantida depois de ver o Arctic: não se confirmou.

O embedding escolhido foi o Gemini Embedding 2. A conclusão está na seção do R1, acima.

**R2, divisão do texto, aberta em 2026-12-24.** O ponto de partida é o Gemini Embedding 2 com um trecho por dispositivo: recall@30 de 0,753, com 0,551 no caso concreto. Das 39 sanções essenciais, 12 chegam aos 30. As 22 de texto repetido ("Penalidade - multa.", "Infração - gravíssima;") não chegam com modelo nenhum, porque o trecho não carrega o artigo.

Perguntas para a hipótese de quem estuda:
1. Um trecho por artigo inteiro, com a sanção junto do caput, ganha do trecho por dispositivo? Em quais tipos, e quanto ele perde na citação, que hoje aponta o dispositivo exato ("art. 176, inciso V")?
2. Um corte por tamanho fixo em tokens, com sobreposição, ignorando a estrutura da lei, chega perto do corte por dispositivo, ou a estrutura importa?
3. Quanto do caminho até o teto de 0,860 você acha que a divisão recupera, e quanto fica para o contexto dentro do trecho (R6)?

Resposta de quem estuda (2026-12-24): "vamos de recomendado".
1. O artigo inteiro ganha nas sanções e no caso concreto, mas perde nas literais, porque o vetor fica diluído; com o contexto igualado, empata ou perde um pouco no total.
2. A estrutura importa: o tamanho fixo fica abaixo do dispositivo.
3. A divisão recupera pouco (menos da metade do caminho de 0,753 a 0,860); a maior parte fica para o R6.

Como o recall@30 de 30 artigos entrega cerca de 5 vezes mais texto que o de 30 dispositivos, a comparação do R2 também iguala o volume de contexto entregue. A hipótese ficou na seção do R2, acima.

**R2, fechada em 2026-12-24.** Dos cinco itens da hipótese, um se confirmou (o artigo ganha nas sanções e no caso concreto). Os outros quatro não: o trecho grande ganha também nas literais e com o contexto igualado, o tamanho fixo empata com o artigo, e a divisão recupera o caminho até o teto. A divisão escolhida foi o pequeno→grande. A conclusão está na seção do R2, acima.

**R3, busca densa, esparsa e híbrida, aberta em 2026-12-24.** O ponto de partida é o Gemini Embedding 2 com o pequeno→grande: busca densa no índice por dispositivo e entrega do artigo. Com 4.000 caracteres, o recall é 0,939:

| literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|
| 1,000 | 0,969 | 0,850 | 0,974 | 0,875 |

Com 2.000 caracteres, o recall cai para 0,754. A esparsa (BM25, ou o `tsvector` do Postgres) acha palavras exatas. A híbrida funde as duas listas pela posição (RRF).

Perguntas para a hipótese de quem estuda:
1. A esparsa sozinha ganha ou perde da densa no total? Em quais tipos? As literais já estão em 1,000 com a densa.
2. A híbrida com RRF ganha da densa, e a diferença passa do acaso? Com pouco espaço em 4.000 caracteres (0,939), a medida principal do R3 deveria ser a de 2.000 (0,754), onde sobra mais?
3. A esparsa deve buscar no dispositivo ou no artigo? No dispositivo, "Penalidade - multa." aparece 75 vezes com as mesmas palavras.

Resposta de quem estuda (2026-12-24): testar as três abordagens, e "vamos de recomendado" na previsão.
1. A esparsa sozinha perde da densa no total, sobretudo na paráfrase e no caso concreto, e empata nas literais.
2. A híbrida ganha pouco: passa do acaso com 2.000 caracteres, não com 4.000. A medida principal do R3 passa a ser a de 2.000.
3. A esparsa sobre o artigo ganha da esparsa sobre o dispositivo.

A hipótese ficou na seção do R3, acima.

**R3, fechada em 2026-12-26.** Dos três itens da hipótese, um se confirmou (a esparsa perde da densa e quase empata nas literais), um em parte (a esparsa no artigo ganha da no dispositivo, só com 4.000 caracteres) e um não: a híbrida perde da densa. A busca escolhida foi a densa. A conclusão está na seção do R3, acima.

**S1, onde guardar os vetores, aberta em 2026-12-26.** O ponto de partida é o que o R3 deixou: a busca densa exata em NumPy sobre 1.910 vetores de 3.072 dimensões (24,2 MB), com 1,5 ms de busca, e 0,754 com 2.000 caracteres. Com busca exata, qualquer banco devolve os mesmos vizinhos; o que muda é o índice aproximado, a consulta que cada um expressa e o que fica ligado. A híbrida não foi escolhida, então ela deixa de ser o que diferencia os bancos; o filtro por vigência e a junção com o resto dos dados continuam.

O que o R3 deixa para o S1 (research R9 do R3):
- os tamanhos e tempos de cada busca, na seção "Tempo e tamanho" do RESULTS do R3;
- a conferência, se a esparsa voltar, de que o banco reproduz a ordem deste BM25: o `ts_rank` do Postgres não usa o IDF;
- **a conferir:** o índice HNSW do pgvector tem limite de dimensões para o tipo `vector`, abaixo das 3.072 do Gemini Embedding 2; o `halfvec` ou a redução de dimensões seriam a saída.

Perguntas para a hipótese de quem estuda:
1. Com o índice aproximado (HNSW) nos parâmetros padrão, quanto do recall com 2.000 caracteres (0,754) você acha que se perde? Algum dos três bancos perde mais?
2. Com 1.910 vetores, a busca exata leva 1,5 ms. Algum banco fica mais rápido que isso, ou a diferença vai ser o caminho até ele (processo, rede, contêiner)?
3. Para o produto, que já tem o Postgres (ADR 0012), o que pesaria mais: ficar no pgvector, mesmo com o limite de dimensões, ou ligar uma peça nova (Qdrant ou ChromaDB)?

Resposta de quem estuda (2026-12-26): "vamos de recomendado".
1. O HNSW padrão perde quase nada com 1.910 vetores: o recall com 2.000 caracteres fica a menos de 0,01 de 0,754. Se algum perder mais, é o ChromaDB.
2. Nenhum banco fica mais rápido que a busca exata; a diferença vem do caminho até ele, e some perto da chamada do embedding.
3. O pgvector, com `halfvec` para as 3.072 dimensões, ganha para o produto: sem peça nova e com o filtro por vigência em SQL.

A hipótese ficou na seção do S1, acima.

**S1, fechada em 2026-12-27.** Dos quatro itens da hipótese, três se confirmaram (nenhum banco ganha da exata em NumPy; o `halfvec` resolve as 3.072 dimensões; o pgvector ganha para o produto, com dois ajustes) e um em parte (o HNSW padrão perde um pouco mais que o previsto, pelo desempate entre textos idênticos). O banco escolhido foi o pgvector. A conclusão está na seção do S1, acima.

**R4, reranker, aberta em 2026-12-27.** O ponto de partida é a densa exata, com o pequeno→grande (o pgvector escolhido no S1 dá o mesmo recall). O recall@30 já é 1,000: todo essencial está nos 30 candidatos. O que falta é a ordem. Com 2.000 caracteres entregues, o recall é 0,754; com 4.000, 0,939. No total, o MRR é 0,936 e o nDCG@10 é 0,564:

| | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| MRR | 1,000 | 0,969 | 0,861 | 0,856 | 1,000 |
| nDCG@10 | 0,630 | 0,613 | 0,499 | 0,445 | 0,641 |

Um reranker não traz nada novo para os 30; ele só pode subir os essenciais que estão no meio da lista, e isso aparece no recall com 2.000 caracteres e no nDCG@10. O S1 deixa uma pergunta para cá: os 371 dispositivos de texto idêntico têm a mesma nota em qualquer reranker que leia só o trecho, mas não se ele ler o artigo entregue.

Perguntas para a hipótese de quem estuda:
1. Um reranker sobre os 30 primeiros sobe o recall com 2.000 caracteres (0,754)? Quanto, e em quais tipos? O caso concreto e as várias normas têm o nDCG@10 mais baixo.
2. O reranker deve ler o dispositivo (o trecho achado) ou o artigo (o trecho entregue)? O dispositivo é curto e barato; o artigo desempata os gêmeos e dá o contexto da sanção.
3. Um reranker aberto, rodando na máquina, chega perto de um comercial por API? E a latência que ele acrescenta (30 pares por pergunta) cabe perto dos ≈ 630 ms do embedding?

Resposta de quem estuda (2026-12-27): "vamos de recomendado".
1. Sobe pouco (+0,02 a +0,05 com 2.000 caracteres), no caso concreto e nas várias normas, sem passar do acaso com 59 perguntas.
2. O artigo ganha do dispositivo, cortado no limite do modelo.
3. O aberto fica a menos de 0,02 do comercial, mas leva segundos na CPU; o comercial fica abaixo de 500 ms.

A hipótese ficou na seção do R4, acima.

**R4, fechada em 2026-12-27.** Dos seis itens da hipótese, dois se confirmaram (o ganho no caso concreto e nas várias normas; o artigo ganha do dispositivo), um se confirmou só no aberto (o corte no limite do modelo), dois em parte ("não passa do acaso" vale só para o aberto; os segundos na CPU sim, os 500 ms do comercial não) e um foi refutado (o aberto a menos de 0,02 do comercial). O reranker escolhido foi a Voyage lendo o artigo. A conclusão está na seção do R4, acima.

**R5, transformar a pergunta, aberta em 2026-12-27.** O ponto de partida passa a ser a densa com a Voyage lendo o artigo. O recall@30 já é 1,000, então a transformação não tem essencial novo para trazer aos 30; ela só pode mudar a ordem da densa e o que o reranker lê. Com 2.000 caracteres entregues, o recall é 0,842; com 4.000, 0,982. O MRR é 0,983 e o nDCG@10 é 0,609. O que sobra está nestes tipos:

| | literal | paráfrase | várias normas | caso concreto | vários saltos |
|---|---|---|---|---|---|
| recall com 2.000 caracteres | 1,000 | 0,823 | 0,817 | 0,795 | 0,800 |

Cada técnica acrescenta uma chamada a um modelo de linguagem por pergunta, antes da busca: custo e tempo que o R4 não tinha.

A hipótese ficou na seção do R5, acima.

**R5, fechada em 2026-12-28.** Dos cinco itens da hipótese, dois se confirmaram (a reescrita empata e o HyDE perde com o reranker lendo a transformada; o custo e o tempo), um em parte (menos de 0,01 com o reranker lendo a original vale para a reescrita e as múltiplas, não para o HyDE), um foi refutado (as múltiplas sem reranker foram as piores), e o critério do produto não foi atingido. A escolha foi não transformar a pergunta. A conclusão está na seção do R5, acima.

**Trilha encurtada em 2026-12-27.** Depois do R5, só o R7 enxuto e a nota para o produto. O R6, o complemento do R7, o R8 e o R9 com S2 viraram issues de backlog no board, cada uma com o gatilho para medir: [#641](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/641), [#642](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/642), [#643](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/643) e [#644](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/644).

**R7, gate de abstenção, aberta em 2026-12-28.** É o primeiro passo desde o R0 que mede a resposta, e não só a busca. O conjunto tem três comportamentos esperados:

| Comportamento | Tipo | Perguntas |
|---|---|---|
| responder | literal, paráfrase, várias normas, vários saltos | 46 |
| citar e delimitar | caso concreto | 13 |
| dizer "não encontrei" | fora do escopo | 10 |

Hoje, com a Voyage, os 30 primeiros sempre trazem algum artigo, mesmo nas 10 perguntas fora do escopo: a busca nunca diz "não há nada". Quem decide é o redator, e no R0 ele errou dos dois lados. O juiz aceitava "não encontrei" quando a pergunta pedia resposta (25 de 59), e 22 erros eram da busca, escondidos atrás da recusa.

As notas do R4 já guardam a nota da Voyage de cada par nas 69 perguntas. O R7 enxuto mede só o gate por nota mínima nelas, sem chamada nova; o gate por juiz e a resposta com o gate ficaram no backlog ([#642](https://github.com/danhenriquex/laboratorio-brasil-aberto/issues/642)).

Perguntas para a hipótese de quem estuda:
1. A maior nota da Voyage separa as perguntas fora do escopo das que pedem resposta? As 10 fora do escopo são todas de trânsito (cadeirinha, IPVA, estacionamento, seguro obrigatório), perto do CTB.
2. Com o limiar escolhido por validação cruzada, quantas das 10 o gate recusa, e quantas das 59 recusa sem motivo?
3. O que pesa mais no produto: responder uma pergunta fora do escopo (inventar) ou recusar uma respondível? Quantas recusas sem motivo são aceitáveis para cada invenção evitada? Isso define o critério para adotar o gate.

A hipótese ficou na seção do R7, acima.

**R7, fechada em 2026-12-28.** Dos quatro itens da hipótese:
- **dois se confirmaram:** o limiar pelo Youden e o critério do produto;
- **um foi em parte:** as recusas;
- **um foi refutado, para melhor:** a separação. A AUC foi 0,998, contra 0,75 a 0,85.

O gate pela maior nota vai para o produto. A conclusão está na seção do R7, acima.

**Nota para o produto, aberta em 2026-12-28.** A trilha medida acabou. A configuração que ganhou do R1 ao R7:
- **busca:**
  - Gemini Embedding 2;
  - pequeno→grande (busca pelo dispositivo, entrega o artigo);
  - busca densa;
  - pgvector com HNSW em `halfvec`;
- **ordenação:** Voyage lendo o artigo sobre os 30 primeiros, sem transformar a pergunta;
- **abstenção:** gate pela maior nota, com limiar de 0,627.

A nota vai para a ADR 0012 do laboratório ([`0012-parte-agentica-do-produto.md`](adr/0012-parte-agentica-do-produto.md)), com os números de cada camada, e daí para a revisão da ADR 0010 do produto.

Perguntas para quem estuda:
1. **Revisão ou ADR nova?** A ADR 0012 ganha uma seção de revisão com o que a trilha mediu, como a 0010 do produto fez para o RDS? Ou cada camada vira uma decisão própria?
2. **A busca híbrida sai?** A ADR 0010 do produto diz "RAG híbrido" (pgvector com `tsvector`). O R3 escolheu só a densa, com o pequeno→grande. Tirar o `tsvector` deixa uma peça a menos para manter.
3. **O reranker comercial:**
   - a Voyage é uma chamada externa a cada pergunta, de ≈ 884 ms e US$ 0,40 por mil perguntas;
   - a segunda opção é a Cohere, e quando as duas falham, vale a ordem da densa;
   - entra assim na revisão, com o custo atrás da cota do chat?
4. **Quando o RAG entra no produto?** Pela decisão de 2026-12-28, a primeira versão do chat usa só CVM e SGS. O RAG das normas (o CTB, a ferramenta `dispositivo_norma` e o gate) fica numa spec própria, depois da 004?

**Nota para o produto, fechada em 2026-12-28.** As respostas foram registradas na revisão da ADR 0012:
1. **Uma revisão na própria ADR 0012,** como a ADR 0010 do produto fez para o RDS, com uma tabela por camada.
2. **A busca híbrida sai:** só a densa, no pgvector, sem o `tsvector` no RAG.
3. **A Voyage entra como chamada externa:**
   - a segunda opção é a Cohere, e a ordem da densa vale quando as duas falham;
   - o custo fica atrás do login e da cota do chat;
   - o gate só decide com a nota da Voyage, e nos outros casos o "não encontrei" volta ao redator.
4. **A primeira versão do chat (spec 004) é a do CTB,** com o que a trilha provou. CVM e SGS vêm numa versão seguinte, depois de uma prova pequena de chamada de ferramenta no laboratório. A ordem mudou por decisão de quem estuda em 2026-12-28; antes, CVM e SGS vinham primeiro.

A parte medida da trilha acabou. O que falta (R6, o complemento do R7, R8 e R9 com S2) está no backlog, com o gatilho de cada um, e o próximo passo é no produto: a revisão da ADR 0010.

## Como retomar

Numa sessão nova, diga ao Claude **"vamos retomar a trilha de RAG"**. Ele lê este arquivo e segue a "Discussão em andamento"; com ela fechada, abre a spec do próximo passo pelo Spec Kit.

Ao fechar um passo:
1. preencher o resultado e a situação dele aqui;
2. acrescentar a lição em `system-design.md`;
3. trocar a "Discussão em andamento" pelo próximo passo;
4. atualizar a tabela da seção 8 da [trilha de estudo](trilha-de-estudo.md).

## Conceito para estudar

- **Avaliação offline com conjunto de referência:** o teste automatizado do mundo de LLM; sem ele, nenhuma técnica desta trilha é comparável.
- **Busca exata contra aproximada (ANN):** HNSW e IVF trocam recall por velocidade; o banco vetorial é, antes de tudo, um índice.
- **Recuperar em duas etapas:** uma busca barata e larga, depois um reranker caro e estreito; o mesmo padrão de funil de qualquer sistema de busca.
- **Fusão por posição (RRF):** juntar listas sem comparar notas de escalas diferentes.
- **Abstenção como resposta certa:** em tema jurídico, "não encontrei" é um acerto, e precisa ser medido como tal.
