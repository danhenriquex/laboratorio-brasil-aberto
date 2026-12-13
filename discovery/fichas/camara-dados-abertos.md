# Ficha da fonte: Câmara dos Deputados — dados abertos

- **Domínio:** estado
- **Documentação oficial:** https://dadosabertos.camara.leg.br/swagger/api.html (API) e https://dadosabertos.camara.leg.br/faq/faq-home.html (FAQ)
- **Última verificação:** 2026-12-13 (sondagem e verificação real do E3)
- **Acesso:** facil

Marque cada campo com o grau de verificação: **[confirmado]** (documentação oficial ou observação direta do endpoint oficial), **[parcial]** (indício de terceiros ou documento oficial antigo) ou **[não verificado]**.

> A página do Swagger é montada por JavaScript, e a leitura automatizada não obteve a lista de endpoints e parâmetros. Os endereços de proposições, tramitações e votações foram confirmados por observação direta no E3 (seção "Endereços confirmados no E3").

## Checklist de discovery

| Pergunta | Resposta | Verificação |
|---|---|---|
| Existe API pública? | Sim: API REST v2 em `https://dadosabertos.camara.leg.br/api/v2/`. `/deputados?itens=1` respondeu 200 em JSON. | [confirmado] sondagem E0 e portal |
| Há documentação oficial? | Sim: Swagger, FAQ e tutoriais no portal. | [confirmado] |
| Exige cadastro, token ou chave? | Não: "não é preciso se cadastrar, nem se identificar". A sondagem respondeu sem credenciais. | [confirmado] FAQ e sondagem E0 |
| Limites de requisição? | Máximo de 100 itens por página, aplicado em silêncio (`itens=500` devolve 100, sem erro); padrão 15. Limite de taxa: não encontrado, e nenhum 429 apareceu nas cerca de 80 chamadas do E3. | máximo de itens [confirmado] sondagem E3; limite de taxa [não verificado] |
| Paginação e filtros? | Parâmetros `pagina` e `itens`; o total vem no cabeçalho `X-Total-Count` e é **0 numa página além do fim**. A resposta traz `dados` e `links`. Em `/proposicoes`: `siglaTipo`, `numero`, `ano`, `keywords`, `autor`, `ordem` e `ordenarPor`. Texto acentuado precisa ir codificado em UTF-8 (`%C3%AD`); sem codificação, a resposta é 400 em HTML do Tomcat. Tramitações, votações de uma proposição, votos e orientações vêm **sem paginação**. | [confirmado] sondagem e verificação do E3 |
| Frequência de atualização? | Arquivos para download: "Atualização diária". API: não informado. | [confirmado] arquivos; API [não verificado] |
| Existe histórico de dados? | Sim, variando por conjunto: legislaturas desde 1826; proposições completas desde 2001; órgãos e membros desde a legislatura 51; cota parlamentar desde 2008. | [confirmado] Swagger e FAQ |
| Formatos disponíveis? | API: JSON e XML, escolhidos pelo cabeçalho `Accept` (tutorial). Sem `Accept` específico, a sondagem recebeu JSON. Arquivos em lote: CSV, XLSX, ODS, JSON, XML. | [confirmado] JSON e arquivos; XML via `Accept` [parcial] |
| Licença e termos de uso? | Licença formal não encontrada. O FAQ diz que os dados são públicos e gratuitos, sem restrição a uso em aplicativos pagos, e cita restrições a informações pessoais e familiares (Ato da Mesa 45/2012). | [parcial] sem licença formal |
| Como as entidades são identificadas? | Deputado e partido têm `id` numérico exclusivo (o do partido não é o eleitoral), e as entidades trazem `uri`. A sondagem viu `id`, `idLegislatura` (inteiros), `uri` e `uriPartido`. Proposições têm `id` numérico, mas a identificação usual **não é única** ("PEC 45/2019" são os registros 2196833 e 2403910). Votações têm id texto `{proposição}-{número}`. Na tramitação, `sequencia` **não é única** (a PEC 45/2019 repete 5). | [confirmado]; unicidade observada no E3 |
| Dados completos ou apenas amostra? | A API é paginada. Os arquivos anuais em lote (`proposicoes-{ano}`, `votacoes-{ano}`, `votacoesVotos-{ano}`) trazem conjuntos completos. | [confirmado] |
| Comportamento em indisponibilidade? | Não documentado. Observado no E3: lentidão grande e variável (busca por autor em 10,4 s e 14,6 s; uma votação acima de 15 s; uma busca acima de 60 s de madrugada). Recurso inexistente: 404 com `{"status": 404, "code": 6}`. | documentação [não verificado]; comportamento [confirmado] observação E3 |
| O dado identifica uma pessoa? | **Sim**: `nome`, `email` e `urlFoto` de parlamentares (figuras públicas). A ferramenta do E0 não guardou os valores. Nos serviços, expor só o necessário e respeitar o Ato da Mesa 45/2012. | [confirmado] estrutura observada |

## Resultado do teste de conectividade
- **Data e hora:** 2026-11-25 20:42:39 UTC (relatório `discovery/reports/inventario-20261125T204235Z.json`)
- **Status HTTP e latência:** 200, 285 ms
- **Endereço:** `https://dadosabertos.camara.leg.br/api/v2/deputados?itens=1`, sem redirecionamento
- **Observações:**
  - formato JSON, sem `Content-Length`;
  - registros em `dados`, com `id`, `idLegislatura` (inteiros), `nome`, `siglaPartido`, `siglaUf`, `email`, `uri`, `uriPartido` e `urlFoto` (textos).

## Endereços confirmados no E3

Observação direta em 2026-12-13 (`specs/007-proposicoes-camara/research.md`, R1 a R9):

| Recurso | Endereço | Observações |
|---|---|---|
| Busca | `GET /proposicoes?siglaTipo&numero&ano&keywords&autor&pagina&itens&ordem&ordenarPor` | total em `X-Total-Count` |
| Proposição | `GET /proposicoes/{id}` | `statusProposicao` com a situação atual e `uriOrgao`; alguns campos chegam como `repr` de lista Python |
| Autores | `GET /proposicoes/{id}/autores` | `nome`, `tipo`, `uri`, `ordemAssinatura`, `proponente`; **sem partido nem UF** (o portal mostra) |
| Tramitação | `GET /proposicoes/{id}/tramitacoes` | lista inteira; datas sem fuso; `sequencia` com lacunas e repetições |
| Votações de uma proposição | `GET /proposicoes/{id}/votacoes` | `aprovacao` 1, 0 ou nulo; `proposicaoObjeto` só aqui |
| Votação | `GET /votacoes/{id}` | sem `proposicaoObjeto` |
| Votos | `GET /votacoes/{id}/votos` | lista inteira; `deputado_` traz `email` e `urlFoto`, que os serviços não devem repassar; existe o voto "Artigo 17" e a sigla "S.PART." |
| Orientações | `GET /votacoes/{id}/orientacoes` | `codTipoLideranca` P (partido) ou B (bloco, federação ou liderança) |
| Órgão | `GET /orgaos/{id}` | `sigla` e `nome` |

O partido registrado no voto parece ser o da data da votação: **[inferido]**, porque a fonte não o declara.

## Decisão
- **Consumir por API, baixar arquivos ou ingerir de forma agendada?** API para consultas pontuais (E3: paginação e filtros). Arquivos anuais em lote para votações e votos, se o volume pedir.
- **Limitações e riscos:**
  - sem licença formal;
  - lentidão grande e variável, que pede prazo generoso (o E3 usa 15 s por pedido e 30 s para a busca por autor);
  - filtro `autor` amplo: "Alessandro Vieira" devolveu 9.526 proposições de vários tipos;
  - identificação usual de proposição não única;
  - dados pessoais de parlamentares nos votos (`email`, `urlFoto`).
- **Uso:** o E3 (`experiments/python/proposicoes-camara/`) consome a API; resultado em `specs/007-proposicoes-camara/RESULTS.md`.
