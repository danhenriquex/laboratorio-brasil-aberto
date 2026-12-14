# Ficha da fonte: Portal da Transparência do Governo Federal — API de dados

- **Domínio:** transparencia
- **Documentação oficial:** https://api.portaldatransparencia.gov.br/swagger-ui/index.html (especificação OpenAPI em `/v3/api-docs`) e https://portaldatransparencia.gov.br/api-de-dados (página da API e cadastro)
- **Última verificação:** 2026-12-14 (execução real do E6, `specs/009-portal-transparencia/verificacao-real-2026-12-14.md`); antes, 2026-12-13 (sondagem, `specs/009-portal-transparencia/sondagem-2026-12-13/`)
- **Acesso:** moderado

Marque cada campo com o grau de verificação: **[confirmado]** (documentação oficial ou observação direta do endpoint oficial), **[parcial]** (indício de terceiros, ou texto oficial lido por intermediário) ou **[não verificado]**.

> A página da API e a de cadastro ficam atrás de um captcha (AWS WAF): a leitura automatizada recebe 405 com o desafio. Os limites abaixo vieram do texto dessas páginas como um buscador o indexou, e por isso são **[parcial]**. A especificação OpenAPI é legível e foi lida inteira.

## Checklist de discovery

| Pergunta | Resposta | Verificação |
|---|---|---|
| Existe API pública? | Sim: API REST em `https://api.portaldatransparencia.gov.br/api-de-dados`, com especificação OpenAPI 3.0.1 ("API REST do Portal da Transparência do Governo Federal", versão 1.0). | [confirmado] especificação e sondagem E6 |
| Há documentação oficial? | Sim: Swagger e especificação OpenAPI. A página da API, com o cadastro e os limites, fica atrás de um captcha. | [confirmado] |
| Exige cadastro, token ou chave? | Sim: chave no cabeçalho `chave-api-dados`, obtida em `portaldatransparencia.gov.br/api-de-dados/cadastrar-email`. Sem chave, a resposta é 401 "Chave de API não informada!"; com chave inválida, 401 "Chave de API inválida!". Segundo a página de cadastro, a chave é enviada ao e-mail da conta gov.br depois da autenticação. A chave do laboratório foi obtida em 2026-12-13 com conta gov.br **nível Ouro** (informado pelo desenvolvedor). O nível mínimo exigido (o catálogo dizia Prata ou Ouro) não foi lido: a página de cadastro devolve 405 à leitura automática (captcha), também em 2026-12-14. | cabeçalho e respostas [confirmado]; Ouro basta [confirmado]; nível mínimo [não verificado] |
| Limites de requisição? | 400 por minuto das 6h às 23h59, 700 por minuto da 0h às 5h59 e 180 por minuto nas "APIs restritas", cuja lista não foi lida. Exceder suspende a chave. Uma página diz "0h às 5h59" e a outra "0h às 6h". Valores antigos de terceiros (90 e 300) parecem desatualizados. As respostas não trazem cabeçalho de limite. | números [parcial]; ausência de cabeçalho [confirmado] sondagem E6 |
| Paginação e filtros? | Parâmetro `pagina` (obrigatório na maioria das rotas) e **15 itens por página**, fixo e não declarado na especificação. Não há total nem links. Um mês acaba na primeira página com menos de 15 itens. Filtros por rota: em `/despesas/transferencias`, `mesAno` (AAAAMM, obrigatório), `codigoIbge`, `tipoTransferencia` (1 ou 2), `codigoOrgao` e `uf`. As rotas de benefício por município pedem `mesAno`, `codigoIbge` e `pagina`. Os formatos de data variam por rota (AAAAMM, MM/AAAA, DD/MM/AAAA). | [confirmado] especificação e sondagem E6 |
| Frequência de atualização? | Não documentada. Observado em 2026-12-13: as transferências do mês anterior já publicadas, e o mês corrente vazio. Em 2026-12-14, o mês corrente já tinha 15 itens (R$ 15,1 milhões em João Pessoa): o mês é **publicado aos poucos**, provavelmente por decêndio do FPM. Os benefícios saem com cerca de 2 meses de defasagem. A CloudFront guarda respostas por 2 h (`max-age=7200`). | [confirmado] observação E6; frequência oficial [não verificado] |
| Existe histórico de dados? | Sim: transferências e benefícios de anos anteriores (2020, 2021 e 2022 vistos). Em 2004-01, João Pessoa veio vazio; o início exato da série não foi encontrado. | [confirmado] parcialmente; início [não verificado] |
| Formatos disponíveis? | JSON. Nas transferências, o valor vem como **texto no formato brasileiro** (`"1.547.928,64"`). O negativo vem como `"-1.234,56"` e, às vezes, **com espaço depois do sinal**: `"- 3.110,00"` (João Pessoa, 2022-06, página 2, item 1154903091). Nos benefícios, o valor vem como **número JSON**. | [confirmado] sondagem e execução real E6 |
| Licença e termos de uso? | A especificação cita como licença o Decreto nº 8.777, de 11 de maio de 2016 (Política de Dados Abertos do Poder Executivo federal). Termos de uso específicos não foram lidos (página atrás do captcha). | licença [confirmado] especificação; termos [não verificado] |
| Como as entidades são identificadas? | Município pelo código IBGE de 7 dígitos (`codigoIbge`; `codigoIBGE` em algumas rotas). Favorecido por CNPJ formatado. Transferências e benefícios têm `id` numérico. | [confirmado] |
| Dados completos ou apenas amostra? | Completos por município e mês, pela paginação. Nenhum `id` repetido entre as páginas de um mês. Um mês pode ser grande: São Paulo em 2023-12 tem 770 itens (52 páginas), e João Pessoa em 2023-12 tem 298 (20 páginas). Em 9 meses de 3 municípios, o total somado página a página é idêntico ao do serviço. | [confirmado] sondagem e execução real E6 |
| Comportamento em indisponibilidade? | Não documentado. Mês sem dados, mês futuro e código IBGE inexistente respondem **200 com lista vazia**, impossíveis de distinguir. Mês mal formado responde 400 com `{"Erro na API": ...}`. Chave inválida responde 401. A resposta ao limite excedido não foi observada: o serviço nunca passou de 120 consultas por minuto, e a fonte não respondeu 429 em nenhuma das execuções reais. | [confirmado] observação E6; limite excedido [não verificado] |
| O dado identifica uma pessoa? | **Sim, em várias rotas**: benefícios por CPF ou NIS, listas de beneficiários por município (nome, CPF mascarado, NIS), servidores, viagens e cartões. As rotas agregadas por município (benefícios) não trazem pessoas. Nas transferências vistas, os favorecidos eram órgãos, fundos, entidades e empresas (CNPJ). | [confirmado] especificação e sondagem E6 |

## Resultado do teste de conectividade
- **Data e hora:** 2026-12-13, 22:22 UTC
- **Status HTTP e latência:** 200 em `/despesas/tipo-transferencia`, 231 ms
- **Observações:** a fonte é servida pela CloudFront. As respostas não têm cabeçalhos de limite, e o 401 sem chave vem em ISO-8859-1. A rota de transferências traz o FPM, o FUNDEB e os royalties ("Constitucionais e Royalties").

## Decisão
- **Consumo:** por API, sob demanda, com cópia guardada e fila de consultas com limite próprio abaixo do da fonte (E6). Para séries longas de muitos municípios, a ingestão agendada é a alternativa natural: uma decisão do produto (ADR 0004).
- **Limitações e riscos:**
  - exceder o limite suspende a chave;
  - lista vazia é ambígua;
  - o valor vem como texto no formato brasileiro;
  - há rotas com dados pessoais, que o laboratório não usa.
- **Resultado do E6:** `specs/009-portal-transparencia/RESULTS.md`. A fonte responde a pergunta 5 do roteiro com procedência, desde que o consumo respeite a cota e trate o mês corrente como parcial.
- **Pendências:** o nível mínimo da conta gov.br, a lista das "APIs restritas" (180 por minuto), a resposta real ao limite excedido e o início da série de transferências.
