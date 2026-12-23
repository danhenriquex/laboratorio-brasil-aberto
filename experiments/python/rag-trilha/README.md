# rag-trilha — R0 da trilha de RAG

O conjunto de avaliação e o medidor da [trilha de RAG](../../../docs/trilha-rag.md). A spec é a [014](../../../specs/014-rag-conjunto-avaliacao/spec.md).

- **O conjunto** (`conjunto/perguntas.yaml`): perguntas sobre o CTB com relevância em três níveis por dispositivo e o comportamento esperado, conferidas contra a versão do corpus do E10 e aprovadas por quem estuda.
- **O medidor**: roda uma configuração (`configuracoes/*.yaml`) sobre o conjunto, grava a rodada em `rodadas/` e compara rodadas pergunta a pergunta.
- **O orçamento** (`orcamento.json`): US$ 0,50 por rodada e US$ 2,00 no total, travados no código.

## Comandos

Rode em `experiments/python/rag-trilha/`, com `uv run rag-trilha <comando>`.

| Comando | O que faz |
|---|---|
| `corpus` | Obtém a cópia da versão do corpus (a do E10 ou por UUID) e confere o SHA-256 |
| `conferir` | Valida o conjunto contra o schema e o corpus |
| `revisar` | Gera `conjunto/revisao.md` |
| `aprovar <id>... --por <nome>` | Marca perguntas como conferidas |
| `indexar <configuracao>` | Calcula os vetores do corpus |
| `rodar <configuracao> [--so-busca]` | Roda a busca e, sem `--so-busca`, a resposta e o juiz |
| `comparar <a> <b>` | Compara a busca de duas rodadas, pergunta a pergunta (a resposta se compara pelo `rodada.json`) |
| `amostra <rodada>` / `concordancia <rodada>` | Amostra para quem estuda e o acordo com o juiz |
| `orcamento` | Gasto acumulado, teto e lançamentos |

## Configurações

| Configuração | O que é |
|---|---|
| `r0-ponto-de-partida` | BGE-M3 denso, busca exata, 10 trechos para o redator, prompt `r0-v1` |
| `r0-v2` | A mesma, com o redator e o juiz da `r0-v2`, depois do julgamento da amostra |
| `prova-da-trava` | A `r0-v2` com teto mínimo: a rodada fica `incompleta` antes da primeira chamada, sem gasto |

A versão do prompt (`prompt.versao`) escolhe as instruções do redator e do juiz; as anteriores continuam no código, para reproduzir as rodadas gravadas.

## Variáveis

Lidas do ambiente e do `.env` da raiz do laboratório.

| Variável | Padrão | Uso |
|---|---|---|
| `OPENROUTER_API_KEY` | — | Só para `rodar` sem `--so-busca` |
| `RAG_TRILHA_DIR_DADOS` | `dados` | Cópia do corpus, vetores e modelo (fora do Git) |
| `RAG_TRILHA_DIR_E10` | `../normas-transito/dados` | Onde procurar a cópia do corpus do E10 |
| `RAG_TRILHA_PRAZO_MODELO_S` | `60` | Prazo de cada chamada a modelo |

## Testes

`uv run pytest`, com a rede bloqueada.

## Notas do ambiente

- **Python 3.13:** o PyTorch 2.16 tem roda para o 3.13 no macOS arm64 (conferido em 2026-12-23).
- **Raciocínio conta no `max_tokens`:** com 1500, o DeepSeek gastou tudo raciocinando e devolveu texto vazio (cc-10) ou cortado (cc-07). O redator usa 4000; a resposta vazia diz o motivo e lança no orçamento o que o provedor cobrou, e a cortada fica marcada em `truncada`.
- **LiteLLM sem rede no import:** por padrão, o LiteLLM baixa a tabela de preços ao ser importado, e sem resposta o import fica parado. O `rag-trilha` liga `LITELLM_LOCAL_MODEL_COST_MAP=True` antes de importá-lo e usa a tabela que vem no pacote.
