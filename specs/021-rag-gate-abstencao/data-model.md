# Data Model: R7 — Gate de abstenção por nota mínima

## Configuração do gate (`configuracoes/r7-gate-voyage.yaml`)

```yaml
nome: r7-gate-voyage
gate:
  notas: r4-voyage-artigo        # arquivo em notas/, sem a extensão
  nota: maior                    # a maior nota entre os candidatos (research R1)
  limiar: youden-loo             # research R3
  reamostragens: 10000
  semente: 14
```

Campos desconhecidos ou valores diferentes de `maior` e `youden-loo` são recusados: o R7 mede uma regra só.

## Nota da pergunta

| Campo | Tipo | O que é |
|---|---|---|
| `pergunta` | texto | o id do conjunto |
| `tipo` | texto | literal, parafrase, varias_normas, varios_saltos, caso_concreto, fora_do_escopo |
| `comportamento` | texto | responder, citar_e_delimitar ou nao_encontrei |
| `nota` | número | a maior nota entre os 30 |
| `artigo` | texto | o artigo da maior nota |
| `cortado` | booleano | se o par da maior nota foi cortado para caber no reranker |
| `limiar` | número | o limiar escolhido sem esta pergunta |
| `recusada` | booleano | `nota < limiar` |

## Rodada do gate (`rodadas/<data>-r7-gate-voyage/gate.json`)

```text
passo: "R7"
configuracao: <a configuração acima>
notas: {nome, sha256, reranker, versao_corpus, versao_conjunto}
perguntas: [<nota da pergunta>] × 69
separacao:
  auc, auc_ic95: [baixo, alto]
  por_comportamento: {comportamento: {n, minimo, mediana, maximo}}
  por_tipo: {tipo: {n, minimo, mediana, maximo}}
gate:
  sem_gate: {recusas_certas: 0, recusas_sem_motivo: 0}
  recusas_certas: {n, de, taxa, ic95_bootstrap, ic95_wilson, perguntas: [ids]}
  recusas_sem_motivo: {n, de, taxa, ic95_bootstrap, ic95_wilson, perguntas: [ids],
                       por_comportamento: {comportamento: {n, de}}, por_tipo: {tipo: {n, de}}}
  limiares: {minimo, mediana, maximo}
  limiar_do_produto: {valor, nota: "escolhido com as 69; não entra nas métricas"}
maior_nota_cortada: <quantas perguntas>
reamostragens, semente
criada_em
```

Validada por `esquemas/gate.schema.json` (cópia de `contracts/gate.schema.json`).

## Passo no resumo da trilha (`docs/dados/trilha-rag.json`)

Cada passo ganha um campo opcional `gate`, preenchido só quando o `referencias.yaml` aponta `gate: <id da rodada>`:

```text
gate: {rodada, auc, auc_ic95, recusas_certas: {n, de, ic95}, recusas_sem_motivo: {n, de, ic95}, limiar_do_produto}
```

A rodada de referência do R7 é a `r4-voyage-artigo` já medida, com o papel "ponto de partida": é a busca que fica igual, sem gate.
