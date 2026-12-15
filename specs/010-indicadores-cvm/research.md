# Research: E9 — Indicadores de empresas abertas (CVM)

**Data**: 2026-12-15 | **Plano**: [plan.md](plan.md)

A sondagem real foi feita em 2026-12-15, sem autenticação: o índice e quatro zips do DFP (2011, 2023, 2024 e 2026), o dicionário de dados, o cadastro, as páginas do catálogo oficial (CKAN) e duas séries do SGS. Os números e as observações estão em [sondagem-2026-12-15/](sondagem-2026-12-15/README.md). A ficha da fonte ainda não existe: ela é a primeira tarefa da implementação (R15).

Graus de verificação: **[confirmado]** por resposta real ou página oficial; **[parcial]** quando há indício oficial incompleto; **[inferido]** dos dados; **[não verificado]**.

## R1. Linguagem e pilha do serviço

- **Decisão:** Python ≥ 3.11 com FastAPI, uvicorn, httpx (download dos arquivos e cliente do E2) e prometheus-client, a mesma pilha do E1 ao E6. A base fica em DuckDB, um arquivo local.
- **Razão:** o roteiro põe o E9 em Python, e a ADR 0004 confirma o ecossistema do produto. Repetir a pilha isola as duas lições do E9: arquivos grandes com premissas explícitas, e a comparação entre as duas formas de transformar.
- **Alternativas:**
  - SQLite como base: não tem leitura de CSV nem o adaptador do dbt da ideia do roteiro;
  - Parquet sem banco: a consulta de uma empresa exigiria ler arquivos inteiros a cada pedido, ou um índice próprio.

## R2. As duas formas de transformar

- **Decisão:**
  - **declarativa:** `dbt-core` 1.12 com `dbt-duckdb` 1.12, Apache 2.0, modelos em SQL e testes nos dados;
  - **propósito geral:** `pandas` 3.x, sem SQL, porque a pergunta do roteiro é "contra pandas puro".
  - As duas leem os mesmos CSVs extraídos (R5) e escrevem as **mesmas tabelas finais** (data-model.md) num arquivo DuckDB novo. O serviço só lê as tabelas finais e não sabe qual forma as produziu.
  - A escolha é por configuração (`INDICADORES_TRANSFORMACAO=dbt|pandas`).
- **Razão:** a decisão 1 da spec pede a comparação com os mesmos casos de referência. Com a extração e a leitura em comum, a medição isola a transformação.
- **Alternativas:**
  - **dbt v2** (o motor reescrito em Rust, hoje o padrão para projetos novos): é um binário sem Python; o adaptador DuckDB é "CLI only"; e a licença do pacote `dbt` é um contrato próprio (existe um `dbt-oss` Apache 2.0) **[parcial: páginas oficiais de 2026-12-04 e 2026-12-10, lidas por intermediário; o contrato de licença não foi aberto]**. A v1 "remains fully supported". Fica registrado como próximo passo no `RESULTS.md`, não como escolha;
  - **polars** no lugar do pandas: mudaria a pergunta do roteiro;
  - **pandas sobre DuckDB** (SQL por baixo): deixaria de ser "pandas puro".

## R3. Python e o dbt [parcial]

- **Decisão:** `requires-python = ">=3.11,<3.15"` não é necessário: o dbt-core 1.12.8 com o dbt-duckdb 1.12.0 instalou e rodou um modelo no Python 3.15.3 (sondagem). O projeto usa `requires-python = ">=3.11"`, e um teste de fumaça do dbt entra na suíte (R13). Se uma versão nova quebrar no 3.15, o `.python-version` do experimento vai para 3.14, que os classificadores do dbt cobrem.
- **Razão:** os classificadores do PyPI param no 3.14, mas a prova real passou.

## R4. dbt em subprocesso [confirmado]

- **Decisão:** a forma declarativa roda `dbt build` num **subprocesso**, com o executável `dbt` do ambiente do projeto, `--project-dir` e `--profiles-dir` apontando para `transformacao_dbt/`, e o caminho do arquivo da base e da pasta dos CSVs passados por variáveis (`--vars`). A telemetria do dbt fica desligada (`DBT_SEND_ANONYMOUS_USAGE_STATS=false`).
- **Razão:** com o `dbtRunner` no mesmo processo, a conexão do `dbt-duckdb` continua aberta e o serviço não consegue abrir o mesmo arquivo como só leitura (sondagem). O subprocesso também isola a memória da carga do processo que atende os pedidos.
- **Alternativa:** `dbtRunner` com o arquivo de destino diferente do arquivo lido pelo serviço. Funcionaria, mas deixa o estado do dbt (conexões, logs, manifest em memória) dentro do serviço.

## R5. Fonte e extração [confirmado]

| Uso | Endereço (base `https://dados.cvm.gov.br/dados/CIA_ABERTA`) |
|---|---|
| Demonstrações anuais de um ano | `/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip` |
| Dicionário de dados | `/DOC/DFP/META/meta_dfp_cia_aberta_txt.zip` |
| Cadastro | `/CAD/DADOS/cad_cia_aberta.csv` |

- **Decisão:**
  - O download é feito com httpx em fluxo, gravado em `dados/arquivos/` com nome temporário e renomeado ao terminar. O tamanho é conferido contra o `content-length`, e o zip é validado (lista de membros e CRC).
  - Guarda-se o `etag`, o `last-modified` e o SHA-256 do zip. Uma carga do mesmo ano com SHA-256 igual ao da última carga bem-sucedida termina como `inalterado`, sem transformar (FR-004, SC-005).
  - Do zip só se extraem 7 membros: o índice e `BPA`, `BPP` e `DRE` (`_con` e `_ind`), para `dados/brutos/{ano}/{sha256}/`. Os demais (DMPL, DVA, DFC, DRA, composição do capital, parecer) não são lidos.
  - O cadastro é baixado a cada carga (é diário) e lido **só com as colunas permitidas** (R11).
- **Razão:** a carga de um ano custa cerca de 1,3 s de download (13 MB) e a transformação de 500 mil linhas. Não há por que ler os 298 MB descompactados.
- **Prazo:** 120 s por arquivo (configurável). Três tentativas com espera de 2 e 4 s em falha de conexão ou 5xx; 404 de um ano é "ano não publicado" e não tenta de novo.

## R6. Unidade de carga e troca atômica

- **Decisão:**
  - Uma carga pede uma lista de anos, baixa o que mudou e **reconstrói a base inteira** (todos os anos já carregados mais os novos) num arquivo novo, `dados/base/base-{carga}.duckdb`. Depois roda os testes nos dados e, se a transformação terminou, troca o ponteiro `dados/base/atual` de forma atômica (`os.replace`).
  - O serviço mantém uma conexão só leitura com a base atual. Depois de uma troca, os pedidos novos usam a nova base, e a anterior é fechada quando o último pedido que a usava termina. As duas últimas bases ficam no disco, e as mais velhas são apagadas.
  - Uma falha em qualquer passo deixa a base atual intocada (FR-002, US2 cenário 4).
  - **Uma carga por vez** no processo. Um pedido de carga com os mesmos anos de uma carga em curso recebe essa carga (200). Com outros anos, recebe `carga-em-andamento` (409), com o endereço da carga em curso.
- **Razão:** 16 anos são cerca de 8 milhões de linhas brutas, mas só cerca de 20 mil por ano depois do filtro das contas (R7). Reconstruir tudo custa segundos e evita atualizar por ano dentro do DuckDB, que tem um só escritor. O SC-005 mede isso.
- **Alternativas:**
  - atualização incremental por ano (apagar e inserir): exigiria escrever na base que o serviço está lendo;
  - uma base por ano: a busca de empresas e os anos disponíveis cruzariam vários arquivos.

## R7. Contas usadas e escolha da demonstração [confirmado pelo plano de contas observado]

- **Decisão:** para cada empresa e ano, a transformação usa o documento do índice com a maior `VERSAO` (que é a única nas demonstrações) e:
  1. a **consolidada**, quando a empresa tem linhas na DRE consolidada daquele ano; senão, a **individual** (FR-010);
  2. só as contas da tabela abaixo, das linhas `ÚLTIMO` (o ano do documento) e `PENÚLTIMO` (o comparativo do mesmo documento);
  3. o valor em reais: `VL_CONTA` × 1000 quando `ESCALA_MOEDA = MIL`, × 1 quando `UNIDADE`.

| Valor-base | Conta(s), formato geral | Observação |
|---|---|---|
| `receita_liquida` | DRE 3.01 | |
| `lucro_liquido` | DRE 3.11 | |
| `lucro_controladores` | DRE 3.11.01 (consolidada); DRE 3.11 (individual) | na individual, todo o lucro é dos controladores |
| `patrimonio_liquido` | BPP 2.03 | |
| `patrimonio_controladores` | BPP 2.03 − 2.03.09 (consolidada); 2.03 (individual) | |
| `ativo_total` | BPA 1 | |
| `ativo_circulante` | BPA 1.01 | |
| `passivo_circulante` | BPP 2.01 | |
| `divida_bruta` | BPP 2.01.04 + 2.02.01 | empréstimos e financiamentos, curto e longo prazo |
| `caixa` | BPA 1.01.01 + 1.01.02 | caixa e equivalentes mais aplicações financeiras |

- **Conta ausente:** o valor-base fica nulo, com o motivo `conta-ausente`. Uma conta com valor 0 publicado é 0, não ausente. Na soma de duas contas, se só uma existe, a soma usa a que existe e a premissa diz isso; se nenhuma existe, fica nula.
- **Linhas repetidas:** linhas idênticas (mesma empresa, versão, ordem, conta e valor) contam uma vez. Valores diferentes para a mesma chave marcam o ano da empresa como `fora_do_padrao` (`conta-repetida-com-valores-diferentes`).

## R8. Formato da demonstração (instituições financeiras) [inferido]

- **Decisão:** o formato de cada empresa e ano vem das descrições das contas:
  - `geral`: BPA 1.01 é "Ativo Circulante";
  - `instituicao_financeira`: DRE 3.01 contém "Intermediação Financeira";
  - `seguradora`: DRE 3.01 contém "Seguradoras";
  - `outro`: nenhum dos anteriores.
- No formato geral, todos os valores e indicadores valem. Nos outros, só `ativo_total`, `lucro_liquido` e `lucro_controladores`, cujos códigos (1, 3.11 e 3.11.01) têm o mesmo significado nos três planos. Os demais valores e **todos os indicadores** vêm nulos com o motivo `nao-se-aplica-ao-formato` (FR-013).
- **Razão:** num banco, 2.03 é "Provisões" e 2.02.01 é "Depósitos". Calcular o retorno sobre o patrimônio de um banco exige localizar o patrimônio por descrição, num plano que muda entre bancos. Cabe num experimento futuro, não no timebox.
- **Alternativa:** usar o setor de atividade do cadastro. Descartada porque holdings de seguros (Porto Seguro) usam o plano geral, e o setor diz "Seguradoras".

## R9. Indicadores e premissas

| Indicador | Fórmula | Vazio quando |
|---|---|---|
| `margem_liquida` | `lucro_liquido / receita_liquida` | receita ausente ou ≤ 0 |
| `roe` | `lucro_controladores / média(patrimonio_controladores no início, no fim)` | patrimônio do início ou do fim ausente ou ≤ 0 |
| `divida_liquida_sobre_pl` | `(divida_bruta − caixa) / patrimonio_liquido` | dívida ausente, patrimônio ausente ou ≤ 0 |
| `liquidez_corrente` | `ativo_circulante / passivo_circulante` | passivo circulante ausente ou ≤ 0 |
| `crescimento_receita` | `receita_liquida(ÚLTIMO) / receita_liquida(PENÚLTIMO) − 1` | base ausente ou ≤ 0 |
| `crescimento_lucro` | `lucro_liquido(ÚLTIMO) / lucro_liquido(PENÚLTIMO) − 1` | base ausente ou ≤ 0 |

- **Início do ano e ano anterior vêm do comparativo do mesmo documento** (`PENÚLTIMO`), e não do documento do ano anterior. É uma base comparável, como a empresa a apresentou naquele ano, e resolve a reapresentação: cerca de 5% dos números de um ano mudam no comparativo do ano seguinte (sondagem). A premissa `comparativo-do-mesmo-documento` vem em toda resposta.
- **Sem patrimônio do início** (primeiro DFP da empresa), o `roe` fica vazio (`sem-patrimonio-do-inicio`), e não usa só o fim.
- **Lucro negativo** é calculado normalmente (margem e retorno negativos). Crescimento sobre uma base negativa ou zero fica vazio (`base-negativa-ou-zero`), porque o sinal perde o sentido.
- **Números:**
  - os valores-base são exatos (`DECIMAL(38,2)` em reais);
  - os indicadores são guardados como razão em `DOUBLE`, sem arredondar. As duas formas fazem as mesmas operações IEEE-754 na mesma ordem, então o resultado é idêntico bit a bit (SC-004). Um teste compara as duas bases;
  - a resposta arredonda só no fim (FR-011): percentuais com 2 casas, razões com 2 casas, meio para cima, a partir de `Decimal(repr(x))`. Saem como texto com casas fixas, como dinheiro e taxas no E5 (ADR 0001).

## R10. Selic e IPCA do ano pelo E2

- **Decisão:**
  - **IPCA do ano:** a observação de dezembro da série **13522** (IPCA acumulado em 12 meses), publicada pelo Banco Central, sem cálculo próprio (como o FR-007 do E2) [confirmado: 4,83% em dez/2024].
  - **Selic do ano:** a composição dos 12 meses da série **4390** ("Selic acumulada no mês", % a.m.): `∏(1 + x/100) − 1` [confirmado: 10,888% em 2024]. A série **não está no catálogo do E2**: entra como uma tarefa deste experimento, com uma entrada no catálogo do E2, a fixture e o teste, sem outra mudança no E2.
  - **Ano fechado:** a comparação só sai se houver as 12 observações da 4390 e a de dezembro da 13522. Senão, `comparacao: null` com o motivo `ano-nao-fechado` (FR-015).
  - **Crescimento real:** `(1 + crescimento_nominal) / (1 + ipca_ano) − 1`, para a receita e o lucro.
  - **Consultas:** duas consultas ao E2 por pedido sem cópia, uma por série, cobrindo o intervalo pedido (o E2 aceita até 30 anos). A cópia vale 24 h por série e intervalo de anos fechados. Prazo de 5 s. Falha do E2 com cópia vencida: usa a cópia, marcada como desatualizada; sem cópia, `comparacao: null` com `e2-indisponivel` (FR-016).
- **Alternativas:**
  - Selic meta (432) no fim do ano: é uma taxa de um dia, não o rendimento do ano;
  - consultar o SGS direto: duplicaria o E2, que já é a fonte desses números no laboratório (spec, premissas).

## R11. Cadastro e dados pessoais [confirmado]

- **Decisão:** do cadastro só se leem `CNPJ_CIA`, `DENOM_SOCIAL`, `DENOM_COMERC`, `CD_CVM`, `SIT`, `DT_REG`, `DT_CANCEL`, `SETOR_ATIV` e `CATEG_REG`, por lista permitida no leitor (`usecols` no pandas, lista de colunas no dbt). As colunas do responsável (`RESP`, `*_RESP`, telefone, e-mail, endereço) nunca entram na base. Um teste procura essas colunas na base de fixtures.
- **Nomes anteriores:** vêm do `DENOM_CIA` do índice de cada ano. A busca (FR-018) procura no nome atual do cadastro e nos nomes anteriores, sem diferenciar maiúsculas nem acentos.
- **Empresa sem cadastro** (registro muito antigo, fora do cadastro atual): o nome vem do índice mais recente, e a situação fica `desconhecida`.

## R12. Ano possivelmente incompleto

- **Decisão:** o ano `Y` é `possivelmente_incompleto` enquanto a data atual (fuso `America/Sao_Paulo`) for anterior a 1º de junho de `Y + 1`.
- **Razão:** o prazo de entrega da DFP é de até três meses depois do fim do exercício (Resolução CVM nº 80/22) **[não verificado: o artigo não foi lido]**. A margem de dois meses cobre entregas atrasadas e reapresentações rápidas. O arquivo de 2026, hoje, só tem exercícios terminados em março e junho.

## R13. Testes

- **Decisão:**
  - `pytest`, `respx` (download da CVM e E2), `TestClient`, `jsonschema` e `openapi-spec-validator`, com rede bloqueada no `conftest.py`, como no E6;
  - **fixtures:** recortes reais do DFP 2023 e 2024 com cerca de 10 empresas escolhidas para cobrir os casos (geral com consolidada, só individual, banco, seguradora, linhas repetidas, escala `UNIDADE`, exercício fora de dezembro, versão > 1, patrimônio negativo, reapresentação pelo comparativo), mais casos sintéticos (conta repetida com valores diferentes, zip corrompido, moeda diferente). Um script gera os zips de fixture a partir dos arquivos reais e fica versionado com eles;
  - **paridade:** um teste carrega as fixtures com as duas formas e compara as tabelas finais, linha a linha e bit a bit (SC-004);
  - **cálculo independente:** os casos de referência têm os valores esperados escritos à mão (com a conta de cada um no comentário), não gerados pelo código (SC-003);
  - o teste com dbt roda o dbt de verdade, em subprocesso, sem rede. É o mais lento da suíte (cerca de 3 s por carga) e fica marcado `dbt`, mas roda por padrão.

## R14. Configuração e operação

- **Decisão:** variáveis `INDICADORES_*`: `TRANSFORMACAO` (`pandas` por padrão até a comparação decidir), `DADOS` (pasta da base e dos arquivos), `URL_CVM`, `URL_E2` (`http://127.0.0.1:8002`), `PRAZO_DOWNLOAD_S` (120), `PRAZO_E2_S` (5), `VALIDADE_E2_S` (86400), `INTERVALO_MAX_ANOS` (20), `HOST` e `PORTA` (8009). Leitura de número recusa valores não finitos (lição da ADR 0001).
- **Métricas** `indicadores_cvm_*`: pedidos por rota e status, duração dos pedidos, consultas ao E2 por resultado, cópia do E2 (acerto e falta), anos carregados, e, por carga, a duração por etapa (download, extração, transformação, testes), o resultado e as violações dos testes nos dados.
- **Registro:** JSON por linha, um evento por pedido e um por carga (com as etapas, a forma de transformação e as violações), com o identificador de correlação.

## R15. Ficha da fonte

- **Decisão:** a primeira tarefa da implementação escreve `discovery/fichas/cvm-dados-abertos.md` a partir do modelo, com a sondagem desta data, e atualiza `discovery/sources.json` (`verification: confirmado` para acesso, formato e licença; a frequência dos anos antigos como parcial).

## R16. Medições da comparação (US5)

- **Decisão:** um script de medição (`scripts/medir_transformacoes.py`) carrega, com cada forma, (a) um ano e (b) todos os anos de 2010 a 2025, três vezes cada, e registra o tempo por etapa e a memória máxima (do subprocesso do dbt e do processo do pandas, pelo `resource.getrusage`). O tamanho do código conta as linhas das regras (SQL e YAML no dbt; Python no pandas) sem comentários. O "indicador novo" da US5 é a **margem bruta** (`DRE 3.03 / DRE 3.01`, resultado bruto sobre receita; o código 3.03 no plano geral deve ser conferido na implementação), adicionado às duas formas depois das medições iniciais, com o tempo de cada uma anotado.

## Decisões da implementação

- **Duas chamadas do dbt (US5, T040):** a transformação roda `dbt build --exclude-resource-type test`, e a etapa de verificação da carga roda `dbt test`, lendo o `run_results.json` (estado e falhas) e o `manifest.json` (severidade). O plano previa um `dbt build` único. Com duas chamadas, cada etapa tem o seu tempo, e um teste `error` com falha não faz o dbt pular as tabelas seguintes. Custo: cada chamada paga cerca de 2,5 s de partida do dbt (`medicoes-transformacoes.md`).
- **Regras explícitas no lugar da ordem das linhas (US5, T040):** o SQL não garante a ordem de leitura, e a forma pandas dependia dela em três pontos. Agora as duas formas usam a mesma regra:
  - escolha do documento: maior `DT_REFER`, maior versão e, no empate, o entregue por último (`DT_RECEB`) e o de maior `ID_DOC`. Os dados reais de 2023 e 2024 têm dois empates de data e versão com documentos diferentes (TRV XLIII Securitizadora e Travessia Securitizadora VI);
  - empresa sem cadastro: o nome e o CNPJ do índice mais recente, pela mesma ordem;
  - formato: basta uma das descrições da conta 1.01 ou 3.01 (nenhuma conta com duas descrições nos dados reais);
  - cadastro com código repetido: as linhas repetidas são iguais nas colunas permitidas (conferido nas 111 repetições do cadastro real), e a escolha segue a ordem dessas colunas.
- **Texto (US5, T040):** corte só dos espaços ASCII das pontas, data só no formato `AAAA-MM-DD` e normalização de nomes por `strip_accents(lower())` no dbt. Esta última foi conferida igual à do Python nos 4.514 nomes do cadastro e dos índices reais.
- **Mensagens de falha da carga (US6, T044):** `transformacao-falhou` e `erro-interno` trazem uma mensagem fixa, com a forma e os anos, e não o texto da exceção. Com o dbt, esse texto era o fim do log, com caminhos de arquivo e SQL (FR-026). O detalhe vai para o evento `carga` do registro, no campo `erro_interno`, sem as linhas que têm `;`. Um erro de leitura do DuckDB repete a linha crua do CSV, e uma linha do cadastro pode trazer as colunas de pessoa (R11).
- **Prazo do E2 para a consulta inteira (US6, T044):** o timeout do httpx vale por fase. Um E2 que demora a responder segurava a resposta além do prazo (3 s com prazo de 0,3 s, no teste). A consulta agora roda dentro de `asyncio.timeout(PRAZO_E2_S)`, e o estouro vira `e2-indisponivel`.
- **Download condicional (fechamento, T048):** na execução real, a carga inalterada de 2010 a 2025 levou 21 s, quase todos baixando de novo os 16 zips só para comparar o SHA-256, e a SC-005 pede menos de 10 s. O servidor da CVM responde 304 sem corpo a `If-None-Match` (ETag) e a `If-Modified-Since`, em cerca de 0,4 s (conferido em 2026-12-15). Quando o ano já está na base e o zip continua no disco com o mesmo SHA-256, o pedido agora leva os dois cabeçalhos, e o 304 reaproveita o arquivo anterior com a data de coleta de agora. Sem o zip no disco, o pedido não é condicional. Resultado: 7,9 s, 7,9 s e 7,7 s, com os anos pedidos um de cada vez. A folga é curta, e pedir os anos em paralelo é o próximo passo se a lista crescer.
- **Aspas são texto (fechamento, T048):** a carga real de 2010 a 2025 com a forma dbt falhou numa descrição do DFP de 2018 com aspas no meio do campo (`"Senior Notes" Reestruturados`). Nenhum campo dos arquivos reais traz `;`, então as duas formas leem sem tratamento de aspas: `quoting=csv.QUOTE_NONE` no pandas e `quote=''` no `read_csv` do DuckDB. Antes, o pandas tirava as aspas em silêncio. Nenhum número mudou.
