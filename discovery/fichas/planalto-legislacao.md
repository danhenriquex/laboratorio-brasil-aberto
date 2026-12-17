# Ficha da fonte: Planalto — legislação federal

- **Domínio:** estado
- **Documentação oficial:** https://www4.planalto.gov.br/legislacao (portal). Não há API nem documentação de acesso automatizado.
- **Última verificação:** 2026-12-16 (sondagem do E10: `specs/012-normas-transito/research.md`, R3)
- **Acesso:** restrito para clientes automatizados que se identificam

Graus de verificação: **[confirmado]** (documento oficial ou observação direta), **[parcial]** ou **[não verificado]**.

> **Bloqueio de cliente identificado.** O servidor encerra a conexão de clientes que se identificam, e o laboratório **não contorna** esse bloqueio (não finge ser navegador). Em consequência, o Planalto não é consultado pelo serviço do E10. Ele continua sendo a referência da conferência manual, feita por uma pessoa no navegador.

## Checklist de discovery

| Pergunta | Resposta | Verificação |
|---|---|---|
| Existe API pública? | Não. Os textos são páginas HTML, como `https://www.planalto.gov.br/ccivil_03/leis/l9503compilado.htm` (CTB compilado). | [confirmado] |
| Há documentação oficial? | Não para acesso automatizado. `robots.txt` responde 404. | [confirmado] |
| Exige cadastro, token ou chave? | Não exige cadastro, mas **recusa clientes automatizados que se identificam**. A conexão foi encerrada (erro 56 do curl) com o User-Agent padrão do curl e com o do laboratório. Respondeu 200 (790.341 bytes, ~1 s) só a um User-Agent de navegador, numa única sondagem do inventário. Pelo `http://`, não houve resposta em 60 s. | [confirmado] observação em 2026-12-16 |
| Limites de requisição? | Não informados. | [não verificado] |
| Paginação e filtros? | Não se aplica: uma página por norma. | [confirmado] |
| Frequência de atualização? | Não informada. A compilação de 2026-12-16 citava as mesmas leis recentes que a do normas.leg.br (até a Lei nº 15.153/2025). | [confirmado] comparação; frequência [não verificado] |
| Existe histórico de dados? | A página compilada mantém algumas redações antigas riscadas (5 `<strike>` e 39 `<s>` no CTB). Há página separada com o texto original. Não há versões datadas. | [confirmado] |
| Formatos disponíveis? | HTML do Microsoft FrontPage 6.0, em latin-1, com quebras CRLF e sem `charset` declarado. Parágrafos `<p ALIGN="JUSTIFY">` com `<font>` e `<span>`. Ordinais em sobrescrito (`§ 1 o`). | [confirmado] |
| Licença e termos de uso? | Termos não encontrados. Textos de lei não são objeto de proteção como direitos autorais: Lei nº 9.610/1998, art. 8º, IV ("os textos de tratados ou convenções, leis, decretos, regulamentos, decisões judiciais e demais atos oficiais"). Texto conferido na compilação vigente da Lei 9.610 no normas.leg.br em 2026-12-16, porque o Planalto recusa o cliente identificado. | lei [confirmado]; termos do portal [não verificado] |
| Como as entidades são identificadas? | Pelo endereço da página (`l9503compilado.htm`). Os dispositivos não têm `id` nem âncora estáveis. As anotações apontam para a lei alteradora (`../_Ato2023-2026/2023/Lei/L14599.htm#art1`). | [confirmado] |
| Dados completos ou apenas amostra? | Completo. | [confirmado] |
| Comportamento em indisponibilidade? | Não documentado. Observado: conexão encerrada para clientes identificados e tempo esgotado pelo `http://`. | [confirmado] observação |
| O dado identifica uma pessoa? | Não no texto da lei, salvo as assinaturas no fim (autoridades públicas), que o laboratório não usa. | [confirmado] |

## Resultado do teste de conectividade
- **Data e hora:** 2026-12-16, entre 11:40 e 12:00 UTC.
- **Status HTTP e latência:**

  | Cliente | Resultado |
  |---|---|
  | curl, User-Agent padrão, `https://` | conexão encerrada (erro 56) |
  | User-Agent `laboratorio-brasil-aberto/0.1`, `https://` | conexão encerrada (erro 56) |
  | `http://` | sem resposta em 60 s |
  | User-Agent de navegador (uma vez, no inventário) | 200, 790.341 bytes, ~1 s |

- **Observações:** o arquivo obtido no inventário não foi versionado nem usado pelo serviço.
- **Anotações no CTB compilado:**
  - "Redação dada" 312, "Incluído" 447, "Revogado" 33, "VETADO" 109, "Vide" 18, "Vigência" 391 e "Renumerado" 7;
  - "(Vigência)" aponta para a cláusula de vigência da lei alteradora (`#art20`), não para uma data.

## Decisão
- **Consumir por API, baixar arquivos ou ingerir de forma agendada?** Nenhum dos três pelo serviço: a fonte recusa o cliente identificado, e o laboratório não contorna bloqueios. O texto vigente do CTB vem do normas.leg.br (ficha `normas-leg-br.md`).
- **Uso no laboratório:** referência da conferência manual do E10 (SC-001), feita por uma pessoa no navegador.
- **Limitações e riscos:**
  - sem acesso automatizado;
  - HTML legado, com redações antigas misturadas;
  - o plano B, uma cópia baixada à mão e versionada, depende de uma pessoa a cada atualização.
- **Próximo passo:** reavaliar se o Planalto publicar acesso para clientes automatizados.
