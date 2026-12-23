# Contrato da linha de comando: `rag-trilha`

O R0 não expõe API HTTP; a interface dele é esta linha de comando, usada por quem estuda. Todos os comandos rodam em `experiments/python/rag-trilha/`. Saída 0 é sucesso; qualquer outra é erro, com a mensagem em português na saída de erro.

| Comando | O que faz | Rede |
|---|---|---|
| `rag-trilha corpus` | Obtém a cópia da versão do corpus (reaproveita a do E10 ou baixa por UUID), confere o SHA-256 e lê os dispositivos | só se não houver cópia |
| `rag-trilha conferir` | Valida `conjunto/perguntas.yaml` contra o schema e contra o corpus; lista as perguntas sem aprovação | não |
| `rag-trilha revisar` | Gera `conjunto/revisao.md` com cada pergunta e o texto de cada dispositivo marcado, por nível | não |
| `rag-trilha aprovar <id>... --por <nome>` | Grava `conferida_por` e `conferida_em` nas perguntas | não |
| `rag-trilha indexar <configuracao>` | Calcula e guarda os vetores do corpus para o modelo da configuração | só para baixar o modelo |
| `rag-trilha rodar <configuracao> [--so-busca]` | Roda a busca, e (sem `--so-busca`) a resposta e o julgamento, sobre as perguntas aprovadas; grava a rodada | sim, sem `--so-busca` |
| `rag-trilha comparar <rodada-a> <rodada-b>` | Mostra a comparação pergunta a pergunta e por tipo | não |
| `rag-trilha amostra <rodada> [--n 20] [--semente N]` | Gera `amostra.md` para o julgamento de quem estuda | não |
| `rag-trilha concordancia <rodada>` | Compara o julgamento de quem estuda com o do juiz e grava `concordancia.json` | não |
| `rag-trilha orcamento` | Mostra o gasto acumulado, o teto e os lançamentos | não |

## Recusas

| Situação | Comando | Mensagem (resumo) | Saída |
|---|---|---|---|
| Id marcado não existe no corpus | `conferir`, `rodar` | `pergunta <id>: dispositivo <x> não existe na versão <uuid>` | 2 |
| Id marcado existe, mas não tem texto próprio (artigo, vetado, revogado) | `conferir`, `rodar` | `pergunta <id>: dispositivo <x> não tem texto próprio; marque o caput ou os filhos` | 2 |
| SHA-256 da cópia diferente do conjunto | `corpus`, `rodar` | `a cópia do corpus não é a versão do conjunto` | 2 |
| Nenhuma pergunta aprovada | `rodar` | `nenhuma pergunta aprovada; rode aprovar` | 2 |
| Orçamento total estouraria | `rodar` | `gasto US$ X + estimativa US$ Y passa do teto US$ 2,00` | 3 |
| Teto da rodada atingido no meio | `rodar` | rodada gravada como `incompleta`, com o motivo | 3 |
| Chave ausente | `rodar` sem `--so-busca` | `defina OPENROUTER_API_KEY no .env` | 2 |

Os formatos dos arquivos estão em [`conjunto.schema.json`](conjunto.schema.json) e [`rodada.schema.json`](rodada.schema.json).
