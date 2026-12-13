# Ficha da fonte: Banco Central — séries temporais (SGS)

- **Domínio:** economia
- **Documentação oficial:** https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom (página do conjunto, com os recursos JSON, CSV e SOAP)
- **Última verificação:** 2026-12-13
- **Acesso:** facil

Marque cada campo com o grau de verificação: **[confirmado]** (documentação oficial ou observação direta do endpoint oficial), **[parcial]** (indício de terceiros) ou **[não verificado]**.

> O `docs_url` atual do catálogo (`https://api.bcb.gov.br/`) só redireciona (302) para a página inicial do BCB; não é documentação. A documentação está nas páginas de recurso de cada série no portal de dados abertos.

## Checklist de discovery

| Pergunta | Resposta | Verificação |
|---|---|---|
| Existe API pública? | Sim: `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json&dataInicial=dd/MM/aaaa&dataFinal=dd/MM/aaaa` e `.../dados/ultimos/{N}?formato=json`. | [confirmado] [recurso JSON](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom/resource/2cb57a62-49de-405d-938b-482051a6e166) e sondagem E0 |
| Há documentação oficial? | Sim, nas páginas de recurso da série no portal de dados abertos ("Interface json do serviço BCData/SGS"). | [confirmado] |
| Exige cadastro, token ou chave? | Não: respondeu 200 sem credenciais. A documentação não menciona autenticação. | [confirmado] sondagem E0 em 2026-11-25 |
| Limites de requisição? | Período máximo de **10 anos** entre `dataInicial` e `dataFinal`, com erro se exceder. `/ultimos/N` **limitado a 20**. Desde 26/03/2025, "tornando-se obrigatório o uso de filtros" de data. Limite de taxa (requisições por minuto): não encontrado. | [confirmado] limites de período e volume; taxa [não verificado] |
| Paginação e filtros? | Sem paginação; o filtro é por período (`dataInicial`, `dataFinal` em `dd/MM/aaaa`) ou por `ultimos/N`. | [confirmado] |
| Frequência de atualização? | Não informada ("Tempestividade: Não se aplica"). | [não verificado] |
| Existe histórico de dados? | Série 432 desde **1999-03-05**, sem data de fim. | [confirmado] [página do conjunto](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom) |
| Formatos disponíveis? | JSON e CSV (`formato=json` ou `formato=csv`); há também uma interface SOAP (WSDL). | [confirmado] |
| Licença e termos de uso? | Open Data Commons Open Database License (**ODbL**). | [confirmado] página do conjunto |
| Como as entidades são identificadas? | A série, pelo código numérico (432 = "meta, definida pelo Copom, para a taxa Selic", % a.a., periodicidade diária). Cada registro tem `data` (texto `dd/mm/aaaa`) e `valor` (**texto**, não número). | [confirmado] código na documentação; campos e tipos na sondagem E0 |
| Dados completos ou apenas amostra? | Completos, mas cada consulta fica limitada a uma janela de 10 anos. | [confirmado] |
| Comportamento em indisponibilidade? | Documentado só o erro de período acima de 10 anos. Observado no E2: **406** (`{"error", "message", "syntax"}`) para período acima de 10 anos ou sem filtro de data, **só nas séries diárias** (a 433 e a 13522, mensais, aceitaram 15 anos); **404** `{"erro": {"statusCode": 404, "detail": "...Value(s) not found"}}` para período sem observações, em vez de lista vazia; em 2026-12-13 (03:24–03:30 UTC), **503** com página HTML do OpenShift e conexões que travavam por 15 s. | [confirmado] sondagem de 2026-12-05 e verificação real de 2026-12-13 (`specs/006-series-bcb/`) |
| Séries usadas no E2 | **432** (meta Selic, % a.a., diária, desde 1999-03-05); **433** (IPCA, variação mensal, desde 1980-01-01); **13522** (IPCA acumulado em 12 meses, desde 1980-12-01). A 432 publica a meta diária **até a próxima reunião do Copom**: em 2026-12-13, `ultimos/1` devolveu 27/01/2027. | código, periodicidade e início [confirmado] por respostas reais; nome e unidade da 433 e da 13522 [não verificado] (a página de metadados recusa acesso automatizado) |
| Séries usadas no E5 (pelo E2) | Taxas médias de juros das operações de crédito, mensais, em **% a.a.**: **20749** (recursos livres, PF, aquisição de veículos, desde 2000-06-01), **20772** (direcionados, PF, imobiliário com taxas de mercado), **20773** (direcionados, PF, imobiliário com taxas reguladas), **20742** (livres, PF, pessoal não consignado), **20746** (livres, PF, consignado para aposentados e pensionistas do INSS) e **20723** (livres, PJ, capital de giro com prazo acima de 365 dias), essas cinco desde 2011-03-01. Licença ODbL. São a média das **novas operações** do mês, publicadas cerca de 30 a 35 dias depois do fim do mês: em 2026-12-13, o último ponto era 01/10/2026. Se a TR ou o IPCA entram na taxa do imobiliário, a nota metodológica não diz. | nome, início, unidade, periodicidade e licença [confirmado] na busca do portal de dados abertos (`package_search`) em 2026-12-13; valores [confirmado] contra `ultimos/1` na verificação real do E5; indexador do imobiliário [não verificado] |
| Recusas e ordem observadas na sondagem do E5 | (1) **Status 200 com uma página HTML** ("Requisição inválida!") em vez de JSON, em parte de 7 chamadas seguidas sem intervalo, com o User-Agent padrão do curl; repetidas com 3 s de intervalo, responderam JSON. (2) `ultimos/N` **sem ordem garantida**: a 25497 e a 25498 vieram em ordem decrescente. (3) 503 e consultas sem resposta depois de várias rodadas. Na verificação real (7 séries, uma consulta por série com 3 s de intervalo), nenhuma recusa. | comportamentos [confirmado] por observação direta (`specs/008-simulador-credito/sondagem-2026-12-13/`); a causa da recusa com 200 (taxa de pedidos, User-Agent ou instabilidade) [não verificado] |
| O dado identifica uma pessoa? | Não: são indicadores agregados. | [confirmado] |

## Resultado do teste de conectividade
- **Data e hora:** 2026-11-25 20:42:37 UTC (relatório `discovery/reports/inventario-20261125T204235Z.json`)
- **Status HTTP e latência:** 200, 206 ms
- **Endereço:** `https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1?formato=json`, sem redirecionamento
- **Observações:**
  - formato JSON, declarado e detectado; 39 bytes, com `Content-Length` informado;
  - estrutura: lista com `data` (data no formato `dd/mm/aaaa`) e `valor` (**texto**). Converter para decimal no serviço, com cuidado com o separador.

## Decisão
- **Consumir por API, baixar arquivos ou ingerir de forma agendada?** Por API, com cache (séries mudam no máximo uma vez por dia). Para histórico longo, paginar por janelas de até 10 anos. É a fonte do E2.
- **Limitações e riscos:**
  - janela máxima de 10 anos e `ultimos` limitado a 20;
  - filtros obrigatórios desde 2025, um sinal de que a API muda de regras;
  - `valor` chega como texto;
  - frequência de atualização não documentada.
- **Próximo passo:** trocar o `docs_url` do catálogo pela página do conjunto. No E2, ler a [página de metadados da série](https://www3.bcb.gov.br/sgspub/consultarmetadados/consultarMetadadosSeries.do?method=consultarMetadadosSeriesInternet&hdOidSerieSelecionada=432) e confirmar o código da série de inflação (IPCA em 12 meses), para responder "Qual é a Selic atual e a inflação em 12 meses?".
