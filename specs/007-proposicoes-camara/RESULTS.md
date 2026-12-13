# Resultados: E3 — Proposições da Câmara dos Deputados

- **Pergunta que o experimento respondia:** o que é preciso para expor as proposições da Câmara como um serviço próprio, que responda "em que fase está este projeto de lei e como cada partido votou?" com procedência, escondendo a paginação, os filtros e os formatos da fonte, e se comportando de forma previsível quando ela falha? E, como lição do roteiro, o que custa normalizar dados que chegam paginados, com filtros próprios e com nomes e siglas que mudam ao longo do tempo?
- **Timebox previsto / usado:** três sessões curtas / specify, plan (com sondagem real) e tasks em 2026-12-13, e uma sessão de implementação e verificação no mesmo dia.
- **Linguagem e ferramentas:** Python 3.11+ (local: 3.15.3 via `uv`), FastAPI, httpx assíncrono, prometheus-client; testes com pytest, respx, jsonschema e openapi-spec-validator.
- **Data de conclusão:** 2026-12-13.

## Resposta à pergunta

**Sim, em quatro pedidos.** Para o PL 2630/2020:

1. `GET /v1/proposicoes?tipo=PL&numero=2630&ano=2020` identifica a proposição (`id` 2256735);
2. `GET /v1/proposicoes/2256735` traz a situação atual: "Pronta para Pauta", no Plenário, último andamento e despacho;
3. `GET /v1/proposicoes/2256735/votacoes` lista as votações em ordem;
4. `GET /v1/votacoes/2310837-8` traz o resultado, o resumo por partido (sim, não, abstenção, obstrução, artigo 17, outro) e as orientações publicadas.

Toda resposta traz fonte, URL consultada e data de coleta. A paginação de 100 itens da fonte, o total no cabeçalho, a codificação dos acentos e os nomes dos campos não chegam ao consumidor.

**O custo da normalização** ficou em três lugares:

- **A paginação.** Uma página do consumidor vira até 2 páginas da fonte, cada uma com cópia própria. Quando o pedido passa do fim, a fonte informa total 0, e é preciso uma consulta extra para obter o total real.
- **A identificação, que não é única.** A PEC 45/2019 tem dois registros. Por isso o serviço passou a endereçar tudo pelo `id` da fonte.
- **As orientações, que não dizem como cada partido orientou** quando o partido está num bloco ou federação. O serviço só atribui orientação ao partido quando a Câmara a publica para o partido. As de blocos ficam à parte, porque a fonte não diz a composição do bloco na votação.

Nomes e siglas que mudam: o partido no voto é o registrado na votação e é repassado como publicado, incluindo "S.PART.". Que ele seja o partido da época é **[inferido]**.

## O que foi feito

- Serviço `experiments/python/proposicoes-camara/` com 8 rotas:
  - busca paginada;
  - proposição com situação e autores;
  - tramitação;
  - votações de uma proposição;
  - detalhe de uma votação, com o resumo por partido;
  - votos individuais;
  - `/health` e `/metrics`.
- Contrato OpenAPI 3.1 escrito à mão em `contracts/proposicoes-camara/openapi.yaml`. Toda resposta dos testes de integração é validada contra ele.
- 34 fixtures em `contracts/proposicoes-camara/fixtures-camara/`, com `README.md` de origem e um gerador versionado das sintéticas:
  - reais: as da sondagem de 2026-12-13, mais a tramitação da PEC 45/2019 coletada na verificação;
  - sintéticas: as demais.

  Emails e fotos foram retirados das fixtures de votos.
- Sondagem real antes do plano (30 chamadas), em `sondagem-2026-12-13/`.
- 247 testes, todos sem rede.
- Verificação real em [`verificacao-real-2026-12-13.md`](verificacao-real-2026-12-13.md).

## Fontes e documentação oficial

- **API de Dados Abertos da Câmara:** `https://dadosabertos.camara.leg.br/api/v2/`, com a [documentação Swagger](https://dadosabertos.camara.leg.br/swagger/api.html). Ficha [`camara-dados-abertos`](../../discovery/fichas/camara-dados-abertos.md), verificada em 2026-12-13.
- **Licença:** sem licença formal; os dados são públicos e gratuitos, segundo o FAQ da Câmara.
- **Dados pessoais:** só id, nome parlamentar, partido e UF do deputado no voto (Ato da Mesa 45/2012; FR-022).

## Como executar localmente

```bash
cd experiments/python/proposicoes-camara
uv sync
uv run pytest                  # 247 testes, rede bloqueada
uv run proposicoes-camara      # http://127.0.0.1:8003
curl -s 'localhost:8003/v1/proposicoes?tipo=PL&numero=2630&ano=2020'
```

## Exemplos de requisição e resposta

Coletados em 2026-12-13, resumidos.

```text
GET /v1/proposicoes?tipo=PEC&numero=45&ano=2019  → 200, 2 candidatas: 2403910 e 2196833 (o serviço não escolhe)

GET /v1/proposicoes/2256735  → 200, 3 consultas
  situacao: "Pronta para Pauta", orgao PLEN (Plenário), ultimo_andamento "Apresentação de Requerimento",
            data_hora 2024-04-24T15:57:00, regime "Urgência (Art. 154, RICD)"

GET /v1/votacoes/2196833-373  → 200, 4 consultas
  nominal: true, total_votos 491, 21 partidos; orientacao só em NOVO e PL; blocos e lideranças à parte

GET /v1/proposicoes?tipo=PL&ano=2020&pagina=999  → 200, dados [], paginacao.total 4757 (não 0)

GET /v1/proposicoes?autor=Alessandro%20Vieira  → 504 fonte-lenta em 15,0 s, com o prazo comum
  "busca, página 1 da Câmara: a Câmara não respondeu em 15 s"
  com o prazo próprio de 30 s → 200 em 13,8 s (total 9526); repetido → 3 ms
```

## Critérios de sucesso

| Critério | Meta | Medido | Situação |
|---|---|---|---|
| SC-001 | pergunta-guia em até 4 pedidos encadeados | busca → proposição → votações → votação, cada um com um id do anterior | ✅ |
| SC-002 | situação, andamentos e resultados idênticos em 3 proposições | PL 2630/2020, PEC 45/2019 e PLP 68/2024 iguais à API (campo a campo) e ao portal (situação) | ✅ (depois da correção do achado da tramitação) |
| SC-003 | resumo por partido = contagem dos votos da fonte | 3 votações nominais (491, 463 e 431 votos), idênticas | ✅ |
| SC-004 | páginas de outro tamanho dão o mesmo conjunto | testes com fixtures; real: PEC de 2019, 116 ids com `itens = 30`, iguais em ordem às páginas de 100 | ✅ |
| SC-005 | fonte e coleta em 100%; nenhum dado pessoal além do permitido | `meta` obrigatório no contrato; nenhum `email` ou `urlFoto` nas respostas nem nos registros | ✅ |
| SC-006 | p95 < 500 ms com o dado guardado; zero consultas extras | p95 de 0,9 ms (proposição), 1,6 ms (votação) e 1,4 ms (busca); `coletado_em` repetido e contagem de chamadas nos testes | ✅ |
| SC-007 | erro ou cópia em até prazo + 2 s | fonte inexistente: 502 em 2 a 4 ms; fonte lenta de verdade: 504 em 15,0 s; prazo próprio da busca por autor testado (504 em prazo + 2 s) | ✅ |
| SC-008 | suíte passa com rede bloqueada | 247 testes; `conftest.py` recusa conexões fora do loopback | ✅ |
| SC-009 | clone → primeira resposta < 5 min | 2,8 s (cache do `uv` aquecido) | ✅ |

## O que funcionou

- **A sondagem antes do plano (R1):** 30 chamadas reais mudaram a spec antes de qualquer código. Elas mostraram o limite de 100 itens, o total no cabeçalho, a identificação não única e os autores sem partido.
- **A tradução da paginação com cópia por página da fonte (R5):** páginas vizinhas do consumidor reaproveitam a mesma consulta, e o total real volta além do fim.
- **A validade por recurso (R10):** votação encerrada vale 24 h; o resto, 1 h. A validade dos votos e das orientações depende da data da votação, por isso a votação é consultada primeiro.
- **A consulta compartilhada protegida por `shield`:** na verificação real, uma votação estourou o prazo, mas a consulta terminou em segundo plano e a tentativa seguinte já a encontrou guardada.
- **Copiar e adaptar do E2:** a US4 (falhas e cópia guardada) passou sem código novo, porque a fundação já trazia o comportamento.
- **A contagem de consultas por pedido (US6):** `meta.consultas`, o registro e o histograma `consultas_por_pedido` mostram quanto cada pedido custou à fonte.

## O que falhou ou surpreendeu

**O que a Câmara ensinou:**

- **o limite de 100 itens é silencioso:** `itens=500` devolve 100, sem erro;
- **o total some além do fim:** uma página depois da última devolve `X-Total-Count: 0`, e não o total;
- **a identificação "PEC 45/2019" não é única:** são dois registros (2196833 e 2403910);
- **texto acentuado sem codificação** recebe 400 com uma página HTML do Tomcat;
- **campos em representação Python:** alguns textos chegam como `repr` de listas Python e são ignorados;
- **tramitação e votos vêm sem paginação**, em listas inteiras;
- **as orientações são por partido ou por bloco** (`codTipoLideranca` P ou B), e a de um bloco não diz como cada partido dele orientou;
- **`sequencia` não é única na tramitação:** a PEC 45/2019 tem 5 sequências repetidas em andamentos diferentes. A regra do plano tratava isso como resposta inesperada, e só a verificação real mostrou o erro (research.md, "Decisões da implementação");
- **lentidão grande e variável:** a busca por autor levou 10,4 s na sondagem e 14,6 s na verificação, e uma votação passou de 15 s. Com isso, a busca por autor deu 504 nas duas tentativas. A busca ganhou então um prazo próprio de 30 s, e a nova tentativa respondeu 200 em 13,8 s.

**Ferramentas:**

- a validação do contrato dentro dos testes pegou cedo campos a mais e a menos;
- `request.query_params` cru, sem a validação automática do FastAPI, manteve os erros de entrada no formato do domínio, como no E2.

## Limitações e pendências

- **Busca por autor lenta e ampla:** a Câmara leva de 10 a 15 s para responder, e o filtro devolve milhares de resultados de vários tipos (9.526 para "Alessandro Vieira"). O serviço dá 30 s a essa busca, e a primeira resposta fica guardada por 1 h. Se a Câmara passar de 30 s, a resposta é 504.
- **Partido da época no voto:** **[inferido]**. A fonte não diz se `siglaPartido` no voto é o partido na data da votação, embora os dados indiquem que sim.
- **Limite de taxa da Câmara:** **[não verificado]**; nenhuma resposta 429 foi vista.
- **Apensamento:** a situação não traz a proposição principal quando a proposição está apensada (R8).
- **Partido e UF dos autores:** a API de autores não os traz, e o portal traz. Buscá-los custaria uma consulta por autor e daria o partido atual (R8).
- **Cache por processo e em memória**, como no E1 e no E2 (Constituição X).

## Comparação das três cópias de código comum (E1, E2 e E3)

Diferenças contadas com `diff` depois de trocar o nome do pacote; "linhas" é o tamanho do módulo.

| Peça | E1 → E2 → E3 (linhas) | O que se repetiu igual | O que precisou mudar no E3 |
|---|---|---|---|
| Correlação e `problem+json` (`api.py`) | idênticos nos três | `correlacao_de`, a regex `[A-Za-z0-9._-]{1,64}` e `problema()` | nada |
| `__main__.py`, `relogio.py` | 24 / 21, iguais | tudo | nada |
| Validador de contrato (`tests/contrato.py`) | E2 e E3: 2 linhas diferentes de 85 | tudo, menos o caminho do contrato | o caminho |
| `registro.py` | 69 → 88 → 91 | formato JSON, correlação por `ContextVar`, evento de resposta inesperada | o campo `consultas` |
| `cache.py` | 88 → 89 → 103 | consulta única por chave, `shield`, cópia vencida quando a fonte falha | validade por chave (número ou função dos dados) e `guardada()` |
| `erros.py` | 56 → 67 → 66 | hierarquia, URNs, status | a "parte" que falhou (`da_parte`) no lugar da série do E2 |
| `metricas.py` | 41 → 46 → 59 | contadores de pedidos, erros e cache; registro próprio por app | rótulo `recurso` em vez de `fonte`; histograma de consultas por pedido |
| `config.py` | 52 → 78 → 79 | leitura do ambiente com prefixo, recusa de `inf`/`NaN`, limites | os campos de cada serviço |

**Leitura:**

- Correlação, `problem+json`, relógio, ponto de entrada e validador de contrato estão **estáveis**: foram copiados sem mudança.
- Cache, registro e erros mudaram **pouco e sempre para acrescentar**: validade por chave, campo `consultas` e parte que falhou. As mudanças do E3 servem também aos outros dois.
- Métricas e configuração variam **por domínio**, mas só nos nomes e nos campos.

**Recomendação:** extrair uma biblioteca comum Python pequena com as peças estáveis e as que só cresceram:
- correlação e `problem+json`;
- relógio;
- cache;
- registro;
- leitura de configuração;
- validador de contrato.

Métricas e erros ficam parametrizados pelo prefixo e pelos rótulos. A biblioteca seria uma dependência de caminho no `uv`, sem publicar pacote. A decisão vai para uma ADR própria (R2), antes do próximo serviço Python. Os experimentos em Java, Go e Rust não entram, porque cada linguagem mantém a própria cópia.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (ficha `camara-dados-abertos`)
- [x] As condições de acesso foram verificadas (anônimo, sem chave; sondagem e verificação de 2026-12-13)
- [x] O dado foi consumido ou baixado
- [x] A estrutura dos dados foi inspecionada (sondagem, fixtures reais e data-model)
- [x] Os casos de erro foram testados (fixtures sintéticas e falhas reais da Câmara: 504 por lentidão)
- [x] O resultado pode ser reproduzido (testes sem rede e quickstart)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada (responde à pergunta-guia 3 em quatro pedidos)

## Decisões e próximos passos

- **ADR 0001:** ganhou a seção "Uso no E3":
  - a paginação traduzida, com cópia por página da fonte;
  - recursos endereçados pelo id da fonte;
  - validade por recurso.
- **Decisões da implementação:** registradas no fim do [research.md](research.md), inclusive a correção da `sequencia` repetida.
- **Próximos:**
  - uma ADR sobre a biblioteca comum Python;
  - o agente de IA da pergunta-guia 3 pode usar este serviço.
