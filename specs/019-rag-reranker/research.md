# Research: R4 — Reranker sobre os 30 primeiros

Conferido em 2026-12-27. O que só tem indício de terceiros fica "a conferir" na verificação real (T003), contra o modelo instalado e uma chamada de verdade.

## R1. Os candidatos e a entrega

- **Decisão:** os candidatos são os 30 primeiros artigos da densa do R3, pelo pequeno→grande: a busca exata em NumPy sobre os vetores guardados do R1, com os artigos na ordem do primeiro dispositivo achado (`artigos_na_ordem`). O reranker reordena só esses 30; do 31º em diante, a ordem continua a da densa. A entrega de 2.000, 4.000 e 8.000 caracteres caminha pela ordem nova.
- **Por quê:** o recall@30 já é 1,000, e o que o R4 mede é a ordem. Manter a cauda igual faz o recall@30 continuar o mesmo (SC-001), e a diferença entre as rodadas fica só no topo.
- **Por que a busca exata, e não o pgvector:** o S1 mostrou que o pgvector escolhido (HNSW, `ef_search` 100) dá o mesmo recall da exata. Tirar os candidatos da exata dispensa o contêiner e não mistura a variação do grafo com a do reranker.
- **Alternativas descartadas:** reranquear os 100 primeiros dispositivos, antes de agrupar em artigos. Isso mudaria quais artigos entram nos 30, e o R4 deixaria de medir só a ordem. Fica como ideia, não como variante.

## R2. As duas leituras

- **Artigo entregue:** o texto do artigo que a rodada entrega (o trecho "grande" do pequeno→grande), inteiro até o limite do modelo. É a mesma unidade que o leitor recebe.
- **Dispositivo achado:** para cada um dos 30 artigos, os dispositivos dele achados pela densa até o 30º artigo entrar na lista. Cada dispositivo vira um par (pergunta, dispositivo), e o artigo fica com a nota do melhor deles (máximo). O número de pares por pergunta varia (no mínimo 30); a T003 mede a média.
- **Por quê o máximo:** é a regra que o pequeno→grande já usa na entrada (o artigo entra pelo melhor achado). A média puniria o artigo longo com dispositivos fora do tema.
- **Empate:** notas iguais mantêm a ordem da densa entre eles (ordenação estável). Na leitura do dispositivo, os gêmeos de texto idêntico empatam sempre; na do artigo, o caput os separa. É o que a FR-010 confere em par-07, cc-10 e vs-03.

## R3. O reranker aberto

- **Decisão:** `BAAI/bge-reranker-v2-m3`, um *cross-encoder* multilíngue sobre XLM-RoBERTa (568 M de parâmetros, licença Apache-2.0), rodando em CPU pelo `CrossEncoder` do `sentence-transformers`, que o projeto já usa.
- **Limite de texto:** a arquitetura vai até 8.192 tokens, mas o modelo foi ajustado com 1.024, e os autores recomendam `max_length=1024` ([discussão no Hugging Face](https://huggingface.co/BAAI/bge-reranker-v2-m3/discussions/9)). O R4 usa 1.024: a pergunta fica inteira e o candidato é cortado no fim. A rodada conta os candidatos cortados.
- **A conferir na T003:** que o `CrossEncoder` carrega o modelo e dá as mesmas notas do exemplo do cartão (`FlagReranker`); o tempo por par em CPU; e quantos artigos passam de 1.024 tokens.
- **Descartados:**
  - os rerankers Qwen (Qwen3-Reranker), por decisão de quem estuda;
  - o `jina-reranker-v3` e o `mxbai-rerank-*-v2`, porque usam o Qwen como base;
  - o `jina-reranker-v2-base-multilingual`, pela licença não comercial (CC-BY-NC-4.0): o resultado do R4 tem de poder ir para o produto.

## R4. Os rerankers comerciais

O OpenRouter, a chave que o laboratório já usa desde o R1, tem um endpoint próprio de rerank (`POST /api/v1/rerank`, com `model`, `query`, `documents` e `top_n` opcional) e um catálogo público (`GET /api/v1/rerank/models`). O catálogo lido em 2026-12-27 tinha 13 modelos:

| Modelo | Contexto | Preço |
|---|---|---|
| `cohere/rerank-5-pro` | 32.768 | US$ 0,05 por milhão de tokens |
| `cohere/rerank-5-fast` | 32.768 | US$ 0,02 por milhão |
| `mongodb/rerank-3` (Voyage) | 32.000 | US$ 0,05 por milhão |
| `mongodb/rerank-3-lite` (Voyage) | 32.000 | US$ 0,02 por milhão |
| `cohere/rerank-4-pro` | 32.768 | US$ 0,00275 por busca |
| `cohere/rerank-4-fast` | 32.768 | US$ 0,0022 por busca |
| `cohere/rerank-v3.5` | 4.096 | US$ 0,002 por busca |
| `nvidia/nemotron-3.5-rerank-8b` | 32.768 | US$ 0,05 por milhão |
| `amazon/rerank-v1` | 512 | US$ 0,001 por busca |
| `qwen/qwen3-reranker-*` | — | fora, por decisão de quem estuda |
| `mongodb/rerank-2.5`, `-lite` | 32.000 | geração anterior do `rerank-3` |

- **Decisão:** `cohere/rerank-5-pro` e `mongodb/rerank-3` (a Voyage, hoje da MongoDB), os dois mais novos de cada família, cobrados por token.
- **Por quê:** os dois estão entre os rerankers comerciais mais citados, aceitam o artigo inteiro (32 mil tokens, sem corte) e, cobrados por token, custam menos que os cobrados por busca para os nossos trechos curtos.
- **Descartados:**
  - os cobrados por busca (`rerank-4-*`, `v3.5`, `amazon`): cerca de US$ 0,19 por rodada, mais que todas as outras juntas;
  - o Amazon (512 tokens) e o `v3.5` (4.096): cortariam os artigos;
  - o Nemotron: a base do modelo não foi conferida, e dois comerciais bastam para a pergunta;
  - as versões *fast* e *lite*: ficam para depois, se o R4 recomendar um comercial.
- **A conferir na T003, com uma chamada pequena (aprovada antes):** o formato da resposta (`results` com `index` e `relevance_score`), se vem `usage` com o custo, e a latência de uma chamada com 30 documentos.

## R5. Custo

A estimativa usa a rodada `r2-pequeno-grande`: 30 artigos somam em média 23.634 caracteres por pergunta, e a pergunta tem 82. Com 3 caracteres por token, a conta pessimista para português, dá:
- **Artigo:** cerca de 7.900 tokens de documentos mais 30 × 27 da pergunta, ≈ 8.700 tokens por pergunta. Nas 69 perguntas, ≈ 600 mil tokens, ou **US$ 0,030 por rodada** a US$ 0,05 por milhão.
- **Dispositivo:** mais pares e mais curtos; a mesma ordem de grandeza (a T003 mede).

| Rodadas pagas | Estimativa |
|---|---|
| Cohere, artigo e dispositivo | US$ 0,06 |
| Voyage, artigo e dispositivo | US$ 0,06 |
| **R4 obrigatório** | **≈ US$ 0,12** |
| opcional: 50 candidatos, no melhor comercial | ≈ US$ 0,05 |

- **Teto do R4:** US$ 0,50 (FR-011); cada chamada de notas tem o teto da configuração e para antes de passar.
- **Orçamento da trilha:** US$ 0,26 gastos de US$ 2,00; depois do R4, cerca de US$ 0,40.
- **As notas são pagas uma vez só:** ficam guardadas, e as rodadas leem delas (FR-005).
- **Fonte do custo:** o `usage.cost` da resposta, se vier (fonte "provedor"); se não vier, tokens × preço (fonte "estimado"), como no R1.

## R6. Calor e tempo do modelo aberto

No S1, a máquina esquentou durante a montagem do grafo com 50 mil vetores, e a medida foi interrompida. Para o `bge-reranker-v2-m3`:
- `torch.set_num_threads(4)`: metade dos núcleos;
- lotes de 8 pares;
- as notas gravadas a cada pergunta, com retomada de onde parou;
- a T003 mede o tempo de 3 perguntas e projeta o total antes da rodada inteira; acima de 15 minutos, a leitura roda em partes (`--ate N`), com pausas.

A latência registrada é a do reranker por pergunta, com o modelo já carregado (a carga do modelo fica à parte).

## R7. Testes sem modelo e sem rede

- Um `Protocol` `Reranker` (`notas(pergunta, textos) -> list[float]`) e um `RerankerFalso` determinístico (palavras em comum), para os testes da ordem, da leitura, do empate e da entrega.
- O adaptador do OpenRouter testado com `respx`: o corpo enviado, a ordem pelo `index`, o custo do `usage`, os erros 4xx e 5xx com nova tentativa e a mensagem sem a chave.
- O do `sentence-transformers`: importa só ao carregar, e a trava do `conftest.py` já recusa `sentence_transformers` e `torch`.

## R8. Segredos

A mesma `OPENROUTER_API_KEY` do `.env` da raiz do laboratório, lida pela `Configuracao` do R1. A chave não entra em argumento, rodada, notas nem mensagem de erro; os testes apagam a variável do ambiente (Constituição IX).

## R9. O que fica para depois

- **ColBERT (opcional, FR-006):** um modelo de *late interaction* multilíngue e de licença aberta, escolhido na tarefa opcional, com a licença conferida. Se nenhum servir em português sem licença não comercial, a variante sai e o motivo fica no RESULTS.
- **LLM generalista como reranker:** fora de escopo (spec).
