# Resultados: S1 — Onde guardar os vetores (pgvector, Qdrant e ChromaDB)

- **Pergunta que o experimento respondia:** com os mesmos vetores, o índice aproximado de cada banco perde recall, ganha tempo ou muda o que o produto opera? E qual banco fica para o produto?
- **Timebox previsto / usado:** 2 sessões curtas / specify, plan e tasks em 2026-12-26 e implementação de 2026-12-26 a 2026-12-27, com um PR por história (#570 da US1, #571 da US2, #572 das opcionais, #573 da US3) e o do fechamento. As opcionais entraram. Duas medidas do sintético com 50.000 vetores ficaram de fora porque a máquina esquentou (ver "Limitações").
- **Linguagem e ferramentas:**
  - Python 3.13 via `uv`, o mesmo projeto `rag-trilha` do R0 ao R3;
  - **pgvector 1.0.0** no PostgreSQL 18.7 (imagem `pgvector/pgvector:1.0.0-pg18`), com `psycopg` 3;
  - **Qdrant 1.21.0** (imagem `qdrant/qdrant:v1.21.0`), com o `qdrant-client` e o REST para o tempo da consulta;
  - **ChromaDB** com servidor 1.0.0 (binário 1.4.4, imagem `chromadb/chroma:1.5.9`), com o `chromadb-client`;
  - as três imagens fixadas por digest em `bancos/compose.yaml`, todas só em `127.0.0.1`;
  - testes com pytest, jsonschema e um banco falso em NumPy.
- **Data de conclusão:** 2026-12-27.

## Resposta à pergunta

**Nesta escala, o banco não muda a qualidade da busca, e quem fica para o produto é o pgvector, com dois ajustes.**

- **Com busca exata, os três bancos devolvem os mesmos vizinhos da régua:** 0,754 com 2.000 caracteres e 0,939 com 4.000, como a densa do R3. É o que mostram o pgvector em `vector` e em `halfvec`, e o Qdrant exato e padrão. O ChromaDB não tem busca exata.
- **O índice aproximado (HNSW) nos padrões perde pouco, e a perda vem do dado, não do índice.** Os vizinhos em comum com a exata nos 30 primeiros foram 0,988 (pgvector), 0,997 (Qdrant) e 0,998 (ChromaDB). O recall com 2.000 caracteres caiu para 0,743, 0,743 e 0,709. Toda essa queda vem do desempate entre dispositivos de **texto idêntico** (371 dos 1.910 têm um gêmeo): o banco devolve outro gêmeo, de outro artigo, no lugar do essencial. Nenhum essencial saiu dos 30 por causa da aproximação.
- **Com 100 candidatos (`ef_search` 100), o pgvector volta à régua** (0,754 e 0,939) sem custo de tempo medível. No Qdrant, o padrão já usa 100 candidatos.
- **Nenhum banco é mais rápido que a busca exata em NumPy no processo** (1,5 ms). No cliente, levam de 5,7 a 7,2 ms; dentro do banco, de 2,1 a 3,2 ms. O resto é a ida e a volta pela rede local e o trabalho do cliente.
- **O filtro é onde os bancos mais diferem.** No pgvector, sem a varredura iterativa, o HNSW filtra depois de achar 40 candidatos e devolve 4 de 30 no filtro amplo e 0 de 15 no seletivo, sem avisar. Com a varredura iterativa (o padrão da 1.0), acerta. O Qdrant e o ChromaDB acertam sem ajuste.
- **A junção com a fonte numa consulta só existe no pgvector,** sem custo medível. Nos outros, a procedência pede uma segunda consulta ao Postgres.
- **O índice aproximado só passa a valer perto de 20 mil vetores** (corpus sintético): com 20.000, o HNSW do Qdrant leva 14,5 ms contra cerca de 17 ms da exata em NumPy; com 50.000, o Qdrant e o ChromaDB levam menos da metade do tempo dela (20,7 e 20,8 ms contra 49,6 ms).

**O NumPy é a régua, não uma opção para o produto.** A busca exata em força bruta é o *ground truth* contra o qual se mede o índice aproximado, como nos benchmarks de busca aproximada. Uma matriz em memória na API seria a mais rápida, mas obrigaria cada réplica a carregar a sua cópia, recarregar a cada versão do corpus e ficar sem filtro e sem junção. Não é como se organiza um produto. As opções reais são o pgvector e um banco vetorial dedicado.

**Banco escolhido: pgvector** (HNSW em `halfvec`, `ef_search` 100, varredura iterativa ligada), atrás de uma porta do produto, escolhido por quem estuda em 2026-12-27 (ver "Decisões").

## A tabela

Rodadas de referência, cada uma contra a densa do R3 (a tabela completa, com todas as colunas, está em [tabela.md](tabela.md)):

| Rodada | Banco | Recall 2.000 / 4.000 | Em comum 30 / 100 | Espaço | Cliente p50 | Banco p50 |
|---|---|---|---|---|---|---|
| densa do R3 (`195147`) | memória (NumPy) | 0,754 / 0,939 | — | 24,2 MB | 1,5 ms | — |
| `s1-pgvector-exato` | pgvector exato `vector` | 0,754 / 0,939 | 1,000 / 1,000 | 26,8 MB | 25,6 ms | — |
| `s1-pgvector-exato-halfvec` | pgvector exato `halfvec` | 0,754 / 0,939 | 1,000 / 1,000 | 26,8 MB | 34,4 ms | — |
| `s1-pgvector-hnsw` | pgvector HNSW `halfvec`, `ef_search` 40 | 0,743 / 0,928 | 0,988 / 0,979 | 40,0 MB | 6,5 ms | 3,2 ms¹ |
| **`s1-pgvector-hnsw-ef100`** | **pgvector HNSW `halfvec`, `ef_search` 100** | **0,754 / 0,939** | **0,999 / 0,991** | **39,9 MB** | **6,3 ms** | **3,3 ms** |
| `s1-qdrant-exato` | Qdrant `exact` | 0,754 / 0,939 | 1,000 / 1,000 | 66,1 MB | 6,7 ms | — |
| `s1-qdrant-padrao` | Qdrant padrão (sem grafo) | 0,754 / 0,939 | 1,000 / 1,000 | 66,1 MB | 6,6 ms | — |
| `s1-qdrant-hnsw` | Qdrant HNSW forçado | 0,743 / 0,928 | 0,997 / 0,999 | 69,4 MB | 5,8 ms | 2,1 ms¹ |
| `s1-qdrant-hnsw-ef100` | Qdrant HNSW, `hnsw_ef` 100 | 0,754 / 0,939 | 0,998 / 1,000 | 69,4 MB | 5,8 ms | 2,1 ms |
| `s1-chroma-hnsw` | ChromaDB HNSW padrão | 0,709 / 0,911 | 0,998 / 0,993 | 26,5 MB | 7,1 ms | não informa |

¹ O tempo dentro do banco entrou na US2; nas rodadas da US1 ele vem das rodadas da T015, sobre a mesma configuração.

O espaço é o da carga atual de cada configuração, em blocos ocupados no disco. A memória em repouso variou entre leituras: pgvector de 62 a 165 MB, Qdrant de 452 a 495 MB, ChromaDB de 140 a 155 MB.

## A hipótese, item a item (SC-006)

| Item da hipótese (2026-12-26) | Número | Veredito |
|---|---|---|
| Com 1.910 vetores, o HNSW padrão acha pelo menos 99% dos mesmos 30 vizinhos nos três bancos, e o recall com 2.000 caracteres fica a menos de 0,01 de 0,754; se algum perder mais, é o ChromaDB | em comum nos 30: pgvector 0,988, Qdrant 0,997, ChromaDB 0,998. Com 2.000 caracteres: 0,743, 0,743 e 0,709. O grafo muda a cada montagem: o Qdrant deu 0,754 e o ChromaDB 0,743 na T015 | **em parte.** O pgvector fica abaixo de 99%, e todos passam de 0,01 de perda em alguma montagem. O ChromaDB perdeu mais no recall (0,709), mas não nos vizinhos em comum |
| Nenhum banco fica mais rápido que a busca exata em NumPy (1,5 ms); a diferença é o caminho até o banco, desprezível perto do embedding (≈ 630 ms) | no cliente, de 5,7 ms (Qdrant) a 7,2 ms (ChromaDB); dentro do banco, 2,1 ms (Qdrant) e 3,2 ms (pgvector) | **confirmou-se** |
| O HNSW do pgvector não aceita 3.072 dimensões em `vector`, e o `halfvec` resolve sem perder mais que 0,005 de recall | o HNSW vai até 2.000 dimensões em `vector` e 4.000 em `halfvec`; a exata em `halfvec` dá 0,754 e 0,939, iguais à `vector` | **confirmou-se** |
| Para o produto, o pgvector ganha: já está no Postgres, faz o filtro e a junção em SQL e não liga peça nova | com `ef_search` 100, volta à régua sem custo de tempo; filtro certo com a varredura iterativa; junção sem custo medível. O Qdrant só passa a exata em NumPy perto de 20 mil vetores e fica com 452 a 495 MB sempre ligados | **confirmou-se, com dois ajustes** (`ef_search` 100 e a varredura iterativa ligada) |

## Os achados do "padrão"

Os padrões de cada banco foram conferidos na T003 e mudaram o plano mais de uma vez:
- **pgvector, o plano:** com 1.910 linhas, o planejador do Postgres prefere a varredura sequencial e ignora o HNSW. Uma rodada "HNSW" sem cuidado mede, na verdade, a busca exata. Por decisão de quem estuda, a sessão do `hnsw` desliga a varredura sequencial (`enable_seqscan = off`), e o adaptador confere pelo `EXPLAIN` que o plano passa pelo índice (T010).
- **pgvector, os candidatos:** o `ef_search` padrão é 40, menor que os 100 vizinhos pedidos. A varredura iterativa (`hnsw.iterative_scan = strict_order`, o padrão da 1.0) completa os 100, mas com 40 candidatos o desempate entre gêmeos idênticos sai diferente da exata em uma pergunta (cc-10).
- **pgvector, a montagem:** com 20.000 vetores, o índice levou 298 s. O grafo não coube nos 64 MB do `maintenance_work_mem`, e o Postgres avisou depois de 9.752 vetores.
- **Qdrant:** o padrão não monta grafo enquanto cada segmento fica abaixo do `indexing_threshold` (10.000 KB), e busca de forma exata sem dizer. Com 1.910 vetores em 4 segmentos, o "padrão" é exato; com 20.000, ele monta o grafo sozinho. Para medir o HNSW, foi preciso forçar `indexing_threshold = 1` (com 0, a indexação desliga) e `full_scan_threshold = 10`, o mínimo.
- **ChromaDB:** a distância padrão é L2, e não cosseno; a coleção foi criada com `space: cosine`. Não há busca exata, e a versão 1.x não expõe o estado do HNSW.
- **Os três grafos mudam a cada montagem.** O recall da trilha variou entre 0,709 e 0,754 só por remontar o índice, sempre por qual gêmeo idêntico entra nos 30.
- **As notas empatam a 1 ULP.** As sanções de texto quase igual empatam no float32, e o NumPy e o pgvector arredondam diferente. Por decisão de quem estuda, um vizinho que empata com a fronteira da exata (até 1e-6 de nota) conta como em comum, e a medida crua fica ao lado (`vizinhos_em_comum_cru`).

## O filtro e a junção (FR-010 e FR-011)

O filtro usa as leis que alteraram o dispositivo, lidas das anotações do corpus, no lugar da vigência, que o corpus não tem. Os dois filtros foram escolhidos pela contagem, antes de medir:
- **amplo:** Lei nº 14.071/2020, que alterou 120 dispositivos;
- **seletivo:** Lei nº 13.614/2018, que alterou 15. É a contagem mais perto de 1%; empatou com a Lei nº 9.602/1998, e ficou a mais recente.

| Banco | Como se escreve | Amplo: vieram · em comum · p50 | Seletivo: vieram · em comum · p50 |
|---|---|---|---|
| pgvector, varredura iterativa | `WHERE alteracoes @> ARRAY['lei-14071']::text[]` | 30 de 30 · 0,989 · 6,5 ms | 14,97 de 15 · 0,998 · 9,3 ms |
| pgvector, sem varredura iterativa | o mesmo, com `hnsw.iterative_scan = off` | **4,0 de 30** · 0,134 · 3,5 ms | **0,06 de 15** · 0,004 · 3,5 ms |
| Qdrant | filtro `must` com `match.any`, sobre um índice de payload `keyword` | 30 de 30 · 1,000 · 4,2 ms | 15 de 15 · 1,000 · 4,0 ms |
| ChromaDB | `where={"altera_lei-14071": true}`: uma chave booleana por lei, porque o metadado não guarda lista | 30 de 30 · 1,000 · 13,6 ms | 15 de 15 · 1,000 · 13,5 ms |

Todos devolveram só dispositivos com a lei. Com a varredura iterativa, uma pergunta (par-08) recebeu 14 dos 15 dispositivos da Lei 13.614: um deles o grafo não alcançou.

**A junção:** no pgvector, uma consulta SQL devolve os vizinhos com a norma, a versão do corpus e a data da cópia, que ficam na tabela `fonte`. Os vizinhos ficam numa subconsulta, para o HNSW continuar no plano. Nas 69 perguntas, os 30 vizinhos são os mesmos da busca sozinha. Em 6 perguntas a ordem muda, porque o índice devolve fora de ordem notas que diferem em até 2e-5, e a junção reordena pela nota. O tempo foi de 4,3 ms com a fonte e 4,2 ms sem. No Qdrant e no ChromaDB, a mesma informação pede uma segunda consulta ao Postgres, pelos ids dos vizinhos, ou a cópia da fonte no payload de cada vetor, refeita a cada versão nova do corpus.

## O que cada banco pediria para operar no produto

O produto já tem um Postgres sempre ligado, com o banco `produto` e o `keycloak` (ADR 0008, agora RDS pela ADR 0013 do produto).

| | pgvector | Qdrant | ChromaDB |
|---|---|---|---|
| Carga dos 1.910 vetores / montar o HNSW | 2,9 s / 1,8 s | 4,1 s / 1,5 s | 2,5 s, com o índice montado durante a carga |
| Espaço com o HNSW | 39,9 MB | 69,4 MB | 26,5 MB |
| Processo novo sempre ligado | nenhum: extensão do Postgres que já existe | um servidor | um servidor (ou embutido no processo, não medido) |
| Memória em repouso medida | entra no Postgres (62 a 165 MB) | 452 a 495 MB | 140 a 155 MB |
| Backup | o do Postgres, junto com o resto | snapshots próprios para um bucket | cópia do diretório de dados |
| Atualização de versão | a da extensão, com o Postgres | imagem nova, com migração do armazenamento | imagem nova; a versão do servidor e a do binário já divergem na mesma imagem |
| Procedência na mesma consulta | sim | não | não |
| Filtro sem ajuste | não: a varredura iterativa tem de ficar ligada | sim | sim |
| Consistência com a versão da norma | na mesma transação | em dois lugares | em dois lugares |

**A leitura:** o Qdrant é o melhor banco vetorial isolado, pela latência e pelo filtro sem ajuste. Mas, para o produto, ele custa uma peça sempre ligada (ADR 0008 do produto) e separa os vetores da procedência, em troca de uma vantagem que só aparece com dezenas de milhares de vetores.

## Tendência com mais vetores (opcional, corpus sintético)

Vetores aleatórios na mesma dimensão, só para tempo e espaço; o recall não é medido.

| | 1.910 (CTB) | 20.000 | 50.000 |
|---|---|---|---|
| exata em NumPy | 1,5 ms | 16 a 18 ms | 50 a 52 ms |
| Qdrant HNSW, no cliente | 5,7 ms | 14,5 ms | 20,7 ms |
| ChromaDB HNSW, no cliente | 7,2 ms | 18,5 ms | 20,8 ms |
| pgvector HNSW, no cliente (no banco) | 6,0 ms (3,2) | 34,8 ms (16,9) | não medido |
| pgvector exato, no cliente | 25,6 ms | 387 ms | não medido |
| montar o índice HNSW | 1,5 a 1,9 s | Qdrant 47 s, pgvector 298 s | Qdrant 82 s |

## Custo e orçamento

| Lançamento | Custo |
|---|---|
| cargas, rodadas, filtros, junções e sintético (bancos na máquina, vetores guardados do R1) | US$ 0 |
| **S1** | **US$ 0** |
| **Orçamento da trilha** | **US$ 0,26 de US$ 2,00** (US$ 0,257681), igual ao fim do R2 |

O `orcamento.json` não mudou desde o R2.

## Critérios de sucesso

| Critério | Situação | Evidência |
|---|---|---|
| SC-001: os três bancos com os mesmos 1.910 vetores, nas 59 perguntas, na versão do corpus do R0 | cumprido | todas as rodadas do S1 com 59 perguntas com essenciais, corpus `1bc08fd5…` e conjunto versão 1; cargas com 1.910 vetores |
| SC-002: a exata num banco reproduz 0,754 e 0,939 | cumprido | pgvector exato em `vector` e em `halfvec`, Qdrant exato e padrão (T007, T010, T011) |
| SC-003: repetir sobre o mesmo índice dá os mesmos vizinhos e métricas | cumprido | 10 pares de rodadas repetidas, com as 69 listas idênticas, os mesmos vizinhos em comum e as mesmas métricas; só a latência muda. Remontar o índice muda o grafo (ver "achados") |
| SC-004: o S1 não gasta | cumprido | US$ 0; `orcamento.json` igual |
| SC-005: a comparação com a densa sai em menos de 1 minuto, sem o banco ligado | cumprido | `comparar` e `tabela` leem só as rodadas e as cargas, com o Docker desligado (T021) |
| SC-006: o veredito de cada item da hipótese com o número | cumprido | a seção acima |
| SC-007: nenhum teste chama a rede, sobe contêiner ou abre conexão com banco | cumprido | T022: 534 testes; a trava falha a sessão se um cliente de banco for importado |
| SC-008: nenhum contêiner do experimento ligado no fim | cumprido | T022: nada do `rag-trilha-s1` em contêineres, volumes ou redes, e `dados/bancos/` vazia; cada tarefa terminou com `down -v` e a pasta apagada |

## Como executar localmente

Em `experiments/python/rag-trilha` (passo a passo em [quickstart.md](quickstart.md)):

```bash
docker compose -f bancos/compose.yaml --profile pgvector up -d --wait
uv run rag-trilha indexar s1-pgvector-hnsw-ef100
uv run rag-trilha rodar s1-pgvector-hnsw-ef100 --so-busca
uv run rag-trilha filtro s1-pgvector-hnsw-ef100
uv run rag-trilha juncao s1-pgvector-hnsw-ef100
docker compose -f bancos/compose.yaml --profile pgvector down -v && rm -rf dados/bancos/pgvector
uv run rag-trilha tabela rodadas/<densa-do-R3> rodadas/<s1-...>
```

Os bancos leem os vetores do Gemini Embedding 2 montados no R1. Nada no S1 chama a rede externa.

## Fontes e documentação

Padrões conferidos nas versões instaladas em 2026-12-26 (T003, em [verificacao-real-2026-12-26.md](verificacao-real-2026-12-26.md)), no próprio banco: `SHOW`, `pageinspect` e `EXPLAIN` no pgvector; `GET /collections` no Qdrant; a configuração da coleção no ChromaDB. Documentação de referência:
- [pgvector](https://github.com/pgvector/pgvector): HNSW, `halfvec`, limites de dimensão e varredura iterativa;
- [Qdrant](https://qdrant.tech/documentation/): índice HNSW, `indexing_threshold`, filtros e índice de payload;
- [ChromaDB](https://docs.trychroma.com/): configuração da coleção e `where`.

## O que funcionou

- **O banco falso em NumPy, atrás de um `Protocol`:** 534 testes sem banco, com a trava do `conftest.py` garantindo que nenhum cliente real seja importado. Os adaptadores reais só rodaram na verificação manual.
- **Medir contra a busca exata, pergunta a pergunta:** os vizinhos em comum separaram o que é perda do índice do que é desempate entre gêmeos, e mostraram que o recall da trilha caiu pelo dado, não pela aproximação.
- **Conferir o padrão antes de medir (T003):** pegou o Qdrant sem grafo e o pgvector com 40 candidatos. Sem isso, a rodada "HNSW" teria medido a busca exata.
- **Um banco por vez, desligado no fim:** nenhum contêiner sobrou.

## O que falhou ou surpreendeu

- **O planejador do Postgres ignorou o HNSW** com 1.910 linhas. Sem conferir o `EXPLAIN`, a medida teria sido da varredura sequencial.
- **O filtro no pgvector sem varredura iterativa** devolve quase nada no filtro seletivo, sem erro. É o tipo de falha que passa calada para a produção.
- **O tie de 1 ULP:** a mesma conta, com os mesmos vetores, dá notas diferentes no último bit no NumPy e no pgvector. Isso exigiu a tolerância de empate.
- **O espaço do Qdrant** apareceu como 587 MB no início, porque ele pré-aloca arquivos esparsos. A medida passou a contar os blocos ocupados.
- **A memória em repouso varia muito entre leituras** (pgvector de 62 a 165 MB), e uma leitura só não basta.
- **A máquina esquentou** com o índice HNSW de 50.000 vetores no Qdrant, e as últimas medidas do sintético foram canceladas.

## Limitações

- **O ChromaDB rodou em contêiner, como servidor,** e não embutido no processo, onde ele ficaria mais perto da exata em NumPy. A latência dele aqui é a de um servidor.
- **O filtro usa as leis que alteraram o dispositivo,** e não a vigência, que o corpus não tem. Mede a mecânica do filtro, não o filtro que o produto vai pedir.
- **O corpus sintético usa vetores aleatórios,** que se espalham de modo diferente dos embeddings reais. Ele mostra a tendência do tempo e do espaço, não o recall. O pgvector com 50.000 e o Qdrant exato com 50.000 não foram medidos.
- **O grafo HNSW muda a cada montagem,** e cada configuração foi montada poucas vezes. As diferenças de recall entre bancos (0,709 a 0,754) estão dentro dessa variação.
- **A latência foi medida numa máquina só** (8 GB, Docker com 4 GB), com o cliente e o banco no mesmo computador. Numa nuvem, a rede entre a API e o banco soma ao tempo do cliente.
- **Escala:** com 1.910 vetores tudo cabe na memória. As conclusões sobre o índice aproximado valem para esta escala.

## Checklist de conclusão

- [x] A fonte foi identificada e documentada (os vetores do R1, as imagens fixadas por digest, os padrões de cada versão na T003)
- [x] As condições de acesso foram verificadas (tudo local, em `127.0.0.1`, sem senha; nenhuma rede externa)
- [x] O dado foi consumido ou baixado (cargas nos três bancos, rodadas, filtros, junções e sintético)
- [x] A estrutura dos dados foi inspecionada (metapágina do HNSW, plano da consulta, estado da coleção, espaço em blocos)
- [x] Os casos de erro foram testados (banco desligado, carga de outra configuração, carga sem as leis, parâmetro que o banco não tem, plano sem o índice)
- [x] O resultado pode ser reproduzido (rodadas e cargas versionadas; repetições idênticas; quickstart conferido em 2026-12-27)
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada (o pgvector vai para o produto, com os ajustes e o gatilho)

## Conceito de system design exercitado

- **Busca aproximada e *ground truth*:** o recall de um índice ANN só existe medido contra a força bruta. A régua nunca vai para produção, mas sem ela não há como saber o que o índice perde. Aqui, ela mostrou que a perda vinha do dado (textos repetidos) e não do índice.
- **Pré-filtragem e pós-filtragem:** um índice aproximado que filtra depois de achar os candidatos devolve menos do que se pediu. A varredura iterativa do pgvector e o índice de payload do Qdrant são duas respostas ao mesmo problema.
- **Custo marginal contra peça dedicada:** uma extensão num banco que já está ligado sai quase de graça; um banco vetorial dedicado cobra o mínimo dele todo mês e separa os vetores da procedência. A peça dedicada se paga com escala, que o produto ainda não tem.

## Decisões e próximos passos

- **Banco escolhido para o produto e para os passos seguintes: pgvector,** escolhido por quem estuda em 2026-12-27.
  - **Configuração:** HNSW sobre `embedding::halfvec(3072)` com `halfvec_cosine_ops`; `hnsw.ef_search = 100`; `hnsw.iterative_scan` ligado (o padrão da 1.0) em toda consulta com filtro.
  - **Motivo:** volta à régua com `ef_search` 100, sem custo de tempo; põe o filtro e a procedência na mesma consulta SQL; e não liga peça nova, porque o produto já tem o Postgres.
  - **Atrás de uma porta do produto:** a busca vetorial entra por uma interface própria, como o `Banco` deste laboratório, para que trocar de banco seja só um adaptador e uma recarga dos vetores, que ficam guardados.
  - **O que se aceita:** montar o índice é lento quando o grafo não cabe no `maintenance_work_mem`. Na carga, esse parâmetro tem de subir.
- **Gatilho para revisitar o banco** (qualquer um deles):
  - o corpus passar de cerca de 100 mil vetores;
  - o p95 da busca dentro do banco passar de 50 ms, com o `maintenance_work_mem` e o `ef_search` já ajustados;
  - o filtro por vigência, no corpus real, trazer em média menos de 99% dos vizinhos que a exata traz no mesmo subconjunto;
  - montar o índice de uma versão nova do corpus não caber na janela da carga.

  Se disparar, o Qdrant é o primeiro candidato, pela latência e pelo filtro sem ajuste.
- **ADR:** a decisão vale para o produto e foi registrada na revisão de 2026-12-27 da ADR 0010 do produto (RAG no Postgres com `pgvector`, confirmado pelo S1). No laboratório, nenhuma ADR nova.
- **Os textos repetidos:** 371 dos 1.910 dispositivos têm um gêmeo de texto idêntico, e o desempate entre eles explica toda a perda de recall do S1. Há duas saídas:
  - desempatar no cliente, pela nota arredondada e pela ordem do dispositivo, pedindo um pouco mais que 100 vizinhos;
  - guardar um vetor por texto distinto, com a lista de dispositivos que ele cobre.

  As duas mexem na divisão (R2), e não no banco. Ficam para o R4 em diante, ou para uma revisão do R2.
- **Merecem medição depois:**
  - o ChromaDB embutido no processo;
  - o `maintenance_work_mem` maior na carga do pgvector;
  - o filtro por vigência, quando o corpus tiver a vigência.
- **Próximo passo da trilha: R4, o reranker,** sobre a densa no pgvector.
