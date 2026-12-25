# Implementation Plan: R3 — Busca densa, esparsa e híbrida

**Branch**: `017-rag-busca-hibrida` | **Date**: 2026-12-24 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/017-rag-busca-hibrida/spec.md`

## Summary

O R3 troca só a busca, com o Gemini Embedding 2 e o pequeno→grande fixos, e confere a hipótese de quem estuda. São três peças no `rag-trilha`:
- **A esparsa:** um módulo novo com o preparo do texto do Postgres (`portuguese`: minúsculas, palavras vazias e radical do Snowball, números mantidos) e o BM25 de Okapi em NumPy, com `k1 = 1,2` e `b = 0,75` (research R2 e R3). O índice é local, sem custo.
- **A híbrida:** a RRF com `k = 60`, sobre a lista de artigos entregues de cada busca (research R4).
- **A comparação com 2.000 caracteres:** o teste pareado passa a ser feito com 2.000 e com 4.000 caracteres, e a tabela ganha a busca, a unidade e o tempo de busca (research R7).

**Buscas** (research R1), todas entregando o artigo:
- referência: a rodada do `r2-pequeno-grande`, sem configuração nova;
- `r3-esparsa-dispositivo` e `r3-esparsa-artigo`;
- `r3-hibrida`: a densa com a melhor das duas esparsas no recall com 2.000 caracteres;
- opcionais, as primeiras a sair: a híbrida com a outra esparsa e a sensibilidade ao k (10 e 100).

## Technical Context

**Language/Version**: Python 3.13 via `uv`, o projeto do R0 ao R2.

**Primary Dependencies**: as do R2, mais o `snowballstemmer` (BSD-3, Python puro, sem dependências), para o radical português (research R3).

**Storage**:
- versionados:
  - `configuracoes/r3-*.yaml`;
  - `indices/esparso--<nome>.json`;
  - `rodadas/<id>/`;
  - `src/rag_trilha/dados/portugues.stop`, a lista de palavras vazias do Snowball;
- fora do Git: `dados/esparso/<versao>/<nome>/` (research R6).

**Testing**: pytest com a rede bloqueada. Um corpus pequeno de teste com textos repetidos, um número de artigo e uma palavra que só existe numa flexão. O BM25 é conferido contra uma conta feita à mão num corpus de três trechos.

**Target Platform**: a máquina do R0 (Apple M1, 8 GB, CPU).

**Project Type**: a linha de comando `rag-trilha`, estendida.

**Performance Goals**:
- o índice esparso montado em menos de 10 s;
- a busca esparsa e a fusão em menos de 10 ms por pergunta;
- a rodada em menos de 1 minuto, e a comparação e a tabela em menos de 1 minuto, sem modelo (SC-005).

**Constraints**:
- nenhuma chamada paga (FR-010), e a chave fora de tudo (FR-011);
- o embedding, a divisão, a entrega e o conjunto do R2, sem mudança;
- a rodada do `r2-pequeno-grande` continua dando 0,754 com 2.000 caracteres e 0,939 com 4.000 (SC-002);
- `k1`, `b`, o preparo e o `k` da RRF fixados antes de medir, sem ajuste no conjunto.

**Scale/Scope**: 1.910 dispositivos em 364 artigos, 4.373 palavras distintas antes do preparo; 69 perguntas, 59 com essenciais; três buscas obrigatórias e até três opcionais.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | O corpus é o do R0; a lista de palavras vazias e o radical vêm do Snowball, com a fonte e a data registradas | ✅ |
| II. Rastreabilidade | O índice esparso registra a divisão, o preparo, a versão do radical e os parâmetros; a rodada registra a busca, a unidade e o k | ✅ |
| III. Verificar antes de afirmar | O BM25 é conferido contra uma conta à mão; a rodada densa prova a régua antes das novas; a versão do pacote e da lista ficam a conferir na implementação | ✅ |
| IV. Testes sem rede | Nada novo chama a rede; a trava de import do R0 continua | ✅ |
| V. Resiliência | Índice esparso que não bate com a divisão é recusado, como no R1 | ✅ |
| VI. Contrato como fronteira | A linha de comando e o `indice-esparso.schema.json` em `contracts/`; os campos novos da rodada no `rodada.schema.json`, opcionais | ✅ |
| VII. Privacidade | Nada sai da máquina | ✅ |
| VIII. Cautela jurídica | Não se aplica: o R3 não gera resposta | ✅ |
| IX. Segredos | Nenhuma chamada nova; a chave segue só no `.env` | ✅ |
| X. Simplicidade | Sem banco nem serviço; o BM25 em cerca de 40 linhas de NumPy; uma dependência pequena, pura e sem dependências | ✅ |

Pós-design: sem mudança. Nada a justificar em Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/017-rag-busca-hibrida/
├── spec.md
├── plan.md              # este arquivo
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md
│   └── indice-esparso.schema.json
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
experiments/python/rag-trilha/
├── configuracoes/
│   ├── r3-esparsa-dispositivo.yaml
│   ├── r3-esparsa-artigo.yaml
│   ├── r3-hibrida.yaml                       # a densa com a melhor esparsa da US1
│   └── r3-hibrida-outra.yaml, r3-hibrida-k10.yaml, r3-hibrida-k100.yaml   # opcionais
├── indices/esparso--<nome>.json
├── src/rag_trilha/
│   ├── esparsa.py               # novo: preparo do texto, IndiceEsparso (montar, guardar, carregar, validar), bm25
│   ├── fusao.py                 # novo: artigos na ordem do primeiro achado de uma lista, rrf
│   ├── dados/portugues.stop     # novo: as palavras vazias do Snowball
│   ├── rodada.py                # a busca da configuração; esparsa e híbrida; tempo de busca; perguntas sem palavra
│   ├── __main__.py              # indexar monta o índice esparso; rodar com a esparsa e a híbrida
│   ├── comparacao.py            # o teste pareado com 2.000 e 4.000 caracteres
│   ├── tabela.py                # a busca, a unidade, o recall com 2.000 e o tempo de busca
│   └── esquemas/indice-esparso.schema.json   # igual ao contracts/ do R3
└── tests/
    ├── unit/test_esparsa.py, test_fusao.py
    └── integration/test_rodada_hibrida.py
```

**Structure Decision**: o R3 estende o `rag-trilha` do R2, porque a régua tem de ser a mesma. A esparsa e a fusão viram módulos próprios, que a rodada usa. A entrega do artigo e as métricas sobre a cobertura são as do R2, sem mudança: as buscas novas só mudam a ordem dos artigos.

## Ordem sugerida

1. **A régua:** a comparação com 2.000 caracteres, e a rodada do `r2-pequeno-grande` de novo, conferindo 0,754 e 0,939 (SC-002).
2. **US1:** o preparo, o BM25 com a conta à mão, o índice esparso, as duas esparsas e a comparação com a densa.
3. **US2:** a fusão, a híbrida com a melhor esparsa da US1 e a comparação.
4. **Opcionais:** a híbrida com a outra esparsa e o k de 10 e 100.
5. **US3:** a tabela, o número do artigo nas perguntas que o citam, o `RESULTS.md` e a trilha.

Não há gasto nem modelo a aprovar: a aprovação deste plano basta.

## Riscos

- **A esparsa melhor ser escolhida pelo mesmo conjunto que mede a híbrida.** É uma escolha entre duas, registrada antes de rodar a híbrida, e a outra combinação é medida como opcional. O `RESULTS.md` registra isso como limitação.
- **O radical juntar palavras diferentes,** como "multa" e "multar". É o comportamento do Postgres, que é o que se quer medir para o S1.
- **Empates na esparsa sobre o dispositivo.** As 75 "Penalidade - multa." têm a mesma nota e empatam pela ordem do corpus. A entrega do artigo transforma isso na ordem dos artigos, e é o efeito que o item 3 da hipótese mede.
- **59 perguntas não separam buscas parecidas.** O teste do sinal e o bootstrap dizem quando a diferença é ruído, agora com 2.000 caracteres.

## Complexity Tracking

Nada a justificar.

## Conceito para estudar

- **BM25 e o IDF:** por que uma palavra rara pesa mais, e por que um trecho longo é penalizado (`b`) e a repetição satura (`k1`).
- **Fusão pela posição (RRF):** juntar listas sem comparar notas de escalas diferentes, e o papel do `k`, que decide quanto o topo de cada lista manda.
- **Índice invertido:** a estrutura de toda busca por palavras, do Lucene ao `tsvector` com GIN do Postgres, e por que ela é rápida.
