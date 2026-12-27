# Implementation Plan: R5 — Transformar a pergunta

**Branch**: `020-rag-transformar-pergunta` | **Date**: 2026-12-27 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/020-rag-transformar-pergunta/spec.md`

## Summary

O R5 muda o texto que vai para a busca e, numa das formas, o que o reranker lê. Ficam fixos o Gemini Embedding 2, o pequeno→grande, a busca densa exata e a Voyage lendo o artigo sobre os 30 primeiros. São três peças no `rag-trilha`:
- **As transformações guardadas:** um comando novo, `transformar`, chama o `gemini-3.5-flash-lite` uma vez por pergunta e técnica (research R1 e R2), vetoriza o texto gerado com o Gemini Embedding 2 e grava `transformacoes/<nome>.json` e os vetores em `dados/`. A estimativa sai antes de qualquer chamada (FR-011).
- **A busca com a pergunta transformada:** a densa usa o vetor transformado no lugar do vetor da pergunta; nas múltiplas consultas, quatro buscas fundidas pela RRF com `k = 60` (research R4).
- **O reranker sobre os novos candidatos:** o `reranquear` do R4 passa a tirar os candidatos da busca transformada, a ler a pergunta original ou a transformada, e a reaproveitar as notas do R4 para os pares que já pagou (research R5).

**Rodadas** (todas sobre as 59 perguntas, entregando o artigo):
- **as referências:** `r2-pequeno-grande` (a densa: 0,754, 0,939, MRR 0,936, nDCG@10 0,564) e `r4-voyage-artigo` (0,842, 0,982, MRR 0,983, nDCG@10 0,609), de novo, a partir do que está guardado (SC-002);
- **sem reranker (US1):** `r5-reescrita`, `r5-multiplas`, `r5-hyde`;
- **com a Voyage lendo a original (US2):** `r5-reescrita-original`, `r5-multiplas-original`, `r5-hyde-original`;
- **com a Voyage lendo a transformada (US2):** `r5-reescrita-transformada`, `r5-multiplas-transformada`, `r5-hyde-transformada`;
- **opcionais**, as primeiras a sair: `r5-multiplas-hyde` (o HyDE como uma das versões) e a reescrita com o `deepseek-v4.1-flash-1214`, nas formas que valerem.

## Technical Context

**Language/Version**: Python 3.13 via `uv`, o projeto do R0 ao R4.

**Primary Dependencies**: as do R4, sem dependência nova. O LiteLLM (o modelo), o `httpx` (embedding e rerank do OpenRouter) e o NumPy (a busca e a RRF).

**Storage**:
- **versionados:**
  - `configuracoes/r5-*.yaml`;
  - `transformacoes/<técnica>-<prompt>-<modelo>.json`, validadas por `contracts/transformacoes.schema.json`;
  - `notas/r5-*-original.json` e `notas/r5-*-transformada.json`;
  - `rodadas/<id>/`;
- **fora do Git:** os vetores do texto transformado, em `dados/vetores/<modelo>/transformacoes/`, com o `sha256` no JSON da transformação.

**Testing**:
- **o modelo falso:** determinístico, devolve uma transformação fixa por técnica e implementa o `Modelo` do R0;
- **o embedding falso** do R0, para os vetores transformados;
- **o reranker falso** do R4;
- **o adaptador do LiteLLM:** já testado; a chamada nova (sem raciocínio, temperatura 0) é testada com a função de chamada substituída;
- **a trava do `conftest.py`:** já recusa o `litellm`.

Nenhum teste chama a rede (SC-007).

**Target Platform**: a máquina do R0 (Apple M1, 8 GB). Tudo pago roda por API; nada pesa na CPU.

**Project Type**: a linha de comando `rag-trilha`, estendida.

**Performance Goals**:
- as transformações de uma técnica em menos de 5 minutos (59 chamadas de ≈ 1 a 2 s, uma a uma);
- a rodada a partir do que está guardado e a comparação em menos de 1 minuto (SC-005).

**Constraints**:
- o gasto do R5 abaixo de US$ 0,50, com cada etapa paga aprovada antes por quem estuda (FR-011);
- a chave só pelo `.env` (FR-013);
- os vetores dos trechos, a divisão, a entrega, o conjunto e o reranker do R4, sem mudança;
- os prompts fixados antes de medir; nenhum parâmetro (prompt, número de versões, `k` da RRF) ajustado olhando o conjunto;
- nenhum processo do experimento fica ligado no fim (SC-008).

**Scale/Scope**: 69 perguntas, 59 com essenciais; três técnicas, três formas, nove rodadas obrigatórias, duas de referência e até três opcionais; ≈ 295 textos transformados.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | Preços do catálogo do OpenRouter, lidos em 2026-12-27; o desligar do raciocínio fica para a T003 | ✅ |
| II. Rastreabilidade | A transformação guarda o modelo, a versão do prompt, o texto, os tokens, o custo e o tempo; a rodada aponta a transformação e as notas pelo `sha256` | ✅ |
| III. Verificar antes de afirmar | As duas referências provam a régua antes das outras; a T003 confere a resposta real do modelo (formato, raciocínio, custo) antes de medir | ✅ |
| IV. Testes sem rede | Modelo, embedding e reranker atrás de protocolos; os testes usam os falsos | ✅ |
| V. Resiliência | Nova tentativa com espera, gravação por pergunta, retomada; a queda para a original é contada, não escondida | ✅ |
| VI. Contrato como fronteira | A linha de comando em `contracts/cli.md`, as transformações em `contracts/transformacoes.schema.json`, o bloco `transformacao` opcional na rodada e na configuração da trilha | ✅ |
| VII. Privacidade | Saem para o provedor só as perguntas do conjunto e o texto público do CTB | ✅ |
| VIII. Cautela jurídica | O HyDE escreve um texto com cara de lei; ele só serve à busca, nunca é mostrado nem citado, e o prompt proíbe inventar número de artigo e valor de multa | ✅ |
| IX. Segredos | A chave do R1, só pelo `.env`; fora dos argumentos, das transformações, das notas, das rodadas e das mensagens | ✅ |
| X. Simplicidade | Nenhuma dependência nova; um comando novo, um bloco de configuração e uma fusão de N listas | ✅ |

Pós-design: sem mudança. Nada a justificar em Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/020-rag-transformar-pergunta/
├── spec.md
├── plan.md              # este arquivo
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md
│   └── transformacoes.schema.json
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
experiments/python/rag-trilha/
├── configuracoes/
│   ├── r5-reescrita.yaml, r5-reescrita-original.yaml, r5-reescrita-transformada.yaml
│   ├── r5-multiplas.yaml, r5-multiplas-original.yaml, r5-multiplas-transformada.yaml
│   ├── r5-hyde.yaml, r5-hyde-original.yaml, r5-hyde-transformada.yaml
│   └── r5-multiplas-hyde*.yaml, r5-reescrita-deepseek*.yaml   # opcionais
├── transformacoes/<técnica>-<prompt>-<modelo>.json             # novo
├── src/rag_trilha/
│   ├── transformacao/
│   │   ├── __init__.py          # ConfigTransformacao, TECNICAS, ErroTransformacao
│   │   ├── prompts.py           # os prompts r5-v1 e a leitura da resposta (as versões, por linha)
│   │   ├── falso.py             # o modelo falso das transformações, usado nos testes
│   │   └── guardadas.py         # gerar com retomada, estimar, vetorizar, gravar e ler; o sha256
│   ├── fusao.py                 # rrf_varias: a RRF de N listas
│   ├── rodada.py                # _Densa com a consulta transformada; o bloco transformacao
│   ├── reranker/notas.py        # candidatos da busca transformada, a pergunta lida e o reaproveitamento
│   ├── __main__.py              # o comando transformar; reranquear e rodar com a transformação
│   ├── tabela.py, resumo.py, pagina.py   # a técnica, a forma e o custo de cada etapa
│   └── esquemas/transformacoes.schema.json   # igual ao contracts/ do R5
└── tests/
    ├── unit/test_transformacao_prompts.py, test_transformacoes.py, test_fusao.py (N listas)
    └── integration/test_transformar_cli.py, test_rodada_transformada.py
```

**Structure Decision**: o R5 estende o `rag-trilha` do R4, porque a régua tem de ser a mesma. A transformação entra antes da busca e só troca o vetor da consulta; o resto da rodada não sabe de onde o vetor veio. Separar `transformar` de `rodar` segue o `indexar` e o `reranquear`: o que custa é feito uma vez e guardado, e a medição é barata e repetível.

## Ordem sugerida

1. **A régua:**
   - o bloco `transformacao` na configuração, os prompts e o modelo falso;
   - as transformações guardadas e a busca com o vetor transformado, testadas com os falsos;
   - a RRF de N listas;
   - as duas referências de novo, conferindo o ponto de partida (SC-002).
2. **US1:**
   - a verificação real (T003): uma pergunta por técnica, o formato, o raciocínio desligado, o custo e o tempo;
   - **parada para aprovar o gasto das transformações**, com a estimativa de cada técnica;
   - as transformações e as rodadas sem reranker, com a comparação contra a densa.
3. **US2:**
   - o `reranquear` com os candidatos transformados, a pergunta lida e o reaproveitamento das notas do R4;
   - **parada para aprovar o gasto do reranker**, com a estimativa dos pares novos;
   - as rodadas com a original e com a transformada, com a comparação contra o R4;
   - a latência e o custo de cada etapa, separados e somados.
4. **Opcionais:** o HyDE dentro das múltiplas consultas e o segundo modelo.
5. **US3 e fechamento:**
   - a tabela, o resumo e a página com a transformação;
   - o passo R5 no `referencias.yaml`, no JSON e na página da trilha;
   - o `RESULTS.md` com o que cada técnica pediria no produto e em que caminho valeria.
