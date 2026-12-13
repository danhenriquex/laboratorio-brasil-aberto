# Research: E3 — Proposições da Câmara dos Deputados

**Data**: 2026-12-13 | **Plano**: [plan.md](plan.md)

As chamadas reais foram feitas em 2026-12-13, entre 04:09 e 04:30 UTC: 30 chamadas à API de dados abertos da Câmara (`https://dadosabertos.camara.leg.br/api/v2`). As respostas brutas, com os cabeçalhos (`h-*.txt`), estão em [sondagem-2026-12-13/](sondagem-2026-12-13/) e servem de base para as fixtures. Nos arquivos de votos, os campos `email` e `urlFoto` dos deputados foram apagados antes de versionar (Constituição VII). Graus de verificação: **[confirmado]** por resposta real, **[inferido]** dos dados e **[não verificado]**.

## R1. Linguagem e pilha

- **Decisão:** Python ≥ 3.11 com FastAPI, uvicorn, httpx assíncrono e prometheus-client, a mesma pilha do E1 e do E2.
- **Razão:** o roteiro põe o E3 em Python. Repetir a pilha isola a lição do E3, que é paginação, filtros e normalização, e não o framework.
- **Alternativas:** outra linguagem, descartada pelo roteiro; um cliente síncrono, descartado porque o detalhe de uma votação faz três consultas em paralelo (R7).

## R2. Projeto separado e código comum com o E1 e o E2

- **Decisão:** projeto `uv` próprio em `experiments/python/proposicoes-camara/`, com contrato em `contracts/proposicoes-camara/`. Cache, problem+json, correlação, registro e métricas são **copiados e adaptados do E2**, como o E2 fez com o E1. A biblioteca comum **não entra no E3**.
- **Razão:**
  - o `RESULTS.md` do E2 pôs a biblioteca em pauta no terceiro serviço Python. Extraí-la agora exige mexer no E1 e no E2, que estão fechados e medidos, e soma uma segunda lição ao timebox de 3 sessões;
  - com três cópias lado a lado, a decisão fica baseada no que de fato se repetiu, e não no que se espera que se repita. O `RESULTS.md` do E3 compara as três cópias e propõe (ou descarta) a biblioteca numa ADR própria;
  - a Constituição X pede necessidade comprovada; a Constituição VI já diz que serviços compartilham contrato, não código.
- **Alternativas:**
  - extrair a biblioteca agora: refatora dois experimentos fechados dentro do timebox de outro;
  - importar o código do E2 direto: acopla os dois serviços sem pacote nem versão.

## R3. Endereços da fonte [confirmado]

| Uso | Endereço | Observado |
|---|---|---|
| Busca | `GET /proposicoes?siglaTipo&numero&ano&keywords&autor&pagina&itens&ordem&ordenarPor` | 200; envelope `{dados, links}`; cabeçalho `X-Total-Count` |
| Proposição | `GET /proposicoes/{id}` | 200; `statusProposicao` com a situação atual |
| Autores | `GET /proposicoes/{id}/autores` | 200; `nome`, `tipo`, `uri`, `ordemAssinatura`, `proponente` |
| Tramitação | `GET /proposicoes/{id}/tramitacoes` | 200; **lista inteira, sem paginação** (76 andamentos do PL 2630/2020) |
| Votações da proposição | `GET /proposicoes/{id}/votacoes` | 200; **lista inteira** (111 da PEC 45/2019) |
| Votação | `GET /votacoes/{id}` | 200; o `id` é texto no formato `{número}-{número}` |
| Votos | `GET /votacoes/{id}/votos` | 200; **lista inteira** (491 votos); vazia em votação sem registro nominal |
| Orientações | `GET /votacoes/{id}/orientacoes` | 200; vazia quando não há |
| Órgão | `GET /orgaos/{id}` | 200; `sigla`, `nome`, `apelido` |
| Tipos | `GET /referencias/proposicoes/siglaTipo` | 200; 544 linhas, com siglas repetidas para subtipos |

- **Proposição ou votação inexistente:** 404 com `{"status":404,"title":"Recurso não encontrado","detail":...,"code":6}` em JSON.
- **Tempo:** a maioria respondeu em 0,3 a 1,5 s. As exceções foram a busca por `autor` (**10,4 s**), a busca sem filtro (6,6 s), as orientações de uma votação (4,1 s) e os votos (até 2,4 s).
- **Cabeçalhos:** `cache-control: public, max-age=360` e `retry-after: 30` em todas as respostas, inclusive as 200. Não houve recusa por excesso de pedidos nas 30 chamadas, feitas com 1 s de intervalo. Limite de taxa: **[não verificado]**, a documentação não informa.

## R4. Identificação de uma proposição

**Observado [confirmado]:** a busca `siglaTipo=PEC&numero=45&ano=2019` devolveu **duas** proposições: a original (id 2196833, apresentada em 2019) e outra com a mesma identificação, apresentada em 2023-11-14 (id 2403910, o retorno do Senado). A identificação usual não é única na fonte. O caso de borda da spec previa isso.

Também se viu que o `ano` é o da identificação e não o da apresentação: o PL 174/2020 tem `dataApresentacao` de 2005.

- **Decisão:**
  - o recurso do serviço é endereçado pelo **identificador da fonte**: `/v1/proposicoes/{id}`;
  - a identificação usual (tipo, número e ano) é um **filtro da busca**, que devolve todas as candidatas, cada uma com o id, a ementa e a data de apresentação. O consumidor escolhe; o serviço não escolhe em silêncio.
- **Razão:** devolver a primeira candidata esconderia a outra. Um erro de "ambíguo" obrigaria a uma segunda rota de qualquer jeito. A busca já existe (US3) e já pagina.
- **Efeito na spec:** a pergunta-guia passa a ser respondida por uma sequência de até 4 pedidos (identificar, situação, votações, uma votação), e não 2. A spec foi ajustada (SC-001, US1 e US3) junto com este plano; ver R7 para o motivo de a votação ser um pedido à parte.
- **Alternativas:** `/v1/proposicoes/{tipo}/{numero}/{ano}` com 409 quando houver duas: duas rotas para o mesmo recurso e um erro que o consumidor teria de tratar sempre.

## R5. Busca e paginação

**Observado [confirmado]:**

- **Máximo de 100 itens por página**, aplicado em silêncio: `itens=101` devolveu 100 itens e links com `itens=100`. O tutorial de 2017 da ficha estava certo.
- O total vem no cabeçalho `X-Total-Count` (4.757 para PL de 2020). Os links trazem `self`, `first`, `next` e `last`.
- **Página além do fim:** 200, lista vazia **e `X-Total-Count: 0`**. O total some justamente onde a ADR 0001 pede que ele continue certo.
- `ordenarPor=id&ordem=DESC` funciona e dá ordem estável.
- **Tipo inexistente** (`siglaTipo=XYZ`): 200 com lista vazia, sem erro.
- **Sem filtro:** 200, 22.274 resultados, em 6,6 s.
- `keywords`: `fake news` e `FAKE NEWS` devolveram os mesmos 7; `notícia falsa` e `noticia falsa`, os mesmos 8. A busca da fonte não depende de maiúsculas nem de acentos **[confirmado em 2 casos]**.
- **Acento sem codificação na URL:** 400 com **página HTML do Tomcat**. Com `%C3%AD`, 200.

**Decisões:**

- **Parâmetros do serviço:** `tipo`, `numero`, `ano`, `palavra_chave`, `autor`, `pagina` (≥ 1, padrão 1) e `itens` (1 a 100, padrão 100). Pelo menos um de `tipo`, `ano`, `palavra_chave` ou `autor` é obrigatório; `numero` sozinho é `entrada-invalida` (FR-011).
- **`tipo`** é validado contra o catálogo de tipos do serviço (R6) **antes** de consultar a fonte. Assim um tipo desconhecido é `entrada-invalida`, e não a lista vazia da fonte.
- **Ordem:** sempre `ordenarPor=id&ordem=DESC`, os cadastrados mais recentemente primeiro. Documentada no contrato (FR-013).
- **Tradução de páginas:** a página do consumidor vira o intervalo de posições `[(pagina−1)·itens, pagina·itens)`. O serviço consulta as páginas de 100 da fonte que cobrem esse intervalo (no máximo **2**, porque `itens ≤ 100`) e recorta. A chave da cópia guardada é a página da fonte (`busca:{filtros normalizados}:{página da fonte}`), para que páginas do consumidor de tamanhos diferentes reaproveitem a mesma cópia, como os blocos do E2.
- **Total:** sai do `X-Total-Count` da primeira página da fonte consultada. Se ela vier vazia com total 0 e a página pedida for maior que 1, o serviço faz **uma** consulta a mais (`pagina=1&itens=1`) para obter o total real. Assim, a página além do fim devolve lista vazia com o total certo (ADR 0001).
- **Limite de consultas por pedido (FR-015):** fica cumprido pela construção: no máximo 3 consultas por busca. Não há erro de "refine os filtros".
- **Codificação:** a URL é montada com `urllib.parse.quote` (UTF-8, espaço como `%20`), a mesma lição do E2. A palavra-chave segue como o consumidor a escreveu; quem cuida de acentos e maiúsculas é a fonte, e a fixture registra isso (FR-014).
- **Itens da busca:** id, tipo, número, ano, ementa e data de apresentação, que é o que a fonte devolve na lista. A situação atual **não** vem na busca, porque exigiria uma consulta por item (até 100 por página). A spec foi ajustada (US3).
- **Mudança na fonte entre páginas:** o contrato avisa que a paginação reflete a fonte no momento de cada coleta.

**Alternativas:**

- repassar a paginação da fonte: obrigaria o consumidor a conhecer o limite de 100 e o total que some;
- baixar todos os resultados e paginar no serviço: 48 consultas para PL de 2020.

## R6. Tipos de proposição oferecidos

**Observado [confirmado]:** a tabela de referência tem 544 linhas, com a mesma sigla repetida para subtipos (por exemplo, 13 linhas de `PDL`). `PDC` é a sigla antiga de projeto de decreto legislativo e `PDL` a atual; as duas existem.

- **Decisão:** catálogo fixo de 7 tipos: `PL` (Projeto de Lei), `PLP` (Projeto de Lei Complementar), `PEC` (Proposta de Emenda à Constituição), `MPV` (Medida Provisória), `PDL` (Projeto de Decreto Legislativo), `PDC` (Projeto de Decreto Legislativo, sigla anterior) e `PLV` (Projeto de Lei de Conversão). O nome de cada um vem da tabela de referência. O consumidor usa a sigla, em maiúsculas.
- **Razão:** são os tipos que respondem "em que fase está este projeto de lei". Requerimentos (`REQ`) e as dezenas de outros tipos ficam de fora; eles aparecem como **objeto** de votações (R7), mas não são buscados. `PDC` entra porque proposições anteriores a 2019 só existem com ela.
- **Alternativa:** repassar os 544 tipos. Siglas repetidas, sem uso para a pergunta-guia.

## R7. Votações e resumo por partido

**Observado [confirmado]:**

- `/proposicoes/{id}/votacoes` traz votações da própria proposição e de **requerimentos ligados a ela** (`proposicaoObjeto`: "REQ 2721/2021", a urgência do PL 2630/2020), em plenário, na Mesa e em comissões.
- A PEC 45/2019 tem **111 votações**. Cada votação nominal tem cerca de 200 KB de votos, que levam de 1 a 2,4 s para chegar.
- `aprovacao` é `1`, `0` ou nulo. A `descricao` repete as contagens em texto ("Sim: 375; não: 113; abstenção:3; total: 491").
- **Votos:** `tipoVoto` com `Sim`, `Não`, `Abstenção` e `Artigo 17` (o presidente da sessão). No requerimento de urgência do PL 2630/2020, havia 431 votos (238 Sim, 192 Não, 1 Artigo 17), enquanto a descrição diz "total: 430": **a descrição não conta o Artigo 17**. Nenhum deputado repetido.
- **O partido no voto é o da época** **[inferido]**: em 2023 aparecem `PATRIOTA` e `PSC`, que depois deixaram de existir. A documentação não diz isso.
- **Ausentes:** a fonte não lista quem não votou.
- **Orientações:** `codTipoLideranca` é `P` (partido, com `codPartidoBloco`) ou `B`, que junta **federações** ("Fdr PT-PCdoB-PV"), **blocos** ("Bl MdbPsdRepPodePsc", às vezes truncado: "Bl UniPpFdrPsdbCid...") e **lideranças** ("Governo", "Maioria", "Minoria", "Oposição"). Na votação de 2º turno da PEC 45/2019, só **2** das 10 orientações eram de partido (`NOVO`, `PL`); os outros 19 partidos estavam em blocos ou federações. Valores: `Sim`, `Não`, `Liberado` (e, pela lógica regimental, `Obstrução` e `Abstenção` **[não verificado]**).
- **Votação sem registro nominal:** votos e orientações vêm como lista vazia (`2256735-128`, uma decisão da Mesa; `2196833-312`, um requerimento rejeitado sem contagem).
- **Campos em formato estranho:** em `/votacoes/{id}`, `efeitosRegistrados`, `proposicoesAfetadas`, `objetosPossiveis` e `ultimaApresentacaoProposicao` vêm como **texto com a representação de um objeto Python** (aspas simples, `None`), e não como JSON. O serviço não os lê.

**Decisões:**

- **Duas rotas:**
  - `GET /v1/proposicoes/{id}/votacoes` lista as votações (uma consulta), cada uma com id, data, órgão, descrição, resultado e objeto. **Sem resumo por partido**;
  - `GET /v1/votacoes/{id}` traz uma votação com o resumo por partido e as orientações: três consultas em paralelo (votação, votos e orientações).
- **Razão:** pôr o resumo na lista custaria uma consulta de votos por votação: 111 consultas e cerca de 20 MB para a PEC 45/2019, muito além do prazo. A spec foi ajustada (SC-001 e US2) junto com este plano.
- **Resumo por partido:** é calculado **a partir dos votos individuais**, agrupando pela `siglaPartido` registrada no voto. As contagens somam o número de votos por construção (FR-006). A descrição em texto **não** é lida.
- **Tipos de voto:** vocabulário fechado `sim`, `nao`, `abstencao`, `obstrucao`, `artigo_17` e `outro`. Um valor fora da lista vira `outro`, com o texto original em `voto_fonte`, e entra no resumo como `outro` (FR-016, FR-017). O `artigo_17` aparece separado e não some do total.
- **Orientação no resumo:** um partido recebe `orientacao` **só quando há uma orientação com `codTipoLideranca = P` e a mesma sigla**. O serviço não deduz a orientação de um partido a partir do bloco ou da federação em que ele estaria, porque a fonte não informa a composição do bloco na votação (Constituição III).
- **Orientações publicadas:** vêm todas numa lista à parte, com `nome` como a fonte publica e `tipo` igual a `partido` (código `P`) ou `bloco_federacao_ou_lideranca` (código `B`), sem tentar separar federação de bloco pelo prefixo (FR-008).
- **Nominal:** `nominal = true` quando há votos individuais. Quando a lista de votos vem vazia, `nominal = false`, `resumo_por_partido = null`, e o contrato diz "a fonte não registra votos individuais (votação simbólica ou sem registro)". O serviço não afirma que foi simbólica.
- **Resultado:** `aprovacao` 1 → `aprovada`, 0 → `rejeitada`, nulo → `nao_informado`, com a `descricao` da fonte ao lado.
- **Deputado repetido nos votos:** `resposta-inesperada-da-fonte`, com o caso registrado (caso de borda da spec).
- **Votos individuais:** `GET /v1/votacoes/{id}/votos`, com id, nome, partido e UF; `email`, `urlFoto`, `uri` e `idLegislatura` são descartados na leitura (FR-022).

**Alternativas:**

- resumo na lista só para votações em plenário: continua com dezenas de consultas na PEC 45/2019;
- ler as contagens da descrição: texto livre, sem o Artigo 17, e sem partido.

## R8. Proposição, situação atual, autores e tramitação

**Observado [confirmado]:**

- `statusProposicao` traz `dataHora`, `sequencia`, `siglaOrgao`, `uriOrgao`, `descricaoTramitacao`, `descricaoSituacao`, `despacho`, `regime` e `apreciacao`. A PEC 45/2019 está "Transformado em Norma Jurídica".
- A tramitação do PL 2630/2020 tem 76 andamentos com `sequencia` de 1 a 128, **com lacunas**. Datas no formato `AAAA-MM-DDTHH:MM`, **sem fuso**; vários andamentos têm `T00:00`.
- Os autores trazem `nome`, `tipo` ("Órgão do Poder Legislativo", "Deputado(a)" e outros) e `uri`. **Não trazem partido nem UF.** O autor do PL 2630/2020 é "Senado Federal - Alessandro Vieira".
- O nome do órgão não vem na proposição; precisa de `/orgaos/{id}` ("PLEN" → "Plenário").

**Decisões:**

- **`GET /v1/proposicoes/{id}`:**
  - consulta a proposição e os autores em paralelo e, em seguida, o órgão da situação atual. São 3 consultas, e a do órgão tem cópia longa (R10);
  - a situação atual tem `descricao` (`descricaoSituacao`), `orgao` (`sigla` e `nome`), `ultimo_andamento` (`descricaoTramitacao` e `despacho`), `data_hora`, `regime` e `apreciacao`, como a fonte publica.
  - O **apensamento** aparece quando a fonte o diz na situação ou no despacho. O serviço não faz consulta extra a `/relacionadas` para descobrir a proposição principal. A spec dizia "quando disponível", e isso fica registrado como limitação.
- **Autores:** `nome` e `tipo` como publicados e, quando o autor é deputado, o `id` tirado da `uri`. Partido e UF do autor **não** são devolvidos: a fonte não os traz na autoria, e buscá-los custaria uma consulta por autor e traria o partido atual, não o da apresentação. A entidade Autor da spec foi ajustada.
- **`GET /v1/proposicoes/{id}/tramitacao`:** todos os andamentos, ordenados por `(data_hora, sequencia)`, com os andamentos de mesma `sequencia` mantidos como publicados (ver "Decisões da implementação": a versão do plano tratava a repetição como `resposta-inesperada-da-fonte`, o que a fonte real desmentiu). As lacunas de numeração são da fonte e não são preenchidas.
- **Datas e horas:** `data_hora` sai como `AAAA-MM-DDTHH:MM:SS`, **sem fuso**, como a fonte publica (o contrato diz "horário como publicado pela Câmara, sem indicação de fuso"). Datas sem hora (`data` das votações) saem como `AAAA-MM-DD` (FR-016).
- **Textos:** são aparados nas pontas e saem como publicados. A ementa com "NOVA EMENTA:" sai inteira; o serviço não escolhe uma parte.

## R9. Normalização de siglas e nomes

- **Decisão:** siglas de tipo, órgão, partido e UF saem **como a fonte publica**, aparadas. O serviço não força maiúsculas (`PCdoB` continua `PCdoB`) nem traduz siglas antigas em novas (`PATRIOTA` continua `PATRIOTA` numa votação de 2023). O contrato documenta isso como o "formato estável" do FR-016: o valor publicado, sem reinterpretação.
- **Razão:** forçar maiúsculas cria siglas que não existem (`PCDOB`); mapear siglas antigas para novas é uma interpretação histórica que a fonte não publica (Constituição III).
- **O que é normalizado:** datas (R8), tipos de voto e de orientação (R7), resultado da votação (R7) e o id da votação (texto).

## R10. Cópia guardada, prazo e consultas paralelas

- **Validade:**
  - **1 h** (`PROPOSICOES_CAMARA_VALIDADE_S`) para busca, proposição, autores, tramitação e lista de votações, que mudam durante as sessões;
  - **24 h** (`PROPOSICOES_CAMARA_VALIDADE_LONGA_S`) para votação, votos e orientações com `data` anterior a hoje, e para órgãos. Votações encerradas não mudam;
  - a fonte declara `max-age=360` (6 min). O serviço guarda por mais tempo, como o E1 e o E2, e o `coletado_em` deixa a idade explícita.
- **Prazo:** **15 s por pedido** (`PROPOSICOES_CAMARA_PRAZO_FONTE_S`), maior que os 10 s do E1 e do E2, porque a busca por autor levou 10,4 s na sondagem. Vale para o conjunto das consultas do pedido (FR-026). SC-007 continua valendo (prazo + 2 s). **Exceção decidida na verificação real:** a busca por autor tem prazo próprio de **30 s** (`PROPOSICOES_CAMARA_PRAZO_BUSCA_AUTOR_S`), aplicado ao pedido e ao tempo limite da consulta HTTP.
- **Consultas paralelas:** no máximo **4** em andamento ao mesmo tempo no processo inteiro (`PROPOSICOES_CAMARA_CONSULTAS_PARALELAS`), por semáforo (FR-031). Nenhuma nova tentativa automática.
- **Cópia vencida, consulta única por chave e falha de uma parte:** iguais ao E2 (R4 e "Decisões da implementação" do E2). Se uma das consultas de um pedido falhar sem cópia, o pedido inteiro falha, e o `detail` diz qual parte falhou (FR-030).

## R11. Procedência

- **Decisão:** o `meta` do E2: `fonte`, `url_fonte`, `url_documentacao`, `licenca`, `coletado_em`, `desatualizado` e a extensão `consultas`, uma por consulta usada. Com várias consultas, `url_fonte` é a base da API, `coletado_em` é a coleta mais antiga, e `desatualizado` é verdadeiro se qualquer uma for (FR-019).
- **Licença:** a fonte não tem licença formal **[parcial]**, segundo a ficha. O `meta` leva `licenca: "sem licença formal; dados públicos e gratuitos (FAQ da Câmara)"`, e o contrato cita o Ato da Mesa 45/2012 (FR-021).
- **Identificador da fonte:** toda proposição e votação levam o `id` da Câmara (FR-018).

## R12. Mapa de erros

| Situação | Erro do serviço |
|---|---|
| `tipo` fora do catálogo, `numero` ou `ano` mal formados, `ano` fora de 1800 até o ano corrente, busca sem filtro, `numero` sem outro filtro, `pagina` < 1, `itens` fora de 1–100, id de proposição não numérico, id de votação fora de `^\d+-\d+$` | `entrada-invalida` (400), antes de consultar a fonte |
| 404 da fonte com `code` 6 para proposição ou votação | `nao-encontrado` (404) |
| Conexão recusada, DNS, TLS, 5xx | `fonte-indisponivel` (502) |
| Prazo do pedido estourado | `fonte-lenta` (504) |
| 400 da fonte (inclusive a página HTML do Tomcat), outro 4xx, 404 com outro corpo, JSON inválido, envelope sem `dados`, campo obrigatório ausente, data fora do formato, deputado repetido nos votos, `sequencia` repetida | `resposta-inesperada-da-fonte` (502) |

Em toda falha da fonte com cópia vencida disponível, o serviço devolve a cópia com `desatualizado = true` (FR-028). O corpo da fonte nunca é repassado (FR-025).

## R13. Verificação do contrato

- **Decisão:** como no E2 (R11), sem suíte de caixa-preta separada. Os testes de integração validam cada resposta contra o `openapi.yaml` com `jsonschema`, e o contrato é validado com `openapi-spec-validator`. O validador `tests/contrato.py` do E2 é copiado.

## R14. Configuração

| Variável | Padrão | Uso |
|---|---|---|
| `PROPOSICOES_CAMARA_HOST` | `127.0.0.1` | endereço de escuta |
| `PROPOSICOES_CAMARA_PORTA` | `8003` | porta; o E1 usa 8000 e o E2, 8002 |
| `PROPOSICOES_CAMARA_URL` | `https://dadosabertos.camara.leg.br/api/v2` | base da fonte |
| `PROPOSICOES_CAMARA_PRAZO_FONTE_S` | `15` | prazo por pedido |
| `PROPOSICOES_CAMARA_PRAZO_BUSCA_AUTOR_S` | `30` | prazo da busca por autor (pedido e consulta) |
| `PROPOSICOES_CAMARA_VALIDADE_S` | `3600` | validade da cópia |
| `PROPOSICOES_CAMARA_VALIDADE_LONGA_S` | `86400` | validade de votações encerradas e órgãos |
| `PROPOSICOES_CAMARA_CONSULTAS_PARALELAS` | `4` | consultas simultâneas à fonte |

Números não finitos (`inf`, `NaN`) são recusados, a regra da ADR 0001. "Hoje" é a data em `America/Sao_Paulo`.

## R15. Métricas e registro

- `proposicoes_camara_pedidos_total{rota,status}`;
- `proposicoes_camara_erros_total{tipo}`;
- `proposicoes_camara_cache_total{recurso,resultado}`, com `recurso` em `busca`, `proposicao`, `autores`, `tramitacao`, `votacoes`, `votacao`, `votos`, `orientacoes` e `orgao`;
- `proposicoes_camara_fonte_duracao_segundos{recurso}`;
- `proposicoes_camara_consultas_por_pedido` (histograma), para mostrar quantas consultas cada pedido custou (US6).

O rótulo `rota` usa o modelo da rota (ADR 0001). O registro tem uma linha JSON por pedido, sem IP e **sem nomes de deputados** (FR-022), e um evento a mais quando a fonte devolve algo que o serviço nunca deveria provocar (400 da fonte).

## Pendências para a ficha da fonte

A ficha `discovery/fichas/camara-dados-abertos.md` ganha, no fechamento, os endereços e comportamentos acima como **[confirmado]**: o máximo de 100 itens, o `X-Total-Count`, a tramitação e os votos sem paginação, o 400 em HTML, a identificação não única e o partido da época no voto como **[inferido]**.

## Decisões da implementação

Registradas durante o `/speckit-implement` em 2026-12-13. Complementam o plano sem mudar o contrato.

- **R7, ordem das consultas do detalhe de uma votação:** a votação é consultada primeiro, e só depois votos, orientações e órgão, em paralelo. O R7 previa as três primeiras em paralelo, mas a validade da cópia de votos e orientações depende da data da votação (24 h se encerrada, R10), que só a própria votação traz. Custa uma ida e volta a mais (cerca de 0,4 s na sondagem) na primeira consulta, e nenhuma depois. O total continua em 4 consultas.
- **R7, `objeto` no detalhe:** `/votacoes/{id}` não traz `proposicaoObjeto`; só a lista `/proposicoes/{id}/votacoes` traz. No detalhe, `objeto` vem nulo. O contrato já descreve o campo como "quando a Câmara a informa".
- **R9, "S.PART.":** a votação `2310837-8` tem um deputado com `siglaPartido` "S.PART." (sem partido). Ele entra no resumo com essa sigla, como publicada.
- **R5, consulta extra do total:** a consulta `pagina=1&itens=1` só é feita quando a primeira página da fonte usada é maior que 1 e veio vazia com total 0. Quando essa página é a 1, o total 0 é o verdadeiro e não há consulta a mais. A cópia dessa consulta fica na chave `busca-total:{filtros}`.
- **US4 sem código novo:** o prazo único por pedido (`asyncio.timeout_at`), a cópia vencida por chave, a consulta compartilhada com `shield` e a combinação das falhas vieram prontos na fundação (cache e `obter_no_prazo`, adaptados do E2). Por isso os testes do T034 passaram sem ajustes, e o T035 se reduziu a este registro. Num pedido com várias consultas, a mais antiga dá o `coletado_em` do `meta`. Assim, quando só os autores servem cópia vencida, o `meta` traz a coleta deles.
- **R8, `sequencia` repetida (verificação real):** a tramitação da PEC 45/2019 tem 368 andamentos e 363 sequências. As 67, 120, 215, 230 e 242 aparecem duas vezes, com despachos ou horários diferentes. A regra do plano ("sequência repetida é resposta inesperada") derrubava com 502 a tramitação de uma das proposições da pergunta-guia. Agora todos os andamentos entram como publicados, ordenados por `(data_hora, sequencia)`, e no empate vale a ordem da Câmara. A fixture real `tramitacoes-2196833.json` cobre o caso. A sondagem não pegou isso porque só baixou a tramitação do PL 2630/2020. Esta decisão substitui o que o T020 e o T022 do `tasks.md` pediam (502 para `sequencia` repetida), e o T051 registra a substituição. A cobertura fica em `test_api_tramitacao.py`: `test_sequencia_repetida_e_mantida_como_publicada` (fixture real) e `test_andamento_identico_repetido_tambem_e_mantido` (sintética).
- **R14, prazo próprio da busca por autor:** a verificação real mediu 14,6 s para a busca por autor direto na Câmara (10,4 s na sondagem), e o serviço respondia 504 com o prazo de 15 s. A decisão foi dar 30 s a essa busca, e só a ela. Subir o prazo de todos os pedidos dobraria o tempo até o erro em qualquer falha (SC-007) por causa de uma consulta. O prazo maior vale para o pedido e para o tempo limite da consulta HTTP, que de outro modo cortaria a resposta em 15 s. Como a primeira resposta fica guardada por 1 h, só ela paga a espera. Conferido contra a fonte real: 200 em 13,8 s, e a repetição em 3 ms.
