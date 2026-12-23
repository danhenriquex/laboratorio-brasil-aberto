# Roteiro de validação: R0 — Conjunto de avaliação e medição

Como provar, de ponta a ponta, que o R0 entrega o que a spec pede. Comandos em [`contracts/cli.md`](contracts/cli.md); formatos em [`data-model.md`](data-model.md).

## Pré-requisitos

- `uv` instalado; Python 3.13 (o `uv` baixa se faltar).
- Para as rodadas com resposta: `OPENROUTER_API_KEY` no `.env` da raiz do laboratório. Os testes e a rodada só de busca não precisam dela.
- Espaço para o modelo de embedding (alguns GB, baixado uma vez).

```bash
cd experiments/python/rag-trilha
uv sync
```

## 1. Testes sem rede (SC-008)

```bash
uv run pytest
```

Esperado: tudo passa com a rede bloqueada, inclusive os exemplos da trilha (nDCG@5 de 0,83 e 0,70).

## 2. Corpus e conjunto (US1; SC-001, SC-002)

```bash
uv run rag-trilha corpus      # versão 1bc08fd5…, SHA-256 conferido, 2.453 dispositivos
uv run rag-trilha conferir    # schema e ids válidos; lista o que falta aprovar
uv run rag-trilha revisar     # gera conjunto/revisao.md para quem estuda ler
uv run rag-trilha aprovar lit-01 lit-02 --por "quem estuda"
```

Esperado:
- `conferir` mostra pelo menos 60 perguntas, 10 ou mais por tipo, e 3 ou mais grupos;
- trocar um id por um inexistente faz `conferir` sair com 2, apontando a pergunta.

## 3. Rodada só de busca, duas vezes (US2; SC-003, SC-004)

```bash
uv run rag-trilha indexar r0-ponto-de-partida
uv run rag-trilha rodar r0-ponto-de-partida --so-busca
uv run rag-trilha rodar r0-ponto-de-partida --so-busca
uv run rag-trilha comparar <primeira> <segunda>
```

Esperado:
- cada rodada termina em menos de 10 minutos;
- a comparação mostra 0 ganhou, 0 perdeu e todas empatadas, com métricas iguais até a terceira casa;
- nenhum custo lançado no orçamento.

## 4. Rodada completa e orçamento (US3, US4; SC-007)

```bash
uv run rag-trilha orcamento                    # gasto e teto antes
uv run rag-trilha rodar r0-ponto-de-partida    # busca, resposta e juiz
uv run rag-trilha orcamento                    # custo medido lançado
```

Esperado:
- a rodada fica `completa`;
- o custo medido vem do provedor e fica abaixo de US$ 0,50;
- o orçamento acumulado fica abaixo de US$ 2,00.

Para ver a trava funcionar sem gastar: `uv run rag-trilha rodar prova-da-trava`, a `r0-v2` com o teto da rodada em US$ 0,00001. A rodada fica `incompleta`, sem métricas, com o motivo (`teto da rodada US$ 0,00001: gasto US$ 0,00 + próxima chamada até US$ 0,000441`), sai com 3 e lança US$ 0,00 no orçamento.

## 5. Concordância do juiz (US3; SC-006)

```bash
uv run rag-trilha amostra <rodada> --n 20 --semente 14
# quem estuda julga as 20 respostas em rodadas/<rodada>/amostra.md
uv run rag-trilha concordancia <rodada>
```

Esperado: `concordancia.json` com o acordo e o kappa por critério. Com 85% ou mais, o juiz vale para as próximas rodadas; abaixo disso, a resposta do ponto de partida fica com o julgamento de quem estuda.

Olhe também o kappa de `comportamento_certo`: o acordo sozinho esconde um juiz que diz "sim" a quase tudo. No ponto de partida, o acordo geral deu 92% e o kappa 0,35, porque o juiz da `r0-v1` aceitava o "não encontrei" quando a pergunta pedia resposta.

## 6. Fechamento (FR-023)

- O `RESULTS.md` traz as métricas por tipo, a resposta, a latência p95, o custo, a configuração e a versão do corpus.
- O `docs/trilha-rag.md` traz os números do ponto de partida e abre a discussão da hipótese do R1.
