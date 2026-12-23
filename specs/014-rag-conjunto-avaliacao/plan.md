# Implementation Plan: R0 — Conjunto de avaliação e medição da trilha de RAG

**Branch**: `014-rag-conjunto-avaliacao` | **Date**: 2026-12-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/014-rag-conjunto-avaliacao/spec.md`

## Summary

O R0 constrói a régua da trilha de RAG (`docs/trilha-rag.md`) e mede o ponto de partida. São três peças:
- **O conjunto de avaliação:** cerca de 60 perguntas sobre o CTB e os grupos de variação, com a relevância em três níveis por dispositivo e o comportamento esperado. Ele é versionado em YAML, conferido contra a versão do corpus do E10 e aprovado por quem estuda.
- **O medidor:** uma linha de comando que roda uma configuração sobre o conjunto, grava a rodada com o resultado de cada pergunta e compara rodadas pergunta a pergunta.
- **O ponto de partida:** o BGE-M3 rodando na máquina, com busca exata em memória e um trecho por dispositivo. Ele responde e é julgado por modelos via LiteLLM e OpenRouter, com o custo medido e travado em US$ 0,50 por rodada e US$ 2,00 no total.

O código confere sozinho o que é verificável por regra: ids citados, "não se aplica" citado, expressões de conselho. O juiz fica com o que exige leitura, e a concordância dele com quem estuda é medida antes de ele decidir qualquer coisa.

## Technical Context

**Language/Version**: Python 3.13 via `uv` (research R1).

**Primary Dependencies**:
- `normas-transito`, o E10, como dependência local para ler a compilação (research R2);
- `sentence-transformers`, para o BGE-M3, e `numpy`, para a busca exata (research R3 e R4);
- `litellm`, para os modelos via OpenRouter (research R5);
- `pyyaml` e `jsonschema`, para o conjunto (research R10);
- `httpx`, para baixar a cópia do corpus quando o E10 não a tiver.

**Storage**: arquivos no repositório, versionados:
- `conjunto/perguntas.yaml`;
- `configuracoes/*.yaml`;
- `rodadas/<id>/`;
- `orcamento.json`.

Ficam em `dados/`, fora do Git: a cópia do corpus, os vetores e o modelo baixado. Não há banco: os bancos são o S1 e o S2 da trilha.

**Testing**: pytest com a rede bloqueada. Os testes usam um embedding falso determinístico, modelos simulados e a fixture `compilacao-extrato.html` do E10 (research R12).

**Target Platform**: a máquina local (macOS ou Linux), na CPU.

**Project Type**: ferramenta de linha de comando (`rag-trilha`), reaproveitada pelos passos R1 a R9.

**Performance Goals**:
- uma rodada de busca sobre o conjunto inteiro em menos de 10 minutos, sem a indexação (SC-004);
- a comparação em menos de 1 minuto, sem chamar modelos (SC-005).

**Constraints**:
- **Orçamento:** US$ 0,50 por rodada e US$ 2,00 no R0, travados no código (research R6).
- **Repetibilidade:** as métricas de busca são iguais até a terceira casa numa rodada repetida (SC-003).
- **Chave:** só no `.env`, nunca em argumento nem em prompt.

**Scale/Scope**: 2.453 dispositivos; cerca de 60 perguntas mais os grupos; cerca de 120 chamadas a modelo por rodada completa.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | O corpus é a compilação da Câmara no normas.leg.br, na versão conferida pelo E10 contra o Planalto; nenhuma fonte nova | ✅ |
| II. Rastreabilidade | A versão e o SHA-256 do corpus vão no conjunto e em cada rodada. Cada trecho entregue ao redator leva o id LexML, o estado e as alterações (vigência), e a resposta cita pelo id | ✅ |
| III. Verificar antes de afirmar | A roda do PyTorch no 3.13, o tempo de indexação, os ids dos modelos, a fonte do custo e o `mock_response` estão marcados como a conferir, cada um com a tarefa que confere | ✅ |
| IV. Testes sem rede | Suíte com a rede bloqueada; as rodadas reais ficam fora da suíte, com data (FR-020) | ✅ |
| V. Resiliência | Prazo e tratamento de erro nas chamadas aos modelos; a rodada fica `incompleta`, sem métricas parciais, se o modelo cair ou o teto for atingido; a cópia do corpus é guardada e reaproveitada | ✅ |
| VI. Contrato como fronteira | Sem API HTTP. A interface é a linha de comando e os formatos de arquivo, documentados em `contracts/` (`cli.md`, `conjunto.schema.json`, `rodada.schema.json`) | ✅ |
| VII. Privacidade | Perguntas fictícias, sem dado pessoal (FR-008), conferidas na aprovação | ✅ |
| VIII. Cautela jurídica | Três comportamentos esperados; "citar e delimitar" exige não afirmar nada sobre a pessoa; expressões de conselho contam como erro, pela lista do E10 (FR-016, FR-017) | ✅ |
| IX. Segredos | `OPENROUTER_API_KEY` só no `.env`; nunca em argumento, prompt, rodada gravada ou registro | ✅ |
| X. Simplicidade | Sem banco (busca exata em memória), sem serviço, sem interface além da linha de comando e de um markdown de revisão | ✅ |

Pós-design: sem mudança. Nada a justificar em Complexity Tracking.

**Dependência entre experimentos:** o R0 depende do pacote do E10 como biblioteca, para ler a compilação. O E10 é Python como o R0, e não há contrato HTTP envolvido. A alternativa, copiar o leitor, deixaria duas leituras do mesmo texto divergirem (research R2).

## Project Structure

### Documentation (this feature)

```text
specs/014-rag-conjunto-avaliacao/
├── spec.md
├── plan.md              # este arquivo
├── research.md          # fase 0
├── data-model.md        # fase 1
├── quickstart.md        # fase 1
├── contracts/
│   ├── cli.md
│   ├── conjunto.schema.json
│   └── rodada.schema.json
├── checklists/
│   └── requirements.md
├── tasks.md             # /speckit-tasks
└── RESULTS.md           # no fechamento
```

### Source Code (repository root)

```text
experiments/python/rag-trilha/
├── pyproject.toml                 # Python 3.13; normas-transito como dependência local
├── README.md
├── conjunto/
│   ├── perguntas.yaml             # o conjunto versionado (US1)
│   └── revisao.md                 # gerado por `revisar`, para quem estuda
├── configuracoes/
│   └── r0-ponto-de-partida.yaml
├── rodadas/                       # uma pasta por rodada, versionada
├── orcamento.json                 # gasto acumulado e teto
├── dados/                         # fora do Git: cópia do corpus, vetores, modelo
├── src/rag_trilha/
│   ├── __main__.py                # a linha de comando
│   ├── corpus.py                  # cópia por versão e SHA-256; dispositivos pelo leitor do E10
│   ├── conjunto.py                # leitura, schema, conferência contra o corpus, aprovação, revisão
│   ├── embeddings.py              # porta do embedding; BGE-M3 e o falso dos testes
│   ├── busca.py                   # busca exata, desempate estável, k largo
│   ├── metricas.py                # recall@k, MRR, nDCG@k
│   ├── modelos.py                 # porta do LLM; LiteLLM via OpenRouter; custo medido
│   ├── orcamento.py               # tetos por rodada e total, lançamentos
│   ├── resposta.py                # instruções ao redator, formato de citação, conferências do código
│   ├── juiz.py                    # instruções ao juiz, julgamento em JSON
│   ├── rodada.py                  # execução, estados, gravação
│   ├── comparacao.py              # ganhou, perdeu e empatou, por tipo e grupos
│   └── concordancia.py            # amostra e acordo com quem estuda
└── tests/
    ├── fixtures/compilacao-extrato.html
    ├── unit/                      # métricas, conjunto, busca, orçamento, conferências, comparação
    └── integration/               # linha de comando de ponta a ponta com modelos simulados
```

**Structure Decision**:
- **Um projeto só:** em `experiments/python/rag-trilha/`, com portas para o embedding e o LLM. Cada passo seguinte da trilha troca o adaptador ou a etapa por configuração, sem mudar o medidor.
- **O que fica no repositório:** o conjunto, as configurações, as rodadas e o orçamento são versionados, porque são o registro do experimento.
- **O que fica fora:** a cópia do corpus, os vetores e o modelo vão para `dados/`, que entra no `.gitignore`.

## Ordem sugerida

1. **US1, o conjunto:** corpus, schema, conferência, revisão e aprovação. O rascunho das perguntas sai do Claude, e a aprovação é de quem estuda. É o passo que mais depende de quem estuda, por isso começa primeiro.
2. **US2, a busca:** embedding, busca, métricas, rodada só de busca, comparação e a prova da repetibilidade.
3. **US3, a resposta:** redator, conferências do código, juiz, orçamento e concordância.
4. **US4, o ponto de partida:** a rodada completa, o `RESULTS.md` e a atualização da trilha.

## Riscos

- **A aprovação de 60 perguntas toma tempo de quem estuda.** O `revisao.md` põe o texto da lei ao lado de cada marcação. Se o timebox apertar, o conjunto começa com as perguntas aprovadas (o mínimo continua 10 por tipo) e cresce depois.
- **A concordância do juiz abaixo de 85%.** Previsto na spec: a resposta do ponto de partida fica com o julgamento de quem estuda, e o ajuste do juiz passa para o R1.
- **O custo fora da estimativa.** A trava por rodada para antes de passar de US$ 0,50, e o orçamento total recusa rodadas novas.
- **Sem roda do PyTorch para o Python 3.13 na máquina.** Conferido na primeira tarefa; a alternativa é o 3.12.

## Complexity Tracking

Nada a justificar.

## Conceito para estudar

- **Separar o que o código confere do que um modelo julga:** o verificável por regra não deve depender de um juiz que erra.
- **Avaliação com juiz automático (*LLM as a judge*) e a concordância com uma pessoa:** porcentagem de acordo e kappa de Cohen, que desconta o acordo ao acaso.
- **Repetibilidade de experimento:** versão do corpus, semente, temperatura zero e desempate estável. Sem isso, a diferença entre duas rodadas pode ser só a rodada.
- **FinOps de IA:** custo medido por chamada, teto por execução e orçamento acumulado.
