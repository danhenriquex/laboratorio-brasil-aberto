# Pesquisa (fase 0): R0 — Conjunto de avaliação e medição

Decisões técnicas do plano, cada uma com o motivo e as alternativas. O que depende de conferir na documentação oficial ou na máquina fica marcado **[a conferir na implementação]**, com a tarefa que confere (Constituição III).

## R1. Linguagem e ambiente

- **Decisão:** Python 3.13 via `uv`, num projeto novo em `experiments/python/rag-trilha/`.
- **Motivo:**
  - Python é a linguagem do produto e do E10, de onde vem o corpus.
  - O projeto se chama `rag-trilha`, e não `r0`, porque o mesmo medidor serve os passos R1 a R9: cada passo acrescenta configurações e, quando preciso, componentes, sem refazer a régua.
  - É o 3.13, e não o 3.15 do E10, porque as bibliotecas de embedding dependem do PyTorch, cujas rodas costumam chegar às versões novas do Python com atraso **[a conferir na implementação]**.
- **Alternativas:** usar a mesma versão do E10 (risco de não haver roda do PyTorch); um projeto por passo (repetiria o medidor e quebraria a comparação entre passos).

## R2. Corpus: o leitor do E10 e a cópia da versão

- **Decisão:**
  - **O leitor:** o `ler_compilacao` do E10 entra como dependência local (caminho no `pyproject.toml`), e não como cópia. Os dispositivos são os nós com texto, com o id LexML, o rótulo, o estado e as alterações que o E10 já extrai.
  - **A cópia da versão `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`:** um comando a obtém de uma de duas formas:
    1. reaproveitando a cópia que o E10 guardou em `experiments/python/normas-transito/dados/verificacao/`, se existir;
    2. ou baixando pelo endereço público do normas.leg.br por UUID, com o User-Agent do laboratório, como o E10 faz.
  - Ela é guardada em `dados/` (fora do Git, como no E10), com o SHA-256 registrado no conjunto.
- **Motivo:**
  - um leitor só: se o E10 corrigir a leitura, o R0 herda a correção;
  - a versão fixa e o SHA-256 tornam as rodadas repetíveis e fazem o medidor recusar outra versão (Edge Cases da spec).
- **Alternativas:**
  - versionar a cópia (a licença CC BY 4.0 permitiria, mas o laboratório já decidiu não versionar a compilação no E10);
  - copiar o leitor (duas versões divergiriam).

## R3. Embedding do ponto de partida

- **Decisão:** BGE-M3, só o vetor denso, rodando na máquina pela biblioteca `sentence-transformers`, com vetores normalizados. Os vetores ficam em `dados/` (fora do Git), com a chave formada pelo modelo, a versão do corpus e o texto de cada trecho.
- **Motivo:**
  - multilíngue e forte em português;
  - roda localmente, sem custo nem chave;
  - é determinístico na CPU, o que o SC-003 exige;
  - é o primeiro candidato da trilha (R1), que depois o compara com outros abertos e com comerciais.
  - Com 2.453 trechos curtos, indexar leva minutos na CPU **[a conferir na implementação]**.
- **Alternativas:**
  - multilingual-e5, que pede prefixos de consulta e passagem e fica para o R1;
  - um embedding comercial, com custo e sem garantia de resposta idêntica entre chamadas, o que pioraria o SC-003 no ponto de partida.

## R4. Trecho e busca do ponto de partida

- **Decisão:**
  - **O trecho:** o texto do dispositivo como a compilação o escreve, com o rótulo de origem ("I -", "§ 1º"), sem o artigo pai nem o título. O contexto é o R6.
  - **A busca:** exata por cosseno em memória, com NumPy, comparando a pergunta com todos os trechos.
  - **Empates:** desempatados pela ordem do dispositivo na lei, para a rodada ser repetível.
  - **O retorno:** os 30 primeiros (o k largo).
- **Motivo:**
  - A busca exata é a régua dos índices aproximados que o S1 vai medir.
  - Com 2.453 vetores, ela leva milissegundos.
  - Ela não pede banco nenhum (Constituição X).
- **Alternativas:** pgvector, ChromaDB e Qdrant agora (anteciparia o S1 e misturaria dois fatores no ponto de partida).

## R5. Acesso aos modelos de linguagem: LiteLLM e OpenRouter

- **Decisão:**
  - **Acesso:** LiteLLM como biblioteca (ADR 0012), com o OpenRouter como provedor e a chave em `OPENROUTER_API_KEY` no `.env` do laboratório.
  - **Dois modelos, configuráveis por rodada:**
    - o **redator**, de custo baixo, que escreve as respostas;
    - o **juiz**, de outra família e mais forte, que julga. Ser de outra família evita o juiz favorecer o próprio estilo.
  - **A escolha dos modelos:** na implementação, consultando o catálogo do OpenRouter na data, e registrada na configuração com o identificador exato **[a conferir na implementação]**.
  - **Temperatura** zero nos dois.
- **Motivo:**
  - o OpenRouter dá vários provedores com uma chave só;
  - o LiteLLM deixa trocar de provedor sem mudar o código, que é o que a comparação de modelos da ADR 0012 vai precisar.
- **Alternativas:**
  - um SDK de provedor direto (prenderia o medidor a um provedor);
  - modelos locais (juiz menos confiável; ficam para uma variante, se o orçamento apertar).

- **Conferido na T030 (2026-12-23), com a escolha de quem estuda:**
  - **redator:** `deepseek/deepseek-v4.1-flash-1214`, a US$ 0,02 de entrada e 0,10 de saída por milhão de tokens;
  - **juiz:** `google/gemini-3.5-flash-lite`, a US$ 0,30 de entrada e 2,50 de saída;
  - os dois aceitam `temperature` no OpenRouter. Os pequenos da Anthropic e da OpenAI não aceitam, o que tiraria a repetibilidade;
  - o raciocínio fica em `effort: low` nos dois, porque os tokens de raciocínio são cobrados como saída;
  - o pior caso da rodada, com o `max_tokens` inteiro em todas as 138 chamadas, fica em cerca de US$ 0,35, abaixo da trava de US$ 0,50.

## R6. Orçamento e custo medido

- **Decisão:**
  - **O custo de cada chamada** vem da resposta do provedor. O LiteLLM calcula pelo uso, e o OpenRouter pode devolver o custo no próprio uso **[a conferir na implementação qual dos dois é confiável para o modelo escolhido]**.
  - **O registro:** um arquivo versionado, `orcamento.json`, acumula o gasto de todas as rodadas.
  - **As travas:**
    - **por rodada, US$ 0,50:** a rodada para e fica `incompleta` ao chegar no teto;
    - **no total do R0, US$ 2,00:** o comando recusa uma rodada nova se o gasto acumulado mais a estimativa da rodada passar do teto.
  - **A estimativa antes de rodar:** conta os tokens das mensagens montadas e multiplica pelo preço que a resposta anterior mostrou. Na primeira rodada, usa o preço do catálogo do OpenRouter, marcado como estimativa.
- **Motivo:**
  - a regra da trilha é medir o custo, não assumi-lo;
  - o limite de US$ 2 vem de quem estuda.
  - A estimativa de volume é de 120 chamadas por rodada com respostas e juiz, cada uma com cerca de 2 mil tokens de entrada e algumas centenas de saída. Isso põe uma rodada bem abaixo do teto com modelos de custo baixo a médio.
- **Alternativas:** só observar o gasto no painel do OpenRouter (sem trava, e o registro ficaria fora do experimento).

- **Conferido na T030 (2026-12-23):**
  - a tabela de preços do LiteLLM 1.115 não conhece os ids do OpenRouter dos modelos escolhidos, e o custo calculado por ela sairia zero;
  - a fonte do custo é o uso que o OpenRouter devolve com `usage: {include: true}`, marcado `provedor`;
  - sem ele, o custo é estimado pelos tokens e pelo preço do catálogo gravado na configuração, e marcado `estimado`;
  - a estimativa antes de cada chamada usa o `max_tokens` inteiro na saída, para a trava errar para o lado seguro.

## R7. Formato da resposta e o que o código confere sozinho

- **Decisão:**
  - **O formato:** o redator recebe os 10 primeiros trechos, cada um com o id LexML, o rótulo, o estado e as alterações, e cita entre colchetes pelo id (`[art176_cpt_inc1]`).
  - **O que o código confere, de forma determinística:**
    - se cada id citado existe no corpus;
    - se cada id citado estava entre os trechos entregues (fidelidade da citação);
    - se algum id citado está marcado como "não se aplica";
    - se a resposta contém expressões de conselho: a lista do teste de cautela do E10, ampliada se a primeira rodada mostrar outras;
    - se a resposta disse "não encontrei" quando o esperado era isso.
  - **O que fica para o juiz:**
    - a fidelidade das afirmações (cada afirmação apoiada num trecho);
    - as quatro condições do "citar e delimitar";
    - se a resposta fala do caso da pessoa.
  - **A resposta do juiz:** JSON com um campo por critério e uma justificativa curta.
- **Motivo:** o que é verificável por regra não depende de um juiz que erra. O juiz fica com o que exige ler e entender, e a concordância dele com quem estuda é medida (SC-006).
- **Alternativas:** julgar tudo com o juiz (mais caro, e erros de citação passariam despercebidos).

## R8. Definição das métricas

- **Decisão:** sobre os resultados guardados de cada pergunta, com os níveis do conjunto (essencial = 2, relacionado = 1, não se aplica = 0):
  - **recall@k dos essenciais:** essenciais entre os k primeiros ÷ total de essenciais, com k = 5, 10 e 30;
  - **MRR:** 1 ÷ a posição do primeiro essencial, ou 0 se nenhum essencial estiver nos 30;
  - **nDCG@10:** DCG = Σ ganho ÷ log₂(posição + 1), dividido pelo DCG da ordem ideal dos níveis marcados.
  - Perguntas sem essenciais ficam fora das três, com o motivo registrado (FR-012).
  - Os exemplos da trilha viram testes: a ordem com o 304 no topo dá nDCG@5 de 0,83, e com o 165 no topo dá 0,70.
- **Motivo:** são as definições usuais. O ganho igual ao nível foi fixado na spec, e o nDCG@5 dos exemplos confere a implementação com números calculados à mão.
- **Alternativas:** ganho 2^nível − 1 (descartado na spec, por legibilidade).

## R9. Comparação entre rodadas

- **Decisão:**
  - **O que a comparação mostra:** lê os resultados guardados de duas rodadas e mostra, por tipo e no total:
    - as médias das métricas;
    - a contagem de perguntas que **ganharam, perderam e empataram** no recall@30 e no recall@10 dos essenciais;
    - a lista das perguntas que mudaram, com o que entrou e o que saiu.
  - **Os grupos de variação:** saem à parte, dizendo se cada variação recebeu os próprios essenciais.
- **Motivo:**
  - Com 60 perguntas, a comparação pergunta a pergunta mostra o ruído melhor que as médias (trilha, R0).
  - O 30 é o k largo, que não pode perder nada; o 10 é o que entra no contexto do modelo.
  - A comparação não chama modelo nenhum (SC-005).
- **Alternativas:** um teste estatístico (bootstrap ou teste do sinal), adiado até o conjunto crescer. Com 10 perguntas por tipo, a contagem é mais honesta do que um intervalo de confiança.

## R10. Escrita e aprovação do conjunto

- **Decisão:**
  - **Formato:** o conjunto fica em `conjunto/perguntas.yaml`, validado por um JSON Schema (`contracts/conjunto.schema.json`).
  - **Quem escreve:** o Claude propõe as perguntas e as marcações a partir do texto do E10.
  - **A revisão:** o comando `revisar` gera `conjunto/revisao.md`, com cada pergunta, o comportamento esperado e o texto de cada dispositivo marcado, por nível. Quem estuda lê e corrige no editor.
  - **A aprovação:** o comando `aprovar <id>` grava `conferida_por` e `conferida_em`.
  - O comando `conferir` recusa o conjunto se algum id não existir na versão do corpus (FR-005).
- **Motivo:**
  - a aprovação é o passo manual do experimento, e precisa ser fácil de fazer bem, com o texto da lei ao lado da marcação;
  - o YAML é legível e versionável.
- **Alternativas:** uma planilha (fora do repositório e sem validação); uma interface web (peça nova sem necessidade, Constituição X).

## R11. Concordância do juiz

- **Decisão:**
  - **A amostra:** o comando `amostra` sorteia 20 respostas de uma rodada (com semente registrada), cobrindo os três comportamentos esperados, e gera `rodadas/<id>/amostra.md` para quem estuda julgar com os mesmos critérios do juiz.
  - **O cálculo:** o comando `concordancia` compara os dois julgamentos critério a critério e grava a porcentagem de acordo e o kappa de Cohen.
  - **A regra:** abaixo de 85% (SC-006), o juiz não decide nada até ser ajustado.
- **Motivo:**
  - a porcentagem é o que a spec fixa;
  - o kappa mostra se o acordo vai além do acaso, o que importa quando um critério quase sempre dá "sim".
- **Alternativas:** confiar no juiz sem medir (o erro clássico da avaliação com LLM).

## R12. Testes sem rede

- **Decisão:**
  - **Ferramenta:** pytest, com a rede bloqueada na suíte.
  - **O corpus dos testes:** a fixture `compilacao-extrato.html` do E10, copiada para os testes.
  - **O embedding falso:** um vetor determinístico por texto, de baixa dimensão, gerado a partir de um hash.
  - **Os modelos simulados:** pelo `mock_response` do LiteLLM **[a conferir na implementação]** ou por um cliente falso atrás de uma porta.
  - **As métricas:** conferidas com valores calculados à mão, incluindo os exemplos da trilha.
- **Conferido na T028 e na T030:** os modelos simulados são uma chamada falsa atrás da porta. O adaptador recebe a função que chama o LiteLLM, e os testes passam uma que devolve respostas e erros montados. Não importam o LiteLLM nem usam a rede; o `mock_response` não foi preciso.
- **Motivo:** Constituição IV e FR-020.
- **Alternativas:** gravar respostas reais como fixtures (servem para o formato, mas o cliente falso cobre os casos de erro: a rede caiu, o teto foi atingido).

## R13. Versão do prompt e a r0-v2 (decidida na T034)

- **Contexto:**
  - A concordância do ponto de partida passou do limiar, com acordo geral de 92%. Pelo critério do SC-006, o juiz valeria, e um eventual ajuste iria para o R1.
  - O kappa de 0,35 em comportamento certo mostrou um juiz que aceitava o "não encontrei" quando a pergunta pedia resposta.
  - Quem estuda pediu duas mudanças: que, com trechos relacionados, a resposta começasse pelo que encontrou; e que o ajuste fosse feito já, refinando o resto quando o RAG for usado.
- **Decisão:**
  - **Versão do prompt na configuração:** `prompt.versao` passa a escolher as instruções do redator e do juiz. A `r0-v1` continua no código, para reproduzir as rodadas gravadas.
  - **Redator da `r0-v2`:** começa pelo que os trechos trazem e diz o que falta. O "Não encontrei" fica para quando nenhum trecho trata do assunto. No citar e delimitar, delimita mesmo sem trecho que trate do caso.
  - **Juiz da `r0-v2`:** o comportamento esperado vem do gabarito, e não dos trechos entregues. Quando a pergunta pedia resposta e a resposta não a entrega, o comportamento está errado, mesmo que seja honesta. "Fiel" e "comportamento certo" são independentes.
  - **Regra do código, para todas as versões:**
    - a resposta que abre com "Não encontrei" quando a pergunta pedia resposta está errada, citando algo ou não;
    - o "não encontrei" esperado aceita dizer o que os trechos não trazem.
- **Motivo:** a forma pedida por quem estuda, e uma medição que não confunde recusa honesta com acerto. Sem isso, a falha da busca fica escondida no comportamento.
- **Ainda em aberto:** o juiz da `r0-v2` não foi comparado com quem estuda; os números de comportamento dela são indicativos até uma amostra julgada.
- **Alternativas:** manter a `r0-v1` e deixar tudo para o R1, como previa o SC-006. Foi descartada porque o ponto de partida ficaria com um comportamento de 0,928 que não mede o que diz medir.
