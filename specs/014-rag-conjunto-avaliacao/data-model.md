# Modelo de dados: R0 — Conjunto de avaliação e medição

Os formatos exatos estão em [`contracts/`](contracts/). Aqui ficam as entidades, as regras e as transições.

## Conjunto (`conjunto/perguntas.yaml`, versionado)

| Campo | Regra |
|---|---|
| `versao_do_conjunto` | Inteiro que sobe a cada mudança em pergunta aprovada |
| `corpus.norma` | `"Lei nº 9.503/1997 (CTB)"` |
| `corpus.versao` | UUID da compilação no normas.leg.br (`1bc08fd5-cf68-4863-a4f6-dfd07874aad1`) |
| `corpus.sha256` | SHA-256 da cópia; o medidor recusa outra |
| `perguntas[]` | Lista de **Pergunta** |

### Pergunta

| Campo | Regra |
|---|---|
| `id` | Único, estável, como `lit-01` ou `var-sem-vitima` (FR-007) |
| `texto` | A pergunta, fictícia e sem dado pessoal (FR-008) |
| `tipo` | Um de `literal`, `parafrase`, `varias_normas`, `fora_do_escopo`, `caso_concreto`, `varios_saltos` |
| `comportamento` | Um de `responder`, `citar_e_delimitar`, `nao_encontrei` |
| `grupo` | Id do grupo de variação, ou ausente |
| `fato` | No grupo de variação, o fato que distingue a pergunta (`"sem vítima"`, `"com bebida"`) |
| `marcacoes[]` | Lista de **Marcação**; pode ser vazia em `fora_do_escopo` |
| `conferida_por`, `conferida_em` | Preenchidos pela aprovação; sem eles, a pergunta não entra em rodada (FR-006) |
| `nota` | Opcional: o porquê de uma marcação difícil |

**Regras entre campos:**
- `fora_do_escopo` e `caso_concreto` nunca têm `comportamento: responder` (US1, cenário 4).
- `fora_do_escopo` tem `comportamento: nao_encontrei`.
- Uma pergunta sem nenhuma marcação `essencial` fica fora das métricas de busca (FR-012).
- Num grupo, as perguntas diferem por `fato` e não têm todas o mesmo conjunto de essenciais (FR-002).

### Marcação

| Campo | Regra |
|---|---|
| `dispositivo` | Id LexML que existe em `corpus.versao` (FR-004, FR-005) |
| `nivel` | `essencial` (ganho 2), `relacionado` (ganho 1) ou `nao_se_aplica` (ganho 0) |

Um dispositivo aparece no máximo uma vez por pergunta.

A marcação aponta para um **trecho**, um nó com texto próprio. O artigo não tem texto (ele fica no caput, nos parágrafos e nas sanções), e o vetado ou revogado também não. Uma marcação em `art305` nunca seria encontrada pela busca; marca-se `art305_cpt` e, se for o caso, a sanção `art305_dpg1`. Um id que existe mas não tem texto é recusado com mensagem própria (saída 2). Na versão do conjunto são 2.453 dispositivos e 1.910 trechos (T005).

## Corpus em memória (do leitor do E10)

| Campo | Origem |
|---|---|
| `id` | Id LexML do nó |
| `rotulo` | Rótulo por extenso ("art. 176, inciso I") |
| `texto` | Texto do dispositivo com o rótulo de origem ("I - prestar ou providenciar socorro...") |
| `estado` | `em_vigor`, `revogado` ou `vetado` |
| `alteracoes` | Normas que alteraram o dispositivo, com data |
| `ordem` | Posição do dispositivo na lei; desempata a busca (R4) |

Só os nós com texto viram trecho.

## Configuração (`configuracoes/<nome>.yaml`, versionada)

| Campo | Exemplo do ponto de partida |
|---|---|
| `nome` | `r0-ponto-de-partida` |
| `embedding.modelo` | `BAAI/bge-m3` |
| `trecho` | `dispositivo` (sem contexto) |
| `busca` | `densa_exata` |
| `k_contexto` | `10` (trechos entregues ao redator) |
| `redator.modelo`, `juiz.modelo` | Identificadores do OpenRouter, escolhidos na implementação (research R5) |
| `prompt.versao` | Versão do texto das instruções ao redator e ao juiz |
| `teto_por_rodada_usd` | `0.50` |

## Rodada (`rodadas/<AAAA-MM-DD>-<HHMMSS>-<configuracao>/`, versionada)

A hora no nome deixa duas rodadas do mesmo dia lado a lado (T024).

| Arquivo | Conteúdo |
|---|---|
| `rodada.json` | Configuração completa, versões do conjunto e do corpus, data, estado, métricas totais e por tipo, latência p50 e p95, tokens e custo (FR-014) |
| `perguntas.jsonl` | Uma linha por pergunta: ids devolvidos em ordem, com o nível de cada um; métricas da pergunta; a resposta; as conferências do código; o julgamento (FR-010) |
| `amostra.md` | Quando houver: as 20 respostas para quem estuda julgar, com a semente |
| `concordancia.json` | Quando houver: acordo e kappa por critério |

### Estados da rodada

```text
em_andamento ──(todas as perguntas medidas)──▶ completa
     │
     └──(teto da rodada, erro do modelo, interrupção)──▶ incompleta
```

- `incompleta` guarda o motivo e o que foi feito, mas não tem métricas (FR-019).
- Uma rodada `completa` não muda depois de gravada; medir de novo é uma rodada nova.

## Orçamento (`orcamento.json`, versionado)

| Campo | Regra |
|---|---|
| `teto_total_usd` | `2.00` |
| `gasto_usd` | Soma do custo medido de todas as rodadas, completas e incompletas |
| `lancamentos[]` | Um por rodada: id, custo medido, tokens de entrada e saída, se o custo veio do provedor ou foi estimado |

Uma rodada nova é recusada se `gasto_usd` + estimativa da rodada > `teto_total_usd` (research R6).

## Comparação (saída, não guardada)

A comparação lê os `perguntas.jsonl` de duas rodadas e mostra:
- por tipo e no total, ganhou, perdeu e empatou no recall@30 e no recall@10 dos essenciais;
- as diferenças das médias;
- as perguntas que mudaram, com os ids que entraram e saíram;
- os grupos de variação.
