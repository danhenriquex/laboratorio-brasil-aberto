# Fixtures da Câmara dos Deputados (E3)

Respostas da API de dados abertos da Câmara (`https://dadosabertos.camara.leg.br/api/v2`) usadas nos testes do E3, que nunca chamam a fonte real (Constituição IV).

- **Reais:** copiadas da [sondagem de 2026-12-13](../../../specs/007-proposicoes-camara/sondagem-2026-12-13/), coletada entre 04:09 e 04:30 UTC. Nos votos, os campos `email` e `urlFoto` foram apagados antes de versionar (Constituição VII); o resto está como a fonte respondeu.
- **Sintéticos:** gerados por [`gerar_sinteticos.py`](gerar_sinteticos.py) a partir dos reais, sem rede.
- **`X-Total-Count`:** a fonte devolve o total de uma busca nesse cabeçalho, que não fica no corpo. A coluna "total" traz o valor gravado, que os testes repassam ao `respx`.

## Reais

| Arquivo | URL de origem (relativa à API) | Total |
|---|---|---|
| `busca-pl-2630-2020.json` | `/proposicoes?siglaTipo=PL&numero=2630&ano=2020` | 1 |
| `busca-pec-45-2019.json` | `/proposicoes?siglaTipo=PEC&numero=45&ano=2019` (dois registros com a mesma identificação) | 2 |
| `busca-pl-2020-pagina-1.json` | `/proposicoes?siglaTipo=PL&ano=2020&itens=100&ordem=ASC&ordenarPor=id` (coletada em ordem crescente) | 4757 |
| `busca-alem-do-fim.json` | `/proposicoes?siglaTipo=PL&ano=2020&itens=100&pagina=999&ordem=DESC&ordenarPor=id` | 0 |
| `busca-palavra-chave.json` | `/proposicoes?keywords=noticia%20falsa&itens=5` | 8 |
| `busca-acento-sem-codificacao-400.html` | `/proposicoes?keywords=notícia falsa&itens=5`, com o acento sem codificação: 400 em HTML do Tomcat | — |
| `proposicao-2256735.json` | `/proposicoes/2256735` (PL 2630/2020) | — |
| `proposicao-2196833.json` | `/proposicoes/2196833` (PEC 45/2019, "Transformado em Norma Jurídica") | — |
| `autores-2256735.json` | `/proposicoes/2256735/autores` | — |
| `tramitacoes-2256735.json` | `/proposicoes/2256735/tramitacoes` (76 andamentos) | — |
| `tramitacoes-2196833.json` | `/proposicoes/2196833/tramitacoes`, coletada na verificação real de 2026-12-13 (368 andamentos, 5 sequências repetidas pela fonte) | — |
| `votacoes-2256735.json` | `/proposicoes/2256735/votacoes` (4 votações) | 4 |
| `votacoes-2196833.json` | `/proposicoes/2196833/votacoes` (111 votações) | 111 |
| `votacao-2310837-8.json` | `/votacoes/2310837-8` (urgência do PL 2630/2020) | — |
| `votos-2310837-8.json` | `/votacoes/2310837-8/votos` (431 votos, 1 "Artigo 17") | — |
| `orientacoes-2310837-8.json` | `/votacoes/2310837-8/orientacoes` | — |
| `votacao-2196833-373.json` | `/votacoes/2196833-373` (2º turno da PEC 45/2019) | — |
| `votos-2196833-373.json` | `/votacoes/2196833-373/votos` (491 votos) | — |
| `orientacoes-2196833-373.json` | `/votacoes/2196833-373/orientacoes` (10 orientações, 2 de partido) | — |
| `votos-vazio.json` | `/votacoes/2196833-312/votos` | — |
| `orientacoes-vazio.json` | `/votacoes/2256735-128/orientacoes` | — |
| `orgao-180.json` | `/orgaos/180` (Plenário) | — |
| `nao-encontrado-404.json` | `/proposicoes/999999999`: 404 com `"code": 6` | — |

## Sintéticos

| Arquivo | O que é |
|---|---|
| `busca-pl-2020-pagina-2.json` | 100 itens que continuam a página 1 (ids maiores que o último dela), sem repetir nenhum id |
| `votacao-2196833-312.json` | a votação sem registro nominal, montada a partir do item `2196833-312` de `votacoes-2196833.json` |
| `orgao-4.json`, `orgao-2002.json` | `MESA` e `CCTI`, no formato de `orgao-180.json` |
| `votos-deputado-repetido.json` | `votos-2310837-8.json` com o primeiro voto repetido no fim |
| `votos-tipo-desconhecido.json` | `votos-2310837-8.json` com o primeiro `tipoVoto` trocado por "Presidente" |
| `orientacoes-tipo-lideranca-desconhecido.json` | `orientacoes-2310837-8.json` com o primeiro `codTipoLideranca` trocado por "X" |
| `tramitacoes-sequencia-repetida.json` | `tramitacoes-2256735.json` com o segundo andamento repetido no fim (mantido como publicado) |
| `proposicao-sem-status.json` | `proposicao-2256735.json` sem `statusProposicao` |
| `envelope-sem-dados.json` | `{"links": []}` |
| `pagina-html-503.html` | página HTML de erro 503 |
