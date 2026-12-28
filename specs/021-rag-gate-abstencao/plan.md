# Implementation Plan: R7 — Gate de abstenção por nota mínima

**Branch**: `021-rag-gate-abstencao` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/021-rag-gate-abstencao/spec.md`

## Summary

O R7 enxuto lê as notas que a Voyage já deu no R4 e não chama nenhum modelo. São três peças no `rag-trilha`:
- **O módulo `gate.py`,** puro e sem E/S:
  - a maior nota de cada pergunta;
  - a AUC de Mann–Whitney com bootstrap estratificado (research R2);
  - o limiar pelo Youden, deixando uma pergunta de fora (research R3);
  - as recusas de cada lado, com o intervalo por bootstrap e o de Wilson (research R4).
- **O comando `gate <configuração>`:**
  - lê `configuracoes/r7-gate-voyage.yaml`, o conjunto aprovado e `notas/r4-voyage-artigo.json`;
  - confere as versões do corpus e do conjunto e se as notas estão completas;
  - grava `rodadas/<data>-r7-gate-voyage/gate.json` e `gate.md`.
- **O resumo e a página:** o passo R7 no `referencias.yaml` aponta a rodada do gate; o JSON da trilha ganha o bloco `gate` do passo, e a página mostra a separação e as recusas.

**Rodadas:**
- **ponto de partida:** `r4-voyage-artigo`, já medida, sem gate (0 de 10 e 0 de 59 recusadas);
- **o gate:** `r7-gate-voyage`, uma rodada só, repetível.

## Technical Context

**Language/Version**: Python 3.13 via `uv`, o projeto do R0 ao R5.

**Primary Dependencies**: as do R5, sem dependência nova. O NumPy faz o bootstrap; o `jsonschema`, já usado, valida a rodada.

**Storage**:
- **versionados:**
  - `configuracoes/r7-gate-voyage.yaml`;
  - `rodadas/<id>/gate.json` e `gate.md`, validadas por `contracts/gate.schema.json`;
- **lidos, sem mudança:** `notas/r4-voyage-artigo.json` (apontadas pelo `sha256`) e o conjunto aprovado.

**Testing**:
- `gate.py` testado com notas inventadas de resultado conhecido:
  - separação perfeita, AUC 1;
  - tudo igual, AUC 0,5;
  - empates;
  - o limiar na LOO que não vê a pergunta medida;
  - o Wilson em 0/10 e 10/10;
- o comando testado com notas e conjunto simulados em pasta temporária;
- nada abre rede nem lê o `.env`; a trava do `conftest.py` segue valendo.

**Target Platform**: a máquina do R0 (Apple M1, 8 GB). A rodada é só aritmética sobre 69 números.

**Project Type**: a linha de comando `rag-trilha`, estendida.

**Performance Goals**: a rodada em menos de 1 minuto (SC-004). São 69 limiares e duas vezes 10.000 reamostragens de 69 números.

**Constraints**:
- nenhuma chamada paga e nenhum gasto no orçamento (FR-002);
- nenhuma regra ajustada olhando as notas: a nota (a maior), a regra do limiar (Youden com LOO), o desempate, a semente e o número de reamostragens ficam fixos aqui, antes da primeira rodada;
- as notas, o conjunto e as rodadas anteriores, sem mudança.

**Scale/Scope**: 69 perguntas, 30 notas cada; uma configuração e uma rodada.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | Não há dado novo: as notas vêm do R4, que conferiu o modelo e o preço no catálogo | ✅ |
| II. Rastreabilidade | A rodada aponta as notas pelo `sha256` e pelas versões do corpus e do conjunto, e guarda a nota, o artigo, o limiar e a decisão de cada pergunta | ✅ |
| III. Verificar antes de afirmar | A regra fica fixa antes de olhar as notas; o resultado vem da LOO, com o intervalo, e o limiar das 69 fica marcado como só registro | ✅ |
| IV. Testes sem rede | `gate.py` é puro; o comando é testado com notas simuladas | ✅ |
| V. Resiliência | Notas ausentes, incompletas ou de outra versão param a rodada com uma mensagem clara, sem medir pela metade | ✅ |
| VI. Contrato como fronteira | A linha de comando em `contracts/cli.md`, a rodada em `contracts/gate.schema.json`, o bloco `gate` opcional no schema da trilha | ✅ |
| VII. Privacidade | Nada sai da máquina | ✅ |
| VIII. Cautela jurídica | O gate só decide entre responder e dizer "não encontrei"; o resultado não afirma nada sobre a lei | ✅ |
| IX. Segredos | O comando nunca revela a chave: a configuração comum da linha de comando carrega o `.env`, mas o `gate` não a usa (o teste falha se ela for revelada) | ✅ |
| X. Simplicidade | Um módulo puro, um comando e uma configuração; nenhuma dependência nova; o gate por juiz ficou no backlog (#642) | ✅ |

Pós-design: sem mudança. Nada a justificar em Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/021-rag-gate-abstencao/
├── spec.md
├── plan.md              # este arquivo
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md
│   └── gate.schema.json
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
experiments/python/rag-trilha/
├── configuracoes/r7-gate-voyage.yaml                 # novo
├── referencias.yaml                                  # o passo R7, com a rodada de partida e o gate
├── src/rag_trilha/
│   ├── gate.py                                       # novo: nota, AUC, Youden com LOO, recusas e intervalos
│   ├── __main__.py                                   # o comando gate
│   ├── resumo.py                                     # o bloco gate do passo
│   ├── pagina.py                                     # o bloco do gate no passo R7
│   └── esquemas/
│       ├── gate.schema.json                          # igual ao contracts/ do R7
│       └── trilha.schema.json                        # o campo gate opcional no passo
└── tests/
    ├── unit/test_gate.py
    └── integration/test_gate_cli.py, test_resumo.py e test_pagina.py (o bloco gate)
```

**Structure Decision**: o gate é um comando à parte, como o `posicao` do R4, porque mede outra coisa que as rodadas de busca: uma decisão por pergunta, e não uma lista ordenada. `gate.py` fica sem E/S para que toda a estatística seja testável com números inventados.

## Ordem sugerida

1. **Fundação:**
   - a configuração `r7-gate-voyage.yaml` e a leitura dela;
   - o schema da rodada (`esquemas/gate.schema.json`, cópia do contrato);
   - a leitura e a conferência das notas (presentes, completas, mesma versão, todas as perguntas).
2. **US1, a separação:** a maior nota, a AUC com bootstrap e a distribuição por comportamento e por tipo, testadas com notas inventadas.
3. **US2, o gate:**
   - o Youden com LOO;
   - as recusas com os dois intervalos e o limiar do produto à parte;
   - o comando `gate` e o `gate.md`;
   - **a rodada real**, a primeira vez que as notas são lidas para o gate.
4. **US3 e fechamento:**
   - o bloco `gate` no resumo e na página, e o passo R7 no `referencias.yaml`;
   - o `RESULTS.md` com a hipótese conferida e o critério do produto;
   - a trilha e o diário atualizados, e a discussão da nota para o produto aberta.
