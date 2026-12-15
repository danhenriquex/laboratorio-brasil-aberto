# Resultados: E9 — Indicadores de empresas abertas (CVM)

- **Pergunta que o experimento respondia:** (1) o que é preciso para transformar os arquivos anuais de demonstrações financeiras da CVM num serviço próprio, que responda "como esta empresa aberta se saiu nos últimos anos, comparada com a Selic e a inflação?", com fórmula, contas, versão do documento e procedência em cada indicador? (2) Uma ferramenta de transformação declarativa com testes nos dados (dbt sobre DuckDB) compensa contra código de propósito geral (pandas) para calcular esses indicadores?
- **Timebox previsto / usado:** 5 sessões curtas / specify, plan, tasks, implementação e fechamento em 2026-12-15, numa sequência de sessões, com um PR por história. Nenhuma história foi cortada: a busca (US4), que era a primeira a sair, entrou.
- **Linguagem e ferramentas:** Python 3.15.3 via `uv`, FastAPI, httpx, DuckDB 2.0.1, pandas 3.1.2, dbt-core 1.12.8 com dbt-duckdb 1.12.0 (em subprocesso) e prometheus-client. Testes com pytest, respx, jsonschema e openapi-spec-validator.
- **Data de conclusão:** 2026-12-15.

## Resposta às perguntas

**1. Sim, e o que foi preciso está abaixo.** `GET /v1/empresas/{codigo}/indicadores?inicio=&fim=&comparar=true` responde a pergunta-guia num pedido. Cada ano traz os valores-base em reais, os 7 indicadores com fórmula e motivo quando vazios, a versão e o link do documento entregue, a Selic e o IPCA do ano (pelo E2) e o crescimento real. Numa execução real de 2010 a 2025, 45 de 45 valores conferidos contra os documentos entregues à CVM foram idênticos. O serviço precisou de:

- **Carga em segundo plano com troca atômica.** A base é reconstruída inteira num arquivo novo e só troca de lugar com a anterior se a transformação e as verificações terminarem. Com 16 anos, isso leva cerca de 40 s, 15 s deles de transformação.
- **Pedido condicional à CVM.** Sem ele, recarregar um ano igual baixava o zip inteiro de novo (21 s para 16 anos). Com ele, 7,7 a 7,9 s.
- **Regras explícitas para o que a fonte não garante:** versão escolhida, desempate, formato da demonstração, escala, linhas repetidas e reapresentação pelo comparativo do mesmo documento.
- **Um motivo para cada vazio** (`conta-ausente`, `nao-se-aplica-ao-formato`, `base-negativa-ou-zero`…), em vez de zero ou de um número calculado num plano de contas que não é o dele.

**2. Não, nesta escala. O produto deve usar a forma pandas, com as verificações nos dados escritas como consultas.** Com as medições na mão (tabela abaixo):

- **Tempo:** empate com 16 anos; a pandas é quase duas vezes mais rápida com 2.
- **Memória:** o dbt usa 3,7 vezes mais.
- **Código:** quase o mesmo tamanho.
- **Indicador novo:** o dbt tocou o triplo de arquivos e repetiu o catálogo em dois lugares.
- **Ciclo de testes:** o do dbt é bem mais lento.
- **Testes nos dados:** o que o dbt traz de próprio cabe em 52 linhas de Python que rodam as mesmas oito consultas, e foram esses testes, nas duas formas, que barraram bases adulteradas.

O dbt compensaria com muitos modelos, várias pessoas mexendo nas regras ou a necessidade de linhagem e documentação geradas. Nada disso existe no produto hoje (ADR 0004, monólito modular). A decisão vai para a ADR 0005.

## A comparação das duas formas (US5)

Mesmas regras, mesmos casos de referência, bases idênticas nas fixtures e na carga real de 16 anos (zero diferenças tabela a tabela). Detalhes em [`medicoes-transformacoes.md`](medicoes-transformacoes.md) e [`verificacao-real-2026-12-15.md`](verificacao-real-2026-12-15.md).

| Medida | pandas | dbt |
|---|---|---|
| Transformação, 2023–2024 (mediana de 3) | 2,30 s | 4,23 s |
| Verificação, 2023–2024 | 0,05 s | 2,78 s |
| Memória máxima, 2023–2024 | 269 MB | 789 MB |
| Transformação, 2010–2025 (mediana de 3) | 14,6 s | 13,9 s |
| Verificação, 2010–2025 | 0,07 s | 2,8 s |
| Memória máxima, 2010–2025 | 489 MB | 1.788 MB |
| Linhas das regras (sem comentários) | 400 (348 + 52) | 453 (386 SQL e Jinja + 67 YAML) |
| Indicador novo (margem bruta): arquivos tocados | 1 (8 linhas) | 3 (semente, projeto, macro) |
| Ciclo de teste da forma | cerca de 2 s | cerca de 47 s (com a paridade) |
| p95 das consultas, 10 anos, sem o E2 | 8,2 ms | 11,1 ms |

- **A partida do dbt é a parte fixa:** cerca de 2,5 s por chamada, duas chamadas por carga (`dbt build` sem os testes e `dbt test`). Com poucos anos, ela domina. Com 16 anos, se dilui, e o DuckDB lendo os CSVs em paralelo deixa a transformação do dbt um pouco mais rápida.
- **A consulta não depende da forma:** as duas deixam a mesma base, e a diferença de p95 está no ruído.
- **Testes nos dados e testes de código pegaram coisas diferentes:**
  - *Testes nos dados* (8 verificações iguais nas duas formas: unicidade, motivo para cada vazio, base sem colunas de pessoa e plausibilidade). Na carga real, só os avisos dispararam: `roe_plausivel` 50, `liquidez_plausivel` 147, `margem_plausivel` 226 e `contas_obrigatorias_geral` 7. São valores extremos de empresas reais (receitas mínimas, patrimônios minúsculos), não erros da transformação. Os de severidade erro nunca falharam com dados reais. Nos testes, com bases adulteradas (linha duplicada, vazio sem motivo, coluna de pessoa), eles barraram a troca.
  - *Testes de código.* O teste de paridade achou três pontos em que a forma pandas dependia da ordem das linhas, o que o SQL não garante. Os dados reais têm dois empates de data e versão com documentos diferentes (TRV XLIII Securitizadora e Travessia Securitizadora VI), e a escolha mudaria de uma execução para outra. Os valores escritos à mão (SC-003) e o contrato pegaram o resto.
  - *Nenhum dos dois* pegou as aspas soltas de uma descrição do DFP de 2018, que pararam o dbt e eram tiradas em silêncio pela pandas, nem o custo de baixar tudo de novo numa carga sem mudança. Só a execução real com os 16 anos mostrou os dois.

## Critérios de sucesso

| Critério | Resultado | Medido |
|---|---|---|
| SC-001 pergunta-guia num pedido | ✅ | Petrobras 2015–2025 com `comparar=true`: 11 anos com indicadores, Selic, IPCA (2024: 10,89 e 4,83), crescimento real, fórmulas, premissas e procedência, nas duas formas |
| SC-002 valores iguais aos publicados | ✅ | 45/45: WEG, Vale, Ambev, Magazine Luiza e Petrobras, 2022–2024, receita, lucro e patrimônio contra o XML do documento entregue (inclui reapresentações v2 e v3) |
| SC-003 indicadores iguais a um cálculo à parte | ✅ | casos de referência com valores escritos à mão na suíte |
| SC-004 duas formas idênticas | ✅ | fixtures, casos sintéticos e carga real de 2010 a 2025: zero diferenças |
| SC-005 carga de todos os anos, tempo e memória; inalterada < 10 s | ✅ (depois de uma correção) | carga de 16 anos em cerca de 40 s nas duas formas; inalterada em 21 s antes do pedido condicional, 7,7 a 7,9 s depois |
| SC-006 p95 < 500 ms sem o E2 | ✅ | 8,2 ms (pandas) e 11,1 ms (dbt), 200 pedidos de 10 anos |
| SC-007 procedência em toda resposta, sem juízo de valor | ✅ | validação de contrato em todas as respostas dos testes e teste de palavras proibidas |
| SC-008 E2 fora: indicadores com comparação ausente ou marcada | ✅ | cópia válida, cópia vencida (`desatualizado: true`) e sem cópia (`e2-indisponivel`), sempre 200 com os 11 anos |
| SC-009 suíte com a rede bloqueada | ✅ | 400 testes três vezes seguidas (T047); 406 depois das correções da execução real |
| SC-010 clone limpo à primeira resposta < 5 min | ✅ com ressalva | 13,1 s, com o cache do `uv` já cheio; o download das dependências numa máquina nova não foi medido |

## O que foi feito

- Serviço `experiments/python/indicadores-cvm/` com rotas de indicadores, empresas (busca e detalhe), base, cargas, `/v1/saude` e `/metrics`, e duas formas de transformar escolhidas por `INDICADORES_TRANSFORMACAO`.
- Projeto dbt em `transformacao_dbt/` (staging, intermediate e marts, semente com o catálogo e testes genéricos e singulares) e a forma pandas em `src/indicadores_cvm/transformacao/pandas_.py`.
- Contrato OpenAPI 3.1 em `contracts/indicadores-cvm/openapi.yaml` e fixtures recortadas dos arquivos reais de 2023 e 2024, com gerador e README de origem.
- Série 4390 (Selic acumulada no mês) no catálogo do E2.
- Script de medição `scripts/medir_transformacoes.py`.
- Ficha `discovery/fichas/cvm-dados-abertos.md`.
- 406 testes, todos sem rede, com o dbt rodando de verdade.

## Fontes e documentação oficial

- **DFP:** `https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip`, [página do conjunto](https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp). **Cadastro:** `.../CAD/DADOS/cad_cia_aberta.csv`, [página](https://dados.cvm.gov.br/dataset/cia_aberta-cad). Licença ODbL. Ficha [`cvm-dados-abertos`](../../discovery/fichas/cvm-dados-abertos.md), verificada em 2026-12-15.
- **Documento entregue:** `http://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?...`, o `documento.link` das respostas. Baixa um zip com o XML estruturado da DFP, o PDF e uma planilha.
- **Selic e IPCA:** séries SGS 4390 e 13522, pelo serviço do E2.

## Como executar localmente

```bash
cd experiments/python/indicadores-cvm
uv sync
uv run pytest                                    # 406 testes, rede bloqueada
uv run indicadores-cvm --base-exemplo            # http://127.0.0.1:8009, base das fixtures
curl -s 'localhost:8009/v1/empresas/9512/indicadores?inicio=2023&fim=2024'
# carga real (dados da CVM) e comparação com o E2 no ar em 127.0.0.1:8002:
curl -s -X POST localhost:8009/v1/cargas -H 'content-type: application/json' -d '{"anos":[2023,2024]}'
INDICADORES_TRANSFORMACAO=dbt uv run indicadores-cvm
uv run python scripts/medir_transformacoes.py --anos 2010-2025 --repeticoes 3
```

## Exemplos de requisição e resposta

Coletados em 2026-12-15 (UTC), resumidos.

```text
GET /v1/empresas/5410/indicadores?inicio=2024&fim=2024  → 200
  documento: versao 1, data_entrega 2025-02-26, demonstracao consolidada, formato geral, escala_original MIL,
             link http://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?...&NumeroSequencialDocumento=145023
  valores: receita_liquida 37986941000.00, lucro_liquido 6318763000.00, patrimonio_liquido 23125217000.00
  meta: fonte CVM — Portal de Dados Abertos, licença ODbL, arquivos [{ano 2024, url ..., data_arquivo, coletado_em}]

GET /v1/empresas/9512/indicadores?inicio=2015&fim=2025&comparar=true  → 200 (742 ms, primeira consulta ao E2)
  2024: selic_ano 10.89, ipca_ano 4.83, crescimento_real_receita -8.55, crescimento_real_lucro -71.79
  2015: crescimento_real_lucro null (crescimento_lucro: motivo base-negativa-ou-zero)
  comparacao.meta: Banco Central do Brasil — SGS, pelo E2, séries 4390 e 13522

POST /v1/cargas {"anos": [2010..2025]} (sem mudança na CVM)  → carga inalterada em 7,9 s, 16 anos "inalterado"
```

## O que funcionou

- Valores idênticos aos documentos entregues (45/45) e às duas formas entre si em 16 anos, com regras escritas uma vez e testadas nas duas.
- Comparativo do mesmo documento como base do início do ano e do ano anterior: as reapresentações deixaram de ser um problema de junção entre anos.
- Troca atômica da base: as falhas reais (o dbt parado pelas aspas) deixaram a base anterior servindo, com uma mensagem fixa para o consumidor e o detalhe no registro.
- Pedido condicional à CVM: 304 em cerca de 0,4 s, sem corpo.
- Lista de colunas permitidas no cadastro: nenhum dado pessoal entra na base, conferido por varredura dos valores reais em todo o repositório.

## O que falhou ou surpreendeu

O que a fonte ensinou:

- **Versões que somem.** As demonstrações só guardam a versão mais recente de cada documento, e 2.430 dos 10.837 documentos da base real (22%) são reapresentações. A Vale tem a DFP de 2024 na versão 3. A versão de um número de ontem pode não existir mais hoje.
- **Reapresentação pelo comparativo.** Cerca de 5% dos números de um ano mudam no comparativo do ano seguinte, sem um documento novo do ano antigo.
- **Linhas repetidas.** Há linhas idênticas, que contam uma vez, e a mesma conta com valores diferentes no mesmo documento: 3 documentos em 2023 (Engelhart, Revee, Automob) e 1 em 2025, marcados `fora_do_padrao`.
- **Escalas misturadas.** 939 documentos em `UNIDADE` e o resto em `MIL`, no mesmo arquivo.
- **Plano de contas dos bancos.** 361 documentos de instituições financeiras, em que 2.03 é "Provisões". Nenhum documento de seguradora saiu do plano geral, e só 1 ficou como `outro`.
- **Dados pessoais no cadastro.** Nome, endereço, telefone e e-mail do responsável, nas mesmas linhas das colunas que o serviço precisa.
- **Aspas soltas.** `"Senior Notes" Reestruturados` numa descrição de 2018: o CSV não é CSV com aspas, e cada leitor tratava isso de um jeito.

Outras surpresas:

- **A carga sem mudança passava da meta** por baixar tudo de novo. O `etag` era guardado, mas não usado no pedido.
- **O servidor de documentos da CVM é instável.** O RAD respondeu "serviço indisponível" ou fechou a conexão em vários downloads seguidos, ao contrário do portal de dados abertos.
- **A ordem das linhas importava** na forma pandas sem que nenhum teste de valor mostrasse isso. Foi preciso a segunda forma, em SQL, para aparecer.

## Limitações

- Indicadores só no plano de contas geral: bancos e seguradoras recebem `ativo_total` e o lucro, e o resto vem com `nao-se-aplica-ao-formato`.
- Só demonstrações anuais (DFP); os trimestrais (ITR) ficaram fora.
- A margem do pedido condicional é curta (cerca de 0,48 s por ano, um pedido de cada vez).
- A carga reconstrói a base inteira; com muito mais anos ou o ITR, isso precisa ser revisto.
- O tempo do clone limpo não conta o download das dependências numa máquina nova.
- Pendências de verificação: o prazo de entrega da DFP (Resolução CVM nº 80/22) **[não verificado]**; os limites de requisição da CVM **[não verificado]**; o compromisso com os anos antes de 2021 **[parcial]** (o catálogo fala em "últimos cinco anos", e a pasta tem desde 2010); o formato pela descrição das contas **[inferido]**; o dbt v2 e a licença dele **[parcial]**.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada
- [x] As condições de acesso foram verificadas
- [x] O dado foi consumido ou baixado
- [x] A estrutura dos dados foi inspecionada
- [x] Os casos de erro foram testados
- [x] O resultado pode ser reproduzido
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada

## Conceito de system design exercitado

**Pipeline em lote com troca atômica e validação antes de publicar.** A carga constrói uma base nova ao lado da atual, roda as verificações nos dados e só então troca o ponteiro. A leitura nunca vê uma base pela metade, e uma falha deixa a anterior servindo. Junto vem a **requisição condicional** (ETag e `If-None-Match`) como a forma barata de saber se algo mudou na origem. Lição: num pipeline, os testes que mais valem são os que rodam com os dados reais, e a validação precisa ficar entre construir e publicar, não depois.

## Decisões e próximos passos

- ADR 0005: forma de transformação de dados no produto (pandas, com as verificações nos dados como consultas).
- ADR 0001: anotação do uso no E9.
- Próximos experimentos:
  - indicadores de bancos (plano de contas próprio, patrimônio por descrição);
  - ITR (trimestrais);
  - dbt v2 (motor em Rust), se o dbt voltar à mesa;
  - um experimento curto com polars contra pandas na mesma transformação;
  - os estudos de engenharia de dados registrados no roteiro (Delta Lake, Postgres e Dagster, MCP e RAG).
