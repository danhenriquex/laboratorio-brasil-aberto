# Research: R1 — Embeddings abertos e comerciais

Conferido em 2026-12-23. Os catálogos e preços mudam: cada item diz de onde veio o dado.

## R1. Os modelos

- **Decisão:**

  | Modelo | Onde roda | Parâmetros | Dimensão | Licença | Papel |
  |---|---|---|---|---|---|
  | `BAAI/bge-m3` | local | cerca de 568 M | 1.024 | MIT | a base do R0 |
  | `intfloat/multilingual-e5-large` | local | 560 M | 1.024 | MIT | aberto multilíngue clássico |
  | `Snowflake/snowflake-arctic-embed-l-v2.0` | local | 568 M | 1.024 | Apache 2.0 | aberto feito para busca, sobre a mesma base do BGE-M3 |
  | `openai/text-embedding-3-large` | OpenRouter | não divulgado | 3.072 **[a conferir na indexação]** | comercial | comercial de referência |
  | `google/gemini-embedding-2` | OpenRouter | não divulgado | **[a conferir na indexação]** | comercial | comercial recente |
  | `mongodb/voyage-4-large` | OpenRouter | não divulgado | **[a conferir na indexação]** | comercial | opcional (primeiro corte) |

  Quem estuda aprova esta lista antes da primeira indexação paga (FR-001).

- **Motivo:**
  - **Os três locais** existem no Hugging Face sem login, com `sentence-transformers` declarado e sem código remoto (API do Hugging Face, 2026-12-23). Com até cerca de 600 M de parâmetros, cabem na CPU de 8 GB, como o BGE-M3 coube no R0 (pico de 1,9 GB).
  - **Os comerciais** estão no catálogo de embeddings do OpenRouter (`/api/v1/embeddings/models`, 43 modelos em 2026-12-23):
    - o OpenAI é o comercial mais usado como referência;
    - o Gemini Embedding 2 é o mais recente de um grande provedor;
    - o Voyage é feito para busca.
  - **O Arctic Embed** foi construído sobre a mesma base do BGE-M3 (`bge-m3-retromae`), com outro treino para busca. Ele mostra quanto o treino muda o resultado com a mesma arquitetura.
- **Descartados:**
  - `Qwen/Qwen3-Embedding-0.6B` e `qwen/qwen3-embedding-8b`: estavam no plano e saíram por decisão de quem estuda (2026-12-23);
  - `google/embeddinggemma-300m`: exige login e aceite de termos no Hugging Face;
  - `perplexity-ai/pplx-embed-v1-0.6b` e `jinaai/jina-embeddings-v3`: exigem `trust_remote_code`, ou seja, rodar código do repositório do modelo; o jina também é não comercial;
  - `cohere/embed-5-pro`: o mesmo preço do Voyage, sem trazer um contraste novo;
  - modelos de 4 B ou mais, rodando localmente: não cabem com folga em 8 GB.

## R2. Acesso aos comerciais

- **Decisão:** um `POST` em `https://openrouter.ai/api/v1/embeddings`, no formato da OpenAI (`model`, `input` em lista), com a chave `OPENROUTER_API_KEY` que o R0 já usa. A chamada sai pelo `httpx`, que já é dependência, com prazo, lotes de 64 textos e tratamento de erro como o do adaptador do R0.
- **Motivo:**
  - o catálogo do OpenRouter tem os três modelos, então não é preciso chave nova;
  - o `httpx` dá controle do corpo e do custo, e os testes simulam a chamada com o `respx`, como no E10;
  - o LiteLLM traria de volta a armadilha do import com rede.
- **A conferir na implementação:**
  - se a resposta traz `usage.cost`, como nas chamadas de chat do R0; sem ele, o custo é estimado pelos tokens (`usage.prompt_tokens`) e pelo preço do catálogo, marcado "estimado";
  - se algum modelo aceita um tipo de entrada (pergunta ou documento) pelo OpenRouter. O catálogo lista `supported_parameters` vazio para os três. Sem ele, pergunta e trecho vão como texto puro, e isso fica registrado.
- **Alternativas:** a chave de cada provedor (três chaves novas, sem ganho para a medição); o LiteLLM `embedding()`.

## R3. O formato de pergunta e de trecho

- **Decisão:**

  | Modelo | Pergunta | Trecho | Fonte |
  |---|---|---|---|
  | BGE-M3 | texto puro | texto puro | como no R0 |
  | multilingual-e5-large | `query: <pergunta>` | `passage: <trecho>` | cartão do modelo: "Each input text should start with 'query: ' or 'passage: '" |
  | Arctic Embed L v2.0 | `query: <pergunta>` | texto puro | `config_sentence_transformers.json` do modelo (`prompts.query = "query: "`) e o cartão: prefixo só na pergunta |
  | comerciais | texto puro | texto puro | R2 |

  O formato fica na configuração (`embedding.formato`).
- **Motivo:** cada modelo foi treinado com um formato; usar outro mede o modelo mal usado (FR-002). 
- **Alternativas:** usar os modelos sem o formato; mediria o modelo mal usado.

## R4. Vetores guardados

- **Decisão:**
  - Os vetores do corpus e das perguntas ficam em `dados/vetores/<modelo>/<versao-do-corpus>/`, fora do Git:
    - `trechos.npz` e `perguntas.npz`, com a chave igual ao SHA-256 do texto já formatado;
    - `indice.json`, com o estado e as medidas.
  - Uma rodada usa só vetores guardados de um índice `completo`. Faltando algum, ela recusa e pede `indexar`.
- **Motivo:**
  - o comercial pode mudar sem aviso, e vetorizar a cada rodada custa;
  - com os vetores guardados, a rodada se repete idêntica (SC-002);
  - a chave pelo texto formatado invalida o vetor quando o formato muda.
- **Alternativas:** guardar só os do corpus, como no R0; a pergunta do comercial seria paga e talvez diferente a cada rodada.

## R5. As medidas da indexação

- **Decisão:** o `indice.json` de cada modelo registra:
  - a data e o estado (`completo` ou `incompleto`, com o motivo);
  - a dimensão, os bytes do `trechos.npz` e o tempo total;
  - os trechos cortados pelo limite do modelo, contados pelo tokenizador nos locais;
  - nos locais, o pico de memória (`resource.getrusage`) e o tamanho do modelo em disco;
  - nos comerciais, os tokens, o custo e a fonte do custo;
  - a latência p50 e p95 da vetorização da pergunta, uma pergunta por vez, as 69 do conjunto;
  - no comercial, o custo estimado por mil perguntas.

  O `indice.json` é copiado para `indices/<modelo>.json`, versionado.
- **Motivo:** o FR-006 e o FR-007. A latência da pergunta só faz sentido medida na vetorização: na rodada, a pergunta já vem do cache.
- **Observação:** o maior trecho do corpus tem 627 caracteres, abaixo do limite de 512 tokens do e5, então não se espera corte. A contagem fica para confirmar.

## R6. Custo e teto

- **Decisão:**
  - **Preços** do catálogo do OpenRouter em 2026-12-23, por milhão de tokens de entrada: OpenAI US$ 0,13; Gemini US$ 0,20; Voyage US$ 0,12.
  - **Tamanho do que se vetoriza:** o corpus tem 245.439 caracteres, entre 61 mil e 82 mil tokens; as perguntas, 5.628 caracteres.

  | Modelo | Corpus no pior caso (82 mil tokens) |
  |---|---|
  | OpenAI 3-large | US$ 0,011 |
  | Gemini 2 | US$ 0,016 |
  | Voyage 4 large | US$ 0,010 |

  Os três somam menos de US$ 0,04, contra o teto de US$ 0,50 do SC-004.
  - **Trava:**
    - cada configuração comercial tem `teto_por_indexacao_usd: 0.10`;
    - antes de cada lote, o código confere o gasto da indexação mais o pior caso do lote (caracteres ÷ 3 × preço) contra esse teto, e o total do orçamento contra os US$ 2,00;
    - o gasto vai para o `orcamento.json` do R0, com a indexação como lançamento.
- **Motivo:** o mesmo mecanismo do R0 (`TetoDaRodada` e `Orcamento`), aplicado à indexação.

## R7. O teste pareado

- **Decisão:** a comparação traz dois números para o recall@30 total, sobre as 59 perguntas pareadas:
  - **teste do sinal**, exato e bilateral: sobre as perguntas que ganharam e perderam, sem os empates. Conta como "passa do acaso" quando p < 0,05;
  - **intervalo de 95% da diferença média por bootstrap pareado:** 10.000 reamostragens das perguntas, com a semente 14.
- **Motivo:**
  - o teste do sinal é o que o "ganhou, perdeu e empatou" do R0 já sugere, e se calcula à mão (binomial com p = 0,5);
  - o bootstrap mostra o tamanho da diferença, não só se ela existe;
  - os dois se fazem sem dependência nova (`math.comb` e `numpy`).
- **Alternativas:** o teste de Wilcoxon, que lida mal com muitos empates e com recall discreto; o teste t pareado, que supõe normalidade.

## R8. As sanções separadas

- **Decisão:** cada rodada registra o recall@30 agregado de dois grupos:
  - os essenciais que são sanções (`_dpg` no id);
  - os demais essenciais.

  Os dois contam os essenciais de todas as perguntas juntos, e não a média por pergunta. Na rodada do R0, isso dá 6 de 39 sanções e 57 de 112 demais.
- **Motivo:** é o número que testa o teto de 0,781 da hipótese. Agregado, ele não depende de quantos essenciais cada pergunta tem.

## R9. A tabela lado a lado

- **Decisão:** o comando `rag-trilha tabela <rodada>...` escreve um markdown com uma linha por rodada:
  - o modelo, o recall@30 total e por tipo, o nDCG@10 e as sanções;
  - a dimensão, o espaço, o tempo de indexação, a latência da pergunta e o custo de indexar e por mil perguntas.

  Os dados de custo vêm do `indices/<modelo>.json`.
- **Motivo:** o FR-010 e a leitura do `RESULTS.md`.

## R10. Testes sem rede

- **Decisão:**
  - o adaptador do OpenRouter é testado com o `respx`: resposta certa, `usage.cost` presente e ausente, erro 4xx e 5xx, prazo, chave fora das mensagens e teto atingido no meio dos lotes;
  - os modelos locais são testados pelo embedding falso, com os formatos;
  - a trava do SC-008 do R0 continua: a sessão falha se carregar `sentence_transformers`, `torch` ou `litellm`.
- **Motivo:** Constituição IV, FR-013 e SC-007.
