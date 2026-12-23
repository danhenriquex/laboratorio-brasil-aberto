# Implementation Plan: R1 — Embeddings abertos e comerciais na busca

**Branch**: `015-rag-embeddings` | **Date**: 2026-12-23 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/015-rag-embeddings/spec.md`

## Summary

O R1 troca só o modelo de embedding na busca do R0 e confere a hipótese de quem estuda. São três peças no `rag-trilha`:
- **Os adaptadores:** o local (`sentence-transformers`) passa a vetorizar pergunta e trecho com o formato de cada modelo, e entra um adaptador para os embeddings do OpenRouter, pelo `httpx`, com custo e teto.
- **O índice guardado:** os vetores do corpus e das perguntas ficam guardados por modelo, com o estado e as medidas da indexação (dimensão, espaço, tempo, memória, latência da pergunta e custo).
- **A comparação reforçada:** o teste do sinal e o intervalo por bootstrap ao lado do ganhou, perdeu e empatou; o recall das sanções separado; e uma tabela lado a lado.

**Modelos** (research R1), aprovados por quem estuda antes da primeira indexação paga:
- três abertos locais: BGE-M3, multilingual-e5-large e Qwen3-Embedding-0.6B;
- dois comerciais pelo OpenRouter: OpenAI text-embedding-3-large e Gemini Embedding 2;
- dois opcionais, os primeiros a sair se o prazo apertar: Voyage 4 large e Qwen3-Embedding-8B por API.

## Technical Context

**Language/Version**: Python 3.13 via `uv`, o projeto do R0.

**Primary Dependencies**: as do R0. O `httpx` passa a chamar o OpenRouter, e o `respx` entra nos testes. Nenhuma dependência nova: o Qwen3 pede `transformers>=4.51` e `sentence-transformers>=2.7`, e o lock do R0 já tem o sentence-transformers 6.3 **[a conferir na indexação do Qwen]**.

**Storage**:
- versionados:
  - `configuracoes/r1-*.yaml`;
  - `indices/<modelo>.json`, as medidas da indexação;
  - `rodadas/<id>/`;
  - `orcamento.json`;
- fora do Git: `dados/vetores/<modelo>/<versao>/` (`trechos.npz`, `perguntas.npz`, `indice.json`) e `dados/modelos/`.

**Testing**: pytest com a rede bloqueada; `respx` para o OpenRouter; o embedding falso do R0 para os locais.

**Target Platform**: a máquina do R0 (Apple M1, 8 GB, CPU).

**Project Type**: a linha de comando `rag-trilha`, estendida.

**Performance Goals**:
- indexar cada aberto em menos de 30 minutos (SC-003); o BGE-M3 levou cerca de 2 min no R0;
- a comparação e a tabela em menos de 1 minuto, sem modelo (SC-005).

**Constraints**:
- gasto comercial do R1 abaixo de US$ 0,50, com a estimativa abaixo de US$ 0,04 (research R6); teto de US$ 0,10 por indexação; o total da trilha abaixo de US$ 2,00, com US$ 0,19 gastos;
- a chave só no `.env`;
- o trecho, a busca e o conjunto do R0, sem mudança (FR-003).

**Scale/Scope**: 1.910 trechos; 69 perguntas, 59 com essenciais; cinco a sete modelos; uma rodada só de busca por modelo, mais a repetição.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | O corpus é o do R0 e do E10; os modelos e preços vêm do catálogo do OpenRouter e do Hugging Face, com data | ✅ |
| II. Rastreabilidade | Cada índice registra o modelo, o formato, a versão do corpus e a data; cada rodada aponta o índice usado | ✅ |
| III. Verificar antes de afirmar | Dimensões dos comerciais, `usage.cost` nos embeddings, tipo de entrada e versões do Qwen marcados a conferir, cada um na tarefa da indexação | ✅ |
| IV. Testes sem rede | `respx` e embedding falso; a trava de import do R0 continua | ✅ |
| V. Resiliência | Prazo, lotes, teto antes de cada lote, índice incompleto recusado pela rodada | ✅ |
| VI. Contrato como fronteira | A linha de comando e os formatos (`indice.schema.json`, campos novos da rodada) documentados em `contracts/` | ✅ |
| VII. Privacidade | Só texto da lei e perguntas fictícias saem para os provedores | ✅ |
| VIII. Cautela jurídica | Não se aplica: o R1 não gera resposta | ✅ |
| IX. Segredos | `OPENROUTER_API_KEY` só no `.env`; nunca em argumento, índice, rodada ou erro | ✅ |
| X. Simplicidade | Sem banco nem serviço; busca exata em memória; `httpx` em vez de mais uma biblioteca; modelos com código remoto descartados | ✅ |

Pós-design: sem mudança. Nada a justificar em Complexity Tracking.

**Dados para fora:** os trechos do CTB (CC BY 4.0, normas.leg.br) e as 69 perguntas fictícias vão para o OpenRouter e os provedores. Não há dado pessoal nem segredo neles.

## Project Structure

### Documentation (this feature)

```text
specs/015-rag-embeddings/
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
│   ├── r1-bge-m3.yaml            # o ponto de partida, com as medidas novas
│   ├── r1-e5-large.yaml
│   ├── r1-qwen3-0.6b.yaml
│   ├── r1-openai-3-large.yaml
│   ├── r1-gemini-2.yaml
│   ├── r1-voyage-4-large.yaml    # opcional
│   └── r1-qwen3-8b.yaml          # opcional
├── indices/<modelo>.json         # medidas da indexação, versionadas
├── src/rag_trilha/
│   ├── embeddings.py             # formato por modelo; pergunta e trecho; índice guardado com estado e medidas
│   ├── openrouter.py             # novo: adaptador de embeddings do OpenRouter (httpx), custo e teto por lote
│   ├── estatistica.py            # novo: teste do sinal e bootstrap pareado
│   ├── comparacao.py             # o teste e as sanções na comparação
│   ├── metricas.py               # recall das sanções separado
│   ├── tabela.py                 # novo: tabela lado a lado
│   ├── rodada.py                 # usa o índice guardado; registra o índice e as sanções
│   └── __main__.py               # indexar estendido; comando tabela
└── tests/
    ├── unit/test_formatos.py, test_openrouter.py, test_estatistica.py, test_indice.py, test_tabela.py
    └── integration/test_indexar_comercial.py
```

**Structure Decision**: o R1 estende o `rag-trilha` do R0, porque o conjunto, o corpus, a busca e o medidor são os mesmos e devem continuar idênticos. Um projeto novo copiaria a régua e deixaria as duas divergirem.

## Ordem sugerida

1. **Base do índice e dos formatos:** o índice guardado com estado e medidas e o formato por modelo, com testes. Depois, reindexar o BGE-M3 no formato novo e conferir que a rodada é idêntica à do R0. É a prova de que nada mudou na régua.
2. **US1 com os abertos:** e5 e Qwen3 0.6B, rodadas, comparação com o teste e as sanções.
3. **US2, os comerciais:** o adaptador do OpenRouter com testes, depois a parada para quem estuda aprovar a lista e o gasto, e a indexação real.
4. **US3, a hipótese:** a tabela, o `RESULTS.md` e a trilha.

## Riscos

- **O Qwen3 pedir uma versão do `transformers` diferente da do lock.** Conferido na indexação; se pedir, atualizar o lock é uma tarefa, com os testes do R0 rodando de novo.
- **O OpenRouter não devolver o custo nos embeddings.** O custo é estimado pelo catálogo, marcado "estimado"; com valores de centavos, não muda nada no teto.
- **Um comercial com dimensão variável ou normalização diferente.** Os vetores são normalizados no código antes da busca, como no R0.
- **59 perguntas não separam modelos parecidos.** É o que a hipótese prevê. O teste do sinal diz quando a diferença é ruído, e o resultado registra isso em vez de escolher pelo décimo.

## Complexity Tracking

Nada a justificar.

## Conceito para estudar

- **Espaço de embedding e assimetria pergunta-trecho:** por que modelos treinados para busca pedem formatos diferentes para a pergunta e para o documento, e o que a instrução muda no vetor.
- **Matryoshka (MRL):** vetores que podem ser cortados para menos dimensões com pouca perda; liga o R1 ao custo de armazenamento do S1.
- **Teste pareado em avaliação:** o teste do sinal e o bootstrap como forma de dizer se a diferença entre dois sistemas no mesmo conjunto passa do acaso.
