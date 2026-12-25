# Data Model: R3 — Busca densa, esparsa e híbrida

O R3 acrescenta ao modelo do R2 ([data-model do R2](../016-rag-divisao/data-model.md)). O conjunto, o corpus, o embedding, a divisão e a entrega não mudam.

## Configuração (`configuracoes/r3-*.yaml`)

O campo `busca` deixa de ser só o texto `densa_exata` e passa a aceitar um bloco:

```yaml
nome: r3-esparsa-artigo
trecho:
  divisao: artigo                 # a unidade da esparsa
busca:
  tipo: esparsa
  preparo: portugues
  k1: 1.2
  b: 0.75
k_contexto: 10
```

```yaml
nome: r3-hibrida
embedding: { ... o bloco do r1-gemini-2, igual ... }
trecho:
  divisao: dispositivo            # a unidade da densa
  entrega: artigo
busca:
  tipo: hibrida
  k_rrf: 60
  esparsa:
    divisao: artigo               # a unidade da esparsa, que pode ser outra
    preparo: portugues
    k1: 1.2
    b: 0.75
k_contexto: 10
```

| Configuração | `trecho` | `busca` |
|---|---|---|
| `r2-pequeno-grande` (a referência, sem mudança) | `{divisao: dispositivo, entrega: artigo}` | `densa_exata` |
| `r3-esparsa-dispositivo` | `{divisao: dispositivo, entrega: artigo}` | `{tipo: esparsa, preparo: portugues, k1: 1.2, b: 0.75}` |
| `r3-esparsa-artigo` | `{divisao: artigo}` | o mesmo |
| `r3-hibrida` | `{divisao: dispositivo, entrega: artigo}` | `{tipo: hibrida, k_rrf: 60, esparsa: {divisao: <a melhor da US1>, …}}` |
| `r3-hibrida-outra` (opcional) | o mesmo | a esparsa com a outra divisão |
| `r3-hibrida-k10`, `r3-hibrida-k100` (opcionais) | o mesmo | `k_rrf: 10` e `k_rrf: 100` |

- O texto `densa_exata` continua valendo e é o mesmo que `{tipo: densa}`.
- A esparsa não leva o bloco `embedding`. A densa e a híbrida levam.
- Na esparsa, a divisão do bloco `trecho` é a unidade da busca, e a entrega segue a regra do R2.
- Na híbrida, a divisão do `trecho` é a da densa; a da esparsa vem do bloco `esparsa`. As duas listas viram listas de artigos antes da fusão, então a entrega é sempre `artigo`.
- `preparo` só aceita `portugues`; `k1` maior que 0; `b` entre 0 e 1; `k_rrf` maior que 0. A esparsa e a híbrida só rodam com `--so-busca`.

## Preparo `portugues`

| Passo | O que faz | Exemplo |
|---|---|---|
| 1 | minúsculas | "Art. 305" → "art. 305" |
| 2 | palavras por `\w+` | "art. 165-A" → `art`, `165`, `a` |
| 3 | tira as palavras vazias do Snowball (`dados/portugues.stop`) | `a` sai |
| 4 | radical do Snowball português | o plural e o singular viram o mesmo radical |
| 5 | números ficam | `165` fica |

## Índice esparso

Em `dados/esparso/<versao>/<nome>/`, com o `indice.json` copiado para `indices/esparso--<nome>.json`. O nome é `<divisão>--portugues-k1-<k1>-b-<b>`, por exemplo `artigo--portugues-k1-1.2-b-0.75`.

| Arquivo | Conteúdo |
|---|---|
| `indice.npz` | `ids` dos trechos; `resumos` (SHA-256 do texto); `tamanhos` (palavras de cada trecho depois do preparo); `vocabulario`; e as listas invertidas: `inicio` (onde começa a lista de cada palavra), `trechos` e `frequencias` |
| `indice.json` | o contrato em [`indice-esparso.schema.json`](contracts/indice-esparso.schema.json): divisão, preparo, versão do `snowballstemmer`, `k1`, `b`, versão do corpus, número de trechos, palavras distintas, tamanho médio, bytes, tempo de montagem e estado |

**Validade**: como no R1. Os ids e os resumos têm de bater com os da divisão gerada agora; senão, a rodada recusa o índice.

## Rodada (`rodada.json`, acréscimos)

| Campo | Conteúdo |
|---|---|
| `indice.busca` | `densa`, `esparsa` ou `hibrida` |
| `indice.esparsa` | na esparsa e na híbrida: o nome do índice esparso, a divisão e o preparo |
| `indice.k_rrf` | na híbrida |
| `latencia_busca_ms` | já existe desde o R0: `{p50, p95}` do tempo de busca por pergunta. Na esparsa e na híbrida, passa a medir do texto ou do vetor da pergunta até a lista de artigos (T004) |
| `perguntas_sem_termo` | na esparsa e na híbrida: quantas perguntas ficaram sem nenhuma palavra do corpus depois do preparo |

As métricas (`metricas.total` e `metricas.por_tipo`) são as do R2, sem campo novo. O `devolvidos` de cada pergunta lista os artigos entregues com os dispositivos que cobrem, como no pequeno→grande.

## Comparação e tabela

| Peça | Acréscimo |
|---|---|
| `Comparacao.contexto_igualado` | passa a ser um por orçamento, `{"2000": …, "4000": …}`, cada um com as médias por tipo, o teste do sinal e o bootstrap; o de 2.000 sai primeiro |
| Tabela | colunas `busca` (densa, esparsa, híbrida e a unidade da esparsa), `recall com 2.000 caracteres` e `busca p50`; o tempo de vetorizar a pergunta sai da coluna `pergunta p50`, que já existe |
