# Data Model: S1 — Onde guardar os vetores

## A configuração do banco

Na configuração, `busca` continua `densa` e ganha o bloco `banco`:

```yaml
busca:
  tipo: densa
  banco:
    nome: pgvector            # pgvector | qdrant | chroma
    indice: hnsw              # exato | hnsw | padrao (Qdrant: o que o banco decidir)
    precisao: halfvec         # vector | halfvec (só pgvector; os outros guardam float32)
    parametros: {}            # vazio = os padrões da versão; ou ef_search / hnsw_ef = 100 (opcionais)
    vizinhos: 100             # research R1
```

| Campo | Regra |
|---|---|
| `nome` | um dos três; outro nome recusa a configuração |
| `indice` | `exato` não monta grafo; `hnsw` monta e usa; `padrao` só no Qdrant |
| `precisao` | `halfvec` só no pgvector, e obrigatório no `hnsw` dele (3.072 > 2.000) |
| `parametros` | só as chaves que o banco conhece; vazio registra os padrões lidos da versão instalada |
| `vizinhos` | inteiro maior que zero; 100 nas rodadas do S1 |

Sem o bloco `banco`, a densa continua em NumPy, como do R1 ao R3.

## A carga (`bancos/cargas/<configuração>.json`)

Validada por `contracts/carga.schema.json`.

| Campo | O que é |
|---|---|
| `configuracao` | o nome da configuração |
| `banco` | nome, versão do banco e da extensão, imagem e digest, cliente e versão |
| `indice` | tipo, precisão, parâmetros efetivos lidos do banco (não os pedidos), distância |
| `vetores` | quantos foram enviados e quantos o banco diz ter; no Qdrant, quantos entraram no grafo |
| `versao_corpus` | a do R0 |
| `tempo_carga_s`, `tempo_indice_s` | enviar os vetores; montar o índice até ficar pronto |
| `espaco_bytes` | tabela e índice (pgvector) ou o diretório de dados (Qdrant, ChromaDB) |
| `memoria_repouso_mb` | `docker stats` 10 s depois da carga, sem consultas |
| `data` | quando a carga terminou |

## A rodada

A do R3. O `indice` da rodada ganha:

| Campo | O que é |
|---|---|
| `banco` | o bloco da configuração, com a versão e os parâmetros efetivos da carga |
| `vizinhos_em_comum` | média, sobre as perguntas, da fração dos 30 e dos 100 primeiros dispositivos que estão nos da busca exata em NumPy: `{"30": 1.0, "100": 0.99}` |
| `vizinhos_devolvidos` | o menor e a mediana do número de vizinhos que o banco devolveu (o caso do `ef_search` do pgvector) |

Cada linha do `perguntas.jsonl` ganha `vizinhos_em_comum` (`{"30": …, "100": …}`) e `vizinhos_devolvidos`. A `latencia_busca_ms` passa a ser a vista pelo cliente, e a `latencia_no_banco_ms` (p50, p95) entra quando o banco informa.

## A consulta com filtro (`bancos/filtros/<configuração>--<lei>.json`)

| Campo | O que é |
|---|---|
| `filtro` | a lei, quantos dispositivos ela alterou, e se é o amplo, o seletivo ou a escolhida com `--lei` |
| `consulta` | o texto da consulta no banco (SQL, filtro do Qdrant, `where` do ChromaDB) |
| `variantes` | uma por modo de varredura do banco (no HNSW do pgvector, `strict_order` e `off`; nos outros, `padrao`), cada uma com `por_pergunta`, `resumo` e `latencia_ms` |
| `por_pergunta` | quantos vieram, se todos têm o atributo, quem veio de fora, os vizinhos em comum com a exata no subconjunto |
| `resumo` | as médias e o pior caso |

## A junção (`bancos/filtros/<configuração>--juncao.json`)

| Campo | O que é |
|---|---|
| `juncao` | se o banco junta a busca à fonte numa consulta só |
| `consulta` | o SQL da junção, ou nada |
| `por_pergunta` | se os vizinhos da junção são os da busca sozinha, e a fonte (norma, versão e data da cópia) |
| `latencia_ms` | p50 e p95 com a fonte e sem ela |
| `fora_do_banco` | sem junção, o que seria preciso fazer fora do banco |
