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

**Ordem combinada:** R0 → R1 → R2 → R3 → S1 → R4 → R5 → R6 → R7 → R8 → R9 com S2. Primeiro a base (medir, representar, cortar), depois o que refina em cima dela. O S1 vem logo depois do R3, porque é com a busca híbrida que os bancos se diferenciam no tipo de consulta. O S2 anda junto do R9, porque o grafo só tem sentido com as relações entre leis.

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

**Situação:** em execução, na spec [`014-rag-conjunto-avaliacao`](../specs/014-rag-conjunto-avaliacao/spec.md).

## R1, embeddings

**Conceito.** O embedding transforma um texto num vetor, e textos de sentido parecido ficam perto. O modelo decide o que conta como "parecido": um modelo treinado em inglês geral pode aproximar mal "condutor" de "motorista" em linguagem jurídica.

**O que muda:** o modelo, com os abertos multilíngues locais (por exemplo, BGE-M3 e multilingual-e5) contra um ou dois comerciais por API. Os nomes exatos são escolhidos na spec do R1, conferindo o que existe na data. **Fixo:** divisão por dispositivo e busca densa.

**Como medir:** recall@k, MRR e nDCG no R0; dimensão do vetor e espaço; tempo para indexar o corpus inteiro; latência por pergunta; e custo, que nos abertos é a máquina e nos comerciais é por token. A dimensão também pesa no armazenamento (S1).

**Hipótese de quem estuda:** a registrar.

**Situação:** pendente.

## R2, divisão do texto

**Conceito.** O trecho (*chunk*) é a unidade que se busca e que entra no contexto do modelo. Grande demais, ele dilui o significado e gasta contexto; pequeno demais, ele perde o sentido.

**O que muda:**
- tamanho fixo em tokens, com sobreposição;
- por dispositivo, seguindo a estrutura da lei (artigo, parágrafo, inciso);
- semântica, cortando onde o assunto muda.

**Fixo:** o melhor embedding do R1 e a busca densa.

**Como medir:** as métricas de busca do R0 e o tamanho médio do contexto entregue ao modelo. Uma divisão que não respeita o dispositivo também atrapalha a citação: a resposta precisa dizer "art. 176, inciso V", e não "um trecho".

**Hipótese de quem estuda:** a registrar.

**Situação:** pendente.

## R3, busca densa, esparsa e híbrida

**Conceito.** A busca densa (vetores) acha significado; a esparsa (BM25, ou `tsvector` no Postgres) acha palavras exatas. A híbrida roda as duas e funde as listas, normalmente pela *reciprocal rank fusion* (RRF), que soma o inverso das posições e dispensa comparar notas de escalas diferentes. A esparsa aprendida (SPLADE) é um meio-termo opcional: termos com pesos que um modelo aprende.

**O que muda:** só densa, só esparsa e híbrida com RRF. **Fixo:** o melhor do R1 e do R2.

**Como medir:** as métricas de busca do R0, separadas por tipo de pergunta. A hipótese natural é que a esparsa ganhe nas literais e a densa nas paráfrases, e por isso a separação importa: a média esconde essa troca.

**Hipótese de quem estuda:** a registrar.

**Situação:** pendente.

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

**O que muda:** o banco. **Fixo:** o melhor do R1 ao R3, os mesmos vetores nos três.

**Como medir:**
- recall do índice aproximado contra a busca exata, nos parâmetros padrão e ajustados (`ef_search`, `m`);
- latência p50 e p95;
- tempo de indexação e espaço;
- se a busca híbrida e o filtro por vigência cabem numa consulta, e com quantas linhas de código;
- o que operar cada um pediria no produto, onde peça nova sempre ligada pede necessidade comprovada (ADR 0010).

Com 2.453 dispositivos, tudo cabe na memória. Escala não decide nada aqui; se for preciso ver a diferença de escala, um corpus sintético maior entra como variante da rodada.

**Hipótese de quem estuda:** a registrar.

**Situação:** pendente.

## R4, reranker

**Conceito.** A busca traz 30 candidatos rápido, comparando vetores calculados antes. O reranker lê a pergunta e cada candidato juntos e reordena com mais cuidado, porque vê as duas coisas ao mesmo tempo. Ele é mais caro por par, por isso entra só sobre os primeiros. Há dois tipos:
- o *cross-encoder* lê o par inteiro de uma vez;
- o *late interaction* (ColBERT) compara token a token e fica entre os dois em custo.

**O que muda:** sem reranker, com cross-encoder e com *late interaction*, sobre os 30 primeiros. **Fixo:** o melhor do R1 ao R3.

**Como medir:** nDCG e MRR (o reranker mexe na ordem, não no que foi achado) e a latência que ele acrescenta.

**Hipótese de quem estuda:** a registrar.

**Situação:** pendente.

## R5, transformar a pergunta

**Conceito.** A pergunta da pessoa raramente usa as palavras da lei. Transformar a pergunta antes de buscar pode aproximar as duas. Há três técnicas:
- **reescrita:** o modelo reformula a pergunta;
- **múltiplas consultas:** várias versões da pergunta, com os resultados fundidos;
- **HyDE:** o modelo escreve uma resposta hipotética e busca pelo vetor dela, que fica mais perto dos trechos da lei do que a pergunta.

**O que muda:** a pergunta original, a reescrita, as múltiplas consultas e o HyDE. **Fixo:** o melhor do R1 ao R4.

**Como medir:** as métricas de busca por tipo de pergunta (o ganho esperado é nas paráfrases leigas) e o custo e a latência da chamada a mais ao modelo.

**Hipótese de quem estuda:** a registrar.

**Situação:** pendente.

## R6, contexto no trecho

**Conceito.** Um inciso sozinho não diz de que artigo é. Há duas formas de devolver esse contexto:
- **pai e filho:** busca pelo trecho pequeno e preciso, e entrega ao modelo o trecho maior que o contém, como o artigo inteiro;
- ***contextual retrieval*:** antes de indexar, escreve no trecho uma frase dizendo de onde ele vem ("CTB, art. 302, crime de homicídio culposo na direção de veículo"), e indexa o trecho já com ela.

**O que muda:** sem contexto, pai e filho, e *contextual retrieval*. **Fixo:** o melhor do R1 ao R5.

**Como medir:** as métricas de busca e de resposta do R0, e o custo de gerar o contexto dos 2.453 dispositivos, que acontece uma vez por versão do corpus.

**Hipótese de quem estuda:** a registrar.

**Situação:** pendente.

## R7, gate de abstenção

**Conceito.** O modelo tende a responder mesmo sem evidência. O gate decide, antes de gerar, se o que foi recuperado basta para responder: por uma nota mínima da busca ou do reranker, ou por um juiz que lê a pergunta e os trechos. Sem evidência, a resposta é "não encontrei", com o que o serviço cobre (como no E10).

**O que muda:** sem gate, gate por nota mínima e gate por juiz. **Fixo:** o melhor do R1 ao R6.

**Como medir:** a abstenção correta nas perguntas fora do escopo e de caso concreto, e o custo dela nas perguntas respondíveis: quantas passam a ser recusadas sem motivo.

**Hipótese de quem estuda:** a registrar.

**Situação:** pendente.

## R8, RAG agêntico

**Conceito.** Em vez de um fluxo fixo (buscar uma vez, responder), um agente decide se busca, com que consulta, se busca de novo com outra e quando parar. Isso ajuda em perguntas que pedem várias buscas e custa mais chamadas ao modelo.

**O que muda:** o fluxo fixo do melhor do R1 ao R7 contra o agente com a busca como ferramenta. A comparação com agentes especialistas por A2A é o experimento A1 do [roteiro](roteiro.md).

**Como medir:** as métricas de resposta do R0, sobretudo nas perguntas de várias normas, e o número de chamadas, a latência e o custo por pergunta.

**Hipótese de quem estuda:** a registrar.

**Situação:** pendente.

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

**Hipótese de quem estuda:** a registrar.

**Situação:** pendente.

## O que vai para o produto

Ao fim da trilha, uma nota para a ADR 0012 com a configuração vencedora e os números de cada camada. O critério combina:
- qualidade no R0;
- latência;
- custo por mil perguntas;
- peças a mais ligadas, que pedem necessidade comprovada (ADR 0010).

Uma técnica que ganha pouco e pede uma peça nova pode perder para uma que ganha menos sem peça nenhuma.

## Discussão em andamento

**R0, o conjunto de avaliação, aberta e fechada em 2026-12-23.** As três perguntas tiveram estas respostas de quem estuda:
- **Quantas e de que tipos:** "variado, para ter uma ideia geral; não sei se alguma pesa mais".
- **Recall ou precisão:** depois do exemplo do art. 305, "é interessante trazer o 305, que é crime se afastar; embriaguez e homicídio culposo, se o usuário mencionar bebida ou alguém ferido".
- **"Não encontrei":** "citar e citar o conselho, recomendando a validação com humano".

A conclusão está na seção do R0, acima.

Próxima discussão: a hipótese do R1 (embeddings), aberta quando o R0 tiver o ponto de partida medido.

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
