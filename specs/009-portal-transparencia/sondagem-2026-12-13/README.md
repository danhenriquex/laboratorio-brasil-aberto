# Sondagem do Portal da Transparência (E6), 2026-12-13

**Quando:** 63 chamadas reais à API de dados do Portal da Transparência (`https://api.portaldatransparencia.gov.br/api-de-dados`), de 22:22 a 22:26 UTC (das 19h22 às 19h26 em Brasília, portanto no horário de limite menor). O intervalo entre chamadas foi de 1,2 a 2 s, ou seja, no máximo cerca de 50 por minuto, bem abaixo de qualquer limite informado.

**Chave:** a do desenvolvedor do laboratório, lida do `.env` da raiz e enviada no cabeçalho `chave-api-dados`. Ela **não aparece** em nenhum arquivo daqui. Os scripts conferiam isso a cada resposta. Os cabeçalhos gravados são os da resposta. Uma sonda foi feita sem chave e outra com uma chave falsa (32 zeros).

## Arquivos

| Arquivo | O que é |
|---|---|
| `{sonda}.json` (ou `.txt`) | corpo da resposta |
| `h-{sonda}.txt` | endereço consultado, modo da chave, status, tempo e cabeçalhos da resposta |
| `resumo.json`, `resumo-recentes.json` | status, tempo, número de itens e tamanho de cada sonda |
| `mes-completo-{caso}.json` | todas as páginas de um mês, concatenadas |
| `resumo-paginacao.json`, `resumo-paginacao-sp.json` | páginas, itens, tipos e tempos por mês percorrido |

**Municípios:** João Pessoa (PB, `2507507`), São Paulo (SP, `3550308`), Serra da Saudade (MG, `3166600`, um dos menores do país) e Porto Alegre (RS, `4314902`, só no Auxílio Reconstrução).

## O que a sondagem mostrou

| Pergunta | Resposta |
|---|---|
| Tamanho da página | **15 itens**, fixo; a especificação não declara. Um mês termina na primeira página com menos de 15 itens, ou vazia |
| Páginas por mês (2024-10) | São Paulo: 147 itens em 10 páginas. João Pessoa: 164 em 11. Serra da Saudade: 20 em 2 |
| Repetição entre páginas | nenhum `id` repetido nos meses completos |
| Tipos de transferência | 2: `1` "Constitucionais e Royalties" e `2` "Legais, Voluntárias e Específicas" (`/despesas/tipo-transferencia`) |
| FPM e FUNDEB | **estão na rota**, no tipo 1: FPM, FUNDEB e a complementação da União, royalties de petróleo, ITR e CIDE. Em João Pessoa, 2024-10, o FPM foi de R$ 47.954.594,95 |
| Total de João Pessoa, 2024-10 | R$ 115.250.049,80: R$ 73.910.179,04 em constitucionais e royalties e R$ 41.339.870,76 em legais, voluntárias e específicas |
| Favorecidos | "Administração Pública Municipal" (a prefeitura), "Administração Pública" (fundos municipais), "Entidades Sem Fins Lucrativos" (conselhos escolares) e "Entidades Empresariais Privadas" (prestadores de saúde). Nenhuma pessoa física nos meses vistos |
| Formato do valor | **texto no formato brasileiro** nas transferências (`"47.954.594,95"`); **número JSON** nos benefícios (`53530147.0`) |
| Campos de um item de transferência | `mesAno`, `id`, `tipoTransferencia` (o nome), `orgao`, `tipoFavorecido`, `favorecido` (código e nome), `funcao`, `programa`, `acao`, `grupoDespesa`, `modalidadeAplicacaoDespesa`, `elementoDespesa` e `valor`. O item não traz o município |
| Benefícios | uma linha por município e mês: `dataReferencia`, `municipio` (IBGE, nome, UF), `tipo` (id e nome do programa), `valor` e `quantidadeBeneficiados`. A página 2 vem vazia |
| Mês sem dados, mês futuro, mês de 2004, código IBGE inexistente (`9999999`) ou de UF (`25`) | todos **200 com `[]`**, ou seja, impossíveis de distinguir |
| Mês inválido (`202413`) | 400 `{"Erro na API": "Informe um mês/ano válido no formato [AAAAMM]."}` |
| Sem chave | 401 `{"Erro na API": "Chave de API não informada! ..."}`, com `charset=ISO-8859-1` (o acento chega quebrado se lido como UTF-8) |
| Chave inválida | 401 `{"Erro na API": "Chave de API inválida!"}` |
| Cabeçalhos de limite | **nenhum** (sem `X-RateLimit-*` nem `Retry-After` nas respostas 200) |
| Cache intermediário | CloudFront, com `Cache-Control: public, max-age=7200` (2 h) |
| Tempo | de 128 a 385 ms; mediana entre 160 e 210 ms |
| Defasagem | transferências: novembro de 2026 já publicado e dezembro (o mês corrente) vazio. Benefícios: outubro de 2026 publicado e novembro ainda vazio |
| Programas sem dado em 2024-10 em João Pessoa | Bolsa Família (encerrado em 2021), Garantia-Safra e PETI: 200 com `[]` |

## O que não foi verificado

- **Resposta ao limite excedido:** não foi provocada de propósito, porque o Portal diz que exceder o limite suspende a chave. O código (provavelmente 429) e um eventual `Retry-After` ficam **[não verificado]**.
- **Quais são as "APIs restritas"** com limite de 180 por minuto: a lista está na página da API, atrás de um captcha (AWS WAF), que a leitura automatizada não atravessa.
- **Pessoa física como favorecido** de transferência: não apareceu nos meses vistos.
