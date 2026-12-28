# ADR 0012: Parte agêntica com MCP como fronteira das ferramentas, RAG no Postgres e chat só com login

- **Status:** aceita (2026-12-18); revisada em 2026-12-28 com o que a trilha de RAG mediu (divisão, embedding, busca, banco, reranker e abstenção); o modelo do redator, o framework do agente e a prova do MCP ainda serão medidos no laboratório
- **Data:** 2026-12-18
- **Experimento de origem:** nenhum ainda. Vem da fase de arquitetura do produto (`docs/arquitetura-produto.md`, bloco 5) e parte do desenho original do quadro de arquitetura do usuário (guardrails → roteador → caminhos → LLM → resposta com fonte). Se apoia no E10 (dispositivo com id LexML, recusa de linguagem de conselho), no E5 (SAC e Price) e nas ADRs [0006](0006-portabilidade-do-produto.md), [0007](0007-autenticacao-e-autorizacao-do-produto.md), [0008](0008-fronteira-dos-modulos-do-produto.md), [0009](0009-comunicacao-entre-modulos-do-produto.md) e [0010](0010-hospedagem-e-execucao-do-produto.md).

## Contexto
O roteiro deixava MCP, RAG e chatbot para depois do backend, mas a arquitetura precisa dizer agora onde eles entram, porque fronteira, lugar do dado e custo variável são caros de mudar. Modelo, divisão dos textos e avaliação, ao contrário, só se decidem medindo.

## Decisão
**Princípio: o LLM conversa, o código calcula.** O LLM entende a pergunta, escolhe a ferramenta e redige. Números, textos legais e simulações vêm de ferramentas determinísticas que devolvem o dado com fonte e `conferido_em`, e a resposta cita isso (Constituição: fonte e data em todo dado; "não encontrei").

1. **Módulo `assistente` no monólito**, com schema próprio para conversas, uso e orçamento (ADR 0008). Gatilho para separar a implantação: respostas longas em streaming ocuparem as instâncias da API. Nesse caso, a mesma imagem sobe com outro ponto de entrada como serviço separado no Cloud Run; o código não se separa.
2. **MCP como fronteira única das ferramentas.** O servidor MCP do produto expõe as ferramentas (`indicadores_empresa`, `series_economia`, `dispositivo_norma`, `simular_credito`…) sobre o `api.py` dos módulos (ADR 0009), além de *resources* (texto de norma por versão) e *prompts*. O chat do produto é um **cliente MCP** no mesmo processo, por transporte em memória; clientes externos usam transporte HTTP, com OAuth e o Keycloak como servidor de autorização (detalhes da especificação: não verificado). Ferramentas de leitura pública podem ser abertas, com limite; as que custam ou tocam dado do usuário exigem login.
3. **RAG no Postgres:** `pgvector` para a busca densa e a busca textual em português (`tsvector`) para a híbrida, no Cloud SQL que já existe. A unidade de indexação é o dispositivo com id LexML (E10). Estimativa de guardanapo: alguns milhares de dispositivos do CTB, dezenas de MB de vetores.
4. **LLM por LiteLLM como biblioteca** (não o proxy, que seria mais uma peça sempre ligada), com interface única, troca de provedor e fallback; o provedor fica atrás de uma porta (ADR 0006). **Rastreamento no Langfuse gerenciado**, plano gratuito (limites: não verificado), alimentado por OpenTelemetry; o Langfuse auto-hospedado pede várias peças ligadas e fica para o laboratório.
5. **Chat só com login** (papel `usuario`), com **cota diária por usuário** e **orçamento por função** gravados em `assistente`. O chat é a única parte com custo por pedido. Resolve a pendência "cota por usuário" da ADR 0007 para o chat; a leitura pública continua aberta.
6. **Guardrails.** Entrada: mascarar dados pessoais e detectar injeção de prompt. Saída: recusar recomendação de investimento (Constituição VIII, como o teste de linguagem de conselho do E10); em tema jurídico, citar norma e vigência; abster-se com "não encontrei" quando a resposta não vier das ferramentas.
7. **Framework do agente confinado a `assistente`**, nunca no domínio (ADR 0006). Candidato: LangGraph, porque o roteador do desenho vira um grafo explícito. A escolha final sai da prova no laboratório.

## Prova no laboratório
Respondendo, para esta parte, à pendência da ADR 0004 ("experimentar aqui antes ou nascer no produto"): experimenta-se aqui antes.
- **Trilha de RAG R0 a R9** (conjunto de avaliação, embeddings, divisão do texto, busca híbrida, reranker, transformação da pergunta, contexto no trecho, gate de abstenção, RAG agêntico, GraphRAG), mudando uma coisa por vez sobre o mesmo conjunto de referência e detalhada no roteiro. O ChromaDB pode servir de comparação.
- **Prova do MCP:** servidor sobre serviços do laboratório, cliente em memória e remoto com OAuth pelo Keycloak; custo da camada de protocolo.
- **Comparação de modelos:** qualidade, latência e custo por mil respostas no conjunto de referência, via LiteLLM. Nenhum preço de token é assumido antes de medir.
- **Conjunto de referência:** as perguntas do roteiro e as respostas conferidas do E10.

## Revisão em 2026-12-28: o que a trilha de RAG mediu

A trilha de RAG mediu, do R0 ao R7, uma camada por vez, as 69 perguntas sobre o CTB do conjunto do R0:
- 46 para responder;
- 13 de caso concreto;
- 10 fora do escopo.

O corpus é a compilação do E10, com 1.910 dispositivos com texto. O gasto foi de US$ 0,57, de um teto de US$ 2,00. O histórico e as hipóteses de cada passo estão em [`docs/trilha-rag.md`](../trilha-rag.md).

**A configuração que ganhou:**

| Camada | Escolha | Número que decidiu | Tempo e custo por pergunta |
|---|---|---|---|
| Embedding (R1) | Gemini Embedding 2, por API | recall@30 de 0,753, contra 0,474 do BGE-M3 | ≈ 630 ms; indexar o corpus custa ≈ US$ 0,01 por versão |
| Divisão (R2) | pequeno→grande: busca pelo dispositivo, entrega o artigo | recall com 4.000 caracteres de 0,797 para 0,939; as 39 sanções nos 30 | — |
| Busca (R3) | só a densa | 0,754 com 2.000 caracteres, contra 0,633 da híbrida com BM25 (RRF, k 60) | 1,5 ms |
| Banco (S1) | pgvector, HNSW em `halfvec`, `ef_search` 100, varredura iterativa ligada | o mesmo recall da busca exata; o filtro por vigência só funciona com a varredura iterativa | 3,3 ms dentro do banco; 40 MB |
| Reranker (R4) | Voyage (`mongodb/rerank-3`) lendo o artigo, sobre os 30 primeiros | 0,842 com 2.000 caracteres e MRR de 0,983, contra 0,754 e 0,936 | ≈ 884 ms; US$ 0,40 por mil perguntas |
| Transformar a pergunta (R5) | nenhuma | nenhuma técnica passou do acaso | evita de 1,5 a 3,7 s |
| Abstenção (R7) | gate pela maior nota do reranker, com limiar de 0,627 | 9 de 10 fora do escopo recusadas, e 2 de 59 sem motivo (AUC 0,998) | nenhum a mais |

**O que muda nas decisões acima:**
- **Item 3, RAG no Postgres:**
  - **a busca fica só densa,** no `pgvector`. A busca textual (`tsvector`) não entra no RAG: no R3, a fusão com o BM25 perdeu da densa em todas as medidas, e o número de artigo já é achado pela densa (as literais ficam em 1,000 com o reranker);
  - **a indexação é por dispositivo e a entrega por artigo** (o id LexML do E10 segue como chave);
  - **o banco é o RDS para PostgreSQL** (revisão da ADR 0010 do produto, de 2026-12-27).
- **Reranker comercial, novo:**
  - é uma chamada externa por pergunta, sem peça ligada;
  - a segunda opção é a Cohere (`rerank-5-pro`), que empatou dentro do acaso;
  - com as duas fora do ar, vale a ordem da densa, que perde ≈ 0,09 de recall com 2.000 caracteres;
  - o custo fica atrás do login e da cota do chat (item 5).
- **Item 6, guardrails, o "não encontrei":** ganha um gate antes do redator.
  - Se a maior nota da Voyage entre os 30 fica abaixo de 0,627, a resposta é "não encontrei", com o que o serviço cobre, e o redator não é chamado.
  - O limiar fica na configuração, junto da versão do reranker, e só vale para ela.
  - Sem a nota da Voyage, o gate não decide, e o "não encontrei" fica com o redator, como antes. Isso vale com a Cohere, cuja escala não foi calibrada, e com a ordem da densa.
- **A pergunta vai como a pessoa escreveu,** sem reescrita, múltiplas consultas ou HyDE (R5).

**O que a trilha não mediu e continua pendente:**
- o modelo que redige e o que julga (a comparação de modelos);
- o framework do agente;
- a prova do MCP.

O contexto no trecho (R6), o complemento do gate (gate por juiz e a resposta com o gate), o RAG agêntico (R8) e o GraphRAG (R9, com onde guardar o grafo) ficam no backlog, cada um com o gatilho para medir: issues #641 a #644 do laboratório.

**Ordem no produto (decisão de 2026-12-28):**
- **A primeira versão do chat (spec 004) responde sobre o CTB,** com o que a trilha provou:
  - a carga do CTB por dispositivo, com os vetores no RDS;
  - a ferramenta `dispositivo_norma` no MCP;
  - o reranker e o gate.
- **CVM e SGS entram numa versão seguinte,** pelas ferramentas sobre o `api.py` de `empresas` e `economia`. Elas pedem antes uma prova pequena no laboratório: o modelo chamando ferramentas, o MCP em memória e o framework do agente.

Esta ordem substitui a de 2026-12-23, que punha CVM e SGS primeiro e as normas depois.

**Revisitar se:**
- **o recall@30 cair abaixo de 1,000,** com um corpus maior ou com várias leis. Isso reabre o R5 e o R6;
- **o corpus passar de cerca de 100 mil vetores,** ou o p95 dentro do banco passar de 50 ms. Isso reabre o S1, com o Qdrant como primeiro candidato;
- **as perguntas reais do chat mostrarem outra faixa de nota fora do escopo.** Isso pede recalibrar o limiar do gate;
- **o reranker, a leitura ou o número de candidatos mudar.** Isso pede medir de novo o R4 e o R7;
- **as perguntas reais pedirem várias buscas** (R8) **ou relações entre normas** (R9).

## Consequências
- **Positivas:** uma definição de ferramenta, usada pelo próprio chat e por clientes externos (o MCP é exercitado todo dia); nenhuma peça nova sempre ligada; o custo variável fica atrás de login, cota e orçamento; as regras da constituição valem no chat como valem na API.
- **Negativas:** uma camada de protocolo entre agente e código, mesmo em memória; dependência de um serviço externo para rastreamento (mitigada pelo OpenTelemetry); o chat não serve anônimos.

## Conceito para estudar
- **Agente com ferramentas** (*tool calling*): o modelo decide o que chamar; o código executa e devolve dado verificável.
- **Protocolo como contrato:** o MCP é para ferramentas de IA o que o OpenAPI é para APIs HTTP; portas e adaptadores num padrão aberto.
- **Dogfooding:** usar a própria interface pública a mantém viva.
- **Gateway de LLM e FinOps de IA:** custo variável por pedido, o oposto das peças sempre ligadas do E12, pede cota e medição por função.
- **Avaliação offline com conjunto de referência** (*golden set*): o teste automatizado do mundo de LLM.
- **RAG híbrido:** busca densa e por termos, fundidas, porque nome de lei e número de artigo são termos exatos. A trilha mostrou que nem sempre compensa: com a busca pelo dispositivo e a entrega do artigo, a densa sozinha ganhou da fusão neste corpus (revisão de 2026-12-28).
- **Recuperar em duas etapas:** uma busca barata e larga (densa, 30 candidatos) e um reranker caro e estreito, que é quem mais sobe o recall com pouco texto entregue.
- **Abstenção por limiar calibrado:** a nota que o reranker já dá decide se há resposta. O limiar é um contrato com a versão do modelo e precisa ser recalibrado quando ela muda.
