# Sondagem do portal de dados abertos da CVM (2026-12-15)

Chamadas reais feitas no plano do E9, sem autenticação. Os arquivos baixados (cerca de 37 MB compactados) **não** foram versionados aqui: os recortes usados nos testes são gerados na implementação a partir deles e ficam em `contracts/indicadores-cvm/fixtures-cvm/`, com o script que os gera. Esta página registra o que foi observado.

## Chamadas

| Recurso | Status | Tamanho | Tempo | `last-modified` |
|---|---|---|---|---|
| `dados/CIA_ABERTA/DOC/DFP/DADOS/` (listagem) | 200 | — | — | — |
| `DFP/DADOS/dfp_cia_aberta_2024.zip` | 200 | 13.397.584 B | 1,3 s | 2026-12-13 10:27:24 GMT |
| `DFP/DADOS/dfp_cia_aberta_2023.zip` | 200 | 13.563.558 B | 1,3 s | — |
| `DFP/DADOS/dfp_cia_aberta_2011.zip` | 200 | 9.225.478 B | 1,0 s | — |
| `DFP/DADOS/dfp_cia_aberta_2026.zip` | 200 | 243.348 B | 0,6 s | — |
| `DFP/META/meta_dfp_cia_aberta_txt.zip` (dicionário) | 200 | 6.794 B | 0,6 s | 2026-12-13 10:38:44 GMT |
| `CAD/DADOS/cad_cia_aberta.csv` (cadastro) | 200 | 1.496.685 B | 0,8 s | 2026-12-15 04:15:18 GMT |
| `api/3/action/package_show?id=cia_aberta-doc-dfp` | 200 | — | — | — |
| `api/3/action/package_show?id=cia_aberta-cad` | 200 | — | — | — |
| SGS `bcdata.sgs.4390` (2024) | 200 | 12 obs. | 0,3 s | — |
| SGS `bcdata.sgs.13522` (2024) | 200 | 12 obs. | 0,4 s | — |

Todas as respostas trazem `etag` e `last-modified`. Os zips de 2020 a 2026 foram regravados entre 2024-12 e 2026-12-13 (listagem), o que confirma que a CVM regera arquivos de anos passados.

## Catálogo oficial (CKAN do portal)

- **DFP**: "Cias Abertas: Documentos: Formulário de Demonstrações Financeiras Padronizadas (DFP)". Licença **ODbL** (`odc-odbl`). Periodicidade de atualização: **semanal**. Base legal citada: Resolução CVM nº 80/22, art. 22, inciso IV, e art. 30. A descrição diz que o conjunto traz as demonstrações "entregues nos últimos cinco anos", e a lista de recursos do catálogo começa em 2021, mas a pasta pública tem arquivos de 2010 a 2026 **[parcial: os arquivos existem; o compromisso da CVM com os anos antigos não está escrito]**.
- **Cadastro**: "Cias Abertas: Informação Cadastral". Licença ODbL. Periodicidade: **diária**, com os dados do último dia útil.

## Formato do DFP

- Um zip por ano, com o índice `dfp_cia_aberta_<ano>.csv` e um CSV por demonstração e tipo (`BPA`, `BPP`, `DRE`, `DRA`, `DFC_MD`, `DFC_MI`, `DMPL`, `DVA`, cada um `_con` e `_ind`), mais `composicao_capital` e `parecer`. Descompactado, 2024 tem **298 MB**.
- CSV em **ISO-8859-1**, separador `;`, fim de linha CRLF, com cabeçalho.
- O "ano" do arquivo é o ano do fim do exercício (`DT_REFER`): o arquivo de 2026 já tem 9 documentos de exercícios terminados em março e junho de 2026.
- Colunas do índice: `CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;CATEG_DOC;ID_DOC;DT_RECEB;LINK_DOC`.
- Colunas das demonstrações: `CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;GRUPO_DFP;MOEDA;ESCALA_MOEDA;ORDEM_EXERC;[DT_INI_EXERC;]DT_FIM_EXERC;CD_CONTA;DS_CONTA;VL_CONTA;ST_CONTA_FIXA` (`DT_INI_EXERC` só na DRE e nas de fluxo). O formato de 2011 é **idêntico** ao de 2024.
- `VL_CONTA` é texto decimal com 10 casas (`490829000.0000000000`).

## Números de 2024

- Índice: **873** documentos de 734 empresas. Versões: 710 na 1, 139 na 2, 22 na 3, 2 na 4. **139 empresas** aparecem mais de uma vez no índice (uma linha por versão).
- Demonstrações: **só a versão mais recente** de cada empresa. Nas 467 empresas da DRE consolidada, a versão no arquivo é a maior do índice em 467 de 467.
- `MOEDA`: sempre `REAL`. `ESCALA_MOEDA`: `MIL` (98%) e `UNIDADE` (2%).
- `ORDEM_EXERC`: `ÚLTIMO` (o ano do documento) e `PENÚLTIMO` (o comparativo do ano anterior), meio a meio.
- Consolidadas: 467 empresas. Individuais: 704. Muitas só publicam a individual.
- **Linhas idênticas repetidas**: 128 chaves repetidas na DRE consolidada (2 empresas, por exemplo CPX Distribuidora), todas com o mesmo valor.
- Fim de exercício fora de 31/12: 12 documentos (março, junho e fevereiro).
- BPA, BPP e DRE (consolidadas e individuais) de 2024 somam **502.909 linhas**, lidas em 0,15 s.

## Reapresentações pelo comparativo

O `PENÚLTIMO` do DFP 2024 comparado com o `ÚLTIMO` do DFP 2023, para as contas 1, 2.03, 3.01 e 3.11 nas consolidadas:

| Demonstração | Pares comparados | Valores diferentes | Escala diferente |
|---|---|---|---|
| DRE | 893 | 52 | 4 |
| BPP | 450 | 21 | 2 |
| BPA | 450 | 31 | 2 |

Cerca de 5% dos números de um ano mudam no comparativo do ano seguinte, parte por troca de escala (milhares para reais) e parte por reapresentação.

## Plano de contas

| Conta | Descrição mais comum (2024, consolidadas) | Outras descrições |
|---|---|---|
| 3.01 | Receita de Venda de Bens e/ou Serviços (450) | Receitas de Intermediação Financeira (17), Receitas das Atividades Seguradoras/Resseguradoras (2) |
| 1.01 | Ativo Circulante (452) | Caixa e Equivalentes de Caixa (17, bancos) |
| 2.03 | Patrimônio Líquido Consolidado (452) | Provisões (10), Passivos Financeiros ao Custo Amortizado (7) |
| 3.11 | Lucro/Prejuízo Consolidado do Período (450) | Lucro ou Prejuízo Líquido Consolidado do Período (10) |
| 3.11.01 | Atribuído a Sócios da Empresa Controladora (450) | — |
| 2.01.04 e 2.02.01 | Empréstimos e Financiamentos (451) | Depósitos (10, bancos) |
| 1.01.01 e 1.01.02 | Caixa e Equivalentes / Aplicações Financeiras (453) | Aplicações de Liquidez (10) |
| 2.03.09 | Participação dos Acionistas Não Controladores | — |

Bancos e seguradoras usam outro plano: o mesmo código significa outra coisa (2.03 é "Provisões" num banco). Uma holding de seguros (Porto Seguro) usa o plano geral.

Valores conferidos (DFP 2024 consolidado, em milhares de reais): Petrobras, receita 490.829.000 e lucro dos controladores 36.606.000; WEG, receita 37.986.941; Magazine Luiza, receita 38.038.068.

## Cadastro

`cad_cia_aberta.csv` tem 47 colunas. Além de CNPJ, nomes, `CD_CVM`, situação, setor e categoria, traz **o nome, o endereço, o telefone e o e-mail do responsável** pela empresa (`RESP`, `*_RESP`). São dados de pessoa física: o serviço lê só as colunas de uma lista permitida (Constituição VII).

O arquivo `parecer` do DFP traz o texto dos pareceres dos auditores, que pode ter nomes de pessoas. Não é lido.

## Selic e IPCA (SGS, para o E2)

- Série **4390** ("Selic acumulada no mês", % a.m., mensal): 12 valores em 2024, com 2 casas. Composta, dá **10,888%** no ano.
- Série **13522** (IPCA acumulado em 12 meses): **4,83%** em dez/2024.

## Prova das ferramentas de transformação

- `dbt-core` 1.12.8 com `dbt-duckdb` 1.12.0 instalam e rodam no Python 3.15.3, embora os classificadores do PyPI parem no 3.14 **[parcial]**. O dbt avisa que "dbt v2 is available, and is the default for new installations".
- Um modelo que lê o CSV da DRE com `read_csv(..., encoding='latin-1', all_varchar=true)` roda em 2,2 s, com acentos corretos e `DECIMAL(38,10)` exato (receita da Petrobras: 490.829.000.000,00 reais).
- Rodando o dbt **no mesmo processo** (`dbtRunner`), a conexão do `dbt-duckdb` fica aberta, e abrir o mesmo arquivo como só leitura falha com "Can't open a connection to same database file with a different configuration". Em **subprocesso**, funciona.
