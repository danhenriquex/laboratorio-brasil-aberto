# System design no laboratório

Material de estudo que cresce com os experimentos. Cada conceito aparece com um exemplo do próprio repositório. As decisões ficam nas ADRs (`docs/adr/`); aqui fica a explicação.

- **Versão visual:** a página "Monólito, modular e monorepo" no claude.ai (privada; https://claude.ai/artifact/EdMTWkcrYctaVtFcAzyJjy). Ela é gerada a partir deste arquivo: quando ele mudar, peça para atualizá-la.
- **Como cresce:** no fechamento de cada experimento, o `RESULTS.md` registra o conceito exercitado, e este arquivo ganha a lição na seção "Diário por experimento".
- **Trilha de estudo:** os temas do curso, o método das conversas e a discussão em andamento estão em [`trilha-de-estudo.md`](trilha-de-estudo.md). As conclusões de cada discussão voltam para cá.
- **Painel:** `docs/painel/index.html` (artefato privado no claude.ai, https://claude.ai/artifact/GoR3pVsL5BXs2fnw3Au8NM), com a visão geral, as linguagens, as APIs, os fluxogramas e as lições.

## 1. Repositório não é arquitetura

Duas perguntas diferentes:

- **Como o código roda?** Quantos processos sobem e como as partes conversam: monólito, monólito modular ou serviços independentes (microsserviços).
- **Onde o código é guardado?** Num repositório só (monorepo) ou em vários (polyrepo).

As respostas são independentes: dá para ter um monólito num monorepo, serviços num monorepo ou serviços espalhados em vários repositórios.

**No laboratório:** é um monorepo de serviços independentes ([ADR 0003](adr/0003-servicos-independentes-num-monorepo.md)). Cada serviço roda no próprio processo, com porta, configuração, dados e cache próprios, e conversa com os outros só pela rede, pelo contrato em `contracts/`.

## 2. As três formas de rodar o código

| Aspecto | Monólito | Monólito modular | Serviços independentes |
|---|---|---|---|
| Unidade de deploy | uma | uma | uma por serviço |
| Chamada entre partes | função, livre | função, só pela interface pública | rede (HTTP, fila) |
| Falha de uma parte | pode derrubar tudo | pode derrubar tudo | fica isolada, se houver prazo, cache e erro tratado |
| Dados | um banco compartilhado | um banco, cada módulo dono dos seus dados | cada serviço dono dos seus dados |
| Consistência | transação única | transação única | eventual, entre serviços |
| Linguagem | uma | uma | uma por serviço, se quiser |
| Escala | tudo junto | tudo junto | cada serviço por si |
| Custo para operar | baixo | baixo | alto: rede, observabilidade, versões de contrato |
| Bom quando | começo, time pequeno, domínio incerto | domínio claro, um time, fronteiras sem rede | times, ritmos, linguagens ou cargas diferentes |

- **Monólito:** uma aplicação, um deploy. As chamadas entre partes são rápidas e não falham por rede. O risco é virar uma "bola de lama", sem fronteiras, em que qualquer mudança mexe em tudo.
- **Monólito modular:** ainda um processo, mas dividido em módulos por domínio. Cada módulo esconde o interior e expõe uma interface. A fronteira é imposta por convenção, pela linguagem (pacotes, visibilidade) ou por testes de arquitetura. Se um módulo precisar escalar sozinho, ele vira serviço com pouca dor.
- **Serviços independentes:** cada domínio num processo próprio, com deploy, dados e linguagem próprios. Ganha isolamento de falha e liberdade de tecnologia; paga com latência, falhas parciais, dados duplicados e mais coisa para operar. "Microsserviços" é este modelo em escala, com times e deploys separados.

Nenhuma é melhor em geral. A pergunta é qual problema justifica o custo. A constituição diz o mesmo (princípio X): separar em serviço exige uma razão.

## 3. Monorepo

Um monorepo guarda vários projetos num repositório só, sem dizer quantos processos rodam.

- **O que dá:** uma mudança que toca a spec, o contrato e o código vai num commit e num PR; uma busca acha tudo; as regras (constituição, ADRs, templates) valem para todos.
- **O que não dá:** isolamento. Nada impede um serviço de importar o código de outro, por isso a regra precisa ser escrita. No laboratório, ela está na constituição (princípio VI) e na ADR 0003: entre serviços se compartilha o contrato, nunca o código.
- **O custo:** com o tempo, build e testes precisam saber o que mudou para não rodar tudo sempre. Com poucos serviços, isso ainda não pesa.

## 4. O laboratório como estudo de caso

Os sinais de que são serviços, e não módulos:

- **Processos separados:** cada serviço sobe sozinho, com configuração própria (`SERIES_BCB_*`, `PROPOSICOES_CAMARA_*`), nas portas 8000, 8002 e 8003 (os serviços Python).
- **Mesmo contrato em quatro linguagens:** o serviço de localidades existe em Python, Java, Go e Rust (E1, E4, E7 e E8). Isso só é possível porque a fronteira é o contrato, e não o código.
- **Dados próprios:** cada serviço tem seu cache. O E5 não vai ler o cache do E2; vai perguntar pela rede.
- **Resiliência obrigatória entre serviços:** o E5 precisa de prazo, cópia vencida e erro padronizado para quando o E2 cair. Num monólito modular, seria uma chamada de função.
- **Código duplicado de propósito:** o `RESULTS.md` do E3 compara três cópias de cache, erros e correlação. É o preço clássico de serviços sem código compartilhado; a biblioteca comum em Python é uma decisão pendente, para uma ADR própria.

**E se fosse um monólito modular?** Os três serviços Python poderiam ser um app só, com módulos `localidades`, `series` e `proposicoes`. Ganharia: um processo, um cache, um `/metrics`, nenhum código duplicado. Perderia: a queda da Câmara e do Banco Central passaria a dividir o mesmo processo, e as implementações em Java, Go e Rust não caberiam dentro dele.

**E o produto?** O monólito modular é a arquitetura do produto, que vai para produção no GCP num repositório próprio ([ADR 0004](adr/0004-laboratorio-e-produto-em-repositorios-separados.md)). Não há contradição com o laboratório: os dois respondem a necessidades diferentes. O laboratório precisa comparar linguagens e isolar experimentos, e serviços independentes servem a isso. O produto precisa de uma stack só (Python), de dados ingeridos e servidos de um lugar e de pouca coisa para operar, e o monólito modular serve a isso. A mesma pergunta ("monólito ou serviços?") tem respostas diferentes porque as razões são diferentes. É a regra do princípio X aplicada duas vezes.

## 5. Perguntas para fixar

1. Se o E5 chamasse o E2 por import de função, em vez de HTTP, quais requisitos do E5 (prazo, cópia vencida, erro "fonte indisponível") deixariam de fazer sentido?
2. A biblioteca comum em Python acopla os serviços? Em que ela é diferente de compartilhar código entre o E5 (Java) e o E2?
3. Quando o E5 precisar das taxas médias, quem deve mudar: o E2, que é dono dos dados do Banco Central, ou o E5? O que a resposta diz sobre "cada serviço é dono dos seus dados"?
4. Se o laboratório fosse dividido em um repositório por linguagem, a arquitetura mudaria? O que ficaria mais difícil?

## 6. Diário por experimento

Uma entrada por experimento concluído: o conceito exercitado e a lição, com o link para o `RESULTS.md`.

- **E1 a E3 (até 2026-12-13):** serviços independentes num monorepo, contrato como fronteira e resiliência a fontes externas (prazo, cache com validade, cópia vencida, consulta única por chave). Formalizado na [ADR 0003](adr/0003-servicos-independentes-num-monorepo.md).
- **E5 (2026-12-13):** primeira comunicação entre serviços (E5 → E2) e modelagem de domínio com regras trocáveis. O E5 não fala com o Banco Central: pergunta ao E2, que é o dono dos dados. Quando faltaram as taxas médias, quem mudou foi o E2, só acrescentando ao catálogo, de forma compatível. O E5 trata o E2 como qualquer fonte externa: prazo, cópia guardada, consulta única por chave e correlação repassada. A procedência atravessa os dois serviços (a data da coleta no Banco Central chega ao consumidor do E5). No domínio, o motor pergunta a cada regra só o que é dela, e o domínio não conhece o Spring. Por isso a carência e os pagamentos extras entraram sem mudar o código existente. A lição: o custo de um domínio bem cortado está na orquestração das combinações (o IOF incorporado depende do cronograma, que depende do IOF), não nas regras. [RESULTS](../specs/008-simulador-credito/RESULTS.md).
- **E6 (2026-12-14):** limite de requisições do lado do cliente, prioridade, backoff e trabalho assíncrono. A fonte exige chave pessoal e suspende quem passa do limite, então o serviço se protege antes da fonte. Quatro conceitos:
  - **Janela deslizante** de 60 s, e não balde de fichas: garante "no máximo N em qualquer minuto", sem rajada. O limite fica abaixo do da fonte (120 contra 400) para sobrar folga a outros usos da chave.
  - **Prioridade por classe:** a mesma janela atende quem espera a resposta (interativa) e o trabalho de fundo (tarefa). A tarefa usa no máximo 75% e só sai quando nenhuma interativa espera. Sem isso, uma série de 60 meses travaria a consulta de um mês por minutos.
  - **Backoff exponencial com variação aleatória** ("full jitter") e `Retry-After`, só nas falhas passageiras e sempre dentro do prazo do pedido. Cada nova tentativa paga a cota de novo. Quem não sairia da fila a tempo desiste já, com 503 e `Retry-After`, em vez de esperar à toa.
  - **Trabalho assíncrono:** o que não cabe num pedido vira tarefa, com 202, `Location`, estados, deduplicação e um executor único. O gargalo é o limite da fonte, não a concorrência, então mais executores não aceleram nada.

  No produto (ADR 0004), isso é o começo de duas peças: o **limitador de saída por fonte**, compartilhado por todos os módulos que usam a mesma chave, e a **fila de trabalhos**. A fila em memória perde tudo num reinício. No produto, ela precisa de um armazenamento durável, e a ingestão agendada (buscar antes de alguém pedir) passa a competir com o pedido sob demanda. A lição: num serviço preso ao limite de outro, o desenho começa pela cota, e as medidas que importam são a espera na fila e as consultas por minuto, não o tempo da rede. [RESULTS](../specs/009-portal-transparencia/RESULTS.md).
- **E9 (2026-12-15):** pipeline em lote (ETL) com arquivo como fonte, carga em segundo plano, troca atômica e testes nos dados. A fonte é uma pasta de zips que a CVM regrava, sem API:
  - **Arquivo como fonte:** o que muda não é avisado. O serviço guarda o `etag`, a data e o SHA-256 de cada zip e faz um **pedido condicional** (`If-None-Match`). Um 304 sem corpo diz "nada mudou" em 0,4 s. Antes disso, recarregar 16 anos iguais levava 21 s; depois, menos de 8.
  - **Carga em segundo plano e troca atômica:** a carga é um trabalho assíncrono (202 e `Location`, como no E6). Ela reconstrói a base inteira num arquivo novo, roda as verificações e só então troca o ponteiro (`os.replace`). A leitura nunca vê uma base pela metade, e uma falha real (o dbt parado por aspas soltas num arquivo de 2018) deixou a base anterior servindo.
  - **Testes nos dados entre construir e publicar:** unicidade, um motivo para cada vazio, nenhuma coluna de dado pessoal e plausibilidade. Erro barra a troca; aviso só registra. Os erros que só os dados reais mostraram (aspas, custo de recarga) apareceram na execução real, não na suíte.
  - **Transformação declarativa contra imperativa:** as mesmas regras em dbt e em pandas saíram idênticas em 16 anos. O tempo empatou com muitos anos, mas o dbt pagou memória, partida e ciclo de teste. O ganho real da segunda forma foi revelar que a primeira dependia da ordem das linhas.

  No produto (ADR 0004 e [ADR 0005](adr/0005-transformacao-de-dados-no-produto.md)), isso é o módulo de ingestão: transformação em Python, verificações como consultas antes de publicar, troca atômica e pedido condicional à origem. A ingestão agendada (Dagster, no estudo) só acrescenta quem dispara a carga. A lição: num pipeline, a validação fica entre construir e publicar, e os testes que mais ensinam são os que rodam sobre os dados reais. [RESULTS](../specs/010-indicadores-cvm/RESULTS.md).
- **E11 (2026-12-15):** implementações intercambiáveis atrás da mesma fronteira, comparadas por paridade. A transformação do E9 ganhou uma terceira implementação (polars), escolhida por configuração:
  - **A fronteira é o dado, não o código:** as três formas não compartilham funções, compartilham a base que gravam. O teste de paridade confere tabela a tabela, bit a bit, então trocar a implementação é uma decisão de custo, não de risco.
  - **Detalhes que quebram a paridade:** a polars arredonda decimais meio para o par, e as outras formas, meio para cima. Sem um teste com meio centavo exato, a diferença só apareceria num empate raro dos dados reais.
  - **Otimizar o que está no caminho de alguém:** a polars transformou 16 anos cerca de 5 vezes mais rápido (2,7 s contra 13,6 s), com 2,7 vezes a memória. A carga roda em segundo plano e é dominada pelo download, então o tempo cortado não chega a ninguém, e a memória a mais é custo de máquina.

  No produto ([ADR 0005](adr/0005-transformacao-de-dados-no-produto.md), "Revisão no E11"), a decisão se mantém. A lição: medir as alternativas atrás da mesma fronteira torna a troca barata no dia em que o gargalo mudar de lugar, e esse dia é o critério para trocar, não a ferramenta mais rápida. [RESULTS](../specs/011-polars-transformacao/RESULTS.md).
- **E10 (2026-12-18):** dado de referência de uma fonte que não controlamos, com cache por versão e falha explícita. O texto do Código de Trânsito vem de uma compilação em HTML, sem estrutura marcada:
  - **Fonte que bloqueia cliente identificado:** o Planalto encerra a conexão e o LexML pede prova de trabalho. Fingir ser navegador funcionaria, mas é contornar um bloqueio. A saída foi outra fonte oficial que aceita o cliente identificado (normas.leg.br, da Câmara), e o Planalto virou referência de conferência humana. A escolha da fonte é uma decisão de arquitetura: ela define licença, estabilidade e o que dá para automatizar.
  - **Cópia por versão em vez de TTL cego:** a fonte publica um UUID por versão. O serviço consulta só os metadados e baixa o texto quando o UUID muda. A validade de 24 h decide quando perguntar, não quando jogar fora. Com a fonte fora do ar, a cópia anterior continua servida e marcada `desatualizado`, com backoff de 5 min e single flight para pedidos simultâneos. O p95 ficou em 2,7 ms, porque nenhuma consulta toca a rede.
  - **Leitor que falha de forma explícita:** um parser de formato não documentado vai encontrar o que não previu. Aqui, ordem de artigos, níveis faltando e um mínimo de artigos fazem a leitura recusar a cópia inteira, e a anterior fica. As três formas novas da compilação real apareceram como erro com o artigo e o nível, não como dispositivo sumido em silêncio.
  - **Separação entre texto, orientação e interpretação:** texto da lei, orientação de órgão e curadoria do laboratório têm fontes, arquivos e marcas diferentes na resposta, e um teste recusa linguagem de conselho em todos eles. A fronteira não é de código, é de responsabilidade sobre o que se afirma.

  No produto, isso vale para qualquer dado de referência externo (normas, tabelas oficiais): a versão da fonte como chave do cache, servir o último dado bom com aviso, e recusar em vez de adivinhar quando o formato muda. Para o RAG, o dispositivo com id LexML é a unidade de indexação, e a pergunta 4 com resposta conferida vira conjunto de avaliação. [RESULTS](../specs/012-normas-transito/RESULTS.md)

- **E12 (2026-12-18):** estimativa de guardanapo confrontada com medição, e custo como requisito não funcional. O experimento mediu as duas peças que o produto mantém ligadas o tempo todo:
  - **A estimativa acha a peça, a medição acerta o número:** o guardanapo apontou certo que o custo vem do que fica ligado (Keycloak e Postgres), não do tráfego, mas errou o tamanho da base por cerca de 50 vezes, porque contou as linhas da fonte em vez das linhas guardadas (8,1 MB em vez de centenas de MB).
  - **JVM em contêiner se mede pelo menor limite que passa:** a memória usada acompanha o limite (heap em fração do limite). Com 768 MiB, o Keycloak aguentou a carga; com 512 MiB, foi morto pelo kernel no primeiro login.
  - **O modelo de cobrança pesa tanto quanto a máquina:** no Cloud Run com instância mínima, a cobrança por pedido custa 3,5 vezes menos que a por instância para o mesmo Keycloak, ao preço de CPU limitada fora dos pedidos. Serverless contra capacidade provisionada não é binário.

  No produto, o custo entra como requisito não funcional com número: cabe nos créditos, e depois deles fica entre US$ 30 e US$ 97 por mês. [RESULTS](../specs/013-pecas-sempre-ligadas/RESULTS.md)
- **R0 da trilha de RAG (2026-12-23):** avaliação offline como contrato de qualidade de um sistema de busca e geração. Antes de trocar uma peça, mede-se com um conjunto fixo, versionado e aprovado por uma pessoa:
  - **Separar a busca da resposta na medição:** a busca se mede sozinha, sem custo, idêntica entre rodadas; a resposta se mede depois, sobre o que a busca entregou. Sem isso, um "não encontrei" honesto parece acerto, quando o erro foi o trecho certo não chegar. Na segunda versão, 22 dos 39 erros de comportamento eram da busca.
  - **Relevância condicionada aos fatos:** o mesmo dispositivo é essencial numa pergunta e "não se aplica" na vizinha, conforme um fato (houve bebida? alguém se feriu?). Os grupos de variação mostram o que a média esconde: a busca segue o assunto e perde o fato.
  - **O que o código confere e o que o juiz julga:** regra verificável fica no código (a citação existe e foi entregue, conselho, "não encontrei"); só o que pede leitura vai para um modelo juiz, e o juiz é medido contra uma pessoa. O acordo de 92% escondia um juiz que dizia "sim" a quase tudo; o kappa de 0,35 mostrou.
  - **Orçamento travado no código:** teto por rodada conferido antes de cada chamada com o pior caso, teto total antes da rodada, custo vindo do provedor. Uma falha real (o raciocínio do modelo gastando todo o `max_tokens`) mostrou que a chamada que falha também é cobrada e precisa entrar na conta.

  No produto, quando houver RAG, o método vai antes do código: o conjunto e o medidor dizem se uma troca de modelo, de divisão ou de busca melhorou, por tipo de pergunta, e quanto custa. [RESULTS](../specs/014-rag-conjunto-avaliacao/RESULTS.md)
- **R1 da trilha de RAG (2026-12-24):** a escolha do embedding também escolhe uma dependência em tempo de execução. Seis modelos foram medidos com o mesmo trecho, a mesma busca e o mesmo conjunto:
  - **Pré-computar o corpus, calcular a pergunta na hora:** o corpus é vetorizado uma vez (centavos), mas cada consulta precisa vetorizar a pergunta pelo mesmo modelo. Com um embedding comercial, isso é uma chamada externa de cerca de 0,6 s por consulta, e trocar de modelo exige reindexar tudo, porque vetores de modelos diferentes não se comparam.
  - **Provar a régua antes de medir com ela:** o índice novo só valeu depois de reproduzir o R0 pergunta a pergunta. No caminho apareceu um ruído de 1e-6, que dependia do lote e decidia o desempate entre textos iguais; vetorizar cada texto uma vez tornou a medida repetível.
  - **Ganho contra acaso:** com 59 perguntas, o teste do sinal e o intervalo por bootstrap separam o ganho real (13 a 2, p = 0,007) do empate que parece ganho (13 a 11, p = 0,839).

  No produto, um embedding comercial entra como decisão de arquitetura, com ADR que pese qualidade (+0,2 de recall@30 sobre o melhor aberto), custo por consulta, latência, privacidade das perguntas e a possibilidade de o modelo mudar por trás da API. [RESULTS](../specs/015-rag-embeddings/RESULTS.md)
- **R2 da trilha de RAG (2026-12-24):** o trecho é a unidade que se busca e a que se entrega, e as duas não precisam ser a mesma. Cinco divisões foram medidas com o mesmo embedding, a mesma busca e o mesmo conjunto:
  - **Igualar o custo antes de comparar:** 30 artigos entregam 5 vezes mais texto que 30 dispositivos, e o recall@30 dava 1,000 a tudo que é grande. Com o mesmo orçamento de 4.000 caracteres, o ganho continuou (+0,148, p = 0,004) e a divisão semântica apareceu como a pior. É o cuidado de comparar latência com a mesma carga.
  - **Separar o que se indexa do que se entrega:** buscar no dispositivo e entregar o artigo empatou com indexar o artigo (p = 1,000). O índice fino ordena, e a entrega grossa carrega o contexto, como um índice secundário que aponta para a linha inteira. Mudar a entrega não exige reindexar.
  - **Contexto resolve o que o modelo não resolve:** as 22 sanções de texto repetido, que nenhum embedding achava, chegaram aos 30 quando viajaram com o caput. O preço é a citação: o trecho que traz um essencial tem em média 10,8 dispositivos.

  No produto, a divisão entra junto com o embedding numa ADR: o índice por dispositivo com entrega do artigo, e a citação apontando o dispositivo achado, e não o artigo inteiro. [RESULTS](../specs/016-rag-divisao/RESULTS.md)
- **R3 da trilha de RAG (2026-12-26):** a busca híbrida é a recomendação comum de RAG, e aqui ela piorou. Foram medidas a densa, a esparsa (BM25 local) e as duas fundidas pela posição (RRF), com o mesmo embedding, a mesma divisão e o mesmo conjunto:
  - **Fundir só ajuda quando os erros são diferentes:** com 2.000 caracteres, a esparsa achou 0,483 contra 0,754 da densa e ganhou dela em só 2 perguntas. Fundida com peso igual, puxou a densa para 0,633. Vale para réplicas que votam e para ensembles: antes de juntar dois sistemas, meça quanto um acerta onde o outro erra.
  - **Peça nova só com necessidade medida:** a híbrida pediria um segundo índice, sempre em dia com o corpus, e uma segunda consulta por pergunta. A medição mostrou que ela não paga esse custo, como pede a ADR 0008 para o que fica ligado.
  - **Parâmetro escolhido no conjunto de teste é número otimista:** o k da RRF mudou o recall com 4.000 caracteres de 0,781 para 0,871. Sem um conjunto de validação separado, o k ficou no valor da literatura (60).

  No produto, a busca fica densa, sem índice de palavras. O `tsvector` do Postgres continua disponível para uma busca por código ou número exato, se um caso real pedir. [RESULTS](../specs/017-rag-busca-hibrida/RESULTS.md)
- **S1 da trilha de RAG (2026-12-27):** os mesmos 1.910 vetores no pgvector, no Qdrant e no ChromaDB, contra a busca exata em NumPy como régua:
  - **Índice aproximado se mede contra a força bruta:** a régua não vai para produção, mas é ela que diz o que o índice perde. Comparando os vizinhos pergunta a pergunta, a queda de recall (0,754 → 0,743) era o desempate entre 371 dispositivos de texto idêntico, e não a aproximação.
  - **Confira o padrão antes de medir:** o planejador do Postgres ignorava o HNSW com poucas linhas, e o Qdrant não montava o grafo abaixo do `indexing_threshold`. Nos dois, "HNSW no padrão" era busca exata. O `EXPLAIN` e o estado da coleção vêm antes do número.
  - **Filtrar depois do índice perde em silêncio:** sem a varredura iterativa, o HNSW do pgvector devolveu 4 de 30 vizinhos num filtro amplo e 0 de 15 num seletivo, sem erro. É a diferença entre pré-filtragem e pós-filtragem.
  - **Peça dedicada se paga com escala:** o Qdrant foi o melhor banco isolado, mas só passa a exata em memória perto de 20 mil vetores e fica com meio gigabyte sempre ligado. O pgvector entra no Postgres que já existe e põe o filtro e a procedência na mesma transação.

  No produto, o pgvector fica atrás de uma porta, com um gatilho escrito para rever o banco (corpus acima de cerca de 100 mil vetores, p95 acima de 50 ms, filtro perdendo vizinhos ou índice fora da janela da carga), registrado na revisão da ADR 0010 do produto. [RESULTS](../specs/018-rag-banco-vetorial/RESULTS.md)
- **R4 da trilha de RAG (2026-12-27):** os 30 primeiros artigos da densa reordenados por um reranker, com as notas pagas ou calculadas uma vez e guardadas:
  - **Busca em duas etapas:** a primeira etapa já trazia todos os essenciais nos 30, e a segunda decidiu o que cabe em 2.000 caracteres (0,754 → 0,842 com a Voyage). Com recall alto na primeira etapa, mais candidatos (50) não ajudaram: só deram ao reranker mais chances de errar.
  - **Quem lê junto ordena melhor, e custa mais:** o cross-encoder lê a pergunta e o artigo juntos; o ColBERT codifica o artigo uma vez e compara token a token. O ColBERT foi o mais barato e o pior, porque no caso concreto a pergunta e a lei usam palavras diferentes.
  - **A unidade que o modelo lê importa tanto quanto o modelo:** o dispositivo sem o caput piorou a ordem nos três rerankers; o artigo inteiro melhorou nos três.
  - **Separar o caro do repetível:** as notas guardadas por pergunta fizeram cada chamada paga acontecer uma vez, com estimativa e teto antes, e retomada depois de falha. As rodadas, a tabela e o resumo só leem o que ficou gravado.
  - **Degradação graciosa:** um provedor externo no caminho da busca precisa de saída quando cair. Aqui a saída é a ordem da densa, que já é a régua.

  No produto, o reranker comercial entra como uma chamada externa, sem peça ligada, com a Cohere como segunda opção e a ordem da densa quando os dois falharem. É uma revisão da ADR 0010 do produto, a fazer com aprovação. [RESULTS](../specs/019-rag-reranker/RESULTS.md)
- **R5 da trilha de RAG (2026-12-28):** a pergunta transformada por um modelo antes da busca (reescrita, múltiplas consultas e HyDE), sem reranker e com a Voyage lendo a original ou o texto transformado:
  - **O ganho de uma camada depende do que as anteriores deixaram:** com todos os essenciais nos 30 e um reranker forte, transformar a pergunta só pode mudar a ordem, e o reranker já ordena melhor. Nenhuma técnica passou do acaso.
  - **Latência no caminho crítico:** uma chamada a um modelo de linguagem antes da busca soma de 1,5 a 1,7 s a cada pergunta; só se paga com um ganho que o usuário perceba.
  - **Cache por chave de conteúdo:** a nota de um par (pergunta, artigo) depende só do par e da versão do modelo. Guardada assim, valeu para todas as variantes com a pergunta original, e 6.329 pares saíram sem chamada.
  - **Fusão dilui a fonte mais confiável:** a RRF dá o mesmo peso à pergunta da pessoa e às três versões do modelo, e as versões trouxeram vizinhos que empurraram o essencial para baixo.
  - **O modelo traz o que sabe:** citando artigo de memória, ele parece melhorar a busca num corpus que decorou. É vazamento de conhecimento, e não vale para um corpus que ele não conhece.

  No produto, nada muda: a busca segue sem transformação, e nenhuma ADR foi criada. [RESULTS](../specs/020-rag-transformar-pergunta/RESULTS.md)
- **R7 da trilha de RAG (2026-12-28):** o gate de abstenção pela maior nota da Voyage, com o limiar escolhido deixando cada pergunta de fora, sobre as notas guardadas do R4:
  - **Decidir com um sinal que já existe:** a nota do reranker já era calculada para ordenar. Usada para decidir se há resposta, separou as fora do escopo quase por completo (AUC 0,998), sem chamada nem tempo a mais. Vale olhar os sinais do caminho antes de pôr uma peça nova (um juiz).
  - **Limiar calibrado é um contrato com a versão do modelo:** 0,627 só vale para aquela escala de nota. Trocar o reranker sem recalibrar quebra o gate em silêncio.
  - **Validação cruzada honesta perto da fronteira:** as duas perguntas que erram são as que mudam o próprio limiar ao sair da conta. O número da LOO é o que o produto teria com uma pergunta nova.
  - **Critério antes do número:** fixar "pelo menos 5 de 10 e no máximo 2 de 59" antes de medir tornou a decisão mecânica.

  No produto, o gate entra pela nota para o produto (ADR 0012), com o limiar preso à versão do reranker e o redator como reserva quando o reranker cai. [RESULTS](../specs/021-rag-gate-abstencao/RESULTS.md)

## 7. Conceitos discutidos na trilha

Conclusões das discussões da [trilha de estudo](trilha-de-estudo.md), uma por tema, sempre a partir de um caso do laboratório.

### Consistência (discutido em 2026-12-18)

**Caso:** três instâncias do E10 no Cloud Run, cada uma com a sua cópia da compilação em memória e validade de 24 h. A Câmara publica uma versão nova, e cada instância só descobre quando a sua validade vence.

- **Modelo de hoje: consistência eventual com atraso limitado** (*bounded staleness*), de até cerca de 24 h mais o tempo de baixar a versão nova. Não é forte (duas instâncias servem versões diferentes ao mesmo tempo) e não há **leituras monotônicas**: a mesma pessoa pode ler a versão nova e, no pedido seguinte, cair noutra instância e receber a antiga. O atenuante é que a resposta mostra a versão e a data da cópia, então a inconsistência fica visível.
- **O modelo se escolhe por dado e por operação.** Texto legal tolera o atraso: a compilação da fonte já atrasa em relação ao Diário Oficial, vigência não é publicação e ninguém escreve no sistema com base na leitura. Saldo não tolera: leitura velha vira escrita errada (dois saques sobre o mesmo saldo), e o erro não se desfaz. A escrita do saldo precisa de uma fonte de verdade única e transação (`SELECT ... FOR UPDATE` ou controle otimista por versão). A pergunta que decide: se alguém agir sobre um valor velho, o que dá errado, e dá para desfazer?
- **Coordenação: separar exclusão mútua de cópia única.** "Só uma instância baixa" é um lock com **lease** (prazo que expira se o dono morrer). "Todas usam a mesma versão" é um armazenamento compartilhado com a versão atual. O ZooKeeper (e o etcd, com Raft) oferece lock por nó efêmero, eleição de líder e watch para aviso imediato, mas é infraestrutura nova. O Postgres do produto cobre o caso: `pg_try_advisory_lock` ou uma tabela de lease, a cópia gravada com o UUID da versão como chave e `LISTEN/NOTIFY` se for preciso aviso. Como gravar a mesma versão duas vezes não faz mal (idempotência), o lock é só otimização, não protege a correção.
- **Melhor que coordenar é não precisar:** um job agendado (Cloud Scheduler e Cloud Run Job) baixa e publica, e as instâncias só leem. Um escritor único dispensa o lock, como a carga separada da leitura no E9.
- **Quando o lock distribuído se justifica:** quando dois donos ao mesmo tempo corrompem dados. Aí ele precisa de **fencing token** (número crescente que o armazenamento confere, recusando o dono antigo que voltou de uma pausa longa achando que ainda tinha o lock).

## 8. Glossário

- **Monólito:** uma aplicação que roda e é implantada como uma unidade só.
- **Monólito modular:** um monólito dividido em módulos por domínio, com fronteiras e interfaces explícitas.
- **Microsserviços:** muitos serviços pequenos, cada um com deploy e dados próprios, que conversam pela rede.
- **Monorepo:** vários projetos num repositório só. Escolha de organização, não de execução.
- **Polyrepo:** um repositório por projeto ou serviço.
- **Contrato:** a descrição pública de como falar com um serviço (aqui, OpenAPI). A única coisa que serviços compartilham.
- **Acoplamento:** quanto uma mudança numa parte obriga a mudar outra.
- **Dono dos dados:** o único serviço que lê e escreve um dado; os outros pedem a ele.
- **Bola de lama:** monólito sem fronteiras, em que tudo depende de tudo.
- **Consistência forte (linearizável):** depois que um valor muda, toda leitura, em qualquer lugar, devolve o valor novo.
- **Consistência eventual:** sem novas mudanças, todas as cópias acabam iguais; até lá, leituras podem divergir.
- **Leituras monotônicas:** quem já leu uma versão nunca recebe depois uma mais antiga.
- **Lease:** lock com prazo; se o dono some, o prazo vence e outro pode assumir.
- **Fencing token:** número crescente entregue com o lock, que o armazenamento usa para recusar escritas de um dono antigo.
