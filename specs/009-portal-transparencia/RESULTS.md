# Resultados: E6 — Portal da Transparência: recursos federais por município

- **Pergunta que o experimento respondia:** o que é preciso para expor os recursos federais recebidos por um município como um serviço próprio, com procedência, quando a fonte exige uma chave pessoal e limita as requisições por minuto? Isso inclui respeitar o limite sob muitos pedidos, nunca expor a chave e continuar previsível quando a fonte recusa ou falha. E, como lição do roteiro: o que custam a fila e o backoff, e o que muda quando o trabalho deixa de caber num pedido e vira uma tarefa acompanhada?
- **Timebox previsto / usado:** 4 sessões curtas. Foram usadas: specify, plan (com sondagem real) e tasks em 2026-12-13, e a implementação das 7 histórias e o fechamento em 2026-12-13 e 2026-12-14, um PR por história (#178 a #181). A US5 (benefícios), a primeira a sair se o prazo apertasse, entrou.
- **Linguagem e ferramentas:**
  - Python 3.15 com `uv`, FastAPI, `httpx` assíncrono e `prometheus-client`;
  - testes com pytest, `respx`, `jsonschema` e `openapi-spec-validator`, com relógio virtual para a fila e o backoff.
- **Data de conclusão:** 2026-12-14.

## Resposta à pergunta

**É preciso desenhar a partir da cota, e não da rede.** O serviço responde "quanto este município recebeu e como evoluiu?" com um pedido por mês e uma tarefa por período, sempre com procedência. Os totais de 9 meses, de três municípios de portes muito diferentes, são idênticos ao centavo à soma feita direto na API. Uma série de 60 meses de João Pessoa saiu em 4 min 7 s, sem nenhum "limite excedido" da fonte. O que tornou isso possível:

- **Um limitador do lado do cliente**, com janela deslizante de 60 s e o limite abaixo do da fonte (120 contra 400 por minuto). Ele garante no máximo N consultas em qualquer minuto, e não só em média. Na execução real, a janela nunca passou de 120.
- **Duas classes na mesma janela:** quem espera a resposta (interativa) passa na frente, e a tarefa usa no máximo 75%. Durante a série de 60 meses, um mês de São Paulo com 823 itens respondeu em 5,7 s. As 181 consultas interativas esperaram 2,7 s somados.
- **Backoff só nas falhas passageiras**, com variação aleatória, `Retry-After` e sempre dentro do prazo. Quem não sairia da fila a tempo desiste já, com 503 e `Retry-After`.
- **A chave num tipo próprio**, que só sai no cabeçalho enviado à fonte. Os testes procuram uma chave canário, até em trechos de 8 caracteres, em toda resposta e registro. Na execução real, 14 registros com 1.861 linhas não tinham nada da chave.

**O custo da fila e do backoff:**

| Medida | Valor |
|---|---|
| Tarefa de 60 meses (João Pessoa, 2020–2024), com limite de 120/min | 246,7 s, 375 consultas (346 páginas e 29 descartadas) |
| Consultas por minuto usadas | 90 com só a tarefa (a cota de 75%); 120 quando um pedido interativo entra junto |
| Espera somada da tarefa na fila | 481 s em 375 consultas: 1,3 s em média, e várias consultas esperando juntas |
| Espera das consultas interativas | 2,7 s somados em 181 consultas: 15 ms em média |
| Tarefa de 24 meses com limite de 20/min | 242 s para 71 consultas, com a janela parada em 15 |
| Novas tentativas por 429 | nenhuma: a fonte nunca respondeu "limite excedido" |

A estimativa do plano (cerca de 6 min para 60 meses) ficou alta, porque assumia 11 páginas por mês. João Pessoa teve 5,8 páginas por mês em média.

**O que muda quando o trabalho vira tarefa:**

- **O contrato ganha estados.** `POST /v1/tarefas` responde 202 com `Location`, e o consumidor acompanha o estado: `na_fila`, `em_andamento`, `concluida` ou `falhou`.
- **A deduplicação passa a ser necessária.** O mesmo pedido, com a tarefa ativa, devolve a mesma tarefa (200). Sem isso, um cliente impaciente dobra a fila.
- **A cópia guardada passa a ser compartilhada.** Os meses da tarefa ficam na mesma cópia dos pedidos de um mês, e uma tarefa com tudo guardado nasce concluída.
- **Um prazo próprio:** 30 min para a tarefa, contra os 10 s de um pedido.
- **Uma validade para o resultado:** 1 h depois da conclusão.
- **A perda no reinício:** tudo vive na memória, então um reinício perde as tarefas, e o `GET` passa a responder 404 com a explicação. No produto, a fila precisa de armazenamento durável.
- **O número que importa muda.** Deixa de ser a latência e passa a ser a espera na fila e as consultas por minuto. Por isso a US7 mede esses dois.

## O que foi feito

- **Serviço** em `experiments/python/portal-transparencia/` (porta 8006), com 2.255 linhas de código e 3.302 de testes:
  - `GET /v1/municipios/{codigo_ibge}/transferencias/{mes}`: o total exato em `Decimal`, os totais por tipo e por tipo de favorecido, os itens (sem o nome e o código de favorecido pessoa física), as premissas e a procedência por página;
  - `GET /v1/municipios/{codigo_ibge}/beneficios/{mes}`: os 11 programas sociais, só em números agregados, com uma consulta e uma procedência por programa;
  - `GET /v1/programas`: o catálogo fixo;
  - `POST /v1/tarefas` e `GET /v1/tarefas/{id}`: períodos de até 120 meses, de transferências ou de benefícios;
  - `/health`, com `chave_configurada`, e `/metrics`.
- **Contrato** OpenAPI 3.1 em `contracts/portal-transparencia/openapi.yaml`. Cada resposta dos testes de integração é validada contra ele.
- **Fixtures** em `contracts/portal-transparencia/fixtures-transparencia/`, reais (da sondagem) e sintéticas, sem a chave.
- **Testes:** 343, sem rede, com relógio virtual. Minutos de fila e de backoff rodam em milissegundos.
- **Execução real** em [verificacao-real-2026-12-14.md](verificacao-real-2026-12-14.md), em duas rodadas: a primeira achou dois defeitos, e a segunda confirmou as correções.

## Fontes e documentação oficial

- **API de dados do Portal da Transparência (CGU):** `https://api.portaldatransparencia.gov.br/api-de-dados`. Especificação em `https://api.portaldatransparencia.gov.br/swagger-ui/index.html`, lida em 2026-12-13.
- **Página da API e cadastro da chave:** `https://portaldatransparencia.gov.br/api-de-dados`. Fica atrás de captcha (405 à leitura automática, em 2026-12-13 e em 2026-12-14).
- **Licença:** Decreto nº 8.777/2016 (Política de Dados Abertos do Poder Executivo federal), citado na especificação.
- **Ficha:** [discovery/fichas/portal-transparencia.md](../../discovery/fichas/portal-transparencia.md), verificada em 2026-12-14.

## Como executar localmente

```bash
cd experiments/python/portal-transparencia
uv sync
uv run pytest                                            # 343 testes, sem rede e sem chave
uv run --env-file ../../../.env portal-transparencia     # com TRANSPARENCIA_API_KEY no .env da raiz
curl -s localhost:8006/v1/municipios/2507507/transferencias/2024-10
```

O passo a passo completo, com a tarefa, a fila e as falhas, está no [quickstart](quickstart.md). Do clone à primeira resposta real foram 6,8 s, com o cache do `uv` vazio.

## Exemplos de requisição e resposta

Coletados em 2026-12-14, resumidos.

```bash
curl -s localhost:8006/v1/municipios/2507507/transferencias/2024-10
```

```json
{"dados": {"municipio": {"codigo_ibge": "2507507"}, "mes": "2024-10", "publicado": true,
           "total": "115250049.80",
           "por_tipo": [{"id": 1, "nome": "Constitucionais e Royalties", "reconhecido": true, "total": "…", "itens": …}, …],
           "itens": [… 164 itens …], "premissas": [{"id": "cobertura", …}, {"id": "mes-parcial", …}, …]},
 "meta": {"fonte": "Portal da Transparência do Governo Federal (CGU)",
          "url_fonte": "https://api.portaldatransparencia.gov.br/api-de-dados",
          "coletado_em": "2026-12-14T16:22:05.…Z", "desatualizado": false,
          "consultas": [… 11 páginas, cada uma com url_fonte (sem a chave), coletado_em e desatualizado …]}}
```

```bash
curl -si -X POST localhost:8006/v1/tarefas -H 'Content-Type: application/json' \
  -d '{"dados":"transferencias","codigo_ibge":"2507507","inicio":"2020-01","fim":"2024-12"}'
# HTTP 202, Location: /v1/tarefas/4aae73ac-…, "estado": "na_fila"
# 246,7 s depois: "estado": "concluida", 60 meses, "total": "6992299495.17", "meses_desatualizados": 0
```

```bash
curl -s localhost:8006/v1/municipios/2507507/beneficios/2024-10
# total "104373396.96": Novo Bolsa Família 53530147.00 (82.155 beneficiários), BPC 47979491.96 (29.767),
# Pé-de-Meia 2851050.00 (10.452), Seguro Defeso 12708.00 (3); os outros 7 com publicado: false
```

## Critérios de sucesso

| Critério | Resultado | Situação |
|---|---|---|
| SC-001: a pergunta 5 com um pedido por mês e uma tarefa por período, com procedência | um mês em 0,2 a 3,6 s; 60 meses em 4 min 7 s, cada mês com o seu `meta` | atingido |
| SC-002: totais idênticos à fonte em 3 municípios × 3 meses | 9 de 9 idênticos ao centavo, com os mesmos itens (de 19 a 770 por mês) | atingido |
| SC-003: o limite nunca passa, sob carga simulada | teste com o triplo do limite: nenhuma janela acima de 20 com limite 20 | atingido |
| SC-003a: 60 meses sem "limite excedido" | `concluida`, 375 consultas, nenhum 429 | atingido (na 2ª rodada) |
| SC-003b: um mês durante a tarefa, no prazo | São Paulo 2023-05, 823 itens, em 5,7 s | atingido (na 2ª rodada) |
| SC-004: a chave aparece zero vezes | zero nos testes (canário, a cada teste de integração), nos 14 registros reais e nos 905 arquivos do repositório | atingido |
| SC-005: procedência em 100% das respostas, sem pessoa física | teste de contrato em todas as respostas; nas transferências, o nome e o código de favorecido pessoa física são omitidos; benefícios só agregados | atingido |
| SC-006: p95 < 500 ms com o dado guardado | 1,9 ms (transferências) e 0,9 ms (benefícios) | atingido |
| SC-007: fonte fora, chave recusada ou 429 permanente dentro de prazo + 2 s | fonte inexistente: 502 em 1,9 s; chave recusada: 502 em 112 ms; 429 permanente: testado só com a fonte simulada | atingido (o 429 real não foi provocado) |
| SC-008: suíte com a rede bloqueada | 343 testes; o `conftest` recusa qualquer conexão fora do loopback | atingido |
| SC-009: do clone à 1ª resposta em menos de 5 min | 6,8 s com o cache do `uv` vazio | atingido |

## O que funcionou

- **Relógio virtual nos testes.** O limitador e o backoff dormem pelo relógio do serviço, e o relógio dos testes salta para o próximo despertar quando nada mais tem o que fazer. Uma tarefa de 60 meses com limite de 20 por minuto roda em milissegundos, e os instantes de cada consulta são exatos. Sem isso, a US3 teria testes lentos ou instáveis.
- **O porteiro no cliente da fonte.** Toda consulta (página, tipos ou programa) passa por um único ponto, que aplica o limitador e o backoff. A US3 entrou sem mudar o código que lê as páginas.
- **A cópia com consulta única por chave, herdada do E3.** Ela atendeu a US6 inteira sem mudar código. Os testes de falha passaram de primeira e foram conferidos desligando cada peça de propósito.
- **A chave canário com varredura automática** em todo teste de integração. Sem custo de manutenção, ela pega vazamentos em respostas, cabeçalhos e registros.
- **A verificação real como etapa obrigatória.** Ela achou dois defeitos que os 332 testes da época não pegavam, porque nenhuma fixture tinha aquele formato e nenhum mês simulado era tão grande.

## O que falhou ou surpreendeu

- **Um formato de valor que a sondagem não mostrou.** `"- 3.110,00"` (sinal, espaço e número), num estorno de João Pessoa em 2022-06. Nenhum dos 1.400 itens da sondagem tinha esse formato, e a tarefa de 60 meses falhou nele. A lição: "o valor vem em texto brasileiro" não basta, porque o texto também varia. E o erro não dizia o mês, porque só as falhas de consulta citavam a parte. Os dois foram corrigidos (T055, T056).
- **O tamanho de um mês varia 40 vezes.** Serra da Saudade tem 2 páginas por mês, e São Paulo chega a 55. Lidas em sequência, as 52 páginas de São Paulo em 2023-12 levavam 16 s, acima do prazo de 10 s. Agora saem em ondas paralelas que crescem (1, 2, 4, 4…), em 3,6 s (T057). O custo são as páginas pedidas depois do fim, porque a fonte não informa o total: 7,7% das consultas da tarefa.
- **Um mês grande come a cota.** Mesmo em 3,6 s, um mês de 55 consultas usa quase metade da cota de 120 por minuto. Na execução real, o mesmo mês recebeu 503 `servico-no-limite` quando a janela já tinha 70 consultas. O serviço fez o certo (avisou já, com `Retry-After`), mas a lição para o produto é que municípios grandes pedem coleta antecipada, e não sob demanda.
- **O mês corrente é publicado aos poucos.** Na sondagem de 2026-12-13, o mês corrente vinha vazio. Em 2026-12-14, já tinha 15 itens (R$ 15,1 milhões em João Pessoa), provavelmente o primeiro decêndio do FPM. O serviço o mostrava como `publicado: true`, sem aviso. Agora há a premissa `mes-parcial` (T058).
- **Lições da fonte, da sondagem e da implementação:**
  - **páginas:** 15 itens fixos, sem total e sem links. O fim é a primeira página com menos de 15, e um mês com múltiplo de 15 itens custa uma consulta vazia;
  - **lista vazia ambígua:** mês sem transferência, mês não publicado e código IBGE desconhecido respondem igual;
  - **dois formatos de valor:** texto brasileiro nas transferências e número JSON nos benefícios. Por isso o JSON é lido com `parse_float=Decimal`;
  - **o 401 de chave ausente vem em ISO-8859-1**, e o de chave inválida em UTF-8;
  - **a documentação humana fica atrás de captcha.** Os limites oficiais (400, 700 e 180 por minuto) só foram lidos por um intermediário, então são [parcial].

## Limitações e pendências

- **[não verificado] Nível mínimo da conta gov.br.** A chave foi obtida com conta Ouro (informado pelo desenvolvedor). Se Prata basta, não se sabe, porque a página de cadastro fica atrás de captcha.
- **[parcial] Os limites oficiais e a lista das "APIs restritas".** Os números vêm de um intermediário. A lista não foi lida.
- **[não verificado] A resposta real ao limite excedido.** Ela nunca apareceu e não foi provocada, porque exceder pode suspender a chave.
- **[não verificado] O início da série de transferências.** João Pessoa em 2004-01 veio vazio.
- **Comparação com o site do Portal:** não feita, por causa do captcha. O SC-002 foi conferido contra a soma feita direto na API.
- **Tarefas na memória:** um reinício perde as tarefas e os resultados. Isso é aceitável no laboratório, mas o produto precisa de um armazenamento durável.
- **O limitador é do processo.** Duas instâncias com a mesma chave somariam os limites. No produto, ele precisa ser compartilhado (por exemplo, no Redis ou no banco).
- **A cota sob demanda não escala para muitos municípios.** São 5.570 municípios, 60 meses e cerca de 2 a 55 consultas por mês: a pergunta 5 para o país inteiro pede ingestão agendada, uma decisão do produto (ADR 0004).

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (ficha, especificação OpenAPI da fonte, sondagem e execução real)
- [x] As condições de acesso foram verificadas (chave no cabeçalho, conta gov.br Ouro; o nível mínimo e os limites oficiais ficam [parcial] ou [não verificado], por causa do captcha)
- [x] O dado foi consumido ou baixado (transferências e benefícios, um mês e 60 meses, contra a fonte real)
- [x] A estrutura dos dados foi inspecionada (sondagem, fixtures reais e os dois formatos de valor)
- [x] Os casos de erro foram testados (sem chave, chave recusada, 429, 5xx, conexão, tempo, fora do formato, página no meio, prazo e fila cheia; os reais estão no relatório)
- [x] O resultado pode ser reproduzido (testes sem rede, quickstart, roteiro da verificação real descrito)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada: responde a pergunta 5 com procedência, e mostrou que a fonte serve para consulta sob demanda de poucos municípios, mas que o país inteiro pede ingestão agendada

## Conceito de system design exercitado

**Limite de requisições do lado do cliente, prioridade, backoff com variação aleatória e trabalho assíncrono.** Quando o serviço depende da cota de outro, ele precisa se limitar antes, priorizar quem espera e transformar em tarefa o que não cabe num pedido. A lição: o desenho começa pela cota, e as medidas que importam são a espera na fila e as consultas por minuto. A entrada está no [Diário por experimento](../../docs/system-design.md#6-diário-por-experimento).

## Decisões e próximos passos

- **ADR 0001:** a seção "Uso no E6", com os três tipos de erro novos (`servico-nao-configurado`, `credenciais-recusadas` e `servico-no-limite` com `Retry-After`), o padrão de tarefa (202, `Location`, 200 na deduplicação e 404 depois da validade) e o `/health` com `chave_configurada`.
- **Decisões da implementação** no [research.md](research.md), entre elas as páginas em ondas, que mudam o R9, e o valor negativo com espaço.
- **Para a fase de arquitetura do produto:**
  - o limitador de saída compartilhado por fonte;
  - a fila de trabalhos durável;
  - a coleta antecipada (ingestão agendada) para municípios grandes e séries longas;
  - o tratamento do mês parcial na cópia guardada (validade menor para o mês corrente e o anterior).
