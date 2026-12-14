# Fixtures do Portal da Transparência (E6)

Respostas da API de dados do Portal da Transparência usadas nos testes do serviço (`experiments/python/portal-transparencia/`). As reais vêm da [sondagem de 2026-12-13](../../../specs/009-portal-transparencia/sondagem-2026-12-13/README.md), coletadas entre 22:22 e 22:26 UTC. As sintéticas são derivadas das reais por [`gerar_sinteticos.py`](gerar_sinteticos.py), que também copia as reais; rode-o da raiz do repositório.

Nenhum arquivo contém a chave da fonte. As URLs abaixo mostram só a consulta; a chave vai no cabeçalho `chave-api-dados`. Base: `https://api.portaldatransparencia.gov.br/api-de-dados`.

## Reais

| Arquivo | Origem | Observação |
|---|---|---|
| `tipos-transferencia.json` | `/despesas/tipo-transferencia` | os 2 tipos |
| `transferencias-jp-202410.json` | `/despesas/transferencias?mesAno=202410&codigoIbge=2507507&pagina=1` a `11` | as 11 páginas concatenadas: 164 itens; os testes fatiam em páginas de 15 |
| `transferencias-peq-202410.json` | o mesmo, `codigoIbge=3166600`, páginas 1 e 2 | 20 itens |
| `transferencias-sp-202410.json` | o mesmo, `codigoIbge=3550308`, páginas 1 a 10 | 147 itens |
| `lista-vazia.json` | `/despesas/transferencias?mesAno=202712&codigoIbge=2507507&pagina=1` | `[]` (mês futuro) |
| `erro-mes-invalido-400.json` | `/despesas/transferencias?mesAno=202413&…` | 400 |
| `erro-chave-errada-401.json` | `/despesas/transferencias?…`, com uma chave falsa | 401 |
| `erro-sem-chave-401.txt` | `/despesas/transferencias?…`, sem chave | 401, em ISO-8859-1. A sondagem gravou o texto decodificado; o gerador regrava os bytes como a fonte serve (`Content-Type: application/json;charset=ISO-8859-1`) |
| `beneficio-novo-bolsa-familia-jp-202410.json` | `/novo-bolsa-familia-por-municipio?mesAno=202410&codigoIbge=2507507&pagina=1` | R$ 53.530.147,00, 82.155 beneficiários |
| `beneficio-bpc-jp-202410.json` | `/bpc-por-municipio?…` | |
| `beneficio-seguro-defeso-jp-202410.json` | `/seguro-defeso-por-municipio?…` | |
| `beneficio-pe-de-meia-jp-202410.json` | `/pe-de-meia-por-municipio?…` | |

## Sintéticas

| Arquivo | O que testa |
|---|---|
| `transferencias-tipo-desconhecido.json` | 3 itens reais, um com `tipoTransferencia` "Tipo Novo" |
| `transferencias-valor-negativo.json` | um item com `"valor": "-1.234,56"` (estorno) |
| `transferencias-negativo-com-espaco.json` | dois itens reais, o segundo com `"valor": "- 3.110,00"` (sinal e espaço), formato visto na execução real de 2026-12-14 em João Pessoa, 2022-06, página 2 |
| `transferencias-pessoa-fisica.json` | um item com `tipoFavorecido` "Pessoa Física" e um favorecido fictício |
| `transferencias-valor-invalido.json` | `"valor": "1,2,3"` |
| `transferencias-nao-lista.json` | corpo que não é lista |
| `beneficio-duas-linhas.json` | duas linhas do mesmo programa e município |
| `beneficio-com-dados-pessoais.json` | uma linha real acrescida de `cpf`, `nis` e `nome` fictícios |
| `erro-ecoando-chave-500.json` | um 500 cujo corpo ecoa a chave canário dos testes |
| `pagina-html-503.html` | página HTML de 503 |
