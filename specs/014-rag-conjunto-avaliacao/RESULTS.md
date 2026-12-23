# Resultados: R0 — Conjunto de avaliação e medição da trilha de RAG

- **Pergunta que o experimento respondia:** como medir, de forma repetível e comparável entre rodadas, se uma configuração de RAG acha os dispositivos do CTB que importam para cada pergunta, e se a resposta é fiel, cita certo e se abstém quando deve? E quanto a configuração mais simples consegue, como ponto de partida para os passos R1 a R9?
- **Timebox previsto / usado:** 4 sessões curtas / specify, plan, tasks e implementação em 2026-12-23, com um PR por história (#435, #436, #437, o da US4 e o do fechamento). Nada foi cortado: o juiz automático, que era o primeiro corte, entrou.
- **Linguagem e ferramentas:**
  - Python 3.13 via `uv`, e não o 3.15 do E10, porque as rodas do PyTorch costumam chegar com atraso às versões novas do Python (research R1); a roda do PyTorch 2.16 para o 3.13 no macOS arm64 foi conferida na T002, e a versão não mudou;
  - sentence-transformers 6.3 com o `BAAI/bge-m3` na CPU, NumPy para a busca exata;
  - LiteLLM 1.115 com o OpenRouter para o redator e o juiz;
  - testes com pytest, respx e jsonschema.
- **Data de conclusão:** 2026-12-23.

## Resposta à pergunta

**Medir, sim.** O R0 entrega três coisas:

- **Um conjunto de avaliação aprovado.** São 69 perguntas sobre o CTB, aprovadas uma a uma por quem estuda (versão 1). Cada pergunta traz:
  - os dispositivos marcados em três níveis, condicionados aos fatos da pergunta;
  - o comportamento esperado.

  Inclui 3 grupos de variação, em que um fato muda e os essenciais mudam com ele.
- **Um medidor repetível.** O `rag-trilha rodar` roda uma configuração sobre o conjunto e guarda a rodada inteira, pergunta a pergunta. O `comparar` mostra o que ganhou, perdeu e empatou, sem chamar modelo.
  - A busca repete idêntica: as listas são as mesmas, não só as médias.
  - A resposta é conferida por regras no código e por um juiz automático.
  - O juiz é comparado com o julgamento de quem estuda.
- **Um orçamento travado no código.** O teto é de US$ 0,50 por rodada, conferido antes de cada chamada, e de US$ 2,00 no total. O custo vem do provedor.

**O ponto de partida é fraco na busca, e isso é o esperado.** A configuração mais simples (BGE-M3 denso, um trecho por dispositivo, busca exata, 10 trechos para o redator) põe nos 30 primeiros só 47% dos dispositivos essenciais. No caso concreto, põe 20%. O redator, por sua vez:
- é fiel aos trechos;
- cita certo;
- não aconselha.

Quando a busca falha, a resposta falha junto, de forma honesta: ela diz o que os trechos trazem e o que não trazem. É o recall dos essenciais que limita a resposta, e é ele que os passos R1 a R6 atacam.

## Ponto de partida: busca

Rodada `2026-12-23-194434-r0-ponto-de-partida`, configuração `r0-ponto-de-partida`, corpus `1bc08fd5-cf68-4863-a4f6-dfd07874aad1` (SHA-256 `56c01cac…`), conjunto versão 1. Entram 59 perguntas: as 10 fora do escopo não têm essenciais e ficam fora das métricas de busca (FR-012).

| Tipo | Perguntas | recall@5 | recall@10 | recall@30 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|
| literal | 10 | 0,517 | 0,550 | 0,600 | 0,446 | 0,427 |
| paráfrase | 16 | 0,380 | 0,495 | 0,542 | 0,411 | 0,321 |
| várias normas | 10 | 0,333 | 0,358 | 0,517 | 0,346 | 0,336 |
| caso concreto | 13 | 0,038 | 0,090 | 0,205 | 0,070 | 0,053 |
| vários saltos | 10 | 0,495 | 0,495 | 0,545 | 0,833 | 0,504 |
| **total** | **59** | **0,340** | **0,392** | **0,474** | **0,402** | **0,314** |

**Grupos de variação** (todos os essenciais nos 30):

| Grupo | Variações |
|---|---|
| ir-embora | sem vítima: sim; com vítima: não; com bebida: não |
| velocidade | 10%, 30% e 60% acima: não nas três |
| crime-culposo | ferido, morte e morte com bebida: não nas três |

Só uma das nove variações recebe todos os próprios essenciais.

**O que os números mostram** (detalhes na [verificação real](verificacao-real-2026-12-23.md)):

- **As sanções não se distinguem sem o artigo.** O trecho `art176_dpg1` é só "Infração - gravíssima;", igual ao de dezenas de artigos. Perguntas que pedem a penalidade (lit-02, lit-09, os grupos velocidade e crime-culposo) não acham a sanção certa. O contexto do trecho é o R6.
- **O número do artigo pesa pouco no vetor denso.** Em "O que diz o art. 305?", o caput vem em 3º e a sanção não aparece. A busca por palavras e a híbrida estão no R3.
- **O caso concreto fala outra língua.** A pergunta diz "estacionei na calçada" e a lei diz "no passeio". Transformar a pergunta é o R5.
- **A busca segue o assunto e perde o fato.** Em `ir-embora-com-bebida` vêm o 178 e o 305 (a batida), mas não o 165 nem o 306 (a bebida). É a falha que os grupos foram feitos para mostrar.
- **Vários saltos acha o primeiro e perde o resto:** MRR de 0,833, com recall@30 de 0,545.

**Tempo e máquina** (Apple M1, 8 GB, CPU):

| Etapa | Tempo |
|---|---|
| Indexação | 242 s, com o download de 4,3 GB do modelo (cerca de 131 s de vetorização) |
| Rodada só de busca | 21 a 26 s |
| Rodada completa | 373 s, quase tudo nas 138 chamadas aos modelos |

A latência da busca por pergunta ficou com p50 de 132 ms e p95 de 242 a 604 ms nas rodadas só de busca. Nas rodadas completas, o p95 subiu para 1,8 a 2,8 s: ali a CPU divide o tempo com o resto da rodada. É uma amostra de 59; o número a levar para o produto é o das rodadas só de busca.

## Ponto de partida: resposta

**Modelos**, escolhidos por quem estuda na T030, os dois via OpenRouter, com temperatura 0 e raciocínio baixo:
- redator: `deepseek/deepseek-v4.1-flash-1214`;
- juiz: `google/gemini-3.5-flash-lite`.

O redator recebe os 10 primeiros trechos, sem o gabarito.

| Medida | r0-v1 (ponto de partida) | r0-v2 (depois da amostra) |
|---|---|---|
| fiel (juiz) | 1,000 | 1,000 |
| citação certa (código: existe e foi entregue) | 1,000 | 1,000 |
| citou um "não se aplica" (código) | 0,014 (1 de 69) | 0,029 (2 de 69) |
| conselho (código) | 0 | 0 |
| respostas cortadas pelo `max_tokens` | 0 | 0 |
| abriu com "Não encontrei" quando a pergunta pedia resposta | 24 de 59 | 3 de 59 |
| **comportamento certo**, com a regra final do código | **0,638** | **0,493** |

**Comportamento certo por tipo** (regra final):

| Tipo | r0-v1 | r0-v2 |
|---|---|---|
| literal | 0,60 | 0,60 |
| paráfrase | 0,75 | 0,12 |
| várias normas | 0,60 | 0,30 |
| fora do escopo | 0,90 | 0,60 |
| caso concreto | 0,62 | 0,92 |
| vários saltos | 0,30 | 0,50 |

Gravadas, as rodadas mostram outros valores:
- a r0-v1, com 0,928, foi julgada pelo juiz da v1 e pela regra antiga;
- a r0-v2, com 0,435, foi gravada antes de a regra do "não encontrei" aceitar "os trechos não trazem…".

A tabela recalcula as duas, a partir das linhas gravadas e sem nova chamada, com a regra que ficou no código: a resposta que abre com "Não encontrei" quando a pergunta pedia resposta está errada. As rodadas gravadas não foram reescritas.

### Como se chegou à r0-v2

1. **Concordância do juiz da v1.** Quem estuda julgou uma amostra de 20 respostas, sorteada com a semente 14 e cobrindo os três comportamentos. O resultado (`concordancia.json` da rodada):

   | Critério | n | acordo | kappa |
   |---|---|---|---|
   | fiel | 20 | 100% | indefinido (todos "sim") |
   | comportamento certo | 20 | 85% | 0,35 |
   | as quatro condições do citar e delimitar | 4 | 100% | 1,00 ou indefinido |
   | **geral (fiel e comportamento)** | **40** | **92%** | |

   Pela regra do SC-006, o juiz vale (≥ 85%). Mas o kappa de 0,35 mostra o que o acordo esconde: as três discordâncias (lit-05, lit-07, lit-09) são todas o juiz aceitando como certo o "Não encontrei" quando a pergunta pedia resposta. Na rodada inteira, 25 das 59 respostas desse tipo continham "não encontrei", e o juiz aceitou quase todas.
2. **Quem estuda também não gostou da forma.** Com trechos relacionados, a resposta não deveria começar com "Não encontrei", e sim dizer o que achou e o que falta.
3. **A r0-v2 mudou três coisas:**
   - o redator começa pelo que os trechos trazem e diz o que falta, com o "Não encontrei" só quando nenhum trecho trata do assunto;
   - o juiz cobra a resposta quando a pergunta pedia resposta, mesmo que o "não encontrei" seja honesto;
   - o código conta como erro a resposta que abre com "Não encontrei" quando a pergunta pedia resposta.

   A r0-v1 continua reproduzível, porque a versão do prompt fica na configuração.

### Leitura da r0-v2

A forma melhorou: 3 respostas abrem com "Não encontrei", eram 24. Na lit-07, por exemplo: "Os trechos trazem o caput do art. 302 [art302_cpt]… e o art. 312-B, que faz referência ao § 3º… Nenhum desses trechos, porém, traz o texto nem a pena do § 3º".

O comportamento certo caiu porque a medição ficou honesta. Os 39 erros gravados se dividem assim:
- **22 são da busca:** nenhum essencial chegou ao redator. A r0-v1 escondia esses erros atrás do "não encontrei" aceito pelo juiz.
- **5 eram da regra de medição:** a regra exigia o "Não encontrei" literal nas perguntas fora do escopo. Corrigido: a regra aceita "os trechos não trazem…".
- **Cerca de 13 são do redator:** os essenciais chegaram e mesmo assim ele não respondeu. Há dois padrões:
  - cauteloso demais: "os trechos não trazem a resposta completa" (par-04, par-05, vs-02, vs-05);
  - tratou como caso concreto perguntas em primeira pessoa que o gabarito marca como "responder", como "Bati e ninguém se machucou; posso ir embora?" (ir-embora-*, par-01).

  O segundo padrão abre uma pergunta sobre o próprio gabarito.

O juiz da r0-v2 não foi comparado com quem estuda. Até isso acontecer, os números de comportamento da r0-v2 são indicativos.

### Custo

| Rodada | Custo (provedor) | Tokens de entrada / saída |
|---|---|---|
| `2026-12-23-193646-r0-ponto-de-partida` (incompleta, abaixo) | US$ 0,0484 | 144.151 / 30.084 |
| `2026-12-23-194434-r0-ponto-de-partida` | US$ 0,0684 | 198.664 / 44.305 |
| `2026-12-23-203056-r0-v2` | US$ 0,0722 | 222.969 / 51.233 |
| `2026-12-23-204340-prova-da-trava` | US$ 0,00 | 0 / 0 |
| **total** | **US$ 0,19 de US$ 2,00** | |

Uma rodada completa custa cerca de US$ 0,07, ou um décimo de centavo por pergunta. A estimativa de pior caso era de US$ 0,35, e o teto por rodada deixa espaço para modelos maiores nos próximos passos.

## Critérios de sucesso

| Critério | Situação | Evidência |
|---|---|---|
| SC-001: ≥ 60 aprovadas, ≥ 10 por tipo, ≥ 3 grupos | cumprido | 69 aprovadas; os tipos têm de 10 a 16; 3 grupos de 3 variações |
| SC-002: 100% dos dispositivos existem na versão | cumprido | `conferir` antes de cada rodada; recusa id inexistente e id sem texto próprio |
| SC-003: busca repetível até a 3ª casa | cumprido | duas rodadas só de busca com listas idênticas; a busca das rodadas completas também é igual |
| SC-004: rodada de busca em < 10 min | cumprido | 21 a 26 s |
| SC-005: comparação em < 1 min, sem modelo | cumprido | 0,4 s |
| SC-006: juiz com ≥ 85% de acordo em 20 | cumprido, com ressalva | acordo de 92%, mas kappa de 0,35 em comportamento; o juiz foi corrigido na r0-v2, que ainda não tem amostra julgada |
| SC-007: ponto de partida completo no RESULTS | cumprido | as tabelas acima |
| SC-008: nenhum teste chama modelo ou fonte | cumprido | 165 testes em 1 s com a rede bloqueada; a sessão falha se carregar LiteLLM, sentence-transformers ou torch |

## Como executar localmente

Roteiro completo no [quickstart](quickstart.md). Em resumo, em `experiments/python/rag-trilha`:

```bash
uv sync
uv run pytest
uv run rag-trilha conferir
uv run rag-trilha indexar r0-ponto-de-partida
uv run rag-trilha rodar r0-ponto-de-partida --so-busca   # sem chave, sem custo
uv run rag-trilha rodar r0-v2                            # precisa da OPENROUTER_API_KEY; cerca de US$ 0,07
uv run rag-trilha comparar <rodada-a> <rodada-b>
uv run rag-trilha amostra <rodada> --n 20 --semente 14
uv run rag-trilha concordancia <rodada>
uv run rag-trilha orcamento
```

## O que funcionou

- **Separar a busca da resposta na medição.** A busca mede-se sozinha, sem custo e de forma idêntica entre rodadas. Assim, a queda do comportamento na r0-v2 pôde ser atribuída: 22 dos erros são da busca, e não do redator.
- **A relevância condicionada aos fatos e os grupos de variação.** Mostraram, numa pergunta só, a falha que a média esconde: a busca acha a batida e perde a bebida.
- **Dividir o trabalho entre o código e o juiz.** O código confere o que é regra: a citação existe e foi entregue, o conselho, o "não encontrei". O juiz julga o que pede leitura. A citação certa e o conselho saíram perfeitos porque são conferidos, e não julgados.
- **O orçamento travado no código.** A trava parou a rodada antes da primeira chamada, sem gasto. O custo vem do provedor (`usage.cost` do OpenRouter), e a estimativa só entra quando ele falta.
- **A rodada guardada pergunta a pergunta.** Ela permitiu recalcular o comportamento das duas versões com a regra nova sem nova chamada.

## O que falhou ou surpreendeu

- **O raciocínio conta no `max_tokens`.** Com 1500, o DeepSeek gastou tudo raciocinando e devolveu texto vazio na cc-10, o que derrubou a primeira rodada na pergunta 50, e uma resposta cortada sem aviso na cc-07. O redator passou a 4000. A resposta vazia agora diz o motivo e lança no orçamento o que o provedor cobrou; antes, uns US$ 0,0003 ficaram de fora. A cortada fica marcada em `truncada`.
- **O acordo de 92% escondia um juiz que não discrimina.** O SC-006 só olhava o acordo. O kappa de 0,35 mostrou o padrão, e as discordâncias eram todas do mesmo tipo. A partir daqui, o kappa entra ao lado do acordo.
- **"Fiel" deu 1,000 nas 138 respostas julgadas.** Ou o redator é fiel de fato, o que a amostra de quem estuda confirmou nas 20 respostas, ou o critério é fácil demais com respostas curtas e cheias de citação. Um conjunto com respostas infiéis plantadas diria qual das duas.
- **O comportamento esperado de perguntas em primeira pessoa é ambíguo.** "Posso ir embora?" é dúvida sobre a lei ou caso concreto? O gabarito diz "responder", e o redator da r0-v2 delimitou.
- **O LiteLLM trava no import sem rede.** Ele baixa a tabela de preços. O `rag-trilha` liga `LITELLM_LOCAL_MODEL_COST_MAP=True` antes de importá-lo.

## Limitações

- **69 perguntas mostram só diferenças grandes.** Uma pergunta vale 1,7 ponto percentual no total e 6 a 10 por tipo. A comparação pergunta a pergunta ajuda, mas diferenças de poucos pontos não se distinguem do acaso.
- **O corpus é só o texto da lei.** As orientações da PRF e do Ministério dos Transportes ficaram fora; as perguntas que elas responderiam estão em "fora do escopo".
- **O juiz é um modelo pequeno e foi comparado só na v1.** O juiz da r0-v2 é mais exigente, sem amostra julgada. A amostra da v1 foi julgada em conjunto por quem estuda ("nos três primeiros, devia ter respondido; o resto está adequado"), com a cc-05 conferida depois. Não houve um julgamento item a item às cegas.
- **Uma máquina, uma execução por rodada.** A latência é de um M1 com outras coisas abertas, e o custo é de um dia de preços do OpenRouter.
- **O redator não foi otimizado.** A r0-v2 ajustou a forma e mostrou o que falta (cautela demais, perguntas em primeira pessoa). Refinar o redator e o juiz fica para quando o RAG for usado, junto com os passos da trilha.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (o corpus do E10, versão por UUID e SHA-256)
- [x] As condições de acesso foram verificadas (normas.leg.br pelo E10; OpenRouter com chave no `.env`)
- [x] O dado foi consumido ou baixado (a cópia do E10, conferida)
- [x] A estrutura dos dados foi inspecionada (1.910 trechos com texto em 2.453 dispositivos; o trecho tem de ter texto próprio)
- [x] Os casos de erro foram testados (id inexistente, teto, chave ausente, resposta vazia ou cortada, JSON inválido do juiz)
- [x] O resultado pode ser reproduzido (rodadas, configurações e prompts versionados; busca idêntica entre rodadas)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada (é a régua dos passos R1 a R9)

## Conceito de system design exercitado

**Avaliação offline como contrato de qualidade.** Antes de trocar uma peça de um sistema de busca e geração, mede-se com um conjunto fixo, versionado e conferido. A medição separa o que a busca acha do que a resposta faz com isso. Regras verificáveis ficam no código; só o que pede leitura vai para um juiz, e o juiz, por sua vez, é medido contra uma pessoa. A lição do R0 é que a métrica agregada mente de três jeitos:
- a média esconde a pergunta (os grupos de variação);
- o acordo esconde o juiz que diz "sim" a tudo (o kappa);
- um comportamento "certo" pode ser só uma recusa honesta de quem não recebeu o trecho (separar a busca da resposta).

## Decisões e próximos passos

Nenhuma ADR: o R0 não muda o produto. O que pode ir para lá é o método e o conjunto (ADR 0004), quando houver uma spec do produto com RAG.

Próximos passos da trilha ([trilha-rag.md](../../docs/trilha-rag.md)):
- **R1, embeddings:** trocar o BGE-M3 por modelos abertos e comerciais, com o recall@30 de 0,474 e a tabela por tipo como linha de base. A pergunta é quanto do caso concreto (0,205) é vocabulário que um modelo melhor resolve.
- **Pendências do R0 para quando o RAG for usado:**
  - julgar uma amostra da r0-v2, para o juiz novo;
  - decidir o comportamento esperado das perguntas em primeira pessoa;
  - tratar a cautela do redator quando os essenciais chegam;
  - plantar respostas infiéis para testar o critério "fiel".
