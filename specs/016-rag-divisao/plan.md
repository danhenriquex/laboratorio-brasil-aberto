# Implementation Plan: R2 — Divisão do texto

**Branch**: `016-rag-divisao` | **Date**: 2026-12-24 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/016-rag-divisao/spec.md`

## Summary

O R2 troca só a divisão do corpus em trechos, com o Gemini Embedding 2 e a busca do R1, e confere a hipótese de quem estuda. São três peças no `rag-trilha`:
- **A divisão:** um módulo novo transforma o corpus em trechos por dispositivo, por artigo, por tamanho fixo ou pelo assunto. Cada trecho sabe quais dispositivos cobre, inteiros ou em parte.
- **O índice por divisão:** o índice do R1 passa a ter a divisão no nome e na pasta, e reaproveita as perguntas do índice por dispositivo.
- **As métricas sobre a cobertura:** o recall, o MRR e o nDCG contam os dispositivos cobertos pelos trechos. Entram o recall com o mesmo volume de contexto (2.000, 4.000 e 8.000 caracteres), o texto entregue e a citação exata.

**Divisões** (research R1):
- referência: `dispositivo`, o índice do Gemini do R1, sem gastar;
- `artigo`: 364 trechos, média de 680 caracteres;
- `tamanho_fixo`: 110 palavras com 22 de sobreposição, o tamanho médio do artigo sem a estrutura;
- opcionais, as primeiras a sair: `semantica` (364 trechos cortados nas menores semelhanças vizinhas) e a entrega do artigo a partir da busca pelo dispositivo.

## Technical Context

**Language/Version**: Python 3.13 via `uv`, o projeto do R0 e do R1.

**Primary Dependencies**: as do R1. Nenhuma dependência nova: o tamanho fixo é contado em palavras (research R2).

**Storage**:
- versionados:
  - `configuracoes/r2-*.yaml`;
  - `indices/<modelo>--<divisão>.json`;
  - `rodadas/<id>/`;
  - `orcamento.json`;
- fora do Git: `dados/vetores/<modelo>/<versao>/divisoes/<divisão>/` (research R7).

**Testing**: pytest com a rede bloqueada; `respx` para o OpenRouter; o embedding falso do R0; um corpus pequeno de teste com artigos de tamanhos diferentes, sanções repetidas e um dispositivo maior que a janela.

**Target Platform**: a máquina do R0 (Apple M1, 8 GB, CPU). Nada roda modelo local no R2.

**Project Type**: a linha de comando `rag-trilha`, estendida.

**Performance Goals**:
- cada indexação em menos de 5 minutos (a do Gemini por dispositivo levou 111 s no R1);
- a rodada, que agora ordena todos os trechos para o orçamento, em menos de 1 minuto: 69 perguntas × até 1.910 produtos;
- a comparação e a tabela em menos de 1 minuto, sem modelo (SC-005).

**Constraints**:
- gasto do R2 abaixo de US$ 0,20, com a estimativa perto de US$ 0,04 e o pior caso de US$ 0,06 (research R6); teto de US$ 0,10 por indexação; o total da trilha abaixo de US$ 2,00, com US$ 0,22 gastos;
- a chave só no `.env`;
- o modelo, o formato, a busca e o conjunto do R1, sem mudança (FR-004);
- a divisão por dispositivo dá exatamente a rodada do R1 (SC-002).

**Scale/Scope**: 1.910 dispositivos em 364 artigos; 69 perguntas, 59 com essenciais; três a cinco divisões; uma rodada só de busca por divisão, mais a repetição.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | O corpus é o do R0 e do E10; o texto do trecho é o da compilação, sem reescrita | ✅ |
| II. Rastreabilidade | Cada trecho sabe os dispositivos que cobre; cada índice registra a divisão e os parâmetros; cada rodada aponta o índice e a divisão | ✅ |
| III. Verificar antes de afirmar | O número de trechos do tamanho fixo e o custo real ficam a conferir na indexação; a divisão por dispositivo prova a régua contra o R1 | ✅ |
| IV. Testes sem rede | `respx` e embedding falso; a trava de import do R0 continua | ✅ |
| V. Resiliência | Teto antes de cada lote, índice incompleto recusado pela rodada, como no R1 | ✅ |
| VI. Contrato como fronteira | A linha de comando e o `indice.schema.json` estendidos em `contracts/`; os campos novos da rodada no `rodada.schema.json`, opcionais | ✅ |
| VII. Privacidade | Só texto da lei sai para o provedor; as perguntas não saem de novo | ✅ |
| VIII. Cautela jurídica | Não se aplica: o R2 não gera resposta | ✅ |
| IX. Segredos | `OPENROUTER_API_KEY` só no `.env`; nunca em argumento, índice, rodada ou erro | ✅ |
| X. Simplicidade | Sem banco nem serviço; palavras em vez de um tokenizador; a cobertura recalculada em vez de guardada; o corte semântico com os vetores que já existem | ✅ |

Pós-design: sem mudança. Nada a justificar em Complexity Tracking.

**Dados para fora:** os trechos do CTB (CC BY 4.0, normas.leg.br) vão para o OpenRouter e o Google. Não há dado pessoal nem segredo neles.

## Project Structure

### Documentation (this feature)

```text
specs/016-rag-divisao/
├── spec.md
├── plan.md              # este arquivo
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md
│   └── indice.schema.json
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
experiments/python/rag-trilha/
├── configuracoes/
│   ├── r2-artigo.yaml
│   ├── r2-tamanho-fixo.yaml
│   ├── r2-semantica.yaml         # opcional
│   └── r2-pequeno-grande.yaml    # opcional
├── indices/<modelo>--<divisão>.json
├── src/rag_trilha/
│   ├── divisao.py                # novo: Divisao, Trecho com a cobertura, as quatro regras e o nome com os parâmetros
│   ├── indice.py                 # a divisão na pasta, no nome e na validade; perguntas reaproveitadas; tamanho dos trechos
│   ├── metricas.py               # métricas sobre a cobertura; orçamento de contexto; citação exata
│   ├── rodada.py                 # usa a divisão do índice; ordena todos os trechos para o orçamento; entrega por artigo
│   ├── comparacao.py             # o teste pareado também no recall com 4.000 caracteres
│   ├── tabela.py                 # as colunas novas
│   ├── esquemas/indice.schema.json   # igual ao contracts/ do R2
│   └── __main__.py               # indexar e rodar com a divisão
└── tests/
    ├── unit/test_divisao.py, test_metricas_cobertura.py, test_indice_divisao.py
    └── integration/test_rodada_divisao.py
```

**Structure Decision**: o R2 estende o `rag-trilha` do R1, porque a régua tem de ser a mesma. A divisão vira um módulo próprio, que o índice e a rodada usam; o corpus continua devolvendo dispositivos, e o resto do código não sabe como eles foram juntados.

## Ordem sugerida

1. **A régua sobre a cobertura:** a divisão, com o `dispositivo` primeiro, e as métricas sobre a cobertura, com testes. Depois, rodar a divisão por dispositivo pelo índice do R1 e conferir 0,753 (SC-002). É a prova de que nada mudou.
2. **US1:** o artigo e o tamanho fixo, a indexação com as perguntas reaproveitadas, as rodadas e a comparação.
3. **US2:** o orçamento de contexto, o texto entregue e a citação exata, com a comparação no recall com 4.000 caracteres.
4. **Opcionais:** a semântica e a entrega por artigo, se couberem.
5. **US3:** a tabela, o `RESULTS.md` e a trilha.

Como a indexação paga é pequena (perto de US$ 0,04 somada, research R6) e os modelos não mudam, não há parada para aprovar uma lista: a aprovação desta lista e do gasto é a deste plano.

## Riscos

- **O orçamento esconder o efeito da posição.** Um trecho grande na primeira posição pode gastar o orçamento sozinho. É o efeito que se quer medir; o resultado mostra quantos trechos couberam em média em cada orçamento.
- **O nDCG sobre a cobertura não reproduzir o do R1.** A prova com a divisão por dispositivo pega isso antes de qualquer gasto.
- **Sobreposição contar o mesmo essencial duas vezes.** Cada dispositivo conta uma vez, na primeira posição (research R3); há teste para isso.
- **59 perguntas não separam divisões parecidas.** O teste do sinal e o bootstrap do R1 dizem quando a diferença é ruído.

## Complexity Tracking

Nada a justificar.

## Conceito para estudar

- **Chunking por estrutura, por tamanho e por semântica:** o que cada um preserva e o que quebra num texto normativo.
- **Small-to-big (parent document retrieval):** buscar com o vetor do pedaço pequeno, que é preciso, e entregar o pedaço grande, que tem o contexto.
- **Avaliação com orçamento de contexto:** por que o recall@k favorece trechos grandes e como igualar o volume de texto entregue torna a comparação justa.
