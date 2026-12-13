# Resultados: E2 — Séries do Banco Central (SGS) e expectativas de mercado (Focus)

- **Pergunta que o experimento respondia:** dá para responder "qual é a Selic atual e a inflação em 12 meses, e o que o mercado espera para elas?" num único serviço, com fonte e data, escondendo os limites das APIs do Banco Central (janela de 10 anos, filtros obrigatórios, valores como texto, datas `dd/mm/aaaa`, erros fora do padrão)?
- **Timebox previsto / usado:** três sessões curtas / specify, plan e tasks em 2026-12-05 e 2026-12-06, e uma sessão de implementação e verificação em 2026-12-13.
- **Linguagem e ferramentas:** Python 3.11+ (local: 3.15.3 via `uv`), FastAPI, httpx assíncrono, prometheus-client; testes com pytest, respx, jsonschema e openapi-spec-validator.
- **Data de conclusão:** 2026-12-13.

## Resposta à pergunta

**Sim.** `GET /v1/indicadores/atuais` responde a Selic e o IPCA em 12 meses num pedido, cada um com a data de referência, o código da série e a procedência. `GET /v1/expectativas` responde as medianas da Focus ao lado, numa rota e num schema separados, sem comparação. Os limites da fonte ficaram escondidos:

- 25 anos da meta Selic diária saem num pedido, montados a partir de blocos de década que nunca provocam o 406 do SGS;
- valores saem como número exato;
- datas saem em ISO;
- os erros das duas fontes viram `problem+json` com a série que falhou.

Contra o Banco Central real, os valores comparados foram idênticos aos publicados, inclusive os 9.132 dias da meta Selic de 2000 a 2024. A instabilidade do SGS durante a verificação mostrou na prática os caminhos de falha: 502 com as séries citadas, 504 no prazo e a outra fonte seguindo normalmente.

## O que foi feito

- Serviço `experiments/python/series-bcb/` com 8 rotas: indicadores atuais, catálogo, uma série, observações por período, expectativas (todas ou de um indicador), `/health` e `/metrics`.
- Contrato OpenAPI 3.1 escrito à mão em `contracts/series-bcb/openapi.yaml`. Cada resposta dos testes de integração é validada contra ele (R11), e o próprio contrato é validado com `openapi-spec-validator`.
- 21 fixtures em `contracts/series-bcb/fixtures-bcb/`: 9 reais (sondagem de 2026-12-05) e 12 sintéticas, com um `README.md` de origem e um gerador versionado.
- Ficha nova `discovery/fichas/bcb-expectativas.md` e entrada `bcb-expectativas` em `discovery/sources.json`.
- 188 testes, todos sem rede.
- Verificação real em [`verificacao-real-2026-12-13.md`](verificacao-real-2026-12-13.md).

## Fontes e documentação oficial

- **SGS:** `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados`; documentação na [página do conjunto da 432](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom) e nas páginas de metadados de cada série. Ficha [`bcb-sgs`](../../discovery/fichas/bcb-sgs.md), verificada em 2026-12-05.
- **Expectativas de Mercado (Focus):** `https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/`; [documentação](https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/documentacao) e [conjunto](https://dadosabertos.bcb.gov.br/dataset/expectativas-mercado). Ficha [`bcb-expectativas`](../../discovery/fichas/bcb-expectativas.md), verificada em 2026-12-05.
- **Licença:** ODbL, confirmada para a 432 e as expectativas, e inferida para a 433 e a 13522.

## Como executar localmente

```bash
cd experiments/python/series-bcb
uv sync
uv run pytest              # 188 testes, rede bloqueada
uv run series-bcb          # http://127.0.0.1:8002
curl -s localhost:8002/v1/indicadores/atuais
```

## Exemplos de requisição e resposta

Coletados em 2026-12-13 (UTC), resumidos.

```text
GET /v1/indicadores/atuais  → 200 (03:26:06Z)
  selic_meta:    {"serie": {"codigo": "432", ...}, "data_referencia": "2027-01-27", "valor": 13.75}
  ipca_12_meses: {"serie": {"codigo": "13522", ...}, "data_referencia": "2026-11-01", "valor": 4.82}
  meta: url_fonte = https://api.bcb.gov.br/dados/serie, 2 consultas, coletado_em = 2026-12-13T03:25:55.424Z

GET /v1/expectativas  → 200 (03:24:31Z)
  data_pesquisa = 2026-12-04
  selic 2026 = 13.75 (142), selic 2027 = 13.0 (140), ipca 2026 = 5.1822 (143), ipca 2027 = 5.316 (142); ausentes = []

GET /v1/indicadores/atuais com o SGS em 503  → 502 fonte-indisponivel
  "série 432 (Taxa de juros: meta Selic definida pelo Copom): o SGS respondeu com status 503;
   série 13522 (IPCA acumulado em 12 meses): o SGS respondeu com status 503"
```

## Critérios de sucesso

| Critério | Meta | Medido | Situação |
|---|---|---|---|
| SC-001 | Selic e IPCA 12 meses num pedido, com datas e procedência | `/v1/indicadores/atuais`, 200, 2 consultas no `meta` | ✅ |
| SC-002 | valores idênticos aos publicados | 2 indicadores atuais e 3 meses da 433 idênticos à consulta direta | ✅ |
| SC-003 | 25 anos de série diária sem lacunas nem repetições | testes com 3 blocos de fixtures; real: 9.132 observações = 9.132 dias, sem repetição, em ordem, idênticas valor a valor à soma das 3 consultas diretas por década | ✅ |
| SC-004 | 100% das respostas com fonte, código e coleta | `meta` obrigatório no contrato; toda resposta de teste validada contra ele | ✅ |
| SC-005 | p95 < 500 ms com o dado guardado; zero consultas extras | p95 de 1,3 ms (expectativas), 0,9 ms (indicadores) e 27,4 ms (25 anos); `coletado_em` repetido e contagem de chamadas nos testes | ✅ |
| SC-006 | erro ou cópia em até prazo + 2 s | fonte inexistente: 502 em 4 ms; SGS travado: 504 em 10,02 s | ✅ |
| SC-007 | suíte passa com rede bloqueada | 188 testes, `conftest.py` recusa conexões fora do loopback | ✅ |
| SC-008 | clone → primeira resposta < 5 min | 12,2 s (cache do `uv` aquecido; 10 s foram o prazo do primeiro pedido, com o SGS travando) | ✅ |
| SC-009 | medianas idênticas às publicadas | 4 de 4 idênticas, com os respondentes | ✅ |

## O que funcionou

- **Blocos de década (R5):** nunca provocam o 406, se reaproveitam entre pedidos de períodos diferentes e tornam a emenda testável. Os 25 anos reais vieram com 9.132 dias contínuos.
- **Prazo único por pedido, com cópia vencida por chave:** quando o prazo estoura, a chave que tem cópia vencida é servida, e só as outras viram `fonte-lenta`.
- **Números exatos sem dependência nova (R6):** a verificação `Decimal(repr(float(v))) == v` acontece na leitura e na saída.
- **Validação do contrato dentro dos testes (R11):** pegou cedo diferenças de forma sem precisar de uma suíte separada.
- **Copiar e adaptar do E1:** cache, correlação, registro e métricas saíram quase sem retrabalho.

## O que falhou ou surpreendeu

**O que o SGS ensinou:**

- o 406 da janela de 10 anos vale só para as séries **diárias**; a 433 e a 13522 aceitam 15 anos;
- um período vazio volta **404** com `{"erro": {"detail": "...Value(s) not found"}}`, e não lista vazia. As duas coisas contrariam a documentação;
- **a meta Selic tem data no futuro:** `ultimos/1` da 432 devolveu `27/01/2027`, porque o SGS preenche a meta diária até a próxima reunião do Copom. Os "indicadores atuais" repassam essa data como a fonte publica, conforme o caso de borda "Selic entre reuniões do Copom" da spec (a observação mais recente, com a data dela);
- **instabilidade real:** às 03:24–03:30 UTC de sábado, o SGS alternou entre 503 com HTML do OpenShift e conexões travadas por 15 s.

**O que o OData ensinou:**

- `$top` conta linhas, não datas (daí o `$top=40` para garantir a data mais recente completa);
- os erros 400 vêm sem `Content-Type`, com o JSON embrulhado em `/* */`;
- o `@odata.context` aponta para um host interno do BCB (`was-p.bcnet.bcb.gov.br`), e o serviço não o repassa;
- a consulta com espaços codificados como `%20` funcionou; o serviço evita o `+` de formulário, que o OData não garante ler como espaço.

**Ferramentas:**

- o `respx` casa as rotas pela ordem de registro, e o decorador `@respx.mock(...)` com argumentos cria um roteador próprio. Por isso os testes usam fixtures do roteador;
- o `jsonschema` só checa o formato `uri` com um pacote extra, e o verificador foi escrito à mão em `tests/contrato.py`.

## Limitações e pendências

- **Nome e unidade da 433 e da 13522** continuam `nao-verificado` (T034). A página de metadados do SGS recusa acesso automatizado (403); falta conferir no navegador.
- **Semântica da Selic anual** na Focus (fim do ano ou média do ano) não está documentada pela fonte.
- **Licença da 433 e da 13522** é inferida (ODbL), porque elas não têm página própria no portal.
- **Selic com data futura nos indicadores atuais:** `data_referencia` pode vir no futuro (2027-01-27 em 2026-12-13), porque o SGS publica a meta até a próxima reunião do Copom. É o comportamento da spec ("usa a observação mais recente e informa a data dela"). Um consumidor que espere "a data de hoje" precisa ler o campo.
- **Duplicação com o E1 (R2):** `cache.py`, a correlação e o `problem+json` do `api.py`, `registro.py`, `metricas.py` e a configuração foram copiados e adaptados. São candidatos a uma biblioteca comum quando vier o terceiro serviço Python (provavelmente o E3).
- O cache é por processo e em memória, como no E1 (Constituição X).

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (fichas `bcb-sgs` e `bcb-expectativas`)
- [x] As condições de acesso foram verificadas (anônimo, ODbL; sondagem de 2026-12-05 e verificação de 2026-12-13)
- [x] O dado foi consumido ou baixado
- [x] A estrutura dos dados foi inspecionada (fixtures reais e data-model)
- [x] Os casos de erro foram testados (fixtures sintéticas e falhas reais do SGS)
- [x] O resultado pode ser reproduzido (testes sem rede e quickstart)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada (responde à pergunta-guia; base do E9)

## Decisões e próximos passos

- **ADR 0001:** ganhou a seção "Uso no E2", com a extensão `consultas` no `meta`, o `MetaCatalogo`, números exatos e a verificação do contrato nos próprios testes.
- **Decisões da implementação:** registradas no fim do [research.md](research.md).
- **Próximos:** o E9 usa a Selic e o IPCA deste serviço. Uma biblioteca comum de serviço Python entra em pauta no E3.
