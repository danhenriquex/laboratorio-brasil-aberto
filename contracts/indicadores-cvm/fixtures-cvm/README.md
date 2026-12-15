# Fixtures do E9

Recortes reais dos arquivos do portal de dados abertos da CVM, gerados em 2026-12-15 por [gerar_fixtures.py](gerar_fixtures.py) a partir dos originais. A URL, o `last-modified` e o SHA-256 de cada original e de cada recorte estão em [origem.json](origem.json). Para gerar de novo:

```sh
uv run --project experiments/python/indicadores-cvm \
    python contracts/indicadores-cvm/fixtures-cvm/gerar_fixtures.py /caminho/para/os/originais
```

**Licença:** os dados são da CVM, sob a Open Database License (ODbL). Estes recortes são uma base derivada e seguem a mesma licença, com atribuição à CVM (Portal de Dados Abertos, conjuntos "Cias Abertas: Documentos: Formulário de Demonstrações Financeiras Padronizadas (DFP)" e "Cias Abertas: Informação Cadastral").

## Recortes reais

`dfp_cia_aberta_2023.zip` e `dfp_cia_aberta_2024.zip` têm só os 7 membros lidos pelo serviço (o índice, `BPA`, `BPP` e `DRE`, consolidadas e individuais), com o mesmo cabeçalho, encoding (ISO-8859-1), separador (`;`) e fim de linha (CRLF) dos originais, e só estas empresas:

| Código | Empresa | Por quê |
|---|---|---|
| 009512 | Petrobras | geral, consolidada, com não controladores; duas versões no índice de 2023 |
| 005410 | WEG | geral, consolidada |
| 022470 | Magazine Luiza | geral, não controladores zero; busca por nome e pelo CNPJ `47.960.950/0001-21` |
| 001023 | Banco do Brasil | instituição financeira (outro plano de contas) |
| 016659 | Porto Seguro | holding de seguros que usa o plano geral |
| 027839 | CPX Distribuidora | linhas idênticas repetidas na DRE consolidada; só em 2024 (não tem DFP 2023 no recorte) |
| 024805 | Vivara | escala `UNIDADE` |
| 025496 | Jalles Machado | exercício terminado em 31 de março (`DT_REFER` 2023-03-31 e 2024-03-31); duas versões no índice de 2023 |
| 020478 | PDG Realty | patrimônio líquido negativo |
| 024066 | TCP Terminal de Contêineres de Paranaguá | só individual; registro `CANCELADA` no cadastro |
| 015539 | Neoenergia | versões 1 e 2 no índice de 2024 (as demonstrações só têm a 2) |
| 020524 | Even Construtora e Incorporadora | reapresentação: a receita de 2023 é 2.973.650 mil no DFP 2023 e 1.789.941 mil no comparativo do DFP 2024 |

Outras observações dos dados reais, cobertas pelos recortes:

- **Nome no índice diferente do cadastro:** a Even é "EVEN CONSTRUTORA E INCORPORADORA S.A." no índice e "EVEN CONSTRUTORA E INCORPORADORA S/A" no cadastro; a busca por `incorporadora s.a.` só a encontra pelo nome do índice. O Banco do Brasil é "BCO BRASIL S.A." nos índices e "BANCO DO BRASIL S.A." no cadastro; a busca por `bco brasil` o encontra pelo nome anterior.
- **Cadastro com linha repetida:** a Petrobras tem duas linhas no cadastro com o mesmo `CD_CVM`.
- **Índice com uma linha por versão:** Petrobras e Jalles Machado (2023) e Neoenergia (2024).

## Cadastro

`cad_cia_aberta.csv` tem as linhas dessas empresas com as **47 colunas** do original, para testar a lista de colunas permitidas do leitor (research.md, R11). Os valores de endereço e contato da empresa, dos dados do responsável (pessoa física) e do auditor foram trocados por marcadores fixos (`RESPONSAVEL-SINTETICO`, `ENDERECO-SINTETICO`, `responsavel@exemplo.invalid`, `empresa@exemplo.invalid`, `0000-0000`, `AUDITOR-SINTETICO`). Nenhum dado pessoal real é versionado; uma verificação procurou os 85 valores reais dessas colunas nos recortes e não achou nenhum.

## Sintéticos (derivados do recorte de 2024)

| Arquivo | O que muda | Caso |
|---|---|---|
| `dfp_2024_conta_repetida_valores_diferentes.zip` | a WEG ganha uma segunda linha `3.01` `ÚLTIMO` na DRE consolidada, com valor `1.0000000000` | `fora_do_padrao`, `conta-repetida-com-valores-diferentes` |
| `dfp_2024_moeda_dolar.zip` | a Vivara com `MOEDA=DOLAR` em todas as demonstrações | `fora_do_padrao`, `moeda-diferente-do-real` |
| `dfp_2024_sem_demonstracoes.zip` | a Neoenergia só no índice | `fora_do_padrao`, `sem-demonstracoes` |
| `dfp_2024_corrompido.zip` | os primeiros 1000 bytes do recorte de 2024 | zip inválido na carga |
