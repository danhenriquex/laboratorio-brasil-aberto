# Verificação real do E3: 2026-12-13

Serviço rodando localmente (`uv run proposicoes-camara`, porta 8003) contra a API real da Câmara, entre 03h e 05h de Brasília. Tempos medidos no cliente; "consultas" é o número de itens em `meta.consultas` (0 quando tudo veio da cópia guardada). Configuração padrão: prazo de 15 s, validade de 1 h e validade longa de 24 h.

## 1. Pedidos do quickstart (T043)

| Pedido | Status | Tempo | Consultas | Observação |
|---|---|---|---|---|
| `/v1/proposicoes?tipo=PL&numero=2630&ano=2020` | 200 | 2010 ms | 1 | 1 candidata, `id` 2256735, `total` 1 |
| `/v1/proposicoes/2256735` | 200 | 400 ms | 3 | "Pronta para Pauta", `PLEN`, autor "Senado Federal - Alessandro Vieira" |
| `/v1/proposicoes/2256735/votacoes` | 200 | 249 ms | 1 | 4 votações; `2310837-8` com `objeto` "REQ 2721/2021" |
| `/v1/votacoes/2310837-8` | 200 | 1649 ms | 4 | `nominal`, 431 votos = soma do resumo; 1 `artigo_17`; partidos e blocos separados |
| `/v1/proposicoes?tipo=PEC&numero=45&ano=2019` | 200 | 2035 ms | 1 | **2 candidatas** (2403910 e 2196833, em ordem decrescente de id) |
| `/v1/votacoes/2196833-373` | 200 | 4403 ms | 4 | 491 votos; só `NOVO` e `PL` com orientação própria |
| `/v1/votacoes/2196833-312` | 200 | 666 ms | 4 | `nominal: false`, `resumo_por_partido: null` |
| `/v1/votacoes/2196833-373/votos` | 200 | 8 ms | 1 | cópia `votos:{id}` do pedido anterior (acerto); sem `email` |
| `/v1/proposicoes/2256735/tramitacao` | 200 | 180 ms | 1 | 76 andamentos, em ordem |
| `/v1/proposicoes?tipo=PL&ano=2020&itens=30&pagina=1` | 200 | 3543 ms | 1 | `total` 4757, 159 páginas |
| `/v1/proposicoes?tipo=PL&ano=2020&itens=30&pagina=2` | 200 | 3 ms | 1 | mesma página da fonte, da cópia; 60 ids distintos nas duas páginas |
| `/v1/proposicoes?tipo=PL&ano=2020&pagina=999` | 200 | 2521 ms | 2 | `dados: []`, `total` 4757 (consulta extra, R5) |
| `/v1/proposicoes?palavra_chave=not%C3%ADcia%20falsa` | 200 | 133 ms | 1 | 8 resultados |
| `/v1/proposicoes?palavra_chave=noticia%20falsa` | 200 | 133 ms | 1 | os mesmos 8, na mesma ordem |
| `/v1/proposicoes?numero=2630` | 400 | 3 ms | 0 | `entrada-invalida` |
| `/v1/proposicoes?tipo=XYZ` | 400 | 3 ms | 0 | `entrada-invalida`, lista os tipos aceitos |
| `/v1/proposicoes/999999999` | 404 | 304 ms | 2 | `nao-encontrado` |
| `/v1/votacoes/abc` | 400 | 3 ms | 0 | `entrada-invalida` |
| `/v1/proposicoes?autor=Alessandro%20Vieira` | **504** | 15008 ms | 1 | `fonte-lenta`; repetido: 504 de novo (ver achado 2). Com o prazo próprio de 30 s: 200 em 13,8 s |
| `/health` com `X-Correlation-Id: teste-1` | 200 | — | 0 | o cabeçalho volta igual |
| `/metrics` | 200 | — | 0 | pedidos por modelo de rota, cache por recurso, histogramas de duração e de consultas por pedido |

## 2. Conferências

**SC-002 (situação, andamentos e votações de 3 proposições):** comparadas com a API da Câmara (campo a campo) e com a ficha de tramitação no portal (`camara.leg.br/proposicoesWeb/fichadetramitacao`).

| Proposição | Situação (serviço = API = portal) | Andamentos | Votações |
|---|---|---|---|
| PL 2630/2020 (2256735) | "Pronta para Pauta", `PLEN` | 76 = 76 | 4, resultados iguais |
| PEC 45/2019 (2196833) | "Transformado em Norma Jurídica", `MESA` | 368 = 368 (depois da correção do achado 1) | 111, resultados iguais (96 aprovadas, 3 rejeitadas, 12 sem resultado) |
| PLP 68/2024 (2430143), escolhida na hora, com votações nominais em plenário | "Transformado em Norma Jurídica", `MESA` | 114 = 114 | 31, resultados iguais |

**SC-003 (resumo por partido = contagem dos votos individuais da fonte):** confere nas 3 votações nominais: `2196833-373` (491 votos, 21 partidos), `2447439-8` (PLP 68/2024, 463 votos, 20 partidos) e `2310837-8` (431 votos, 22 partidos). Em `2447439-8` a descrição da Câmara diz "total: 462", e os votos individuais são 463. A diferença é o voto "Artigo 17" (presidente), que o serviço conta à parte em `artigo_17`.

**SC-004 (paginação traduzida):** `tipo=PEC&ano=2019` (116 resultados) percorrida com `itens = 30` (páginas 1 a 5) deu os mesmos 116 ids, na mesma ordem e sem repetição, que as páginas 1 e 2 de 100 da fonte. A página 5 veio vazia com `paginas = 4`.

**SC-005 (dados pessoais):** nenhuma resposta do lote tinha `email` ou `urlFoto`. Os registros do serviço também não têm IP, email nem nomes de deputados.

## 3. Medições (T044)

**SC-006: p95 com o dado guardado (200 pedidos por rota, em sequência):**

| Rota | p50 | p95 | máx |
|---|---|---|---|
| `/v1/proposicoes/2256735` | 0,7 ms | 0,9 ms | 2,4 ms |
| `/v1/votacoes/2310837-8` | 1,5 ms | 1,6 ms | 1,8 ms |
| `/v1/proposicoes?tipo=PL&numero=2630&ano=2020` | 0,7 ms | 1,4 ms | 3,3 ms |

Meta < 500 ms: **atendida** com folga.

**SC-007 (fonte inexistente, `PROPOSICOES_CAMARA_URL=http://127.0.0.1:9`):** proposição, votação e busca responderam 502 `fonte-indisponivel` em 2 a 4 ms, e o `detail` citava cada parte (por exemplo "proposição 2256735: …; autores da proposição 2256735: …"). Com a fonte lenta de verdade (achado 2), a resposta foi 504 em 15,0 s. Meta (prazo + 2 s = 17 s): **atendida**.

**SC-009 (clone limpo à primeira resposta):** 2,8 s (`git clone` do repositório local, `uv sync`, subir o serviço e a busca do PL 2630/2020). **Ressalva:** o cache do `uv` e o Python já estavam na máquina. Numa máquina sem eles, o tempo depende do download, como no E2. Meta < 5 min: **atendida**, com essa ressalva.

## 4. Achados

1. **`sequencia` não é única na tramitação.** A PEC 45/2019 tem 368 andamentos e 363 sequências; as sequências 67, 120, 215, 230 e 242 aparecem duas vezes, com despachos ou horários diferentes. A regra do plano ("sequência repetida é `resposta-inesperada-da-fonte`") fazia o serviço responder 502 para a tramitação de uma das proposições da pergunta-guia. **Corrigido**: os andamentos são mantidos como publicados (research.md, "Decisões da implementação"; nova fixture real `tramitacoes-2196833.json`).
2. **A busca por autor fica no limite do prazo.** A Câmara levou 14,6 s para responder a busca por "Alessandro Vieira" quando chamada direto (10,4 s na sondagem). Com o prazo de 15 s, o serviço respondeu 504 nas duas tentativas. O comportamento é o previsto (FR-026), mas na prática a busca por autor não funciona no horário medido. **Resolvido** com um prazo próprio de 30 s para a busca por autor (`PROPOSICOES_CAMARA_PRAZO_BUSCA_AUTOR_S`). Conferido em seguida contra a fonte real: 200 em 13,8 s, e a repetição, da cópia guardada, em 3 ms. Observação: "Alessandro Vieira" devolveu 9.526 resultados, com emendas (`EMS`) e documentos (`DOC`). O filtro `autor` da Câmara é amplo, e o serviço o repassa como está.
3. **Lentidão variável em outros recursos.** O detalhe da votação `2447439-8` deu 504 na primeira tentativa, porque a própria votação passou de 15 s. A consulta compartilhada continuou em segundo plano (`shield`) e ficou guardada, e a tentativa seguinte respondeu 200 em 10,8 s. Uma chamada direta à busca de PEC de 2019 passou de 60 s nesse mesmo intervalo. A fonte oscilou bastante durante a madrugada.
4. **O portal mostra o partido e a UF do autor** ("Senado Federal - Alessandro Vieira - CIDADANIA/SE", "Baleia Rossi - MDB/SP"); a API de autores não. Continua pendente (R8).
