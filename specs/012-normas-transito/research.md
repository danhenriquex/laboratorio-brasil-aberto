# Research: E10 — Normas de trânsito

**Data**: 2026-12-16 | **Plano**: [plan.md](plan.md)

As chamadas reais foram feitas em 2026-12-16, entre 11:40 e 12:15 UTC, com o User-Agent identificado do laboratório (`laboratorio-brasil-aberto/0.1`), salvo onde se diz o contrário. As respostas que servem de base para as fixtures estão em [sondagem-2026-12-16/](sondagem-2026-12-16/). O extrato da compilação foi gravado **sem o cabeçalho do documento**: as propriedades do arquivo Word embutidas no HTML trazem o nome de um servidor que preparou a compilação, e esse nome não entra no repositório (Constituição VII; R8). Graus de verificação: **[confirmado]** por resposta real ou documento oficial, **[inferido]** dos dados e **[não verificado]**.

## R1. Linguagem e pilha

- **Decisão:** Python ≥ 3.11 com FastAPI, uvicorn, httpx assíncrono e prometheus-client, a mesma pilha do E1, do E2 e do E3. Para ler o HTML, a biblioteca padrão (`html.parser`), sem dependência nova.
- **Razão:** a lição do E10 é a fonte de texto legal (estrutura, anotações, vigência) e a cautela jurídica, não o framework. O HTML da compilação é regular (R4): um `<p>` por dispositivo e as anotações em `<a><span>`. Um leitor de eventos da biblioteca padrão basta.
- **Alternativas:** `lxml` ou `BeautifulSoup`, descartadas por não haver necessidade comprovada (Constituição X). Ficam como plano B se o leitor padrão tropeçar em HTML malformado, com o motivo registrado.

## R2. Projeto separado e código copiado

- **Decisão:** projeto `uv` próprio em `experiments/python/normas-transito/`, com contrato em `contracts/normas-transito/openapi.yaml` e porta padrão 8010. O problem+json, a correlação, o registro, as métricas e o relógio são copiados e adaptados do E3, como nos serviços anteriores.
- **Razão:** a fonte, o ciclo de dados (um documento grande, que muda poucas vezes por ano) e o domínio são diferentes dos outros serviços (Constituição X: ciclo de dados diferente). A biblioteca comum continua fora, como o E3 registrou.
- **Alternativas:** pôr as rotas num serviço existente, descartado porque nenhum trata de texto legal.

## R3. Fonte do texto vigente [confirmado]

Quatro caminhos oficiais foram sondados:

| Fonte | O que entrega | Acesso automatizado |
|---|---|---|
| Planalto, `https://www.planalto.gov.br/ccivil_03/leis/l9503compilado.htm` | HTML compilado (FrontPage, latin-1, CRLF, sem `charset`), com anotações de alteração | **Conexão encerrada** (erro 56 do curl) com o User-Agent padrão do curl e com o do laboratório; 200 (790.341 bytes, ~1 s) só com User-Agent de navegador; pelo `http://`, sem resposta em 60 s; `robots.txt` 404 |
| LexML, busca SRU `https://www.lexml.gov.br/busca/SRU` | busca de normas | **Desafio anti-robô** do Senado ("Verificação de segurança", prova de trabalho) |
| LexML, página da URN `https://www.lexml.gov.br/urn/urn:lex:br:federal:lei:1997-09-23;9503` | metadados (título, data, ementa, publicação no DOU de 24/09/1997, p. 21201, retificação de 25/09/1997) e link para o texto do Planalto | 200 (64 KB); a interface OAI-PMH devolveu 503 |
| normas.leg.br (Senado e Câmara), API pública `https://normas.leg.br/api/public/` | metadados em schema.org/JSON-LD e o **texto compilado vigente da Câmara** em HTML UTF-8 | **200 com o User-Agent do laboratório**, sem chave; licença **CC BY 4.0** declarada nos metadados |

- **Decisão:** a fonte principal do serviço é a **compilação vigente publicada no normas.leg.br**, obtida em dois passos:
  1. `GET /api/public/normas?urn=urn:lex:br:federal:lei:1997-09-23;9503&tipo_documento=maior-detalhe` (7,9 KB, ~0,6 s). A lista `encoding` traz três versões: `Original` (publicação de 24/09/1997), `Intermediate` (retificação de 25/09/1997) e `Current` (`additionalType` `CompilacaoMonoVigenteNaCD`). Cada versão tem um `contentUrl` com um identificador próprio (UUID).
  2. `GET /api/public/binario/{uuid}/texto` da versão `Current` (801.280 bytes, ~0,8 s, `text/html`, UTF-8, gerado pelo Aspose.Words a partir do documento da Câmara).
- **Detalhe do caminho:** o `contentUrl` da resposta aponta para `/api/binario/...`, que devolve **404**. O caminho que funciona é `/api/public/binario/...`, o mesmo que a aplicação web do normas.leg.br usa. O serviço monta o endereço público a partir do UUID e registra os dois na ficha.
- **Atualização:** a compilação da Câmara e a do Planalto citam as mesmas leis recentes: a Lei nº 15.153/2025 aparece 11 vezes em cada uma, e as leis 15.x somam 23 citações em cada uma. O art. 176 tem o mesmo texto nas duas ("Deixar o condutor envolvido em sinistro com vítima:"). [confirmado por comparação em 2026-12-16]
- **Razão:**
  - o Planalto recusa clientes que se identificam. Contornar isso fingindo ser um navegador é contornar um bloqueio da fonte, e o laboratório não faz isso. O mesmo vale para o desafio do LexML;
  - o normas.leg.br responde ao cliente identificado, declara a licença e entrega um HTML mais limpo que o do Planalto (R4);
  - a spec previa a troca: "Se a ficha mostrar o contrário, a fonte principal muda, com o motivo registrado".
- **Papel das outras fontes:**
  - **Planalto:** referência da conferência manual (SC-001), feita por uma pessoa no navegador. Não é consultado pelo serviço.
  - **LexML:** fonte da URN, que identifica a norma na citação. O serviço usa a URN que o próprio normas.leg.br devolve (`legislationIdentifier` e `sameAs`), sem consultar o LexML.
  - **Senado, dados abertos** (`https://legis.senado.leg.br/dadosabertos/legislacao/551379`): responde sem desafio e lista 78 "vides" do CTB (54 alterações permanentes, 12 provisórias, 6 de constitucionalidade, 4 correlatas, 2 regulamentações), cada uma com a norma posterior, a data de publicação e os dispositivos alterados. Entra na ficha e na conferência das listas de alterações (SC-001), não no serviço (R5).
- **Alternativas:**
  - Planalto com User-Agent de navegador: descartado (contorno de bloqueio);
  - cópia do Planalto baixada à mão e versionada: funciona, mas cada atualização depende de uma pessoa, e a cópia não vem com licença declarada. Fica como plano B, se o normas.leg.br sair do ar por muito tempo;
  - documento Word da compilação no Senado: binário, exige outra dependência para ler.

## R4. Estrutura da compilação e regras de leitura [confirmado]

Observado no arquivo inteiro (2.704 parágrafos):

- **Um `<p>` por dispositivo**, com o texto em `<span>`. Não há `id` nem âncoras: o dispositivo é reconhecido pelo rótulo no começo do parágrafo.
- **Rótulos:** `Art. 176.`, `Art. 1º`, `Art. 312-A.`, `Parágrafo único.`, `§ 1º`, `§ 1º-A.`, `§ 10.`, `I -` (às vezes com travessão `–`), `a)`, `1.` (item). Títulos, capítulos e seções são parágrafos próprios (`CAPÍTULO XV`, `DAS INFRAÇÕES`), lidos só como contexto. Foram contados 381 começos de artigo no texto, que incluem os artigos com letra.
- **Não há redação antiga riscada:** nenhum `<s>`, `<strike>` ou `line-through`. A compilação é "monovigente": traz só o texto em vigor. (O Planalto mantém 5 `<strike>` e 39 `<s>`.)
- **Anotações:** entre parênteses, em itálico, dentro de um link `<a href>` para a norma alteradora no portal da Câmara (`www2.camara.leg.br/legin/...`). Ficam no fim do parágrafo do dispositivo que alteram. Foram contadas 693 anotações. As formas mais comuns:

| Forma | Quantidade |
|---|---|
| `Parágrafo acrescido pela …` | 194 |
| `Inciso acrescido pela …` | 75 |
| `VETADO` | 71 |
| `Inciso com redação dada pela …` | 56 |
| `"Caput" do artigo com redação dada pela …` | 47 |
| `Revogado pela …` | 28 |
| `Artigo acrescido pela …` | 25 |
| outras (alínea, item, penalidade, expressão, MP convertida, renumeração) | 197 |

- **A norma alteradora** vem com número e data de assinatura (`Lei nº 14.599, de 19/6/2023`). Muitas anotações trazem também a publicação e a vigência por extenso: `publicada no DOU de 5/5/2016, em vigor 180 dias após a publicação`.
- **Dispositivo revogado ou vetado:** o parágrafo traz só o rótulo e a anotação, por exemplo `VII - (Revogado pela Lei nº 14.071, de 13/10/2020, publicada no DOU de 14/10/2020, em vigor 180 dias após a publicação)` e `§ 4º (VETADO)`.
- **Casos difíceis vistos:** medida provisória com vigência encerrada (`com prazo de vigência encerrado em 23/9/2014, conforme Ato Declaratório nº 38…`), MP convertida em lei, parágrafo único transformado em § 1º, e veto de expressão dentro de um dispositivo vigente (`Expressão "…" vetada…`).
- **Terminologia:** desde a Lei nº 14.599/2023, o CTB usa "sinistro" onde usava "acidente" (34 ocorrências de "sinistro" na compilação). O roteiro mantém o nome "acidente de trânsito", que é a palavra de quem pergunta, e explica a troca na própria resposta (R9).

**Decisões de leitura:**

- O leitor percorre os parágrafos em ordem e monta a árvore pelo rótulo: artigo → caput, parágrafos → incisos → alíneas → itens. O texto do caput é o do parágrafo `Art. N.`, sem o rótulo.
- As anotações saem do texto e viram `Alteracao` (data-model.md). O texto do dispositivo é o do parágrafo **sem** as anotações e sem espaços duplicados. Nenhuma outra mudança é feita (aspas, travessões e erros de digitação da fonte ficam como estão: "Prestar" com maiúscula no art. 176, V).
- A anotação é lida por uma gramática pequena: `(<nível> <ação> pela <norma>, de <data>[, publicada no DOU de <data>][, em vigor <texto>][, …])`. As ações reconhecidas são `acrescido`, `com redação dada`, `revogado`, `vetado`, `renumerado` e `transformado`. Uma anotação que não casa com a gramática **não derruba** a leitura: vira uma alteração de tipo `outro`, com o texto original. Isso fica contado nas métricas e no RESULTS.
- A leitura **falha de forma explícita** (FR-012) quando a estrutura não é a esperada: menos de 341 artigos, artigos fora de ordem, um parágrafo de dispositivo sem artigo antes dele, ou um rótulo repetido no mesmo nível. Nesse caso a cópia nova é descartada e a anterior continua servindo (R6).

## R5. Lista de alterações e vigência

- **Decisão:** as alterações de um dispositivo vêm das anotações da própria compilação, na ordem em que aparecem, que é a cronológica. A vigência mostrada é a **que a fonte escreve**:
  - `publicada_em`: a data do DOU, quando a anotação traz;
  - `vigencia_texto`: o trecho literal ("em vigor 180 dias após a publicação"), quando a anotação traz;
  - quando não há nem um nem outro, a resposta diz "a fonte não informa a vigência desta alteração".
- **Sem cálculo de vacância:** o serviço não soma dias a datas. Se a anotação trouxer uma **data explícita** de entrada em vigor posterior à coleta ("em vigor em 1º/1/2027"), a resposta marca `vigencia_futura` e avisa (US2, cenário 5). Prazos relativos ("180 dias após") são mostrados como texto, com o aviso de que a vigência deve ser conferida na norma alteradora.
- **Texto do CTB em si:** a vigência da Lei nº 9.503/1997 é citada como está no art. 340 do próprio Código e nos metadados (publicação no DOU de 24/09/1997).
- **Razão:** a spec manda não calcular prazos (Assumptions). A compilação é monovigente; não há como saber, só por ela, se uma redação recém-publicada já vale. Mostrar o texto da fonte e avisar é o limite honesto.
- **Alternativas:**
  - cruzar com as "vides" do Senado no serviço: soma uma segunda fonte em tempo de consulta para um ganho pequeno, porque as "vides" também não trazem a data de vigência, só a de publicação. A conferência cruzada fica manual, no SC-001;
  - calcular a vacância (data de publicação + prazo): descartado pela spec e pela Constituição VIII.

## R6. Cópia guardada, validade e falhas

- **Decisão:**
  - **Em disco:** a última compilação lida com sucesso fica em `dados/copias/ctb-compilacao.html`, com um `ctb-compilacao.json` ao lado (`url`, `uuid`, `coletado_em`, `sha256`, `tamanho`). O diretório `dados/` fica no `.gitignore`. A cópia em disco atende a FR-011 mesmo depois de reiniciar o serviço.
  - **Em memória:** a árvore lida da cópia, para responder em milissegundos (SC-006).
  - **Validade:** 24 horas (`NORMAS_TRANSITO_VALIDADE_H`). Vencida, a próxima consulta tenta renovar: busca os metadados, compara o UUID da versão `Current` e só baixa o binário se o UUID mudou. Consultas simultâneas aguardam a mesma renovação, como no cache do E3.
  - **Falha:** fonte fora do ar, lenta (prazo de 15 s, `NORMAS_TRANSITO_PRAZO_FONTE_S`) ou com estrutura irreconhecível. O serviço responde com a cópia que tem, marcada `desatualizado: true`, e com a data de coleta. Sem cópia nenhuma, responde 502 ou 504 em problem+json, com "não encontrei" no `detail`.
  - **Primeira coleta:** acontece no primeiro pedido ou por `POST /v1/operacao/atualizar`. Esta rota força a renovação e devolve o resultado (versão nova, a mesma, ou a falha).
- **Razão:** o documento muda poucas vezes por ano e tem 800 KB; buscar a cada pedido desrespeitaria a fonte (Constituição V) e não cumpriria o SC-006.
- **Alternativas:** banco de dados, descartado (Constituição X: um arquivo basta); ingestão agendada, fora do escopo da spec.

## R7. Endereçamento do dispositivo

- **Decisão:** o pedido usa parâmetros com os rótulos da lei:
  `GET /v1/normas/ctb/dispositivo?artigo=176&inciso=V`, com `artigo` (`176`, `312-A`), `paragrafo` (`1`, `1-A`, `unico`), `inciso` (romano: `V`), `alinea` (`a`) e `item` (`1`). Cada nível exige o anterior, exceto `inciso` direto no artigo (incisos do caput) e `alinea` direto num parágrafo, que a compilação real tem (art. 244, § 1º; achado na verificação real da T027).
- **Na resposta:** o dispositivo ganha um `id` no padrão LexML e o rótulo por extenso ("art. 176, inciso V"). O padrão foi conferido em 2026-12-16 na Parte 2 (item 4.3.6) e na Parte 3 (Tabela 3) da documentação oficial (`discovery/fichas/lexml.md`) [confirmado]:
  - números sempre arábicos: `art312-A` → `art312-1`, alínea "a" → `ali1`;
  - parágrafo único → `par1`;
  - incisos do caput → `art176_cpt_inc5`;
  - itens → `iteN`;
  - as linhas de sanção, que a Lei Complementar nº 95/1998 não prevê, usam o identificador genérico `dpgN`.

  O serviço não consulta o LexML.
- **Pedido de artigo inteiro:** devolve o caput e todos os subdispositivos, cada um com texto, estado e alterações.
- **Norma:** o caminho aceita `ctb` e `lei-9503-1997`. Qualquer outra norma (`resolucao-contran-…`, `lei-estadual-…`) devolve 404 com "não encontrei" e o que o serviço cobre (FR-007).
- **Sem texto livre:** o serviço não aceita perguntas em texto. Isso cumpre a FR-013 por construção: não há onde a pessoa escrever dados do acidente. As perguntas sobre casos concretos do SC-003 viram pedidos de tema inexistente (`GET /v1/roteiros/vou-ser-multado`), que respondem "não encontrei". O RESULTS registra esse limite, que volta à pauta no RAG.
- **Alternativas:** um identificador único no caminho (`/dispositivos/art176_cpt_inc5`), descartado como entrada porque exige que a pessoa conheça a convenção. Ele continua aceito na saída.

## R8. Dados pessoais e licença

- **Dados pessoais:**
  - o leitor lê só o `<body>`. As propriedades do documento (autor, revisor), que ficam no `<head>`, nunca são lidas, registradas nem servidas;
  - a cópia em disco é o arquivo bruto, necessária para conferir o `sha256`, e fica fora do Git;
  - as fixtures versionadas são extratos só com o `<body>`, e um teste falha se aparecer `DocumentProperties`, `o:Author` ou `o:LastAuthor` em qualquer fixture;
  - os pedidos só têm rótulos de dispositivo e temas, e o registro não grava parâmetros além deles.
- **Licença:** os metadados do normas.leg.br declaram `license` e `sdLicense` `https://creativecommons.org/licenses/by/4.0/` [confirmado]. A resposta cita a fonte e a licença, como a CC BY pede. Textos de lei não são protegidos por direito autoral (Lei nº 9.610/1998, art. 8º, IV) [a conferir no texto oficial durante a ficha, US1]; a compilação e os metadados seguem a licença declarada.

## R9. Roteiro "acidente de trânsito"

- **Decisão:** a curadoria fica num arquivo versionado, `experiments/python/normas-transito/curadoria/roteiro-acidente.json`. Ele traz os assuntos e, em cada um, os dispositivos (pelos mesmos parâmetros da R7) com o `motivo` de estar ali, escrito como descrição do assunto do dispositivo e não como conselho. O texto vem da compilação na hora da resposta (FR-008, US3 cenário 2).
- **Candidatos a conferir na curadoria** (do texto lido em 2026-12-16):
  - **socorro e conduta no local:** art. 176 (I a V) e art. 177;
  - **sinalização e remoção do veículo:** dispositivos citados na curadoria depois da leitura do capítulo de normas gerais de circulação;
  - **crimes ligados a sinistros:** arts. 302 a 305 e 312;
  - **penas:** art. 312-A.
- **Validação da curadoria:** um teste carrega o arquivo e confere que todo dispositivo citado existe no extrato das fixtures. Na verificação real, todo dispositivo é conferido na compilação inteira. Um dispositivo da curadoria que deixou de existir derruba a montagem do item com uma mensagem clara, em vez de sumir em silêncio.
- **Linguagem:** o roteiro avisa que o CTB passou a usar "sinistro" (Lei nº 14.599/2023) e que o tema "acidente de trânsito" corresponde a esse termo.

## R10. Orientações de órgãos públicos (US4)

- **Decisão:** as orientações também ficam num arquivo versionado de curadoria (`curadoria/orientacoes.json`): órgão, título, endereço oficial, data da coleta, o trecho **literal** copiado da página e os dispositivos que ele cita. O serviço serve sempre a cópia guardada, com a data, e diz que é cópia (US4, cenário 3).
- **Conferência:** um script manual (`scripts/conferir_orientacoes.py`, com rede, fora da suíte) busca cada página com o User-Agent do laboratório e diz se o trecho ainda está lá. O resultado vai para a verificação real com a data. Uma página que bloquear o cliente identificado fica registrada e **não** é contornada.
- **Fontes candidatas:** Polícia Rodoviária Federal e Secretaria Nacional de Trânsito, em páginas do gov.br. Detrans só com página oficial estável. As páginas ainda não foram sondadas: a sondagem é a primeira tarefa da US1, e a escolha final fica na ficha [não verificado].
- **Razão:** as páginas de orientação são poucas, curtas e mudam sem aviso. Raspar HTML do gov.br em tempo de consulta traria um segundo leitor frágil para pouco ganho. O trecho literal com data é a forma mais honesta de citar.
- **Alternativas:** buscar a página a cada pedido, descartado pelo motivo acima.

## R11. Cautela jurídica nas respostas

- **Decisão:**
  - toda resposta traz `aviso`, um texto fixo: "Texto oficial e orientação publicada, com a fonte. Não é aconselhamento jurídico nem interpretação para um caso concreto.";
  - texto da lei e orientação ficam em campos separados (`dispositivos` e `orientacoes`), cada um com o `tipo` (`texto_legal` ou `orientacao_orgao_publico`);
  - um teste percorre todos os textos fixos do serviço e dos arquivos de curadoria procurando expressões proibidas ("você deve", "recomendamos", "o certo é", "procure um advogado", "você será") (SC-007).
- **Razão:** Constituição VIII e FR-010.

## R12. Testes

- **Decisão:** pytest, respx, jsonschema e openapi-spec-validator, com a rede bloqueada como nos serviços anteriores. Fixtures:
  - o extrato da compilação (arts. 1º, 9º, 176, 177 e 312-A, sem o `<head>`);
  - um HTML sintético pequeno para os casos difíceis: MP com vigência encerrada, expressão vetada, § transformado, vigência futura com data explícita, anotação fora da gramática e estrutura quebrada;
  - as respostas de metadados da sondagem.
- **Conferência real:** um script com rede, fora da suíte, baixa a compilação inteira e grava em `verificacao-real-AAAA-MM-DD.md` os números da leitura (artigos, dispositivos, alterações por tipo, anotações `outro`) e a tabela dos 30 dispositivos do SC-001, conferidos à mão contra o Planalto no navegador e contra as "vides" do Senado.
