# Data Model: E10 — Normas de trânsito

**Data**: 2026-12-16 | **Plano**: [plan.md](plan.md) | **Decisões**: [research.md](research.md)

O serviço não tem banco. As entidades vivem em memória, montadas da cópia guardada da compilação (R6) e dos dois arquivos de curadoria (R9, R10). Os nomes abaixo são os do contrato.

## Norma

A lei a que um dispositivo pertence ou a que o alterou.

| Campo | Tipo | Regra |
|---|---|---|
| `tipo` | texto | `Lei`, `Medida Provisória`, `Decreto-Lei`… como a fonte escreve |
| `numero` | texto | como a fonte escreve, com ponto de milhar (`14.599`) |
| `data` | data | data de assinatura (`19/6/2023` → `2023-06-19`) |
| `publicada_em` | data ou nulo | data do DOU, quando a fonte informa |
| `urn` | texto ou nulo | só para o CTB (`urn:lex:br:federal:lei:1997-09-23;9503`), vindo dos metadados |
| `url` | URI ou nulo | o link da anotação (portal da Câmara) ou, para o CTB, o endereço do normas.leg.br |

O CTB é uma `Norma` fixa, com a ementa, os apelidos e a publicação vindos dos metadados (`headline`, `alternateName`, `datePublished`).

## Dispositivo

Uma parte endereçável do CTB.

| Campo | Tipo | Regra |
|---|---|---|
| `id` | texto | padrão LexML (Parte 3, Tabela 3): `art176`, `art176_cpt_inc5`, `art2_par1` (parágrafo único), `art312-1` (art. 312-A), `art96_cpt_inc2_ali6_ite1`; sanções `art176_dpg1` |
| `rotulo` | texto | por extenso: "art. 176, inciso V" |
| `nivel` | enum | `artigo`, `caput`, `paragrafo`, `inciso`, `alinea`, `item`, `sancao` |
| `rotulo_fonte` | texto | o rótulo como aparece no texto (`V -`, `§ 1º-A.`, `Parágrafo único.`) |
| `texto` | texto ou nulo | o texto vigente sem o rótulo e sem as anotações; nulo quando revogado ou vetado |
| `estado` | enum | `em_vigor`, `revogado`, `vetado` |
| `alteracoes` | lista de `Alteracao` | na ordem da fonte (cronológica) |
| `subdispositivos` | lista de `Dispositivo` | só no pedido de um nível com filhos |
| `contexto` | lista de texto | títulos, capítulos e seções acima do artigo ("CAPÍTULO XV — DAS INFRAÇÕES") |

**Regras:**

- `estado = revogado` quando a última alteração do próprio dispositivo é do tipo `revogado`; `vetado` quando o parágrafo só traz o rótulo e `(VETADO)`. Nos dois casos, `texto` é nulo e a resposta diz "não está em vigor" (FR-006).
- As linhas de sanção (`Infração - …`, `Penalidade - …`, `Medida administrativa - …`, `Penas - …`) são subdispositivos de nível `sancao` do parágrafo em curso, ou do artigo quando não há parágrafo antes delas, numeradas `dpg1`, `dpg2`… na ordem.
- Um artigo é endereçado com `nivel = artigo`. Ele não tem texto próprio: o texto é o do `caput`, que é o primeiro subdispositivo.
- O caminho do `id` é único na árvore. Um rótulo repetido no mesmo nível derruba a leitura (FR-012).

## Alteracao

Uma alteração lida de uma anotação da compilação. Uma anotação pode trazer várias alterações: cada "pel[ao] <norma> nº <número>, de <data>" abre uma (por exemplo, "acrescido pela Lei nº 14.071 …, revogado pela Medida Provisória nº 1.153 …" dá duas). "Convertida na Lei …" não é alteração.

| Campo | Tipo | Regra |
|---|---|---|
| `tipo` | enum | `redacao_dada`, `incluido`, `revogado`, `vetado`, `renumerado`, `outro` |
| `norma` | `Norma` ou nulo | nulo em `vetado` sem norma citada |
| `publicada_em` | data ou nulo | "publicada no DOU de …" |
| `vigencia_texto` | texto ou nulo | o trecho literal "em vigor …" ou "com prazo de vigência encerrado em …" |
| `data_vigencia` | data ou nulo | interno: a data de "em vigor em <data>", só quando escrita assim; prazos relativos ficam nulos |
| `vigencia_futura` | booleano | verdadeiro só quando `vigencia_texto` traz uma data explícita posterior à coleta (R5) |
| `anotacao_original` | texto | a anotação inteira, sem os parênteses, sempre presente |

**Mapeamento das ações** (R4): `acrescido` → `incluido`; `com redação dada` → `redacao_dada`; `revogado` → `revogado`; `VETADO`, `vetada` → `vetado`; `renumerado`, `transformado` → `renumerado`; o resto → `outro`.

## Vigencia (na resposta do dispositivo)

| Campo | Tipo | Regra |
|---|---|---|
| `desde` | data ou nulo | `publicada_em` da última alteração que deu o texto atual; para texto original do CTB, nulo e `descricao` com o art. 340 |
| `descricao` | texto | o `vigencia_texto` da última alteração, ou "a fonte não informa a vigência desta alteração" |
| `aviso` | texto ou nulo | quando há prazo relativo ou `vigencia_futura` |

## CopiaDaFonte

| Campo | Tipo | Regra |
|---|---|---|
| `url` | URI | o endereço público do binário (`/api/public/binario/{uuid}/texto`) |
| `uuid` | texto | o identificador da versão `Current` nos metadados |
| `coletado_em` | instante | UTC, milissegundos |
| `sha256` | texto | dos bytes brutos |
| `tamanho` | inteiro | em bytes |

**Estados:** `ausente` → `valida` (até 24 h) → `vencida`. Na renovação, uma das três:

- o UUID é o mesmo: a cópia volta a `valida` sem baixar o binário;
- o UUID mudou e a leitura funcionou: a cópia nova substitui a anterior no disco e na memória;
- a fonte falhou ou a leitura falhou: a cópia anterior continua servindo, marcada `desatualizado`, e a falha vai para o registro e as métricas.

## Roteiro (curadoria)

`curadoria/roteiro-acidente.json`:

| Campo | Tipo | Regra |
|---|---|---|
| `tema` | texto | `acidente-de-transito` |
| `titulo` | texto | "Acidente de trânsito (sinistro, no CTB)" |
| `nota_terminologia` | texto | a troca de "acidente" por "sinistro" pela Lei nº 14.599/2023 |
| `revisado_em` | data | data da última revisão da curadoria |
| `assuntos[]` | lista | `nome` e `itens[]`; cada item tem os parâmetros do dispositivo (R7) e o `motivo` |

`motivo` descreve o assunto do dispositivo ("trata da conduta do condutor envolvido em sinistro com vítima"), nunca o que a pessoa deve fazer (R11).

## Orientacao (curadoria, US4)

`curadoria/orientacoes.json`:

| Campo | Tipo | Regra |
|---|---|---|
| `orgao` | texto | nome oficial do órgão |
| `titulo` | texto | o título da página |
| `url` | URI | página oficial (domínio `gov.br` ou do órgão) |
| `coletado_em` | data | dia em que o trecho foi copiado |
| `trecho` | texto | cópia literal |
| `dispositivos_citados` | lista | parâmetros do dispositivo (R7), quando a página cita o CTB |
| `conferido_em` | data ou nulo | última vez que `conferir_orientacoes.py` achou o trecho na página |
| `nota_divergencia` | texto ou nulo | escrita na curadoria quando o trecho cita um texto diferente do vigente (por exemplo, "acidente" em vez de "sinistro"); descreve a diferença sem julgar qual está certa |

Na resposta, cada orientação sai com `tipo = orientacao_orgao_publico` e `copia_guardada = true`. Os dispositivos citados saem com o texto vigente, ao lado, e a `nota_divergencia`, quando houver (US4, cenário 2). A divergência é achada na curadoria, por uma pessoa, e não por comparação automática.
