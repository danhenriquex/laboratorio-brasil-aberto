# Ficha das fontes: orientações de órgãos públicos sobre sinistros de trânsito

- **Domínio:** estado
- **Documentação oficial:** páginas de serviço e de perguntas frequentes no gov.br (abaixo). Não há API.
- **Última verificação:** 2026-12-16, 13:16 UTC, com o User-Agent `laboratorio-brasil-aberto/0.1` (sondagem do E10, tarefa T011)
- **Acesso:** variavel

Graus de verificação: **[confirmado]** (página oficial ou observação direta), **[parcial]** ou **[não verificado]**.

Orientação de órgão público não é norma (Constituição VIII). O serviço do E10 guarda **trechos literais** destas páginas, com órgão, endereço e data, numa seção separada do texto da lei (research R10).

## Páginas avaliadas

| # | Órgão | Página | Status (tempo) | Resultado |
|---|---|---|---|---|
| 1 | Polícia Rodoviária Federal (serviço no gov.br) | "Comunicação de Sinistro de Trânsito", `https://www.gov.br/pt-br/servicos/declarar-acidente-de-transito` | 200 (1,1 s) | **escolhida** |
| 2 | Ministério dos Transportes | "Rodovias Federais - Perguntas Frequentes - Acidentes em Rodovias", `https://www.gov.br/transportes/pt-br/assuntos/transporte-terrestre_/rodovias-federais/rodovias-federais-perguntas-frequentes-acidentes-em-rodovias` | 200 (26,8 s) | **escolhida** |
| 3 | Polícia Rodoviária Federal | "Como solicitar atendimento", `https://portal.prf.gov.br/atendimento-a-acidentes/solicitacao-de-atendimento-1` | sem resposta em 30 s | descartada: inacessível |
| 4 | Polícia Rodoviária Federal | dúvidas da DAT, `https://www.prf.gov.br/declarante/publico/duvidas.jsf` | conexão encerrada (erro 56 do curl) | descartada: recusa o cliente identificado, e o laboratório não contorna |
| 5 | Polícia Rodoviária Federal (notícia regional de 2021) | `https://www.gov.br/prf/pt-br/noticias/estaduais/parana/anteriores/2021/novembro/prf-orienta-motoristas-sobre-como-agir-em-casos-de-acidentes` | 401 "Conteúdo Restrito" | descartada: exige autenticação; notícia datada não é página estável |
| — | Secretaria Nacional de Trânsito (Senatran) | nenhuma página sobre o que fazer num sinistro encontrada na busca de 2026-12-16 | — | **não encontrei** |
| — | Detrans e prefeituras (Paraná, Pará, Joinville, São José, Passo Fundo, Vitória da Conquista) | apareceram na busca | — | descartadas: estaduais ou municipais, fora da cobertura federal da spec |

## Página 1: Comunicação de Sinistro de Trânsito (PRF)

| Pergunta | Resposta | Verificação |
|---|---|---|
| O que cobre? | O serviço para registrar sinistros **sem vítimas** em rodovias federais, com as hipóteses em que pode ser usado, quem pode usar, documentos, prazo de análise (até 5 dias úteis) e gratuidade. | [confirmado] |
| Cita o CTB? | Não cita artigos. | [confirmado] |
| Termo usado | "sinistro". A página registra: "Até 31/07/2025, este documento era denominado Declaração de Acidente de Trânsito (DAT)". | [confirmado] |
| Data da página | Não mostra data de publicação nem de atualização. | [confirmado] |
| Termos de uso | Rodapé do gov.br: "Todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada" (CC BY-ND 3.0). | [confirmado] |
| Identifica uma pessoa? | Não. | [confirmado] |

## Página 2: Perguntas frequentes sobre acidentes em rodovias (Ministério dos Transportes)

| Pergunta | Resposta | Verificação |
|---|---|---|
| O que cobre? | O que fazer num acidente sem vítimas (DAT), como pedir atendimento (191 da PRF, ou o serviço da concessionária em rodovia concedida), o que fazer num acidente com vítimas (191; Boletim de Acidente de Trânsito; não mover as vítimas), tipos e causas de acidentes e o painel de dados. | [confirmado] |
| Cita o CTB? | Diz "Código Brasileiro de Trânsito-CBT" ao falar da classificação dos acidentes, sem citar artigo. | [confirmado] |
| Termo usado | "acidente" e "DAT". A página 1 diz que a DAT passou a se chamar Comunicação de Sinistro de Trânsito em 31/07/2025, e o CTB usa "sinistro" desde a Lei nº 14.599/2023. Essas divergências vão para a `nota_divergencia` da curadoria, sem julgar qual texto está certo. | [confirmado] |
| Data da página | "Publicado em 11/09/2020 10:28 Modificado em 15/02/2024 09:41". | [confirmado] |
| Termos de uso | CC BY-ND 3.0 (rodapé do gov.br). | [confirmado] |
| Comportamento | Lenta na sondagem de 2026-12-16 (26,8 s); em 2026-12-17, três buscas responderam em menos de 1 s. O tempo varia. | [confirmado] observação |
| Identifica uma pessoa? | Não. | [confirmado] |

## Decisão
- **Consumir por API, baixar arquivos ou ingerir de forma agendada?** Nenhum dos três. Trechos literais copiados à mão para `experiments/python/normas-transito/curadoria/orientacoes.json`, com a data. A conferência é feita por um script manual com o User-Agent identificado (research R10; tarefas T033 e T035).
- **Licença:** CC BY-ND 3.0 permite reproduzir com atribuição e sem modificar. O serviço copia o trecho literal, com órgão e endereço, e não o reescreve.
- **Limitações e riscos:**
  - páginas que mudam sem aviso (a 1 não tem data);
  - página 2 desatualizada quanto ao nome do documento e aos termos;
  - páginas da PRF fora do gov.br inacessíveis para o cliente identificado;
  - nenhuma página da Senatran encontrada.
- **Próximo passo:** curadoria da US4 com as páginas 1 e 2.
