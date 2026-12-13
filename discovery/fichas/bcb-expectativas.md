# Ficha da fonte: Banco Central — Expectativas de Mercado (pesquisa Focus, OData)

- **Domínio:** economia
- **Documentação oficial:** https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/documentacao (serviço) e https://dadosabertos.bcb.gov.br/dataset/expectativas-mercado (conjunto no portal)
- **Última verificação:** 2026-12-05
- **Acesso:** facil

Marque cada campo com o grau de verificação: **[confirmado]** (documentação oficial ou observação direta do endpoint oficial), **[parcial]** (indício de terceiros) ou **[não verificado]**.

Base das chamadas: `https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/` (OData v4). Detalhes e respostas brutas em [`specs/006-series-bcb/research.md`, R8](../../specs/006-series-bcb/research.md) e [`specs/006-series-bcb/sondagem-2026-12-05/`](../../specs/006-series-bcb/sondagem-2026-12-05/).

## Checklist de discovery

| Pergunta | Resposta | Verificação |
|---|---|---|
| Existe API pública? | Sim, OData v4. Entidades usadas: `ExpectativasMercadoAnuais`; existem também `ExpectativasMercadoSelic` (por reunião do Copom), conjuntos Top5 e outras. | [confirmado] documentação e `$metadata` (sondagem de 2026-12-05) |
| Há documentação oficial? | Sim, a página de documentação do serviço Olinda e a página do conjunto no portal de dados abertos. | [confirmado] |
| Exige cadastro, token ou chave? | Não. Acesso declarado como anônimo; 8 chamadas sem credenciais responderam. | [confirmado] |
| Limites de requisição? | A documentação não informa limite de `$top` nem de taxa. `$top` conta **linhas**, não datas. | [confirmado] ausência na documentação; limite real [não verificado] |
| Paginação e filtros? | Parâmetros OData: `$filter`, `$select`, `$orderby`, `$top`, `$skip`, `$format=json`. | [confirmado] |
| Frequência de atualização? | Semanal ("todo primeiro dia útil da semana"), com estatísticas calculadas por dia útil. Em 2026-12-05, a data mais recente era 2026-11-27. | [confirmado] documentação e sondagem |
| Existe histórico de dados? | Sim, uma linha por dia útil, indicador, ano de referência e base de cálculo. | [confirmado] sondagem |
| Formatos disponíveis? | JSON, XML, CSV e HTML (`$format`). | [confirmado] |
| Licença e termos de uso? | Open Data Commons Open Database License (**ODbL**). | [confirmado] página do conjunto |
| Como as entidades são identificadas? | `Indicador` (`IPCA`, `Selic`, …), `Data` (texto `AAAA-MM-DD`, data do cálculo), `DataReferencia` (texto, o ano) e `baseCalculo` (`0` = expectativas dos últimos 30 dias; `1` = dos últimos 4 dias úteis). Estatísticas (`Media`, `Mediana`, `DesvioPadrao`, `Minimo`, `Maximo`) vêm como número JSON com 4 casas; `numeroRespondentes` como inteiro. | [confirmado] documentação e sondagem |
| Semântica da Selic anual | A documentação diz só "ano para qual a estatística é esperada". Se o valor é a Selic esperada para o fim do ano ou a média do ano não está escrito. | [não verificado] |
| Dados completos ou apenas amostra? | Completos para as estatísticas agregadas. O recurso por instituição está desativado pela fonte. | [confirmado] |
| Comportamento em indisponibilidade? | Filtro malformado ou entidade inexistente → **400**, sem `Content-Type`, com o JSON embrulhado em `/* */`. O `@odata.context` aponta para um host interno do BCB (`was-p.bcnet.bcb.gov.br`). Erros 5xx não foram observados. | [confirmado] erros 400; 5xx [não verificado] |
| O dado identifica uma pessoa? | Não: são estatísticas agregadas das instituições. | [confirmado] |

## Resultado do teste de conectividade
- **Data e hora:** 2026-12-05, entre 12:21 e 12:26 UTC (8 chamadas)
- **Status HTTP e latência:** 200 nas consultas válidas; 400 nas malformadas
- **Endereço:** `ExpectativasMercadoAnuais?$filter=(Indicador eq 'IPCA' or Indicador eq 'Selic') and baseCalculo eq 0&$orderby=Data desc&$top=40&$select=Indicador,Data,DataReferencia,Mediana,numeroRespondentes&$format=json`
- **Observações:**
  - 40 linhas, 10 por data (5 anos de referência × 2 indicadores) em 4 datas;
  - IPCA 2026 = 5.1715 (147 respondentes) e Selic 2026 = 13.7500 (144 respondentes) na pesquisa de 2026-11-27.

## Decisão
- **Consumir por API, baixar arquivos ou ingerir de forma agendada?** Por API, com uma consulta estreita (filtro, seleção, ordenação e limite) e cópia guardada por 1 h. É a fonte da história 5 do E2.
- **Limitações e riscos:**
  - a semântica da Selic anual não está documentada;
  - os erros vêm em formato não padrão (`/* */`, sem `Content-Type`);
  - limites de uso não documentados.
- **Impedimento?** Nenhum: sem autenticação, licença aberta e resposta estável. A história 5 segue.
- **Próximo passo:** confirmar com o BCB (ou na documentação da pesquisa Focus) o que a Selic anual representa.
