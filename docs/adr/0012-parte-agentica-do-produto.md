# ADR 0012: Parte agêntica com MCP como fronteira das ferramentas, RAG no Postgres e chat só com login

- **Status:** aceita (2026-12-18); modelo, divisão dos textos, avaliação e framework do agente serão medidos no laboratório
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

## Consequências
- **Positivas:** uma definição de ferramenta, usada pelo próprio chat e por clientes externos (o MCP é exercitado todo dia); nenhuma peça nova sempre ligada; o custo variável fica atrás de login, cota e orçamento; as regras da constituição valem no chat como valem na API.
- **Negativas:** uma camada de protocolo entre agente e código, mesmo em memória; dependência de um serviço externo para rastreamento (mitigada pelo OpenTelemetry); o chat não serve anônimos.

## Conceito para estudar
- **Agente com ferramentas** (*tool calling*): o modelo decide o que chamar; o código executa e devolve dado verificável.
- **Protocolo como contrato:** o MCP é para ferramentas de IA o que o OpenAPI é para APIs HTTP; portas e adaptadores num padrão aberto.
- **Dogfooding:** usar a própria interface pública a mantém viva.
- **Gateway de LLM e FinOps de IA:** custo variável por pedido, o oposto das peças sempre ligadas do E12, pede cota e medição por função.
- **Avaliação offline com conjunto de referência** (*golden set*): o teste automatizado do mundo de LLM.
- **RAG híbrido:** busca densa e por termos, fundidas, porque nome de lei e número de artigo são termos exatos.
