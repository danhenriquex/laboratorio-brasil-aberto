# Data Model: R2 — Divisão do texto

O R2 acrescenta ao modelo do R1 ([data-model do R1](../015-rag-embeddings/data-model.md)). O conjunto, o corpus e o modelo não mudam.

## Configuração (`configuracoes/r2-*.yaml`)

O bloco `trecho` deixa de ser só o texto `dispositivo` e passa a aceitar a regra e os parâmetros:

```yaml
nome: r2-artigo
embedding: { ... o bloco do r1-gemini-2, igual ... }
trecho:
  divisao: artigo
busca: densa_exata
k_contexto: 10
```

| Configuração | `trecho` | Nome da divisão |
|---|---|---|
| `r1-gemini-2` (a referência, sem mudança) | `dispositivo` | `dispositivo` |
| `r2-artigo` | `{divisao: artigo}` | `artigo` |
| `r2-tamanho-fixo` | `{divisao: tamanho_fixo, palavras: 110, sobreposicao: 22}` | `tamanho_fixo-110-22` |
| `r2-semantica` (opcional) | `{divisao: semantica, trechos: 364}` | `semantica-364` |
| `r2-pequeno-grande` (opcional) | `{divisao: dispositivo, entrega: artigo}` | `dispositivo`, entrega `artigo` |

- O texto `dispositivo` continua valendo e é o mesmo que `{divisao: dispositivo}`.
- `sobreposicao` precisa ser menor que `palavras`; `trechos` precisa ser pelo menos 1 e no máximo o número de dispositivos.

## Trecho

| Campo | Conteúdo |
|---|---|
| `id` | o id do dispositivo (`art176_cpt_inc5`), do artigo (`art176`), da janela (`fixo-0042`) ou do trecho semântico (`sem-0042`) |
| `texto` | o texto da compilação, sem reescrita; no artigo e no semântico, os dispositivos separados por quebra de linha |
| `ordem` | a posição no corpus, para o desempate |
| `cobre` | lista de `(id do dispositivo, inteiro)`, na ordem do corpus; `inteiro` é falso quando a janela pegou só parte do dispositivo |

A cobertura não é guardada: a divisão é determinística e é refeita a cada rodada. O resumo (SHA-256) do texto de cada trecho, guardado no `trechos.npz`, garante que é a mesma do índice.

## Índice

O do R1, em outra pasta para as divisões novas (research R7), com três campos novos no `indice.json` ([`contracts/indice.schema.json`](contracts/indice.schema.json)):
- `divisao`: `{nome, regra, parametros}`;
- `tamanho_trechos`: `{media, mediana, maximo}`, em caracteres;
- `perguntas_reaproveitadas`: a pasta do índice de onde vieram as perguntas, ou `null`.

O índice do Gemini por dispositivo do R1 não ganha os campos novos e continua valendo: sem `divisao`, vale a por dispositivo.

## Rodada (acréscimos ao `rodada.json`)

- `configuracao.trecho`: a divisão como na configuração.
- `indice.divisao`: o nome da divisão do índice usado, e `indice.entrega` quando for `artigo`.
- **Por pergunta:**
  - `devolvidos`: os 30 primeiros trechos com o `id` e o `score`; fora da divisão por dispositivo, também os dispositivos que cada um cobre (`cobre`) e, em `nivel`, o melhor nível entre eles. Por dispositivo, a linha fica igual à do R1;
  - `orcamento`: `{"2000": recall, "4000": recall, "8000": recall}` e quantos trechos couberam em cada orçamento;
  - `entregue_30_chars`: os caracteres dos 30 primeiros;
  - `citacao`: para cada essencial encontrado nos 30, o número de dispositivos do trecho que o trouxe.
- **Agregados (`metricas.total` e `metricas.por_tipo`):**
  - `orcamento`: o recall médio com 2.000, 4.000 e 8.000 caracteres;
  - `entregue_30_chars`: a média;
  - `citacao_exata`: a fração dos essenciais encontrados nos 30 com citação exata (research R5), e `dispositivos_por_achado`, a média;
  - `sancoes` e `outros`, como no R1, contados sobre os dispositivos cobertos.

As métricas do R0 (recall@5, 10 e 30, MRR e nDCG@10) continuam com o mesmo nome, calculadas sobre a cobertura (research R3). Os campos novos são opcionais no `rodada.schema.json`, para as rodadas do R0 e do R1 continuarem válidas.

## Comparação

A do R1, com `teste_sinal` e `bootstrap` repetidos para o recall com 4.000 caracteres, em `contexto_igualado`.

## Orçamento

Como no R1: cada indexação é um lançamento `indexacao:<modelo>:<divisão>:<data>` no `orcamento.json`.
