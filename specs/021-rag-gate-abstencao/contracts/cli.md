# Contrato da linha de comando: R7

Os comandos rodam em `experiments/python/rag-trilha`.

| Situação | Comando | Mensagem (resumo) | Saída |
|---|---|---|---|
| rodada do gate | `gate r7-gate-voyage` | `gate r7-gate-voyage sobre r4-voyage-artigo: 69 perguntas (10 fora do escopo, 59 que pedem resposta)`; `AUC X [a, b]`; `recusas certas N de 10 [a, b]; sem motivo M de 59 [a, b]`; `limiares de L1 a L2; limiar do produto L (só registro)`; `rodada gravada em rodadas/<id>` | 0 |
| notas ausentes | `gate` | `as notas r4-voyage-artigo não estão em notas/` | 2 |
| notas incompletas | `gate` | `as notas r4-voyage-artigo não estão completas; o gate não mede com perguntas faltando` | 2 |
| outra versão | `gate` | `as notas r4-voyage-artigo são de outra versão do corpus ou do conjunto` | 2 |
| pergunta sem nota | `gate` | `faltam notas para: <ids>` | 2 |
| configuração inexistente | `gate r7-nada` | `configuração r7-nada não encontrada em configuracoes/r7-nada.yaml` | 2 |
| configuração sem bloco gate | `gate r4-voyage-artigo` | `a configuração r4-voyage-artigo não tem o bloco gate` | 2 |
| regra desconhecida | `gate` | `o R7 mede só nota: maior e limiar: youden-loo` | 2 |
| menos de duas perguntas de um lado | `gate` | `o gate precisa de pelo menos duas perguntas de cada lado, para a LOO ter os dois grupos` | 2 |

O `gate` não chama nenhum modelo, nunca revela a chave (a configuração comum da linha de comando carrega o `.env`, mas o comando não a usa) e não lança gasto no orçamento.

O `resumo` lê, além das rodadas, o `gate` de cada passo no `referencias.yaml`, e a `pagina` mostra o bloco do gate no passo R7. A tabela e a comparação não mudam.
