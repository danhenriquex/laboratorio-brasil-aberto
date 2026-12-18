# Ficha da fonte: normas.leg.br (Senado Federal e Câmara dos Deputados)

- **Domínio:** estado
- **Documentação oficial:** não encontrada para a API. A aplicação web está em https://normas.leg.br/ e cita o canal de dados abertos do Senado (`legis.senado.leg.br/dadosabertos`). As rotas abaixo foram descobertas no código da própria aplicação web e confirmadas por chamadas.
- **Última verificação:** 2026-12-16 (sondagem do E10: `specs/012-normas-transito/research.md`, R3 e R4, e `specs/012-normas-transito/sondagem-2026-12-16/`)
- **Acesso:** moderado

Graus de verificação: **[confirmado]** (documento oficial ou observação direta do endpoint oficial), **[parcial]** (indício ou documento incompleto) ou **[não verificado]**.

> **Dado pessoal no documento.** O HTML da compilação é gerado a partir de um documento Word. O `<head>` traz as propriedades do documento (`<o:DocumentProperties>`), com o nome de quem o preparou. O laboratório lê só o `<body>` e nunca versiona, registra ou cita essas propriedades.

## Checklist de discovery

| Pergunta | Resposta | Verificação |
|---|---|---|
| Existe API pública? | Sim, em `https://normas.leg.br/api/public/`. É a API que a aplicação web usa (Angular, versão 2.8.0, configuração `publicApiUrl: "/api/public/"`). | [confirmado] chamadas em 2026-12-16 |
| Há documentação oficial? | Não encontrada: `/api/public/`, `/api/public/v3/api-docs`, `/api/v3/api-docs` e `/api/public/swagger-ui.html` respondem 404. As rotas vêm do código da aplicação web. | [confirmado] ausência nos endereços testados; existência em outro lugar [não verificado] |
| Exige cadastro, token ou chave? | Não. Responde ao User-Agent identificado `laboratorio-brasil-aberto/0.1`, sem cookie nem desafio. `robots.txt`: `User-agent: *` / `Allow: /`. | [confirmado] |
| Limites de requisição? | Não informados. Nenhum 429 nas cerca de 15 chamadas da sondagem. | [não verificado] |
| Paginação e filtros? | Não se aplica: a norma é pedida pela URN. | [confirmado] |
| Frequência de atualização? | Não informada. Os metadados de 2026-12-16 trazem `sdDatePublished` 2026-10-02. No Senado, a "Compilação Monovigente na CD" tem `dataAtualizacao` 2026-09-22. A compilação cita as mesmas leis recentes que a do Planalto (até a Lei nº 15.153/2025). | datas [confirmado]; frequência [não verificado] |
| Existe histórico de dados? | Sim, em parte: `encoding` lista o texto original (`Original`, DOU de 24/09/1997), a retificação (`Intermediate`, 25/09/1997) e a compilação vigente (`Current`, `CompilacaoMonoVigenteNaCD`). Não há texto do CTB numa data passada. | [confirmado] |
| Formatos disponíveis? | Metadados em JSON-LD (schema.org, `@type: Legislation`). Textos em HTML UTF-8 gerado pelo Aspose.Words. | [confirmado] |
| Licença e termos de uso? | `license` e `sdLicense`: `https://creativecommons.org/licenses/by/4.0/` (CC BY 4.0), declaradas nos metadados da norma e de cada versão do texto. | [confirmado] metadados |
| Como as entidades são identificadas? | Norma pela URN LexML (`urn:lex:br:federal:lei:1997-09-23;9503`), com `sameAs` para a página do LexML e para o Senado (`DetalhaSigen.action?id=551379`). Cada versão do texto tem um UUID no `contentUrl`, que muda quando a compilação é atualizada. Os dispositivos **não** têm identificador no HTML: são reconhecidos pelo rótulo. | [confirmado] |
| Dados completos ou apenas amostra? | Completo: a compilação vigente traz a lei inteira: 2.709 parágrafos, do art. 1º ao art. 341 (381 começos de artigo, contando os com letra), e os anexos. | [confirmado] |
| Comportamento em indisponibilidade? | Não documentado. Observado: erros em JSON do Spring (`{"timestamp", "status", "error", "path"}`); 400 sem `tipo_documento`; 404 em `/api/binario/…`. A compilação não tem `ETag` nem `Last-Modified`. | [confirmado] observação |
| O dado identifica uma pessoa? | O texto da lei, não. As propriedades do documento Word no `<head>`, sim (nome de quem preparou o arquivo): **nunca ler**. | [confirmado] |

## Resultado do teste de conectividade
- **Data e hora:** 2026-12-16, 12:13 UTC (sondagem) e 13:10 UTC (geração do extrato das fixtures)
- **Status HTTP e latência:**

  | Recurso | Endereço | Status | Tamanho | Tempo |
  |---|---|---|---|---|
  | Metadados completos | `GET /api/public/normas?urn=urn:lex:br:federal:lei:1997-09-23;9503&tipo_documento=maior-detalhe` | 200 | 7,9 KB | 0,56 s |
  | Metadados sem `tipo_documento` | `GET /api/public/normas?urn=…` | 400 | | 0,60 s |
  | Metadados resumidos | `GET /api/public/metadados/simples?urn=…` | 200 | 513 B | |
  | Compilação vigente | `GET /api/public/binario/1bc08fd5-cf68-4863-a4f6-dfd07874aad1/texto` | 200 (`text/html`) | 801.280 B | 0,81 s |
  | Mesmo binário pelo `contentUrl` | `GET /api/binario/1bc08fd5-…/texto` | 404 | | |

- **Observações:**
  - O `contentUrl` dos metadados aponta para `/api/binario/…`, que responde 404. O caminho que funciona é `/api/public/binario/…`, o mesmo que a aplicação web usa.
  - `sha256` da compilação em 2026-12-16: `56c01cacd7a6ea46d242b31ba7c672d70efa09339220727f6fe063ff458b1df5`.

## Estrutura da compilação vigente

- **Parágrafos:** um `<p>` por dispositivo, com o texto em `<span>`. Os rótulos são `Art. 176.`, `Art. 1º`, `Art. 312-A.`, `Parágrafo único.`, `§ 1º`, `§ 1º-A.`, `I -` (às vezes `I –`), `a)`, `1 -` e `1.` (itens).
- **Títulos:** `CAPÍTULO XV` e `Seção II` vêm em parágrafo próprio, seguidos do nome, às vezes em `<h1>`/`<h2>`. Não há títulos ("TÍTULO") no CTB.
- **Sanções:** linhas próprias depois dos incisos: `Infração - …`, `Penalidade - …`, `Medida administrativa - …`, `Penas - …`.
- **Fora dos dispositivos:**
  - cabeçalho até "Faço saber…";
  - anotações de capítulo ("(Capítulo acrescido pela …)");
  - depois do art. 341, "Brasília, …", as assinaturas e os anexos.
- **Sem redação antiga:** nenhum `<s>`, `<strike>` ou `line-through`. É uma compilação "monovigente".
- **Anotações:** 693, entre parênteses, quase sempre dentro de link para a norma no portal da Câmara (`www2.camara.leg.br/legin/…`). Detalhes:
  - uma anotação pode vir partida em vários links (a medida provisória e a lei de conversão);
  - as 71 `(VETADO)` simples vêm sem link;
  - as formas mais comuns são "Parágrafo acrescido pela …" (194), "Inciso acrescido pela …" (75), "VETADO" (71), "Inciso com redação dada pela …" (56), "“Caput” do artigo com redação dada pela …" (47) e "Revogado pela …" (28);
  - muitas trazem "publicada no DOU de …, em vigor …".
- **Terminologia:** "sinistro" no lugar de "acidente" desde a Lei nº 14.599/2023 (34 ocorrências).

### Conferência com o Planalto (2026-12-17 e 2026-12-18, confirmado em 47 dispositivos)

Numa amostra conferida pelo usuário no Planalto (arts. 124, 148-A, 176, 244, 260, 312 e 312-A) e nos 40 dispositivos
da lista de conferência (comparados com o PDF da página do Planalto), estrutura, estados e alterações batem. A
compilação tem erros de grafia que o Planalto não tem (art. 176, I: "vitima"; art. 176, V: "Prestar"; art. 125, I:
"no e de" por "no caso de"; art. 269, caput: "agentes." por "agentes,"; art. 269, I e art. 302, caput: "veiculo"), e às vezes anota menos que o Planalto (art. 244: "Infração" e "Penalidade" do inciso V sem a anotação
da Lei nº 14.071/2020). O serviço reproduz a fonte sem corrigir. Detalhes em
`specs/012-normas-transito/verificacao-real-2026-12-17.md`.

## Decisão
- **Consumir por API, baixar arquivos ou ingerir de forma agendada?** API, sob demanda. Ciclo: metadados → UUID da versão vigente → binário. A cópia fica guardada em disco e só é baixada de novo quando o UUID muda (research R6).
- **Limitações e riscos:**
  - API sem documentação: as rotas podem mudar sem aviso;
  - o `contentUrl` diverge do caminho público;
  - sem `ETag`;
  - frequência de atualização desconhecida;
  - nomes de pessoa nas propriedades do documento.
- **Próximo passo:** fonte principal do serviço do E10 (`experiments/python/normas-transito/`).
