# Research: R7 — Gate de abstenção por nota mínima

Decisões tomadas antes de olhar as notas. Nenhuma depende do resultado.

## R1. Qual nota

**Decisão:** a maior nota da Voyage (`mongodb/rerank-3`, lendo o artigo) entre os 30 candidatos de cada pergunta, lida de `notas/r4-voyage-artigo.json`.

**Por quê:** é a configuração que segue desde o R4 e foi mantida no R5. A maior nota responde à pergunta do gate: "há pelo menos um artigo que o reranker acha que responde?". Notas de um cross-encoder são comparáveis entre perguntas porque saem de uma função de relevância fixa do par, ao contrário da similaridade da densa, que depende da pergunta.

**Alternativas no backlog:** a margem entre a primeira e a segunda, a média das três primeiras, a similaridade da densa sem reranker (o modo degradado). Medir várias notas e ficar com a melhor seria escolher no conjunto.

## R2. Como medir a separação

**Decisão:** a AUC, calculada como a estatística de Mann–Whitney: a fração dos 590 pares (uma das 10 fora do escopo, uma das 59) em que a fora do escopo tem nota menor, com empate valendo meio.

**Intervalo:** bootstrap estratificado (reamostra as 10 e as 59 separadamente, com reposição), 10.000 reamostragens, semente 14 (a do `estatistica.py`), percentis 2,5 e 97,5. Estratificar mantém 10 fora do escopo em toda reamostragem; sem isso, algumas teriam 4 ou 16.

## R3. Como escolher o limiar

**Decisão:** validação cruzada deixando uma de fora (LOO), com o índice de Youden nas outras 68.
- **Candidatos a limiar:** os pontos médios entre notas vizinhas distintas das 68, mais um abaixo da menor (não recusa nada) e um acima da maior (recusa tudo), a uma unidade de distância delas. As duas pontas dão J = 0, e só ganham quando nenhum limiar separa.
- **Recusa:** nota menor que o limiar.
- **Youden:** J = (fora do escopo recusadas / fora do escopo) − (que pedem resposta recusadas / que pedem resposta).
- **Empate em J:** o limiar mais baixo, que recusa menos.
- **Aplicação:** o limiar das 68 decide só a pergunta deixada de fora; repete para as 69.

**Por quê:** o Youden dá o mesmo peso às duas taxas, sem um custo escolhido depois de ver os números. O peso maior para inventar entra no critério do produto, aplicado depois ao número da LOO. A LOO usa 68 de 69 perguntas para cada limiar, o máximo possível com tão poucos exemplos; dez dobras deixariam algumas sem nenhuma fora do escopo no teste.

**O limiar do produto:** o Youden com as 69, registrado à parte e marcado como "o valor que iria para o produto". Não entra nas métricas relatadas.

## R4. Intervalos das recusas

**Decisão:** para as duas taxas (recusas certas de 10, recusas sem motivo de 59), o bootstrap estratificado das decisões da LOO, como na AUC, e o intervalo de Wilson ao lado.

**Por quê:** o bootstrap foi o registrado na hipótese. Ele colapsa em 0/n e n/n (o intervalo vira um ponto), e o de Wilson não; com 10 exemplos, isso pode acontecer.

## R5. Comportamentos

**Decisão:** o gate distingue só "não encontrei" (as 10 fora do escopo) das outras duas. As 13 de caso concreto esperam citar e delimitar: recusá-las é recusa sem motivo. O comportamento vem do campo `comportamento` do conjunto aprovado.

## R6. Onde fica no código

**Decisão:** um módulo puro, `gate.py` (a maior nota, a AUC, o Youden, a LOO e os intervalos, sem E/S), um comando `gate <configuração>` e uma configuração `configuracoes/r7-gate-voyage.yaml` com o bloco `gate`. A rodada grava `rodadas/<data>-r7-gate-voyage/gate.json`, validada por `esquemas/gate.schema.json`, e `gate.md` para ler.

**Por quê:** a rodada do gate não tem as métricas de busca de `rodada.json`; forçar o formato quebraria a tabela e a comparação. O resumo da trilha ganha, por passo, um bloco `gate` opcional, apontado no `referencias.yaml`.

**Alternativa recusada:** passar o gate dentro do `rodar`. Ele refaria a busca e o rerank só para ler as notas, e misturaria duas medidas diferentes numa rodada.

## R7. Custo e dependências

**Decisão:** nenhuma chamada, nenhuma dependência nova. O NumPy, já no projeto, faz o bootstrap; o Wilson é uma fórmula.
