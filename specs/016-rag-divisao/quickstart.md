# Quickstart: R2 — Divisão do texto

Os comandos rodam em `experiments/python/rag-trilha`, com a chave do OpenRouter no `.env` da raiz do laboratório.

## 1. A régua: o dispositivo pelo índice do R1

```bash
uv run rag-trilha rodar r1-gemini-2 --so-busca
```

Deve dar recall@30 de 0,753, igual à rodada do Gemini do R1 (SC-002), agora com o orçamento de contexto e a citação exata (100% exata).

## 2. Indexar e rodar as divisões

```bash
uv run rag-trilha indexar r2-artigo          # cerca de US$ 0,012
uv run rag-trilha indexar r2-tamanho-fixo    # cerca de US$ 0,015
uv run rag-trilha rodar r2-artigo --so-busca
uv run rag-trilha rodar r2-tamanho-fixo --so-busca
```

Opcionais:

```bash
uv run rag-trilha indexar r2-semantica       # usa os vetores do r1-gemini-2 para cortar
uv run rag-trilha rodar r2-semantica --so-busca
uv run rag-trilha rodar r2-pequeno-grande --so-busca   # sem indexar: busca no dispositivo, entrega o artigo
```

## 3. Comparar com o dispositivo

```bash
uv run rag-trilha comparar rodadas/<dispositivo> rodadas/<artigo>
```

Mostra o recall@30 e o recall com 4.000 caracteres lado a lado, com o teste do sinal e o bootstrap nos dois, e as sanções.

## 4. A tabela

```bash
uv run rag-trilha tabela rodadas/<dispositivo> rodadas/<artigo> rodadas/<tamanho-fixo> \
  rodadas/<semantica> rodadas/<pequeno-grande> --saida /tmp/tabela.md
```

O `--saida` grava só a tabela e sobrescreve o arquivo. O [tabela.md](tabela.md) do R2 tem essa tabela e, abaixo dela, os resumos do `comparar` de cada divisão contra o dispositivo. Para refazer, cole a tabela nova no lugar da antiga.

## Testes

```bash
unset VIRTUAL_ENV; uv run pytest -p no:cacheprovider
```

Nenhum teste chama a rede nem carrega modelo.
