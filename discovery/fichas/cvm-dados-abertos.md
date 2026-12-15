# Ficha da fonte: CVM — Portal de Dados Abertos (companhias abertas)

- **Domínio:** economia
- **Documentação oficial:** https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp (conjunto DFP) e https://dados.cvm.gov.br/dataset/cia_aberta-cad (cadastro)
- **Última verificação:** 2026-12-15 (sondagem e execução real do E9)
- **Acesso:** moderado (arquivos grandes e irregulares; sem autenticação)

Marque cada campo com o grau de verificação: **[confirmado]** (documentação oficial ou observação direta dos arquivos oficiais), **[parcial]** (indício incompleto) ou **[não verificado]**.

> Sondagem de 2026-12-15 no plano do E9: `specs/010-indicadores-cvm/sondagem-2026-12-15/README.md`. A página do catálogo foi lida pela API do CKAN do próprio portal (`/api/3/action/package_show`).

## Checklist de discovery

| Pergunta | Resposta | Verificação |
|---|---|---|
| Existe API pública? | Não para os dados: são **arquivos** numa pasta pública (`https://dados.cvm.gov.br/dados/CIA_ABERTA/`). O catálogo tem a API do CKAN (metadados). O plano de dados abertos 2026-2028 da CVM prevê uma API pública, sem detalhes. | arquivos [confirmado]; API futura [não verificado] |
| Há documentação oficial? | Sim: a página de cada conjunto e o dicionário de dados (`DFP/META/meta_dfp_cia_aberta_txt.zip`, um texto por demonstração). | [confirmado] |
| Exige cadastro, token ou chave? | Não. | [confirmado] sondagem |
| Limites de requisição? | Não documentados. Nenhuma recusa em 9 downloads seguidos na sondagem, nem em 4 cargas de 16 anos e várias cargas condicionais na execução real (2026-12-15). O servidor de documentos entregues (`rad.cvm.gov.br`, o link de cada documento) é outro: respondeu "serviço indisponível" ou fechou a conexão em vários downloads seguidos. | portal [não verificado, sem recusa observada]; RAD instável [confirmado] |
| Paginação e filtros? | Não há: um zip por ano (`DFP/DADOS/dfp_cia_aberta_{ano}.zip`) e um CSV do cadastro. Todas as respostas trazem `etag` e `last-modified`, e o servidor responde **304** sem corpo a `If-None-Match` e a `If-Modified-Since` (cerca de 0,4 s). | [confirmado] |
| Frequência de atualização? | DFP **semanal**; cadastro **diária**, com os dados do último dia útil (campos do catálogo). Os zips de anos passados são **regravados**: os de 2020 a 2026 tinham datas entre 2024-12 e 2026-12-13. | [confirmado] |
| Existe histórico de dados? | Zips de **2010 a 2026**. O catálogo descreve "as demonstrações financeiras entregues nos últimos cinco anos" e lista recursos a partir de 2021. O formato de 2011 é idêntico ao de 2024. | arquivos [confirmado]; compromisso com os anos antes de 2021 [parcial] |
| Formatos disponíveis? | CSV dentro de zip, **ISO-8859-1**, separador `;`, fim de linha CRLF, com cabeçalho. `VL_CONTA` é texto decimal com 10 casas. **Aspas não delimitam campos:** nenhum campo dos arquivos de 2010 a 2025 nem do cadastro traz `;`, e há aspas soltas no texto (219 linhas de `DS_CONTA`, como `"Senior Notes" Reestruturados` em 2018). O arquivo tem de ser lido sem tratamento de aspas. | [confirmado] |
| Licença e termos de uso? | **Open Database License (ODbL)** nos dois conjuntos. Base legal do DFP: Resolução CVM nº 80/22, art. 22, IV, e art. 30. | [confirmado] catálogo |
| Como as entidades são identificadas? | Empresa por `CD_CVM` (texto de 6 dígitos com zeros) e `CNPJ_CIA` (com pontuação). Documento por `ID_DOC` e `VERSAO`. Conta por `CD_CONTA` (por exemplo `3.01`). Ano = ano de `DT_REFER` (fim do exercício). | [confirmado] |
| Dados completos ou apenas amostra? | Completos, mas **só a versão mais recente** de cada documento fica nas demonstrações (em 2024, 873 linhas no índice para 734 empresas, e uma versão por empresa nas demonstrações). Cerca de 5% dos números de um ano mudam no comparativo do ano seguinte (reapresentação). | [confirmado] |
| Comportamento em indisponibilidade? | O portal de dados abertos não ficou fora em nenhum momento das cargas reais. Um ano sem arquivo deve responder 404 (não testado contra o real). O RAD (documentos entregues) falhou de forma intermitente. | portal [não verificado]; RAD [confirmado] |
| O dado identifica uma pessoa? | As demonstrações, não. O **cadastro** traz nome, endereço, telefone e e-mail do **responsável** pela empresa (`RESP`, `*_RESP`), e o arquivo `parecer` do DFP traz o texto dos pareceres, que pode ter nomes. O E9 lê do cadastro só uma lista de colunas permitidas e não lê o parecer. | [confirmado] |

## Formato observado (DFP 2024)

- 19 membros no zip: o índice, `BPA`, `BPP`, `DRE`, `DRA`, `DFC_MD`, `DFC_MI`, `DMPL`, `DVA` (cada um `_con` e `_ind`), `composicao_capital` e `parecer`; **298 MB** descompactados para 13 MB compactados.
- `MOEDA` sempre `REAL`; `ESCALA_MOEDA` `MIL` (98%) ou `UNIDADE`.
- `ORDEM_EXERC` `ÚLTIMO` (o ano) e `PENÚLTIMO` (o comparativo).
- Linhas idênticas repetidas em 2 empresas da DRE consolidada.
- 12 documentos com exercício fora de 31/12 (março, junho, fevereiro).
- **Bancos e seguradoras usam outro plano de contas:** o mesmo código significa outra coisa (2.03 é "Provisões" num banco). Holdings de seguros podem usar o plano geral.

## Execução real do E9 (2026-12-15)

Cargas de 2010 a 2025 com as duas formas de transformar, registradas em `specs/010-indicadores-cvm/verificacao-real-2026-12-15.md`:

- **Volume:** 10.837 documentos em 16 anos (de 625 a 766 por ano). 2.430 deles (22%) estão numa versão maior que 1, ou seja, foram reapresentados. Download dos 16 zips em cerca de 23 s.
- **Escala:** 939 documentos em `UNIDADE`, e o resto em `MIL`.
- **Formato:** 361 documentos de instituições financeiras e 1 em outro plano; nenhuma seguradora saiu do plano geral nesses anos.
- **Conta repetida com valores diferentes no mesmo documento:** 3 documentos em 2023 e 1 em 2025.
- **Valores contra o documento entregue:** o link do RAD baixa um zip com o XML estruturado da DFP (`DadosDFP/Formulario/DfConsolidadas` e `DfIndividuais`, valores na escala do documento), o PDF e uma planilha. Receita (3.01), lucro (3.11) e patrimônio (2.03) de 5 empresas em 3 anos: 45 de 45 iguais aos arquivos de dados abertos.
- **Dados pessoais:** os 7.051 valores reais das colunas do responsável foram procurados em todo o repositório, sem nenhuma ocorrência como dado. O XML do documento entregue também tem um bloco do responsável, vazio nos documentos lidos, e não deve ser lido.

## Resultado do teste de conectividade
- Data e hora: 2026-12-15, cerca de 13:30 a 14:00 UTC.
- Status HTTP e latência: 200 em todos; zip de 13 MB em 1,3 s; cadastro (1,5 MB) em 0,8 s; catálogo (CKAN) 200.
- Observações: `content-type` `application/zip` nos zips e `application/octet-stream` no CSV do cadastro.

## Decisão
- **Baixar arquivos** e carregar numa base local, a pedido do operador, verificando `etag`/SHA-256 para não reprocessar o que não mudou (E9, research R5 e R6).
- Limitações e riscos: versões antigas somem; reapresentações aparecem só no comparativo do ano seguinte; plano de contas diferente nas financeiras; dados pessoais no cadastro.
- Feito: execução real do E9 (2026-12-15), com as cargas de 2010 a 2025, o pedido condicional e a conferência de valores contra os documentos entregues ([RESULTS](../../specs/010-indicadores-cvm/RESULTS.md)). Pendências: prazo de entrega da DFP **[não verificado]**; limites de requisição **[não verificado]**; anos antes de 2021 **[parcial]**.
