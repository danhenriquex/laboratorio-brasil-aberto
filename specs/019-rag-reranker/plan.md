# Implementation Plan: R4 — Reranker sobre os 30 primeiros

**Branch**: `019-rag-reranker` | **Date**: 2026-12-27 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/019-rag-reranker/spec.md`

## Summary

O R4 muda só a ordem dos 30 candidatos. Ficam fixos o Gemini Embedding 2, o pequeno→grande, a busca densa e o banco do S1, e o plano confere a hipótese de quem estuda. São três peças no `rag-trilha`:
- **Os rerankers:** um `Protocol` `Reranker` e dois adaptadores. Um roda o `bge-reranker-v2-m3` na máquina, pelo `CrossEncoder` (research R3). O outro chama o endpoint de rerank do OpenRouter, com a chave do R1, para o `cohere/rerank-5-pro` e o `mongodb/rerank-3` (research R4).
- **As notas guardadas:** um comando novo, `reranquear`, dá a nota de cada par (pergunta, candidato) uma vez só, com a estimativa de custo antes, e grava `notas/<configuração>.json`. As rodadas leem dali, sem chamar o modelo (FR-005).
- **A rodada com reranker:** os 30 primeiros artigos da densa são reordenados pelas notas, com o empate na ordem da densa. A entrega, as métricas e a comparação continuam as do R3, e a rodada ganha o bloco `reranker` (modelo, leitura, cortes, latência e custo).

**Rodadas** (todas sobre as 59 perguntas, entregando o artigo):
- **o ponto de partida:** `r2-pequeno-grande` de novo, conferindo 0,754, 0,939, MRR 0,936 e nDCG@10 0,565 (SC-002);
- **aberto:** `r4-bge-dispositivo` e `r4-bge-artigo`;
- **comerciais:**
  - `r4-cohere-dispositivo` e `r4-cohere-artigo`;
  - `r4-voyage-dispositivo` e `r4-voyage-artigo`;
- **opcionais**, as primeiras a sair:
  - o melhor reranker sobre 50 candidatos;
  - um ColBERT aberto, se houver um de licença aberta que sirva ao português (research R9).

## Technical Context

**Language/Version**: Python 3.13 via `uv`, o projeto do R0 ao S1.

**Primary Dependencies**: as do S1, sem dependência nova. O `sentence-transformers` (o `CrossEncoder`) já está no projeto desde o R1, e o `httpx` também. Os três clientes de banco do S1 ficam, sem uso no R4.

**Storage**:
- **versionados:**
  - `configuracoes/r4-*.yaml`;
  - `notas/<configuração>.json`, as notas de cada par, validadas por `contracts/notas.schema.json`;
  - `rodadas/<id>/`;
- **fora do Git:** o modelo aberto, em `dados/modelos/` (cache do Hugging Face, como no R1).

**Testing**:
- **o reranker falso:** determinístico, por palavras em comum, implementa o `Reranker`;
- **o adaptador do OpenRouter:** com `respx`, sem rede;
- **o do `CrossEncoder`:** só as funções puras (os pares, o corte), sem carregar o modelo;
- **a trava do `conftest.py`:** já recusa `sentence_transformers` e `torch`.

Nenhum teste chama a rede ou carrega um modelo real (SC-007).

**Target Platform**: a máquina do R0 (Apple M1, 8 GB, CPU), sem GPU. O modelo aberto roda com 4 threads (research R6).

**Project Type**: a linha de comando `rag-trilha`, estendida.

**Performance Goals**:
- as notas de uma leitura comercial em menos de 5 minutos;
- as do modelo aberto em menos de 15 minutos por leitura, ou em partes (research R6);
- a rodada a partir das notas e a comparação em menos de 1 minuto (SC-005).

**Constraints**:
- o gasto do R4 abaixo de US$ 0,50, com cada chamada paga aprovada antes por quem estuda (FR-011);
- a chave só pelo `.env` (FR-013);
- os vetores, a divisão, a entrega e o conjunto do R3, sem mudança;
- a rodada sem reranker reproduz o ponto de partida (SC-002);
- nenhum parâmetro do reranker é ajustado olhando o conjunto: o limite de 1.024 tokens do aberto vem do cartão do modelo, e os 30 candidatos vêm da trilha;
- nenhum processo do experimento fica ligado no fim (SC-008).

**Scale/Scope**: 69 perguntas, 59 com essenciais; 30 artigos por pergunta (≈ 2.070 pares na leitura do artigo); três rerankers, duas leituras, seis rodadas obrigatórias e até duas opcionais.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | Os preços e limites vêm do catálogo do OpenRouter e do cartão do modelo, lidos na data; o que não foi conferido fica para a T003 | ✅ |
| II. Rastreabilidade | As notas registram o modelo, a versão, a leitura, a data, os cortes e o custo; a rodada aponta o arquivo de notas pelo `sha256` | ✅ |
| III. Verificar antes de afirmar | A rodada sem reranker prova a régua antes das outras; a T003 confere a resposta do endpoint e as notas do `CrossEncoder` antes de medir | ✅ |
| IV. Testes sem rede | O reranker fica atrás de um protocolo; os testes usam o falso e o `respx` | ✅ |
| V. Resiliência | Chamada com timeout e nova tentativa com espera; notas gravadas por pergunta, com retomada; falha não grava notas incompletas como completas | ✅ |
| VI. Contrato como fronteira | A linha de comando em `contracts/cli.md`, as notas em `contracts/notas.schema.json` e o bloco `reranker` da rodada, opcional, no `rodada.schema.json` | ✅ |
| VII. Privacidade | Saem para o provedor só as perguntas do conjunto e o texto público do CTB | ✅ |
| VIII. Cautela jurídica | Não se aplica: o R4 não gera resposta | ✅ |
| IX. Segredos | A chave do R1, só pelo `.env`; fora dos argumentos, das notas, das rodadas e das mensagens | ✅ |
| X. Simplicidade | Nenhuma dependência nova; um comando novo e um bloco de configuração | ✅ |

Pós-design: sem mudança. Nada a justificar em Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/019-rag-reranker/
├── spec.md
├── plan.md              # este arquivo
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md
│   └── notas.schema.json
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
experiments/python/rag-trilha/
├── configuracoes/
│   ├── r4-bge-dispositivo.yaml, r4-bge-artigo.yaml
│   ├── r4-cohere-dispositivo.yaml, r4-cohere-artigo.yaml
│   ├── r4-voyage-dispositivo.yaml, r4-voyage-artigo.yaml
│   └── r4-*-50.yaml, r4-colbert-*.yaml          # opcionais
├── notas/<configuração>.json                     # novo: as notas de cada par
├── src/rag_trilha/
│   ├── reranker/
│   │   ├── __init__.py              # o Protocol Reranker, a configuração, ErroReranker
│   │   ├── leitura.py               # os pares de cada leitura, a nota do artigo (máximo), a ordem estável
│   │   ├── falso.py                 # o reranker falso, usado nos testes
│   │   ├── cross_encoder.py         # bge-reranker-v2-m3 (sentence_transformers só ao carregar)
│   │   ├── openrouter.py            # POST /api/v1/rerank, custo do usage, nova tentativa
│   │   └── notas.py                 # gravar, retomar e ler as notas; estimar o custo
│   ├── rodada.py                    # _Densa com reranker: reordena os 30 a partir das notas
│   ├── __main__.py                  # o comando reranquear; rodar lê as notas; o comando posicao
│   ├── tabela.py, resumo.py         # o reranker, a leitura e a latência dele
│   └── esquemas/notas.schema.json   # igual ao contracts/ do R4
└── tests/
    ├── unit/test_leitura.py, test_reranker_openrouter.py, test_notas.py
    └── integration/test_rodada_reranker.py, test_reranquear_cli.py
```

**Structure Decision**: o R4 estende o `rag-trilha` do S1, porque a régua tem de ser a mesma. O reranker entra entre a busca e a entrega: a densa dá a ordem inteira, os 30 primeiros artigos são reordenados, e a entrega e as métricas continuam iguais. Separar `reranquear` de `rodar` segue o `indexar` do R1: o que custa (dinheiro ou CPU) é feito uma vez e guardado, e a medição é barata e repetível.

## Ordem sugerida

1. **A régua:**
   - o protocolo, a leitura e o reranker falso;
   - a rodada com reranker, testada com o falso;
   - o `r2-pequeno-grande` de novo, conferindo o ponto de partida (SC-002).
2. **US1:**
   - o adaptador do `CrossEncoder`;
   - a verificação real (T003): as notas do modelo, o tempo por par, os cortes;
   - as notas e as rodadas `r4-bge-*`, com a comparação contra a densa.
3. **US2:**
   - o adaptador do OpenRouter, a estimativa e o teto;
   - **parada para aprovar o gasto**, com a estimativa de cada leitura;
   - as notas e as rodadas `r4-cohere-*` e `r4-voyage-*`;
   - a latência, o custo por mil perguntas e a posição do essencial nos gêmeos.
4. **Opcionais:** os 50 candidatos e o ColBERT.
5. **US3 e fechamento:**
   - a tabela e o resumo com o reranker;
   - o passo R4 no `referencias.yaml` e no JSON da trilha;
   - o `RESULTS.md` com o que cada reranker pediria no produto.
