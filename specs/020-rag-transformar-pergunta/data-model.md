# Data Model: R5 — Transformar a pergunta

## Configuração (`configuracoes/r5-*.yaml`)

A do R4, com um bloco novo, `transformacao`, e dois campos novos no `reranker`.

```yaml
nome: r5-hyde-transformada
embedding: {modelo: google/gemini-embedding-2, fornecedor: openrouter, ...}   # o do R4, sem mudança
trecho: {divisao: dispositivo, entrega: artigo}
busca: densa_exata
k_contexto: 10
transformacao:
  tecnica: hyde                 # reescrita | multiplas | hyde
  prompt: r5-v1                 # a versão dos prompts (research R2)
  modelo: google/gemini-3.5-flash-lite
  versoes: 1                    # 3 nas múltiplas; 1 nas outras
  inclui_hyde: false            # opcional: o HyDE como uma das versões das múltiplas
  max_tokens: 300
  raciocinio: {effort: minimal}   # o provedor não deixa desligar (T002)
  preco: {entrada_por_milhao: 0.30, saida_por_milhao: 2.50}
  teto_usd: 0.05
  k_rrf: 60                     # só nas múltiplas
reranker:                       # ausente nas rodadas sem reranker
  modelo: mongodb/rerank-3
  fornecedor: openrouter
  leitura: artigo
  candidatos: 30
  pergunta: transformada        # original | transformada (padrão: original)
  reaproveitar: r4-voyage-artigo  # notas de onde vêm os pares já pagos (só com pergunta original, ou a original nas múltiplas)
  preco: {por_milhao: 0.05}
  teto_usd: 0.05
  limite_tokens: 32000
```

**Regras de validação:**
- `tecnica` em `reescrita`, `multiplas` ou `hyde`; `versoes` é 3 nas múltiplas e 1 nas outras; `k_rrf` só nas múltiplas;
- `inclui_hyde` só nas múltiplas;
- `reranker.pergunta: transformada` exige o bloco `transformacao`;
- `reaproveitar` exige as mesmas chaves do reranker (modelo, fornecedor, leitura, candidatos, limite) nas notas reaproveitadas, e a mesma versão do modelo;
- duas configurações com a mesma `transformacao` (técnica, prompt, modelo, versões, `inclui_hyde`) usam o mesmo arquivo de transformações.

## Transformações guardadas (`transformacoes/<técnica>-<prompt>-<modelo>.json`)

Validadas por `contracts/transformacoes.schema.json`.

| Campo | Tipo | Descrição |
|---|---|---|
| `tecnica`, `prompt`, `modelo`, `versoes`, `inclui_hyde` | | a chave da transformação |
| `versao_modelo` | string | o modelo que o provedor devolveu |
| `versao_corpus`, `versao_conjunto` | | as do R0 |
| `estado` | `incompleta` \| `completa` | |
| `data` | ISO 8601 | da última gravação |
| `perguntas[]` | lista | uma entrada por pergunta com essenciais |
| `perguntas[].pergunta` | string | o id |
| `perguntas[].textos` | lista de string | o texto transformado (um) ou as versões (três, ou quatro com o HyDE) |
| `perguntas[].caiu_na_original` | bool | o formato falhou duas vezes; a busca usa só a original |
| `perguntas[].tokens` | {entrada, saida} | somados nas tentativas |
| `perguntas[].custo_usd`, `perguntas[].tempo_ms` | number | da chamada que valeu, com as tentativas somadas no custo |
| `custo` | {usd, fonte} | o total, com a fonte (`provedor`, `estimado`) |
| `vetores` | {modelo, dimensao, arquivo, sha256, custo_usd} \| null | os vetores do texto transformado, em `dados/`; `null` até vetorizar |

**Estados:** `incompleta` → `completa` quando todas as perguntas têm texto e os vetores estão gravados. A rodada só lê `completa`, da mesma versão do corpus e do conjunto, e confere o `sha256` dos vetores.

## Notas do reranker (`notas/r5-*.json`)

As do R4 (`contracts/notas.schema.json` da spec 019), com:
- `reranker.pergunta`: `original` ou `transformada`;
- `transformacao`: o nome do arquivo de transformações, quando a pergunta lida é a transformada ou os candidatos vêm da busca transformada;
- `pares[].versao` (opcional): o índice da versão lida, nas múltiplas com a pergunta transformada (0 é a original);
- `pares[].reaproveitado` (opcional): `true` quando a nota veio das notas do R4, sem chamada.

A nota do artigo nas múltiplas com a pergunta transformada é a maior entre as versões; o arquivo guarda todas, e a regra vai para a rodada.

## Rodada (`rodadas/<id>/rodada.json`)

A do R4, com um bloco opcional `transformacao`:

| Campo | Descrição |
|---|---|
| `tecnica`, `prompt`, `modelo`, `versoes` | da configuração |
| `arquivo`, `sha256` | as transformações lidas |
| `caiu_na_original` | quantas perguntas usaram só a original |
| `latencia_ms` | {p50, p95} da chamada de transformação |
| `custo_mil_perguntas_usd` | {transformacao, embedding, reranker, total} |
| `regra_multiplas` | nas múltiplas: "RRF k = 60 da original e das versões"; e, com a pergunta transformada, "a maior nota entre as versões" |

E, no `reranker` da rodada, `pergunta` (`original` ou `transformada`) e quantos pares foram reaproveitados.

## Resumo da trilha (`docs/dados/trilha-rag.json`)

A `configuracao` de cada rodada ganha `transformacao` ({tecnica, modelo, prompt} ou `null`), e o `reranker` ganha `pergunta`. A rodada ganha `transformacao_p50_ms` e `transformacao_mil_perguntas_usd` (`null` sem transformação). Campo novo é `null` nas rodadas antigas.
