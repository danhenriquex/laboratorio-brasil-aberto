# Implementation Plan: S1 — Onde guardar os vetores: pgvector, ChromaDB e Qdrant

**Branch**: `018-rag-banco-vetorial` | **Date**: 2026-12-26 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/018-rag-banco-vetorial/spec.md`

## Summary

O S1 troca só onde os vetores ficam. O Gemini Embedding 2, o pequeno→grande e a busca densa ficam fixos, e o plano confere a hipótese de quem estuda. São três peças no `rag-trilha`:
- **Os bancos:** um `Protocol` `Banco` e três adaptadores (pgvector, Qdrant e ChromaDB), cada um carregando os 1.910 vetores do R1 e devolvendo os 100 vizinhos de cada pergunta (research R1). Os três rodam em contêiner, num `compose.yaml` do experimento, presos a `127.0.0.1` e desligados no fim (research R2).
- **A rodada pelo banco:** a busca densa passa a vir do banco. A entrega e as métricas continuam as do R3, e a rodada ganha os vizinhos em comum com a busca exata em NumPy e a latência vista pelo cliente (research R6).
- **A carga e o filtro:** um registro por carga (versão, tempo, espaço, memória em repouso) e a consulta com filtro pelas leis que alteraram o dispositivo, num filtro amplo e num seletivo (research R7).

**Rodadas** (research R3 a R5), todas sobre as 59 perguntas e entregando o artigo:
- **pgvector:**
  - exata em `vector`, a referência;
  - exata em `halfvec`, para medir a troca de precisão;
  - HNSW padrão sobre `halfvec`;
- **Qdrant:**
  - `exact`;
  - o padrão puro, que talvez nem monte o grafo;
  - o HNSW forçado;
- **ChromaDB:** o HNSW padrão, com a distância cosseno;
- **opcionais**, as primeiras a sair:
  - os HNSW com mais candidatos (`ef_search` ou `hnsw_ef` igual a 100);
  - o corpus sintético de 20.000 vetores, só para tempo e espaço.

## Technical Context

**Language/Version**: Python 3.13 via `uv`, o projeto do R0 ao R3.

**Primary Dependencies**: as do R3, mais os três clientes, cada um importado só dentro do adaptador:
- `psycopg[binary]` 3;
- `qdrant-client`;
- `chromadb-client`, o cliente HTTP, sem o servidor.

As versões ficam a conferir na T001. As imagens são `pgvector/pgvector`, `qdrant/qdrant` e `chromadb/chroma`, fixadas por versão e digest na T001.

**Storage**:
- **versionados:**
  - `configuracoes/s1-*.yaml`;
  - `bancos/compose.yaml`;
  - `bancos/cargas/<configuração>.json`, o registro de cada carga;
  - `rodadas/<id>/`;
- **fora do Git:** os volumes dos contêineres, em `dados/bancos/<banco>/`, apagados no fim.

**Testing**:
- **o banco falso:** um banco em NumPy que implementa o `Banco` e pode "perder" vizinhos de propósito;
- **os adaptadores:** só as funções puras (o texto do SQL, o filtro do Qdrant, o `where` do ChromaDB), sem cliente;
- **a trava do `conftest.py`:** passa a recusar também `psycopg`, `qdrant_client` e `chromadb`.

Nenhum teste sobe contêiner (SC-007).

**Target Platform**: a máquina do R0 (Apple M1, 8 GB, CPU), com Docker 29 e Compose 5.8. Um banco ligado por vez, para a memória de um não pesar no outro.

**Project Type**: a linha de comando `rag-trilha`, estendida.

**Performance Goals**:
- a carga de cada banco em menos de 2 minutos;
- a rodada pelo banco em menos de 1 minuto;
- a comparação e a tabela em menos de 1 minuto, com o banco desligado (SC-005).

**Constraints**:
- nenhuma chamada paga (FR-013);
- nenhum segredo: o PostgreSQL usa autenticação `trust`, presa a `127.0.0.1` (research R9);
- os vetores, a divisão, a entrega e o conjunto do R3, sem mudança;
- a exata do pgvector em `vector` reproduz 0,754 e 0,939 (SC-002);
- os parâmetros padrão de cada banco são lidos da versão instalada e registrados antes de medir; nenhum parâmetro é ajustado olhando o recall do conjunto. A variante com mais candidatos é fixada aqui (100);
- nenhum contêiner do experimento fica ligado no fim (SC-008).

**Scale/Scope**: 1.910 vetores de 3.072 dimensões (≈ 23 MB em float32); 69 perguntas, 59 com essenciais; três bancos, sete rodadas obrigatórias e até quatro opcionais.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Como o plano atende | Situação |
|---|---|---|
| I. Fontes oficiais primeiro | Os padrões e os limites vêm da documentação de cada projeto; o que só tem indício de terceiros fica "a conferir" contra a versão instalada (research R3 a R5) | ✅ |
| II. Rastreabilidade | A carga registra a versão, o digest da imagem e os parâmetros lidos do banco; a rodada registra o banco, o índice e a precisão | ✅ |
| III. Verificar antes de afirmar | A exata do pgvector prova a régua antes das aproximadas; o "padrão" do Qdrant é conferido pelo número de vetores indexados, e não suposto | ✅ |
| IV. Testes sem rede | Os bancos ficam atrás de um protocolo; os testes usam um banco falso, e a trava recusa os três clientes | ✅ |
| V. Resiliência | Banco desligado ou carga incompleta recusa a rodada com uma mensagem que diz como subir ou carregar; cada consulta tem timeout | ✅ |
| VI. Contrato como fronteira | A linha de comando em `contracts/cli.md` e o registro da carga em `contracts/carga.schema.json`; os campos novos da rodada no `rodada.schema.json`, opcionais | ✅ |
| VII. Privacidade | Nada sai da máquina; os contêineres só ouvem em `127.0.0.1` | ✅ |
| VIII. Cautela jurídica | Não se aplica: o S1 não gera resposta | ✅ |
| IX. Segredos | Nenhum segredo: autenticação `trust` local e bancos sem chave, presos a `127.0.0.1` | ✅ |
| X. Simplicidade | O `compose.yaml` é do experimento e não da produção (ADR 0004); um banco ligado por vez e desligado no fim; três clientes pequenos, só para medir | ✅ |

Pós-design: sem mudança. Nada a justificar em Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/018-rag-banco-vetorial/
├── spec.md
├── plan.md              # este arquivo
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── cli.md
│   └── carga.schema.json
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
experiments/python/rag-trilha/
├── bancos/
│   ├── compose.yaml                  # novo: pgvector, qdrant e chroma, perfis separados, portas em 127.0.0.1
│   └── cargas/<configuração>.json    # novo: o registro de cada carga
├── configuracoes/
│   ├── s1-pgvector-exato.yaml, s1-pgvector-exato-halfvec.yaml, s1-pgvector-hnsw.yaml
│   ├── s1-qdrant-exato.yaml, s1-qdrant-padrao.yaml, s1-qdrant-hnsw.yaml
│   ├── s1-chroma-hnsw.yaml
│   └── s1-*-ef100.yaml                # opcionais
├── src/rag_trilha/
│   ├── banco/
│   │   ├── __init__.py               # o Protocol Banco, ErroBanco, a configuração do banco
│   │   ├── pgvector.py               # SQL puro + conexão (psycopg só dentro de conectar)
│   │   ├── qdrant.py                 # filtro e parâmetros puros + conexão
│   │   ├── chroma.py                 # where puro + conexão
│   │   └── medidas.py                # vizinhos em comum, espaço, memória pelo docker stats
│   ├── rodada.py                     # _Densa pelo banco; vizinhos em comum; latência do cliente
│   ├── __main__.py                   # indexar carrega o banco; rodar pelo banco; o comando filtro
│   ├── tabela.py, resumo.py          # o banco, o índice e os vizinhos em comum
│   └── esquemas/carga.schema.json    # igual ao contracts/ do S1
└── tests/
    ├── unit/test_banco_config.py, test_vizinhos.py, test_pgvector_sql.py, test_qdrant_filtro.py, test_chroma_where.py
    └── integration/test_rodada_banco.py   # com o banco falso
```

**Structure Decision**: o S1 estende o `rag-trilha` do R3, porque a régua tem de ser a mesma. O banco entra como a origem dos vizinhos da busca densa. A entrega, as métricas e a comparação continuam as mesmas, e o banco só muda quais dispositivos chegam e em quanto tempo. Os adaptadores importam os clientes só ao conectar, e por isso o resto do projeto, e os testes, não dependem deles.

## Ordem sugerida

1. **A régua:**
   - o `compose.yaml`;
   - o protocolo e o banco falso;
   - a exata do pgvector em `vector`, conferindo 0,754 e 0,939 (SC-002).
2. **US1:**
   - os três adaptadores;
   - as rodadas exatas e aproximadas;
   - os vizinhos em comum;
   - o achado do `ef_search` do pgvector e o do grafo do Qdrant.
3. **US2:**
   - a carga (tempo, espaço, memória);
   - a latência;
   - os dois filtros;
   - a junção no pgvector.
4. **Opcionais:** os HNSW com 100 candidatos e o corpus sintético.
5. **US3 e fechamento:**
   - a tabela;
   - o passo S1 no `referencias.yaml` e no JSON da trilha;
   - o `RESULTS.md` com a operação de cada banco.
