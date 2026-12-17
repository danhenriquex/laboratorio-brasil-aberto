# Ficha da fonte: Senado Federal — dados abertos de legislação

- **Domínio:** estado
- **Documentação oficial:** https://legis.senado.leg.br/dadosabertos/v3/api-docs (OpenAPI da API "Dados Abertos Legislativos do Senado Federal e Congresso Nacional", versão 4.1.3.120) e https://www12.senado.leg.br/dados-abertos
- **Última verificação:** 2026-12-16 (sondagem do E10: `specs/012-normas-transito/research.md`, R3 e R5)
- **Acesso:** facil

Graus de verificação: **[confirmado]** (documento oficial ou observação direta), **[parcial]** ou **[não verificado]**.

## Checklist de discovery

| Pergunta | Resposta | Verificação |
|---|---|---|
| Existe API pública? | Sim. Os caminhos de legislação são `/dadosabertos/legislacao/lista`, `/legislacao/{codigo}`, `/legislacao/{tipo}/{numdata}/{anoseq}`, `/legislacao/urn`, `/legislacao/tiposdeclaracao/detalhe`, `/legislacao/tiposVide`, `/legislacao/tiposPublicacao`, `/legislacao/tiposNorma`, `/legislacao/termos` e `/legislacao/classes`. | [confirmado] OpenAPI e chamadas |
| Há documentação oficial? | Sim: o OpenAPI em `/dadosabertos/v3/api-docs`. | [confirmado] |
| Exige cadastro, token ou chave? | Não: "API de acesso público, sem necessidade de autenticação". Respondeu ao User-Agent `laboratorio-brasil-aberto/0.1`, sem desafio. | [confirmado] documentação e sondagem |
| Limites de requisição? | "Mais de 10 requisições por segundo estão sujeitas a receber o erro HTTP 429". `robots.txt` responde 403. | [confirmado] documentação |
| Paginação e filtros? | `lista` filtra por tipo, número e ano: `?tipo=LEI&numero=9503&ano=1997` devolve o código 551379. | [confirmado] |
| Frequência de atualização? | Não informada. A "Compilação Monovigente na CD" do CTB tem `dataAtualizacao` 2026-09-22. | [confirmado] campo; frequência [não verificado] |
| Existe histórico de dados? | Sim, as publicações do CTB: original e retificação no DOU, com links, e a compilação da Câmara como binário Word. | [confirmado] |
| Formatos disponíveis? | XML por padrão. JSON pelo cabeçalho `Accept: application/json` ou pelo sufixo `.json`. CSV em alguns recursos. `/legislacao/551379` tem 315 KB em XML e 240 KB em JSON. | [confirmado] |
| Licença e termos de uso? | O OpenAPI não declara licença nem termos (`license` e `termsOfService` vazios). | [não verificado] |
| Como as entidades são identificadas? | Código numérico do documento (CTB = 551379); `identificacao` traz a URN e o `urlDocumento` no normas.leg.br. | [confirmado] |
| Dados completos ou apenas amostra? | Completos para o que a API cobre: metadados, publicações e "vides". O texto compilado só vem como binário Word. | [confirmado] |
| Comportamento em indisponibilidade? | Não documentado. | [não verificado] |
| O dado identifica uma pessoa? | Não nos metadados e "vides" de normas observados. | [confirmado] |

## As "vides" do CTB

`/dadosabertos/legislacao/551379` traz 78 "vides", cada uma com:
- `nomeNormaPosterior`, `codnormaposterior`, `datAssinatura` e `datapub`;
- `comentario`, o tipo de declaração;
- a publicação oficial (`nomePub`, `edicao`, `pagina`, `coluna`, `urlPubOficial`);
- `itens.item[]`, com `dispositivo` (por exemplo, `Art. 176, caput `) e `comentario` (por exemplo, `Alteração`).

| Tipo (`comentario`) | Quantidade |
|---|---|
| Declaração de Alteração Permanente | 54 |
| Declaração de Alteração Provisória (medidas provisórias) | 12 |
| Declaração de Constitucionalidade | 6 |
| Declaração de Legislação Correlata | 4 |
| Declaração de Regulamentação | 2 |

Exemplo: Lei nº 14.599, de 19/06/2023, `datapub` 20/06/2023, `Art. 176, caput` / `Alteração`.

As "vides" trazem a data de publicação da norma alteradora, mas **não a data de vigência**.

## Resultado do teste de conectividade
- **Data e hora:** 2026-12-16, entre 11:40 e 12:10 UTC, com o User-Agent `laboratorio-brasil-aberto/0.1`.
- **Status HTTP e latência:**
  - `GET /dadosabertos/legislacao/lista?tipo=LEI&numero=9503&ano=1997` → 200;
  - `GET /dadosabertos/legislacao/551379` → 200 (XML, 315 KB);
  - `GET /dadosabertos/legislacao/551379.json` → 200 (JSON, 240 KB);
  - `GET /dadosabertos/v3/api-docs` → 200.
- **Observações:** o campo de data das "vides" é `datapub`, no formato `dd/mm/aaaa`.

## Decisão
- **Consumir por API, baixar arquivos ou ingerir de forma agendada?** Não no serviço do E10. As "vides" servem para conferir à mão as listas de alterações (SC-001), porque não trazem a vigência e somariam uma segunda fonte em tempo de consulta (research R5).
- **Limitações e riscos:**
  - sem licença declarada;
  - limite de 10 requisições por segundo;
  - texto compilado só em Word.
- **Próximo passo:** usar na verificação real do E10 (`specs/012-normas-transito/verificacao-real-*.md`).
