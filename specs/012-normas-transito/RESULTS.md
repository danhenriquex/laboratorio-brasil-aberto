# Resultados: E10 — Normas de trânsito

- **Pergunta que o experimento respondia:** a pergunta 4 do laboratório, "Sofri um acidente de trânsito: o que fazer e quais normas se aplicam?". O que é preciso para respondê-la só com fontes oficiais, citando em cada trecho a norma, o dispositivo, a vigência e a fonte, separando o texto da lei da orientação de um órgão e dizendo "não encontrei" quando a fonte não cobre? E o que as fontes de texto legal (Planalto e LexML) oferecem de fato?
- **Timebox previsto / usado:** 4 sessões curtas / specify, plan e tasks em 2026-12-16; implementação, verificação real e fechamento de 2026-12-17 a 2026-12-18, com um PR por história. Nenhuma história foi cortada: as orientações (US4), que eram o primeiro corte, entraram.
- **Linguagem e ferramentas:** Python 3.15 via `uv`, FastAPI, httpx e `html.parser` da biblioteca padrão (sem dependência de leitura de HTML). Testes com pytest, respx e jsonschema.
- **Data de conclusão:** 2026-12-18.

## Resposta à pergunta

**Sim, com uma troca de fonte.** Quatro rotas respondem a pergunta 4:

- `GET /v1/normas/ctb/dispositivo?artigo=&paragrafo=&inciso=&alinea=&item=` devolve o texto vigente de qualquer dispositivo do Código de Trânsito Brasileiro (Lei nº 9.503/1997). A resposta traz o estado (em vigor, revogado ou vetado), as normas que o alteraram, com data e publicação no DOU, a vigência como a fonte escreve e a citação completa: norma, dispositivo, endereço oficial, versão e data de coleta.
- `GET /v1/roteiros/acidente-de-transito` responde "quais normas se aplicam" num pedido: 15 dispositivos em 5 assuntos (conduta no local, sinalização, exames, crimes e penas), cada um com o texto vigente do mesmo momento da cópia.
- `GET /v1/roteiros/acidente-de-transito/orientacoes` responde "o que fazer" com o texto publicado pela Polícia Rodoviária Federal e pelo Ministério dos Transportes, separado do texto da lei e marcado como orientação de órgão.
- Fora do escopo (resolução do Contran, lei estadual, caso concreto como "vou ser multado?", dispositivo inexistente), a resposta é 404 com "Não encontrei" e o que o serviço cobre.

O que foi preciso:

- **Uma fonte que aceite cliente identificado.** O Planalto e o LexML bloqueiam robôs (abaixo). O texto vem da compilação da Câmara dos Deputados publicada no normas.leg.br, sob licença CC BY 4.0, que responde ao User-Agent do laboratório.
- **Um leitor próprio da compilação, que falha de forma explícita.** A compilação é um HTML sem marcação de estrutura: artigo, parágrafo, inciso e alínea são reconhecidos pelo rótulo no início do parágrafo, e as alterações pelas anotações entre parênteses. O leitor recusa a cópia inteira (e mantém a anterior) se faltar um nível, se um artigo vier fora de ordem ou repetido, ou se houver menos de 341 artigos. Uma leitura parcial nunca é servida.
- **Uma cópia guardada por versão.** O serviço pergunta ao normas.leg.br qual é a versão vigente (UUID) e só baixa o texto de novo quando ela muda. A cópia vale 24 h; se a fonte falhar, a anterior continua servida, marcada `desatualizado: true`.
- **Vigência sem cálculo.** A vigência é a frase da anotação ("em vigor 180 dias após a publicação"), com aviso de que a data está na norma alteradora. O serviço só marca vigência futura quando a fonte dá a data.
- **Textos fixos sem conselho.** Um teste recusa expressões como "você deve" ou "recomenda-se" em todo texto do serviço, inclusive nos trechos citados das orientações.

## A troca da fonte principal

O roteiro previa Planalto e LexML. A sondagem de 2026-12-16 (research R3) achou:

| Fonte | O que aconteceu |
|---|---|
| Planalto (`l9503compilado.htm`) | conexão encerrada para o curl e para o User-Agent do laboratório; 200 só com User-Agent de navegador |
| LexML, busca SRU | desafio anti-robô do Senado (prova de trabalho) |
| LexML, página da URN | 200, mas só metadados e um link para o Planalto; o OAI-PMH respondeu 503 |
| normas.leg.br (Câmara) | 200 com o User-Agent do laboratório, licença declarada, versão por UUID |

Fingir ser navegador seria contornar um bloqueio da fonte, e o laboratório não faz isso (Constituição IV). O Planalto passou a ser a referência da conferência feita por uma pessoa, no navegador. O LexML ficou como padrão de identificação: o serviço usa a URN e os ids de dispositivo no padrão LexML (`art176_cpt_inc5`), sem consultá-lo.

## Fontes e documentação oficial

- normas.leg.br, API pública: `https://normas.leg.br/api/public` (metadados e binário por UUID). Versão usada: `1bc08fd5-cf68-4863-a4f6-dfd07874aad1`. Ficha: `discovery/fichas/normas-leg-br.md`, verificada em 2026-12-18.
- Planalto, compilação da Lei nº 9.503/1997: `https://www.planalto.gov.br/ccivil_03/leis/l9503compilado.htm` (conferência manual, 2026-12-17 e 2026-12-18).
- Senado, lista de alterações por dispositivo: `https://legis.senado.leg.br/dadosabertos/legislacao/551379.json` (cruzamento automático, 2026-12-17).
- LexML, documentação do padrão de URN e de ids: `discovery/fichas/lexml.md`, verificada em 2026-12-16.
- Orientações: PRF ("Comunicação de Sinistro de Trânsito") e Ministério dos Transportes ("Perguntas Frequentes - Acidentes em Rodovias"), em gov.br, conferidas em 2026-12-17. Ficha: `discovery/fichas/orientacoes-transito.md`.

## Como executar localmente

```bash
cd experiments/python/normas-transito
uv sync
uv run pytest                                    # 194 testes, sem rede
uv run normas-transito                           # http://127.0.0.1:8010
curl -s -X POST localhost:8010/v1/operacao/atualizar
uv run python scripts/verificar_compilacao.py    # verificação real (rede)
uv run python scripts/medir_p95.py               # p95 e fonte fora do ar (rede)
uv run python scripts/conferir_orientacoes.py    # trechos das orientações (rede)
```

O roteiro completo está em [quickstart.md](quickstart.md).

## Exemplos de requisição e resposta

Coletados em 2026-12-18, da versão `1bc08fd5…`. Respostas resumidas.

`GET /v1/normas/ctb/dispositivo?artigo=302&paragrafo=2`:

```json
{
  "dados": {
    "id": "art302_par2", "rotulo": "art. 302, § 2º", "estado": "revogado", "texto": null,
    "alteracoes": [{
      "tipo": "revogado",
      "norma": {"tipo": "Lei", "numero": "13.281", "data": "2016-05-04", "publicada_em": "2016-05-05"},
      "vigencia_texto": "em vigor 180 dias após a publicação",
      "vigencia_futura": false
    }]
  },
  "citacao": {
    "norma": "Lei nº 9.503, de 23 de setembro de 1997 (Código de Trânsito Brasileiro)",
    "dispositivo": "art. 302, § 2º",
    "fonte": "normas.leg.br — compilação vigente da Câmara dos Deputados",
    "url": "https://normas.leg.br/api/public/binario/1bc08fd5-cf68-4863-a4f6-dfd07874aad1/texto",
    "coletado_em": "2026-12-18T12:01:39.317Z"
  },
  "meta": {
    "versao": "1bc08fd5-cf68-4863-a4f6-dfd07874aad1",
    "licenca": "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)",
    "desatualizado": false,
    "coletado_em": "2026-12-18T12:01:39.317Z"
  }
}
```

`GET /v1/normas/ctb/dispositivo?artigo=999` → 404, `"detail": "Não encontrei o dispositivo art. 999 no texto vigente do Código de Trânsito Brasileiro."`, com o campo `cobertura`.

`GET /v1/roteiros/acidente-de-transito` → os assuntos "Conduta do condutor no local do sinistro", "Sinalização do veículo imobilizado", "Exames e perícia relacionados ao sinistro", "Crimes de trânsito ligados a sinistros" e "Penas nos crimes de trânsito".

## Verificação real

Compilação inteira lida em 2026-12-17 ([verificacao-real-2026-12-17.md](verificacao-real-2026-12-17.md)):

- 801.280 bytes, lidos em 0,08 s: 391 artigos e 2.453 dispositivos (634 incisos, 503 parágrafos, 405 sanções, 84 alíneas, 45 itens).
- Estados: 1.912 em vigor, 45 revogados, 105 vetados.
- Alterações: 370 inclusões, 265 redações dadas, 106 vetos, 45 revogações, 22 renumerações e 3 anotações fora da gramática (`outro`): uma declaração de inconstitucionalidade (ADI 5.322) e duas remissões ("Vide").
- Nenhum parágrafo sem rótulo ficou de fora.

A primeira leitura real achou três formas que o extrato de teste não tinha, e cada uma virou correção e teste: alínea direto sob parágrafo (art. 244, § 1º), "Medida Administrativa" com maiúscula e o resto "; e" em incisos vetados (art. 148-A, § 5º, I; art. 269, VII). A última só apareceu na conferência com o Planalto.

### Critérios de sucesso

| Critério | Resultado | Evidência |
|---|---|---|
| SC-001: 30 dispositivos idênticos à fonte (≥ 10 alterados, 5 revogados ou vetados, 3 com letra) | **atendido**: 30 de 30 (12 alterados, 8 revogados ou vetados, 5 com letra, 5 sem alteração) com estrutura, estado e alterações iguais ao Planalto; o cruzamento com o Senado achou 3 divergências, todas explicadas (lacuna ou nível errado do Senado, alteração vetada) | verificação real, tabela do SC-001, conferência dos 40 dispositivos |
| SC-002: toda resposta com texto legal traz norma, dispositivo, fonte, endereço, coleta e vigência ou o motivo | **atendido** | validação das respostas contra o contrato nos testes de integração; vigência herdada ou "a fonte não informa a vigência desta alteração" |
| SC-003: 15 pedidos fora do escopo com "não encontrei" | **atendido**: 15 de 15 | `test_fora_do_escopo_nao_encontrei` |
| SC-004: roteiro num pedido, cada item conferido | **atendido**: 15 itens; os 12 conferidos no Planalto batem, e os outros 3 (176, 312, 312-A) estavam na amostra do usuário | conferência dos 40 dispositivos (parte B) |
| SC-005: trechos das orientações presentes na página citada e separados do texto da lei | **atendido**: 2 de 2 | `conferir_orientacoes.py`, 2026-12-17 |
| SC-006: p95 < 500 ms depois da primeira coleta; fonte fora do ar responde com a cópia marcada | **atendido**: p95 2,7 ms em 1.000 pedidos; com a fonte recusando conexão, 200 com `desatualizado: true` | `medir_p95.py`, 2026-12-18 |
| SC-007: nenhum conselho para caso concreto | **atendido** | `test_cautela` (expressões proibidas nos textos fixos e em toda a curadoria, inclusive os trechos citados) e revisão dos textos |
| SC-008: suíte sem rede | **atendido**: 194 testes | `uv run pytest` |

**Diferenças de texto entre as fontes.** A compilação da Câmara tem seis diferenças de grafia em relação ao Planalto nos dispositivos conferidos: art. 125, I ("no e de" por "no caso de", a única que muda o sentido); art. 176, I ("vitima"); art. 176, V ("Prestar"); art. 269, caput ("agentes." por "agentes,"); art. 269, I e art. 302, caput ("veiculo"). O serviço reproduz a fonte sem corrigir (FR-003), e as diferenças ficam registradas. A compilação também anota menos que o Planalto em alguns pontos (art. 244, V: "Infração" e "Penalidade" sem a Lei nº 14.071/2020).

## O que funcionou

- A compilação do normas.leg.br é limpa o bastante para ser lida só com a biblioteca padrão: monovigente (sem texto riscado), com anotações regulares ("Redação dada pela Lei nº …, de …, publicada no DOU de …, em vigor …").
- O UUID da versão como chave da cópia: renovar é uma consulta pequena aos metadados; o binário só é baixado quando a versão muda.
- O leitor que recusa em vez de adivinhar. As três formas novas da compilação real apareceram como erro com o artigo e o nível, e não como dispositivo sumido.
- A conferência com o Planalto feita por uma pessoa e comparada por script (o PDF da página contra a árvore do serviço) cobriu 85 nós em minutos, sem tocar no Planalto pelo laboratório.
- O cruzamento com as "vides" do Senado, automático, apontou onde olhar.

## O que falhou ou surpreendeu

- As duas fontes que davam nome ao experimento bloqueiam clientes identificados. O texto acabou vindo de uma terceira, que nem estava no roteiro.
- A compilação oficial tem erros de digitação, e um deles muda o sentido da frase (art. 125, I). Citar a fonte literalmente significa citar o erro.
- "Vigência" quase nunca é uma data: é "em vigor 180 dias após a publicação". Calcular a data exigiria regras de contagem de prazo (Lei Complementar nº 95/1998) e a data de publicação de cada norma. O serviço não calcula.
- O Senado registra alterações no nível errado ou deixa lacunas: serve para cruzar, não como verdade.
- A terminologia mudou no meio do código: "sinistro" no lugar de "acidente" desde a Lei nº 14.599/2023 (34 ocorrências). O roteiro se chama "acidente de trânsito" porque é assim que a pessoa pergunta, com nota explicando a troca.

## Limitações

- **Sem texto livre.** O serviço não entende perguntas: recebe o endereço do dispositivo ou o nome do roteiro. Buscar por palavra e responder pergunta em linguagem natural é trabalho do RAG.
- **Vigência só como a fonte escreve.** Sem cálculo de data; vigência futura só é marcada quando a fonte dá a data.
- **Curadoria não é interpretação.** O roteiro escolhe quais dispositivos mostrar para um tema; não diz qual se aplica ao caso de ninguém. A escolha é do laboratório, revisada em 2026-12-17, e está em `curadoria/roteiro-acidente.json`.
- **Anotações `outro`.** Três anotações fora da gramática (uma ADI e duas remissões) aparecem como tipo `outro`, com o texto original, sem interpretação.
- **Orientações como cópia.** Os trechos das orientações são guardados no repositório e conferidos à mão (`conferir_orientacoes.py`); se a página mudar, o serviço continua mostrando o trecho guardado, com a data da conferência, até a próxima conferência.
- **Orientações dependem da cópia da compilação.** Antes da primeira cópia, com o normas.leg.br fora do ar, `GET /v1/roteiros/acidente-de-transito/orientacoes` responde 502 (`fonte-indisponivel`), embora os trechos estejam no repositório. Isso acontece porque a rota usa a cópia para mostrar, ao lado de cada orientação, o texto vigente dos dispositivos que ela cita, e para preencher `meta`. Ficou assim de propósito: o caso só existe até a primeira cópia (depois disso vale a cópia marcada como desatualizada, FR-011), e servir sem cópia exigiria tornar `meta` opcional no contrato. Se o produto precisar das orientações independentes do texto da lei, elas viram uma rota com fonte e `meta` próprios.
- **Só o CTB.** Resoluções do Contran, leis estaduais e municipais respondem "não encontrei".
- **Erros da fonte reproduzidos.** As diferenças de grafia da compilação chegam à resposta como estão.

## Checklist de conclusão
- [x] A fonte foi identificada e documentada
- [x] As condições de acesso foram verificadas
- [x] O dado foi consumido ou baixado
- [x] A estrutura dos dados foi inspecionada
- [x] Os casos de erro foram testados
- [x] O resultado pode ser reproduzido
- [x] As limitações estão registradas
- [x] A utilidade do experimento foi avaliada

## Conceito de system design exercitado

**Cache por versão e falha explícita.** A cópia guardada não expira às cegas por tempo: o serviço pergunta qual é a versão vigente e só baixa quando muda, com single flight para pedidos simultâneos e backoff de 5 min depois de falha. Se a fonte cair, a cópia anterior continua servida e marcada; se a fonte mudar de formato, a leitura recusa tudo em vez de servir metade. A lição: com dado de referência que muda raramente, a versão é a chave do cache, e a disponibilidade vem de servir o último dado bom com o aviso de que ele pode estar velho.

**Separação entre texto, orientação e interpretação.** Texto da lei, orientação de órgão e escolha do laboratório (curadoria) vivem em lugares diferentes, com fontes diferentes e marcados de forma diferente na resposta. O serviço nunca junta os três numa frase própria.

## Decisões e próximos passos

- Nenhuma ADR nova neste experimento: a escolha do normas.leg.br está no research R3 e na ficha. Se o produto tiver texto legal, ela vira ADR na fase de arquitetura.
- **Para o RAG:**
  - os 2.453 dispositivos, com id LexML, rótulo por extenso, estado e alterações, são a unidade de indexação natural (um dispositivo por trecho, com a citação pronta);
  - o roteiro e as orientações conferidas servem como conjunto de avaliação: a pergunta 4 tem resposta conhecida, com os dispositivos e os trechos que precisam aparecer;
  - o RAG precisa herdar as regras daqui: citar norma, dispositivo e vigência, dizer "não encontrei" e não aconselhar caso concreto;
  - a busca por texto livre e a cobertura de resoluções do Contran ficam para lá.
