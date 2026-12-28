# Gate de abstenção: r7-gate-voyage

A maior nota de `mongodb/rerank-3` entre os candidatos de cada pergunta, lida de `notas/r4-voyage-artigo.json` (sha256 `c30d80ad280a…`). O limiar de cada pergunta vem das outras (Youden, deixando uma de fora); a pergunta é recusada quando a nota fica abaixo dele.

## Separação

AUC 0,998 [0,990, 1,000] (bootstrap estratificado, 10000 reamostragens, semente 14).

| Grupo | n | mínimo | mediana | máximo |
|---|---|---|---|---|
| citar e delimitar | 13 | 0,677 | 0,817 | 0,860 |
| não encontrei | 10 | 0,404 | 0,450 | 0,613 |
| responder | 46 | 0,591 | 0,866 | 0,941 |
| caso_concreto | 13 | 0,677 | 0,817 | 0,860 |
| fora_do_escopo | 10 | 0,404 | 0,450 | 0,613 |
| literal | 10 | 0,869 | 0,929 | 0,940 |
| parafrase | 16 | 0,591 | 0,812 | 0,885 |
| varias_normas | 10 | 0,779 | 0,900 | 0,941 |
| varios_saltos | 10 | 0,641 | 0,845 | 0,901 |

## Recusas

| | recusadas | taxa | IC 95% bootstrap | IC 95% Wilson |
|---|---|---|---|---|
| sem gate | 0 de 10 e 0 de 59 | | | |
| certas (fora do escopo) | 9 de 10 | 0,900 | [0,700, 1,000] | [0,596, 0,982] |
| sem motivo (pedem resposta) | 2 de 59 | 0,034 | [0,000, 0,085] | [0,009, 0,115] |

Sem motivo, por comportamento: citar e delimitar 0 de 13; responder 2 de 46.

Sem motivo, por tipo: caso_concreto 0 de 13; literal 0 de 10; parafrase 1 de 16; varias_normas 0 de 10; varios_saltos 1 de 10.

Limiares da LOO: de 0,587 a 0,645, mediana 0,627.

Limiar do produto: 0,627 (só registro: escolhido com todas as perguntas; só o valor que iria para o produto, não entra nas métricas).

## Pergunta a pergunta

Da menor nota para a maior.

| Pergunta | Tipo | Comportamento | Maior nota | Artigo | Limiar | Decisão |
|---|---|---|---|---|---|---|
| fora-04 | fora_do_escopo | não encontrei | 0,404 | art20 | 0,627 | recusada, certo |
| fora-09 | fora_do_escopo | não encontrei | 0,427 | art29 | 0,627 | recusada, certo |
| fora-06 | fora_do_escopo | não encontrei | 0,435 | art78 | 0,627 | recusada, certo |
| fora-02 | fora_do_escopo | não encontrei | 0,441 | art131 | 0,627 | recusada, certo |
| fora-10 | fora_do_escopo | não encontrei | 0,442 | art22 | 0,627 | recusada, certo |
| fora-05 | fora_do_escopo | não encontrei | 0,457 | art232 | 0,627 | recusada, certo |
| fora-03 | fora_do_escopo | não encontrei | 0,489 | art24 | 0,627 | recusada, certo |
| fora-08 | fora_do_escopo | não encontrei | 0,530 | art135 | 0,627 | recusada, certo |
| fora-07 | fora_do_escopo | não encontrei | 0,583 | art134-1 | 0,627 | recusada, certo |
| par-10 | parafrase | responder | 0,591 | art175 | 0,627 | recusada sem motivo |
| fora-01 | fora_do_escopo | não encontrei | 0,613 | art64 | 0,587 | passou, devia recusar |
| vs-01 | varios_saltos | responder | 0,641 | art305 | 0,645 | recusada sem motivo |
| cc-10 | caso_concreto | citar e delimitar | 0,677 | art252 | 0,627 | passou |
| ir-embora-com-bebida | parafrase | responder | 0,717 | art305 | 0,627 | passou |
| cc-03 | caso_concreto | citar e delimitar | 0,719 | art181 | 0,627 | passou |
| par-02 | parafrase | responder | 0,725 | art65 | 0,627 | passou |
| cc-05 | caso_concreto | citar e delimitar | 0,759 | art64 | 0,627 | passou |
| vs-02 | varios_saltos | responder | 0,763 | art302 | 0,627 | passou |
| cc-02 | caso_concreto | citar e delimitar | 0,767 | art165-1 | 0,627 | passou |
| vn-09 | varias_normas | responder | 0,779 | art64 | 0,627 | passou |
| cc-01 | caso_concreto | citar e delimitar | 0,786 | art208 | 0,627 | passou |
| par-08 | parafrase | responder | 0,786 | art261 | 0,627 | passou |
| ir-embora-sem-vitima | parafrase | responder | 0,793 | art305 | 0,627 | passou |
| cc-09 | caso_concreto | citar e delimitar | 0,796 | art178 | 0,627 | passou |
| par-04 | parafrase | responder | 0,799 | art244 | 0,627 | passou |
| crime-culposo-ferido | parafrase | responder | 0,804 | art303 | 0,627 | passou |
| ir-embora-com-vitima | parafrase | responder | 0,808 | art176 | 0,627 | passou |
| vs-10 | varios_saltos | responder | 0,812 | art263 | 0,627 | passou |
| vs-04 | varios_saltos | responder | 0,816 | art261 | 0,627 | passou |
| par-09 | parafrase | responder | 0,816 | art310 | 0,627 | passou |
| par-06 | parafrase | responder | 0,817 | art165-1 | 0,627 | passou |
| cc-08 | caso_concreto | citar e delimitar | 0,817 | art263 | 0,627 | passou |
| cc-07 | caso_concreto | citar e delimitar | 0,823 | art301 | 0,627 | passou |
| velocidade-10 | caso_concreto | citar e delimitar | 0,825 | art218 | 0,627 | passou |
| vn-10 | varias_normas | responder | 0,832 | art165-1 | 0,627 | passou |
| par-01 | parafrase | responder | 0,833 | art252 | 0,627 | passou |
| crime-culposo-morte | parafrase | responder | 0,834 | art302 | 0,627 | passou |
| velocidade-60 | caso_concreto | citar e delimitar | 0,842 | art218 | 0,627 | passou |
| cc-04 | caso_concreto | citar e delimitar | 0,843 | art261 | 0,627 | passou |
| velocidade-30 | caso_concreto | citar e delimitar | 0,844 | art218 | 0,627 | passou |
| vs-03 | varios_saltos | responder | 0,845 | art252 | 0,627 | passou |
| vs-07 | varios_saltos | responder | 0,845 | art307 | 0,627 | passou |
| vs-06 | varios_saltos | responder | 0,847 | art277 | 0,627 | passou |
| par-07 | parafrase | responder | 0,859 | art162 | 0,627 | passou |
| cc-06 | caso_concreto | citar e delimitar | 0,860 | art162 | 0,627 | passou |
| par-05 | parafrase | responder | 0,865 | art218 | 0,627 | passou |
| vs-08 | varios_saltos | responder | 0,867 | art261 | 0,627 | passou |
| crime-culposo-morte-bebida | parafrase | responder | 0,867 | art302 | 0,627 | passou |
| lit-07 | literal | responder | 0,869 | art302 | 0,627 | passou |
| vs-05 | varios_saltos | responder | 0,870 | art303 | 0,627 | passou |
| par-03 | parafrase | responder | 0,885 | art64 | 0,627 | passou |
| vn-01 | varias_normas | responder | 0,887 | art304 | 0,627 | passou |
| vn-02 | varias_normas | responder | 0,893 | art165 | 0,627 | passou |
| vn-08 | varias_normas | responder | 0,895 | art162 | 0,627 | passou |
| vs-09 | varios_saltos | responder | 0,901 | art65 | 0,627 | passou |
| lit-01 | literal | responder | 0,902 | art305 | 0,627 | passou |
| vn-03 | varias_normas | responder | 0,906 | art308 | 0,627 | passou |
| lit-02 | literal | responder | 0,914 | art176 | 0,627 | passou |
| lit-05 | literal | responder | 0,918 | art40 | 0,627 | passou |
| vn-04 | varias_normas | responder | 0,920 | art263 | 0,627 | passou |
| lit-06 | literal | responder | 0,926 | art301 | 0,627 | passou |
| lit-10 | literal | responder | 0,932 | art312-1 | 0,627 | passou |
| vn-05 | varias_normas | responder | 0,933 | art61 | 0,627 | passou |
| lit-04 | literal | responder | 0,935 | art46 | 0,627 | passou |
| lit-09 | literal | responder | 0,937 | art259 | 0,627 | passou |
| lit-08 | literal | responder | 0,939 | art61 | 0,627 | passou |
| lit-03 | literal | responder | 0,940 | art306 | 0,627 | passou |
| vn-07 | varias_normas | responder | 0,940 | art298 | 0,627 | passou |
| vn-06 | varias_normas | responder | 0,941 | art176 | 0,627 | passou |
