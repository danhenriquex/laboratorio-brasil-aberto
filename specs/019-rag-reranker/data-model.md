# Data Model: R4 — Reranker sobre os 30 primeiros

## A configuração do reranker

A configuração é a do `r2-pequeno-grande` (embedding, divisão por dispositivo, entrega do artigo, busca densa exata), mais o bloco `reranker`:

```yaml
reranker:
  modelo: cohere/rerank-5-pro      # ou BAAI/bge-reranker-v2-m3, mongodb/rerank-3
  fornecedor: openrouter            # openrouter | local
  leitura: artigo                   # artigo | dispositivo
  candidatos: 30                    # os primeiros artigos da densa; 50 na variante opcional
  limite_tokens: 32768              # do catálogo (comerciais) ou do cartão (1024 no bge)
  preco: {por_milhao: 0.05}         # só nos comerciais, conferido na data
  teto_usd: 0.10                    # teto das notas desta configuração
```

| Campo | Regra |
|---|---|
| `modelo` | qualquer nome; um modelo Qwen recusa a configuração |
| `fornecedor` | `local` exige um modelo do Hugging Face; `openrouter` exige `preco` e `teto_usd` |
| `leitura` | `artigo` ou `dispositivo` |
| `candidatos` | inteiro de 1 a 100; 30 nas rodadas obrigatórias |
| `limite_tokens` | inteiro maior que zero |

Sem o bloco `reranker`, a rodada é a densa do R3.

## As notas (`notas/<configuração>.json`)

Validadas por `contracts/notas.schema.json`.

| Campo | O que é |
|---|---|
| `configuracao` | o nome da configuração |
| `reranker` | modelo, fornecedor, versão (a revisão do Hugging Face ou o modelo que o provedor devolveu), leitura, candidatos e limite |
| `versao_corpus`, `versao_conjunto` | as do R0 |
| `estado` | `completa` ou `incompleta` (retomável) |
| `data` | quando terminou |
| `perguntas` | uma entrada por pergunta: os pares, a latência e o custo |
| `custo` | o total, com a fonte (`provedor` ou `estimado`) |

Cada pergunta:

| Campo | O que é |
|---|---|
| `pergunta` | o id |
| `candidatos` | os ids dos artigos, na ordem da densa |
| `pares` | um por texto lido: o id (artigo ou dispositivo), o artigo a que pertence, a nota e se foi cortado |
| `latencia_ms` | o tempo do reranker nesta pergunta (o modelo já carregado) |
| `custo_usd` | o desta pergunta, nos comerciais |

A nota do artigo é calculada na rodada, não guardada: na leitura do artigo, a nota do par; na do dispositivo, a maior entre os dispositivos dele.

## A rodada com reranker

O `rodada.json` ganha o bloco opcional `reranker`:

| Campo | O que é |
|---|---|
| `modelo`, `fornecedor`, `versao`, `leitura`, `candidatos` | da configuração e das notas |
| `notas` | o arquivo e o `sha256` dele |
| `pares_por_pergunta` | média, menor e maior |
| `cortados` | quantos textos passaram do limite |
| `latencia_ms` | p50 e p95 do reranker por pergunta |
| `custo_mil_perguntas_usd` | o custo das notas por pergunta × 1.000 |

Cada linha de `perguntas.jsonl` ganha `ordem_densa` (os 30 ids antes do reranker), para a posição de cada essencial antes e depois.

## Transições

```text
configuração r4-* ──reranquear──▶ notas (incompleta) ──retomar──▶ notas (completa) ──rodar --so-busca──▶ rodada
                         │
                         └── estimativa > teto da configuração ou > o que resta no orçamento: recusa, sem chamar
```
