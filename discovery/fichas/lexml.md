# Ficha da fonte: LexML — informação jurídica e legislativa

- **Domínio:** estado
- **Documentação oficial:**
  - https://projeto.lexml.gov.br/documentacao: Parte 2 (LexML URN) e Parte 3 (XML Schema), em PDF;
  - https://www.lexml.gov.br/ (portal).
- **Última verificação:** 2026-12-16 (sondagem do E10: `specs/012-normas-transito/research.md`, R3 e R7)
- **Acesso:** variavel

Graus de verificação: **[confirmado]** (documento oficial ou observação direta), **[parcial]** ou **[não verificado]**.

> **Desafio anti-robô na busca.** A busca SRU (`/busca/SRU`) devolveu uma página "Verificação de segurança" do Senado, com prova de trabalho. O laboratório não resolve nem contorna desafios. O próprio `robots.txt` do LexML proíbe `/busca/`.

## Checklist de discovery

| Pergunta | Resposta | Verificação |
|---|---|---|
| Existe API pública? | Há três interfaces: a busca SRU, a resolução de URN (`/urn/{urn}`) e o OAI-PMH (`/oai/lexml`). Resultados em 2026-12-16: SRU com desafio anti-robô; URN 200; OAI 503 em `verb=Identify`. | [confirmado] observação |
| Há documentação oficial? | Sim, para os padrões: a Parte 2 descreve a URN, e a Parte 3, o XML Schema e os identificadores de dispositivo. Não há guia de uso das interfaces. | [confirmado] |
| Exige cadastro, token ou chave? | Não. A busca exige passar por um desafio de navegador. | [confirmado] |
| Limites de requisição? | `robots.txt`: `Crawl-delay: 5`; `Disallow: /busca/`, `/doc/`, `/linker/`; `Allow: /urn`, `/sru`. | [confirmado] `robots.txt` |
| Paginação e filtros? | Na SRU, sim (CQL), mas ela não foi usável. | [não verificado] |
| Frequência de atualização? | Não informada. | [não verificado] |
| Existe histórico de dados? | A página da URN lista as publicações (original e retificação) e aponta para o texto do Planalto. | [confirmado] |
| Formatos disponíveis? | Página HTML da URN (64 KB no CTB) com título, data, apelido, ementa, URN, publicação no DOU (24/09/1997, p. 21201), retificação (25/09/1997) e link para o "Texto Atualizado Multivigente" do Planalto. A Parte 3 define um XML para os textos. Não foi achado o CTB nesse formato. | [confirmado] página; XML do CTB [não verificado] |
| Licença e termos de uso? | Não encontrados no portal. O normas.leg.br, que usa as mesmas URNs, declara CC BY 4.0 nos seus metadados. | [não verificado] |
| Como as entidades são identificadas? | Por URN: `urn:lex:br:federal:lei:1997-09-23;9503`. Os dispositivos são fragmentos depois de `!`, como `…;9503!art176_cpt_inc5`. Regras na tabela abaixo. | [confirmado] Partes 2 e 3 |
| Dados completos ou apenas amostra? | Catálogo de metadados de várias casas legislativas; o texto fica no órgão de origem. | [parcial] |
| Comportamento em indisponibilidade? | OAI-PMH 503; SRU com desafio. | [confirmado] observação |
| O dado identifica uma pessoa? | Não nos metadados de normas. | [confirmado] página da URN do CTB |

## Identificadores de dispositivo (padrão LexML)

Da Parte 3, Tabela 3, e da Parte 2, item 4.3.6 [confirmado]:

| Dispositivo | Id | Exemplo do padrão |
|---|---|---|
| Artigo | `artN` | Art. 5º → `art5` |
| Artigo com letra | `artN-M` (a letra vira número) | Art. 12-B → `art12-2` |
| Caput | `cpt` | caput do art. 5º → `art5_cpt` |
| Parágrafo | `parN` (parágrafo único = `par1`) | Art. 8-A, parágrafo único → `art8-1_par1` |
| Inciso | `incN` | inciso III do art. 8º → `art8_cpt_inc3`; inciso II do § 2º do art. 20 → `art20_par2_inc2` |
| Alínea | `aliN` (a letra vira número) | alínea "a" do inciso IX do parágrafo único do art. 3º-A-A → `art3-1-1_par1_inc9_ali1` |
| Item | `iteN` | item 1 da alínea "b" do inciso I do art. 39 → `art39_cpt_inc1_ali2_ite1` |
| Dispositivo genérico | `dpgN` | para dispositivos não previstos na Lei Complementar nº 95/1998 |

O serviço do E10 usa esse padrão nos `id` (research R7). As linhas de sanção do CTB (`Infração - …`, `Penalidade - …`, `Medida administrativa - …`, `Penas - …`) não estão na tabela e usam `dpgN`. Essa escolha é do laboratório [inferido].

## Resultado do teste de conectividade
- **Data e hora:** 2026-12-16, entre 11:40 e 13:30 UTC, com o User-Agent `laboratorio-brasil-aberto/0.1`.
- **Status HTTP e latência:**

  | Endereço | Resultado |
  |---|---|
  | `https://www.lexml.gov.br/busca/SRU?…` | página "Verificação de segurança" (desafio de prova de trabalho), sem dados |
  | `https://www.lexml.gov.br/urn/urn:lex:br:federal:lei:1997-09-23;9503` | 200, 64 KB, metadados do CTB |
  | `https://www.lexml.gov.br/oai/lexml?verb=Identify` | 503 |
  | `https://www.lexml.gov.br/robots.txt` | 200 |
  | `https://projeto.lexml.gov.br/documentacao/Parte-2-LexML-URN.pdf` | 200, 73 páginas |
  | `https://projeto.lexml.gov.br/documentacao/Parte-3-XML-Schema.pdf` | 200, 27 páginas |

- **Observações:** a página do desafio inclui o endereço IP de quem pede. Ele não foi registrado.

## Decisão
- **Consumir por API, baixar arquivos ou ingerir de forma agendada?** Não consumir pelo serviço. A URN do CTB vem dos metadados do normas.leg.br (`legislationIdentifier` e `sameAs` para a página do LexML), e os `id` dos dispositivos seguem o padrão LexML.
- **Limitações e riscos:**
  - a busca exige desafio de navegador e está proibida no `robots.txt`;
  - OAI fora do ar na sondagem;
  - termos de uso não encontrados.
- **Próximo passo:** reavaliar a interface `/sru` (liberada no `robots.txt`, diferente de `/busca/SRU`) se o RAG precisar buscar outras normas. Respeitar o `Crawl-delay: 5`.
