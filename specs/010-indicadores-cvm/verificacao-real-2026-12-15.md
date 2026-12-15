# Verificação real do E9 (2026-12-15)

Execução do serviço contra o portal de dados abertos da CVM e o serviço do E2, seguindo os passos 2, 4 e 5 do [quickstart.md](quickstart.md). O registro de cada pedido e carga ficou em `experiments/python/indicadores-cvm/servico.log` (ignorado pelo git); os trechos abaixo vêm dele.

## Verificações locais (T047)

- **Suíte sem rede (SC-009):** 400 testes passando, três vezes seguidas (117 s, 116 s e 116 s), sem falha intermitente. A suíte roda o dbt de verdade e constrói as bases das fixtures com as duas formas.
- **Contrato:** `validar_contrato()` sem erros; `openapi-spec-validator contracts/indicadores-cvm/openapi.yaml`: OK.
- **Compilação:** `python -m compileall -q src` sem erros.
- **Dados pessoais:** os valores reais das colunas do responsável no cadastro da CVM (nome, e-mail, logradouro e telefone, 7.051 valores com 8 caracteres ou mais) foram procurados em todos os 1.017 arquivos versionados ou novos do repositório, dentro dos zips também. Uma única ocorrência: os 8 dígitos de um telefone aparecem no meio das casas decimais de um `VL_CONTA` da DRE de 2024, e não como campo; é coincidência. Nenhum dado pessoal real está versionado.

## Execução real (T048)

Serviços na máquina local: forma `pandas` na porta 8009 e forma `dbt` na 8010, cada uma com a sua pasta de dados, e o E2 (`series-bcb`) na 8002. Os identificadores de correlação abaixo estão no `servico.log`.

### Carga de 2010 a 2025 (SC-005)

| Forma | Correlação | Estado | Total | Download | Extração | Transformação | Verificação |
|---|---|---|---|---|---|---|---|
| pandas | `carga-real-pandas` | concluida | 40 s | 23,6 s | 1,1 s | 15,2 s | 0,07 s |
| dbt (1ª tentativa) | (uuid, cabeçalho errado no script) | **falhou** | 37 s | 23,0 s | 1,0 s | — | — |
| dbt (com a correção) | `carga-real-dbt` | concluida | 41 s | 21,7 s | 1,1 s | 14,3 s | 3,2 s |
| pandas (com a correção, pasta nova) | `carga-real-pandas-2` | concluida | 39 s | 23,9 s | 1,0 s | 14,3 s | 0,06 s |

- Os 16 anos vieram `atualizado`. As verificações deram só avisos: `contas_obrigatorias_geral` 7, `roe_plausivel` 50, `liquidez_plausivel` 147 e `margem_plausivel` 226. Nenhum erro.
- Documentos por ano na base: 2010 663, 2011 679, 2012 662, 2013 650, 2014 652, 2015 633, 2016 625, 2017 632, 2018 630, 2019 670, 2020 731, 2021 766, 2022 729, 2023 732, 2024 709, 2025 674. Nenhum ano marcado `possivelmente_incompleto`.
- **Falha do dbt com aspas soltas.** A descrição de uma conta no DFP de 2018 traz aspas no meio do campo (`"Senior Notes" Reestruturados`). O leitor de CSV do DuckDB, no modo estrito, as tomou por delimitador de texto e parou ("Value with unterminated quote found"). A forma pandas não parava, mas tirava as aspas em silêncio. Nenhum dos arquivos reais (DFP de 2010 a 2025 e o cadastro) traz `;` dentro de um campo: as aspas são texto. Há 219 linhas com aspas em `DS_CONTA` e algumas nas colunas de endereço do cadastro, que o serviço não lê. As duas formas agora leem as aspas como texto (`quoting=QUOTE_NONE` e `quote=''`). Um teste de paridade com aspas soltas falha sem a correção. A base pandas anterior e a nova não diferem em nenhum número.
- **Paridade na carga real de 16 anos (SC-004):** pandas e dbt sem nenhuma diferença nas tabelas. Só a data de coleta dos arquivos difere, porque cada serviço baixou na sua hora.
- **Carga inalterada:** a primeira medição levou **21,0 s**, quase tudo no download, e não cumpriu a meta de 10 s. Cada carga baixava de novo os 16 zips inteiros só para comparar o SHA-256. O servidor da CVM responde 304 a pedidos condicionais (`If-None-Match` e `If-Modified-Since`, cerca de 0,4 s e 0 bytes). Com o download condicional (research.md, "Decisões da implementação"), a medição deu: pandas **7,9 s, 7,9 s e 7,7 s**; dbt **7,9 s**. Todos os anos `inalterado`, sem extração nem transformação. A folga é curta: são cerca de 0,48 s por ano, um pedido de cada vez.

### Valores contra o documento entregue (SC-002)

O `documento.link` baixa do RAD da CVM um zip com o XML estruturado da DFP entregue pela empresa, o PDF e uma planilha. Um script leu do XML (`DadosDFP/Formulario/DfConsolidadas` ou `DfIndividuais`, conforme a `demonstracao` da resposta) as contas 3.01, 3.11 e 2.03 do último exercício, multiplicadas pela escala do documento. Ele comparou com a resposta da forma `dbt`, que é idêntica à `pandas`. O script não lê os dados do responsável pelo documento nem o formulário cadastral. O servidor de documentos da CVM respondeu várias vezes "serviço indisponível" ou fechou a conexão, e o script tentou de novo com espera.

| Empresa | Setor | Anos (versão) | Receita | Lucro | Patrimônio |
|---|---|---|---|---|---|
| WEG (005410) | Máquinas e equipamentos | 2022 v1, 2023 v1, 2024 v1 | 3/3 | 3/3 | 3/3 |
| Vale (004170) | Extração mineral | 2022 v2, 2023 v1, 2024 v3 | 3/3 | 3/3 | 3/3 |
| Ambev (023264) | Bebidas e fumo | 2022 v1, 2023 v1, 2024 v1 | 3/3 | 3/3 | 3/3 |
| Magazine Luiza (022470) | Comércio | 2022 v1, 2023 v1, 2024 v1 | 3/3 | 3/3 | 3/3 |
| Petrobras (009512) | Petróleo e gás | 2022 v1, 2023 v2, 2024 v1 | 3/3 | 3/3 | 3/3 |

**45 de 45 valores idênticos.** Também batem as reapresentações (Vale 2022 v2 e 2024 v3, Petrobras 2023 v2) e os prejuízos da Magazine Luiza em 2022 e 2023. Conferência feita por script, sem conferência manual.

### Comparação com a Selic e o IPCA (SC-001)

Um único pedido, `GET /v1/empresas/9512/indicadores?inicio=2015&fim=2025&comparar=true`, nas duas formas (`sc001-8009`: 742 ms, primeira consulta ao E2; `sc001-8010`: 38 ms). Respostas 200 iguais. Cada um dos 11 anos traz os indicadores, `selic_ano`, `ipca_ano` (2024: 10,89 e 4,83), `crescimento_real_receita` e `crescimento_real_lucro`, com o `meta` do E2 (séries 4390 e 13522, data de coleta). O `meta` da resposta lista os arquivos da CVM com URL, data do arquivo e data da coleta. O crescimento real do lucro vem nulo em 2015, 2016 e 2017 porque o nominal é nulo, com o motivo `base-negativa-ou-zero` (a Petrobras teve prejuízo de 2014 a 2016).

### E2 fora do ar (SC-008)

O mesmo pedido, com o E2 desligado:

| Caso | Correlação | Status | Tempo | Indicadores | Comparação |
|---|---|---|---|---|---|
| cópia dentro da validade | `sc008-copia-valida` | 200 | 16 ms | 11 anos | da cópia, `desatualizado: false` |
| sem cópia (serviço reiniciado) | `sc008-sem-copia` | 200 | 104 ms | 11 anos | nula, `motivo_comparacao: e2-indisponivel` |
| cópia vencida (`INDICADORES_VALIDADE_E2_S=1`) | `sc008-copia-vencida` | 200 | 27 ms | 11 anos | da cópia, `desatualizado: true` |

## Medições (T049)

Máquina local: macOS 15.8.3 arm64, 8 CPUs, Python 3.15.3, DuckDB 2.0.1, pandas 3.1.2, dbt-core 1.12.8 com dbt-duckdb 1.12.0.

### As duas formas de transformar, 2010 a 2025 (SC-004, SC-005, US5)

`uv run python scripts/medir_transformacoes.py --anos 2010-2025 --repeticoes 3`. Cada construção roda num processo próprio, e a memória conta os subprocessos (o dbt roda em subprocesso). Os valores são a mediana de 3 repetições.

| Forma | Transformação | Verificação | Total | Memória máxima |
|---|---|---|---|---|
| pandas | 14,6 s | 0,07 s | 14,7 s | 489 MB |
| dbt | 13,9 s | 2,8 s | 16,7 s | 1.788 MB |

- Paridade: as bases das duas formas são idênticas.
- Com 2 anos (`medicoes-transformacoes.md`), a pandas era quase duas vezes mais rápida (2,3 s contra 4,2 s). Com 16 anos, a transformação do dbt fica um pouco mais rápida: o custo fixo de partida (cerca de 2,5 s por chamada) se dilui, e o DuckDB lê os CSVs em paralelo. A verificação continua mais cara no dbt (uma chamada a mais), e a memória máxima é 3,7 vezes a da pandas.
- As verificações deram o mesmo resultado nas duas formas: avisos `contas_obrigatorias_geral` 7, `roe_plausivel` 50, `liquidez_plausivel` 147 e `margem_plausivel` 226.

### Consultas sem o E2 (SC-006)

200 pedidos seguidos de `GET /v1/empresas/{codigo}/indicadores?inicio=2015&fim=2024`, alternando as 5 empresas da SC-002, com o E2 desligado e a base real de 16 anos.

| Forma | Mediana | p95 | p99 | Máximo |
|---|---|---|---|---|
| pandas (8009) | 6,9 ms | **8,2 ms** | 10,5 ms | 82 ms |
| dbt (8010) | 8,6 ms | **11,1 ms** | 13,2 ms | 85 ms |

Meta: p95 abaixo de 500 ms. O máximo é o primeiro pedido.

### Carga inalterada (SC-005)

Ver a execução real, acima: 7,7 s a 7,9 s nas duas formas, com o download condicional (meta < 10 s).

### Clone limpo à primeira resposta (SC-010)

`git clone` do branch, `uv sync`, `uv run indicadores-cvm --base-exemplo` numa pasta de dados vazia, e pedidos até a primeira resposta 200 de `/v1/empresas/9512/indicadores`: **13,1 s** (meta < 5 min). A carga das fixtures levou 8,4 s de transformação. Ressalva: o clone foi do repositório local e o cache do `uv` já tinha os pacotes. Numa máquina nova, o download das dependências (o dbt é a maior) entra na conta, e isso não foi medido.
