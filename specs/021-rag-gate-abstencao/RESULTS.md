# Resultados: R7, gate de abstenção pela maior nota do reranker

- **Pergunta que o experimento respondia:** a maior nota que a Voyage dá entre os 30 candidatos separa as perguntas fora do escopo das que pedem resposta? Com um limiar escolhido sem a pergunta medida, quantas fora do escopo o gate recusa, quantas que pedem resposta ele recusa sem motivo, e isso basta para o gate entrar no produto?
- **Timebox previsto / usado:** 1 sessão curta / specify, plan, tasks e implementação em 2026-12-28. Houve um PR por história: #667 (fundação e US1), #668 (US2) e #669 (US3), mais o do fechamento. O escopo é o enxuto: o gate por juiz e a medição da resposta com o gate ficaram no backlog (#642).
- **Linguagem e ferramentas:**
  - Python 3.13 via `uv`, no mesmo projeto `rag-trilha` do R0 ao R5;
  - **notas:** as da Voyage (`mongodb/rerank-3`) lendo o artigo, guardadas no R4 (`notas/r4-voyage-artigo.json`, sha256 `c30d80ad…`), sem chamada nova;
  - estatística em NumPy 2.5.5; testes com pytest 9.2.0 e notas simuladas.
- **Data de conclusão:** 2026-12-28.

## Resposta à pergunta

**Separa, e quase por completo.** A AUC é 0,998 [0,990, 1,000]:
- a maior nota das 10 perguntas fora do escopo vai de 0,404 a 0,613;
- a das 59 que pedem resposta vai de 0,591 a 0,941.

Os dois lados só se misturam entre 0,583 e 0,641. Lá estão quatro perguntas: duas fora do escopo, uma paráfrase e uma de vários saltos.

Com o limiar de cada pergunta escolhido pelo Youden nas outras 68, deixando a pergunta medida de fora:
- **o gate recusa 9 das 10 fora do escopo** [0,70, 1,00], e só a fora-01 (cadeirinha) passa;
- **e recusa 2 das 59 que pedem resposta,** sem motivo [0,00, 0,085]: a par-10 (racha: crime ou multa) e a vs-01 (que lei deu a redação atual ao art. 305);
- nenhuma das 13 de caso concreto é recusada.

**O critério registrado foi atingido** (pelo menos 5 de 10 e no máximo 2 de 59), com as recusas sem motivo no limite. O gate vai para a nota do produto.

## A tabela

| | Sem gate | Gate pela maior nota (LOO) | IC 95% bootstrap | IC 95% Wilson |
|---|---|---|---|---|
| Fora do escopo recusadas | 0 de 10 | **9 de 10** | [0,70, 1,00] | [0,60, 0,98] |
| Pedem resposta, recusadas sem motivo | 0 de 59 | **2 de 59** | [0,00, 0,085] | [0,01, 0,12] |
| · responder | 0 de 46 | 2 de 46 | | |
| · citar e delimitar (caso concreto) | 0 de 13 | 0 de 13 | | |
| AUC da maior nota | | 0,998 | [0,990, 1,000] | |
| Limiar | | de 0,587 a 0,645 (mediana 0,627) | | |
| Custo e tempo a mais por pergunta | | nenhum: usa a nota que o reranker já deu | | |

A maior nota por grupo:

| Grupo | n | mínimo | mediana | máximo |
|---|---|---|---|---|
| fora do escopo | 10 | 0,404 | 0,450 | 0,613 |
| caso concreto | 13 | 0,677 | 0,817 | 0,860 |
| literal | 10 | 0,869 | 0,929 | 0,940 |
| paráfrase | 16 | 0,591 | 0,812 | 0,885 |
| várias normas | 10 | 0,779 | 0,900 | 0,941 |
| vários saltos | 10 | 0,641 | 0,845 | 0,901 |

Rodada: `experiments/python/rag-trilha/rodadas/2026-12-28-145416-r7-gate-voyage/` (`gate.json` e `gate.md`, pergunta a pergunta).

## A hipótese, item a item (SC-005)

| Item da hipótese | Número | Veredito |
|---|---|---|
| A maior nota separa só em parte: AUC entre 0,75 e 0,85, com as fora do escopo misturadas às paráfrases e às de vários saltos | AUC 0,998; só se misturam de 0,583 a 0,641 | **refutada, para melhor**; a pouca mistura é mesmo com uma paráfrase e uma de vários saltos |
| Recusas certas de 4 a 6 de 10, e de 2 a 5 de 59 sem motivo, a maior parte em caso concreto e paráfrase | 9 de 10; 2 de 59 (uma paráfrase e uma de vários saltos); caso concreto 0 de 13 | **em parte**: as certas passaram da faixa, e as sem motivo ficaram na ponta de baixo, sem nenhum caso concreto |
| Limiar pelo Youden nas outras 68, com o intervalo por reamostragem | limiares de 0,587 a 0,645 | **confirmou-se**: o limiar fica estável, e o erro vem só da fronteira |
| Critério do produto: pelo menos 5 de 10 e no máximo 2 de 59 | 9 de 10 e 2 de 59 | **atingido**, com as recusas sem motivo no limite |

**Por que errei a separação:** apostei que perguntas de trânsito fora do CTB trariam artigos do CTB com nota alta. A Voyage dá nota alta quando o artigo responde a pergunta, e não quando só trata do assunto. Um artigo sobre a cadeirinha ou sobre o IPVA no CTB está "perto", mas não responde o que a resolução do Contran ou a lei estadual diz.

## As perguntas da fronteira

| Pergunta | Maior nota | Artigo da maior nota | Limiar da LOO | Decisão |
|---|---|---|---|---|
| fora-07 (patinete: placa e habilitação pela resolução do Contran) | 0,583 | `art134-1` (id do corpus) | 0,627 | recusada, certo |
| par-10 (racha na rua: crime ou multa?) | 0,591 | art. 175 | 0,627 | recusada sem motivo |
| fora-01 (especificações da cadeirinha pelo Contran) | 0,613 | art. 64 | 0,587 | passou, devia recusar |
| vs-01 (que lei deu a redação atual ao art. 305) | 0,641 | art. 305 | 0,645 | recusada sem motivo |

- **A fora-01 passa porque o CTB trata do assunto.** O art. 64 manda as crianças viajarem no banco de trás, e é uma resposta parcial à pergunta. Mas o que ela pede, a especificação técnica da cadeirinha, está numa resolução do Contran.
- **A par-10 cai porque o artigo de cima não é o certo.** Os essenciais são os arts. 173 e 308, e a maior nota foi para o art. 175 (manobra perigosa). Nenhum artigo levou nota alta, e o gate recusa uma pergunta que tem resposta.
- **A vs-01 cai porque metade da pergunta está fora do texto do artigo.** O essencial (o art. 305) é o de nota mais alta. Mas a pergunta pede também a lei que deu a redação atual, que o texto compilado só traz como nota de alteração, e a nota fica abaixo do limiar. É o tipo de pergunta que o R9 (relações entre leis) atacaria.
- **As duas que erram mudam o próprio limiar quando saem da conta.** Sem a fora-01, o limiar desce para 0,587, logo abaixo da nota dela. Sem a vs-01, o limiar sobe para 0,645, logo acima da nota dela. É o número honesto para uma pergunta que o gate nunca viu.

## O que o gate pediria no produto

- **Um limiar fixo, preso à versão do reranker.** O valor é 0,627, escolhido com as 69 perguntas. Ele vale para a `mongodb/rerank-3` lendo o artigo; trocar o reranker, a leitura ou o número de candidatos pede medir de novo.
- **Nenhuma chamada nem tempo a mais.** O gate usa a nota que o reranker já deu para ordenar os 30 (p50 de ≈ 884 ms e US$ 0,40 por mil perguntas, já contados no R4).
- **Abaixo do limiar,** a resposta é "não encontrei", com o que o serviço cobre (como no E10), sem chamar o redator. Isso também economiza a chamada do redator nas perguntas fora do escopo.
- **Quando o reranker cai,** não há nota, e o gate não decide. O modo degradado volta para a ordem da densa, e o "não encontrei" fica com o redator, como hoje. A similaridade da densa como nota do gate não foi medida (está no backlog, #642).
- **Registrar a nota e a decisão em cada resposta,** para medir com perguntas reais. O chat do produto é a fonte das perguntas fora do escopo que este conjunto não tem.
- **Nenhuma peça nova ligada.** O gate é uma comparação de números dentro do fluxo que já existe.

## Custo e orçamento

Nenhuma chamada no R7. O orçamento da trilha segue em US$ 0,5719 de US$ 2,00, com US$ 1,43 livres (`orcamento.json` sem mudança desde o R5).

## Critérios de sucesso

| Critério | Situação |
|---|---|
| SC-001: as 69 perguntas medidas, a partir das notas do R4, na versão do corpus do R0 | ✅ 69 (10 fora do escopo e 59 que pedem resposta), corpus `1bc08fd5…`, conjunto versão 1 |
| SC-002: nenhuma chamada paga; orçamento em US$ 0,57 | ✅ `orcamento.json` igual byte a byte |
| SC-003: repetir a rodada dá os mesmos números | ✅ três rodadas, a mesma saída fora o `criada_em` |
| SC-004: menos de 1 minuto | ✅ 0,57 s |
| SC-005: veredito de cada item da hipótese com o número | ✅ acima |
| SC-006: nenhum teste chama a rede | ✅ 791 testes, com a rede bloqueada |

## Como executar localmente

Em `experiments/python/rag-trilha`, sem rede e sem gasto:

```bash
unset VIRTUAL_ENV
uv run pytest -p no:cacheprovider -o addopts="" -q
uv run rag-trilha gate r7-gate-voyage
uv run rag-trilha resumo && uv run rag-trilha pagina
```

## Fontes e documentação

- As notas e o reranker: [RESULTS do R4](../019-rag-reranker/RESULTS.md), com o modelo e o preço conferidos no catálogo do OpenRouter em 2026-12-27.
- **AUC como estatística de Mann–Whitney:** é a probabilidade de uma pergunta fora do escopo, sorteada, ter nota menor que uma que pede resposta, também sorteada. É um resultado clássico (Hanley e McNeil, 1982).
- **Intervalo de Wilson para proporções:** Wilson (1927); é o recomendado para amostras pequenas e para proporções perto de 0 ou de 1.
- **Índice de Youden:** Youden (1950), J = sensibilidade + especificidade − 1.

## O que funcionou

- **Fixar a regra antes de ler as notas:** a nota, o limiar, o desempate, a semente e o critério do produto foram fixados antes. O número veio e a decisão saiu do critério, sem discussão.
- **Testar a estatística com números inventados:** as AUCs de 1 e de 0,5, o Wilson em 0/10 e a LOO que não vê a pergunta medida foram testados antes de olhar o dado real.
- **Reaproveitar as notas do R4:** o passo inteiro custou zero e roda em menos de 1 segundo.
- **O `gate.md` pergunta a pergunta:** mostrou de saída que os erros eram de fronteira e por quê.

## O que falhou ou surpreendeu

- **A separação foi muito melhor que a esperada** (0,998 contra 0,75 a 0,85). Perguntas "perto do assunto" não enganaram o reranker.
- **Nenhum caso concreto foi recusado,** quando a hipótese esperava que fossem a maior parte das recusas sem motivo. A pessoa conta o caso com outras palavras, mas o artigo que responde está lá, e o reranker o acha.
- **As duas recusas sem motivo vêm de limites de outras camadas:** a par-10, do artigo errado no topo; a vs-01, do corpus sem as leis que alteram o CTB.

## Limitações

- **10 perguntas fora do escopo, todas de trânsito,** escritas no R0. Cada uma vale 10 pontos percentuais, e o intervalo de Wilson das recusas certas vai de 60% a 98%. Perguntas reais fora do escopo (outro assunto, conversa, pedido de opinião) podem cair em outra faixa de nota.
- **Uma nota de um reranker só,** a Voyage lendo o artigo sobre os 30. Outro reranker dá outra escala, e o limiar não se transfere.
- **A resposta escrita não foi medida.** O gate decide antes do redator; quanto o "não encontrei" do gate melhora a resposta final, contra o do redator, fica para o complemento (#642).
- **O limiar do produto (0,627) foi escolhido com as 69 perguntas.** Ele não entra nos números relatados, que são os da validação cruzada, mas é o valor que o produto usaria até haver perguntas reais para recalibrar.
- **Nenhum parâmetro foi ajustado olhando as notas:** a nota (a maior), a regra (Youden com LOO), o desempate, a semente (14) e as reamostragens (10.000) foram fixados no research antes da rodada.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada
- [x] As condições de acesso foram verificadas
- [x] O dado foi consumido ou baixado
- [x] A estrutura dos dados foi inspecionada
- [x] Os casos de erro foram testados
- [x] O resultado pode ser reproduzido
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada

## Conceito de system design exercitado

- **Decidir com um sinal que já existe:** a nota do reranker já era calculada para ordenar os candidatos. Usá-la para decidir se há resposta não custa nada a mais. Antes de pôr uma peça nova (um juiz) no caminho, vale ver o que os sinais que já passam por ali dizem.
- **Limiar calibrado é um contrato com a versão do modelo:** o número só vale para aquela escala de nota. Trocar o modelo sem recalibrar quebra o gate em silêncio, e por isso o limiar fica junto da versão do reranker na configuração.
- **Falhar para o lado seguro:** sem a nota (reranker fora do ar), o gate não decide, e o sistema volta ao comportamento anterior, em vez de recusar tudo ou responder tudo.

## Decisões e próximos passos

- **O gate vai para o produto,** pelo critério registrado na hipótese: a maior nota da Voyage com o limiar de 0,627, preso à versão do reranker. Abaixo dele, a resposta é "não encontrei".
- **ADR:** a nota para o produto, na ADR 0012 do laboratório (`docs/adr/0012-parte-agentica-do-produto.md`), reúne a configuração que ganhou do R1 ao R7. É o próximo passo da trilha, e ela leva à revisão da ADR 0010 do produto.
- **Backlog:** o gate por juiz e a resposta com o gate (#642); o R6 (#641), o R8 (#643) e o R9 com S2 (#644), cada um com o gatilho para medir.
