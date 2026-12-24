# Data Model: R1 — Embeddings

O R1 acrescenta ao modelo do R0 ([data-model do R0](../014-rag-conjunto-avaliacao/data-model.md)). O conjunto, o corpus e o trecho não mudam.

## Configuração (`configuracoes/r1-*.yaml`)

O bloco `embedding` ganha o fornecedor, o formato e, nos comerciais, o preço e o teto:

```yaml
nome: r1-e5-large
embedding:
  modelo: intfloat/multilingual-e5-large
  fornecedor: local                 # local | openrouter
  formato:
    pergunta: "query: {texto}"
    trecho: "passage: {texto}"
trecho: dispositivo
busca: densa_exata
k_contexto: 10
```

```yaml
nome: r1-openai-3-large
embedding:
  modelo: openai/text-embedding-3-large
  fornecedor: openrouter
  formato: {pergunta: "{texto}", trecho: "{texto}"}
  preco: {entrada_por_milhao: 0.13}
  teto_por_indexacao_usd: 0.10
trecho: dispositivo
busca: densa_exata
k_contexto: 10
```

- `formato` é opcional; sem ele, vale `{texto}` nos dois, que é o caso do BGE-M3 e das configurações do R0.
- `{texto}` é trocado pelo texto da pergunta ou do trecho, e nada mais é interpretado.
- O `fornecedor: openrouter` exige `preco` e `teto_por_indexacao_usd`. O `limite_tokens` (o `context_length` do catálogo) é opcional; com ele, o índice registra os textos que passariam do limite no pior caso (FR-006).

## Índice (`dados/vetores/<modelo>/<versao-do-corpus>/`)

| Arquivo | Conteúdo |
|---|---|
| `trechos.npz` | `ids`, `resumos` (SHA-256 do texto formatado) e `matriz` (float32) |
| `perguntas.npz` | `ids`, `resumos` e `matriz` das 69 perguntas |
| `indice.json` | estado e medidas, no `contracts/indice.schema.json` |

`<modelo>` é o nome com `/` trocado por `--`, como `intfloat--multilingual-e5-large`.

**Estados:**
- `incompleto`: indexação começada, parada ou recusada pelo teto, com o `motivo`;
- `completo`: corpus e perguntas vetorizados.

A rodada só aceita `completo`.

**Medidas do `indice.json`:**
- **identificação:** `modelo`, `fornecedor`, `formato`, `versao_corpus`, `data`, `estado`, `motivo`;
- **tamanho e tempo:** `dimensao`, `trechos`, `textos_distintos` (texto repetido é vetorizado uma vez só e repete o vetor), `bytes_trechos`, `tempo_s`;
- **cortes:** `trechos_cortados`, `limite_tokens`;
- **só nos locais:** `pico_memoria_bytes` e `bytes_modelo`;
- **latência da pergunta:** `latencia_pergunta_ms` (`p50`, `p95`);
- **custo:** `custo` (`usd`, `tokens_entrada`, `fonte`) e `custo_mil_perguntas_usd`, este só nos comerciais.

Ao terminar, o `indice.json` é copiado para `indices/<modelo>.json`, versionado.

## Rodada (acréscimos ao `rodada.json` do R0)

- `indice`: `{modelo, data, dimensao, latencia_pergunta_ms, custo_mil_perguntas_usd}` do índice usado (FR-007; as duas últimas só a partir da convergência).
- `metricas.total.sancoes`: `{essenciais, nos_30, recall_30}` dos essenciais que são sanções (id com `_dpg`), agregados sobre todas as perguntas.
- `metricas.total.outros`: o mesmo para os demais essenciais.

A latência da busca continua registrada, agora sem a vetorização da pergunta, que vem do índice.

## Comparação (acréscimos à saída do `comparar`)

- `teste_sinal`: `{ganhou, perdeu, empatou, p, passa_do_acaso}` sobre o recall@30 por pergunta, bilateral, com `passa_do_acaso` quando p < 0,05.
- `bootstrap`: `{diferenca_media, ic95: [inferior, superior], reamostragens: 10000, semente: 14}`.
- `sancoes`: o recall@30 das sanções e dos demais, A → B.

## Orçamento

A indexação comercial é um lançamento no `orcamento.json` do R0, com `rodada` igual a `indexacao:<modelo>:<data>`.
