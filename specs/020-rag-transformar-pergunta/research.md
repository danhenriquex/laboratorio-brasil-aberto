# Research: R5 — Transformar a pergunta

Decisões do plano, cada uma com o motivo e as alternativas. Preços conferidos no catálogo do OpenRouter (`/api/v1/models`) em 2026-12-27.

## R1. O modelo que transforma

- **Decisão:** `google/gemini-3.5-flash-lite`, pelo OpenRouter, com temperatura 0 e sem raciocínio (`reasoning: {enabled: false}`). Preço: US$ 0,30 por milhão de tokens de entrada e US$ 2,50 de saída.
- **Motivo:** já está no laboratório como juiz, com o adaptador do LiteLLM pronto (`modelos.py`), e é rápido. Sem raciocínio, a chamada fica curta e o tempo medido é o que o chat teria. A tarefa (reformular uma frase) não pede raciocínio.
- **Conferido na T002:** o provedor não deixa desligar o raciocínio (erro 400). Com `effort: minimal`, as três chamadas vieram com 0 token de raciocínio, e as configurações usam esse valor ([verificação real](verificacao-real-2026-12-27.md)).
- **Alternativas:**
  - `deepseek/deepseek-v4.1-flash-1214`, o redator do R0: hoje a US$ 0,15/0,60 (subiu de 0,02/0,10 desde o R0). Mais barato na saída, mas mais lento nas medições do R0. Fica como o segundo modelo opcional (FR-007).
  - `google/gemini-3.5-flash` (US$ 1,50/9,00): seis vezes mais caro, sem motivo para uma reformulação curta.
  - Modelos Qwen: fora, por escolha de quem estuda.

## R2. As três técnicas e os prompts (`r5-v1`)

Os prompts ficam no código, com versão, como os do redator e do juiz (`prompt.versao`). São escritos uma vez, antes de medir, e não mudam olhando o conjunto. Recebem só a pergunta. O nome da lei (Código de Trânsito Brasileiro) entra, porque o produto sabe em que lei busca; nada dos essenciais, do tipo da pergunta ou do texto do corpus entra.

- **Reescrita:** "Reescreva a pergunta abaixo com os termos que o Código de Trânsito Brasileiro (Lei nº 9.503/1997) usaria para tratar do assunto, sem responder e sem acrescentar fatos. Devolva só a pergunta reescrita, em uma linha." Saída esperada: ≈ 40 tokens.
- **Múltiplas consultas:** "Escreva três formulações diferentes da pergunta abaixo, para buscar no Código de Trânsito Brasileiro (Lei nº 9.503/1997): uma com os termos da lei, uma mais curta, só com o núcleo do assunto, e uma que nomeie a conduta ou a infração em jogo. Sem responder. Uma por linha, sem numeração." Saída: três linhas, ≈ 90 tokens. A busca usa as três e a original (R4).
- **HyDE:** "Escreva um trecho curto, no estilo de um artigo do Código de Trânsito Brasileiro (Lei nº 9.503/1997), que trataria do que a pergunta abaixo pede. Não invente número de artigo, de inciso nem valor de multa. No máximo 80 palavras." Saída: ≈ 130 tokens.
- **Marcação:** a leitura da resposta retira os marcadores de Markdown (`*`, `_`, `#` e crases), que o HyDE usou na T002. É limpeza no código; o prompt não muda.
- **Formato:** nas múltiplas consultas, a resposta é dividida por linha, sem linhas vazias. Se não vierem três, a chamada é refeita uma vez; se falhar de novo, a pergunta usa só a original, e o arquivo conta a queda (edge case da spec).
- **`max_tokens`:** 300 nas três, folga para a saída esperada sem raciocínio.

## R3. Onde guardar as transformações e os vetores

- **Decisão:** um comando novo, `transformar <configuração>`, faz as duas chamadas pagas e guarda o resultado:
  - os textos em `transformacoes/<técnica>-<prompt>-<modelo>.json` (versionado, validado por `contracts/transformacoes.schema.json`): por pergunta, o texto ou as versões, os tokens, o custo, o tempo da chamada e se caiu na original;
  - os vetores do texto transformado em `dados/vetores/<modelo do embedding>/transformacoes/<mesmo nome>.npz` (fora do Git, como os do R1), com o `sha256` anotado no JSON.
- **Motivo:** o mesmo padrão do `indexar` e do `reranquear`: o que custa é feito uma vez, gravado pergunta a pergunta, com retomada (`--ate`, `--refazer`), e as rodadas só leem. Três configurações da mesma técnica (sem reranker, original, transformada) dividem a mesma transformação.
- **Alternativa:** transformar dentro do `rodar`. Recusada: a rodada deixaria de ser repetível sem custo (SC-003).

## R4. A busca com a pergunta transformada

- **Reescrita e HyDE:** o vetor do texto transformado substitui o vetor guardado da pergunta. O resto é a densa do R3 com o pequeno→grande.
- **Múltiplas consultas:** quatro buscas densas (a original e as três versões). Cada lista vira a lista de artigos na ordem do primeiro achado (`artigos_na_ordem`, do R3), e as quatro são fundidas pela RRF com `k = 60`, o do R3, sem ajuste no conjunto. A `rrf` do R3 funde duas listas; ganha uma irmã que funde N, com o mesmo desempate pela ordem no corpus.
- **Por que a original entra:** sem ela, uma versão ruim do modelo derruba a pergunta inteira; com ela, a fusão só acrescenta. É a forma mais usada (o *RAG-Fusion*).

## R5. O reranker lendo a pergunta original ou a transformada

- **Original:** a Voyage (`mongodb/rerank-3`) lê a pergunta da pessoa e o artigo, como no R4. A nota de um par (pergunta, artigo) não depende de quem trouxe o artigo, então as notas do `notas/r4-voyage-artigo.json` são reaproveitadas, e só os artigos que a transformação trouxe para os 30 são pagos. O reaproveitamento exige o mesmo modelo, a mesma versão (`rerank-3`) e a mesma leitura.
- **Transformada:**
  - na reescrita e no HyDE, o reranker lê o texto transformado no lugar da pergunta, com notas próprias;
  - nas múltiplas consultas, cada candidato recebe a nota de cada uma das três versões; a nota dele é a maior entre elas e a da pergunta original (reaproveitada). É o mesmo critério do R4 para levar a nota do dispositivo ao artigo (o máximo).
- **Empate:** a ordem da busca entre eles, como no R4.

## R6. A estimativa de custo (antes de qualquer chamada)

Com ≈ 300 tokens de entrada por chamada (prompt e pergunta) e a saída do R2:

| Etapa | Cálculo | Estimativa |
|---|---|---|
| reescrita | 59 × (300 × 0,30 + 40 × 2,50) / 10⁶ | US$ 0,011 |
| múltiplas consultas | 59 × (300 × 0,30 + 90 × 2,50) / 10⁶ | US$ 0,019 |
| HyDE | 59 × (300 × 0,30 + 130 × 2,50) / 10⁶ | US$ 0,024 |
| embedding do texto transformado | 295 textos × ≈ 60 tokens × 0,20 / 10⁶ | US$ 0,004 |
| reranker lendo a original | só os artigos novos nos 30, ≈ 10% dos pares | US$ 0,01 |
| reranker lendo a transformada | 5 conjuntos de notas (reescrita, HyDE e três versões) × ≈ US$ 0,028 do R4 | US$ 0,14 |
| **total** | | **≈ US$ 0,21** |

- **Teto do R5:** US$ 0,50 (FR-011). A trilha tem US$ 1,63 livres.
- **Por mil perguntas:** reescrita ≈ US$ 0,19, múltiplas ≈ US$ 0,32, HyDE ≈ US$ 0,41, só a transformação. A hipótese diz "menos de US$ 0,30": o HyDE e as múltiplas já ficam no limite pela estimativa, e a medição decide.
- **Fonte do custo:** o `usage.cost` do provedor, como no R4; sem ele, os tokens × preço; sem tokens, a estimativa pessimista.
- **Opcionais:** o HyDE dentro das múltiplas consultas (≈ US$ 0,03) e o segundo modelo na reescrita (≈ US$ 0,01 mais o rerank, ≈ US$ 0,04).

## R7. O tempo

- **Medido:** o tempo de cada chamada de transformação (p50 e p95), gravado na transformação.
- **Somado na rodada:** a transformação, a vetorização do texto transformado (a latência por pergunta medida no R1, ≈ 630 ms) e o reranker (o p50 do R4). Nas múltiplas consultas, as quatro buscas densas rodam em memória e somam poucos milissegundos.
- **Limitação:** as chamadas são feitas uma a uma, como no chat; não há paralelismo entre as versões.

## R8. Sem dependência nova

O LiteLLM (o modelo), o `httpx` (o embedding e o rerank) e o NumPy (a busca) já estão no projeto. A trava do `conftest.py` já recusa o `litellm` nos testes, que usam um modelo falso.
