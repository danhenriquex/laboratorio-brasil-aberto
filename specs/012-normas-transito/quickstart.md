# Quickstart: E10 — Normas de trânsito

Guia de validação. Os detalhes das respostas estão no [contrato](../../contracts/normas-transito/openapi.yaml) e no [data-model.md](data-model.md).

## Pré-requisitos

- `uv` e Python ≥ 3.11.
- Nenhuma chave: as fontes não pedem cadastro (research R3).

```bash
cd experiments/python/normas-transito
uv sync
```

## 1. Suíte sem rede (SC-008)

```bash
uv run pytest
```

Esperado: tudo passa com a rede bloqueada. Inclui:
- o teste de expressões proibidas (SC-007);
- o teste de fixtures sem propriedades do documento (R8);
- a validação das respostas contra o contrato.

## 2. Subir o serviço

```bash
uv run normas-transito          # http://127.0.0.1:8010
curl -s -X POST localhost:8010/v1/operacao/atualizar | jq .resultado
```

Esperado: `renovada` quando ainda não há cópia em disco (ou a versão mudou); com a cópia da versão vigente já guardada, `mesma_versao`. `dados/copias/ctb-compilacao.html` e `.json` passam a existir, e o `.json` traz `uuid`, `sha256` e `coletado_em`. Uma segunda chamada responde `mesma_versao`.

Na resposta de dispositivo, o nó pedido fica em `dados`. Num artigo, `dados.texto` é nulo: o caput, os incisos e as sanções estão em `dados.subdispositivos`.

## 3. Consulta a dispositivo (US2)

| Pedido | Esperado |
|---|---|
| `GET /v1/normas/ctb/dispositivo?artigo=176` | caput "Deixar o condutor envolvido em sinistro com vítima:" com incisos I a V e alteração `redacao_dada` pela Lei nº 14.599/2023; sanções (infração, penalidade, medida administrativa) ao lado do caput |
| `GET /v1/normas/ctb/dispositivo?artigo=176&inciso=V` | só o inciso V, com `citacao.dispositivo` "art. 176, inciso V" |
| `GET /v1/normas/ctb/dispositivo?artigo=312-A` | artigo com letra; no caput, alteração `incluido` pela Lei nº 13.281/2016 com `publicada_em` 2016-05-05 |
| `GET /v1/normas/ctb/dispositivo?artigo=302&paragrafo=2` | `estado: revogado`, `texto: null`, alteração `revogado` pela Lei nº 13.281/2016, `vigencia_texto` "em vigor 180 dias após a publicação" |
| `GET /v1/normas/ctb/dispositivo?artigo=999` | 404, `detail` começando com "Não encontrei" e `cobertura` |
| `GET /v1/normas/resolucao-contran-918/dispositivo?artigo=1` | 404 "não encontrei" |
| `GET /v1/normas/ctb/dispositivo?artigo=176&alinea=a` | 400 (alínea sem inciso) |

Toda resposta 200 traz `aviso`, `citacao`, `contexto`, `dados` e `meta` (`versao`, `sha256`, `licenca`, `coletado_em`).

## 4. Roteiro e orientações (US3, US4)

```bash
curl -s localhost:8010/v1/roteiros/acidente-de-transito | jq '.assuntos[].nome'
curl -s localhost:8010/v1/roteiros/acidente-de-transito/orientacoes | jq '.orientacoes[] | {orgao, url, coletado_em}'
curl -s -o /dev/null -w '%{http_code}\n' localhost:8010/v1/roteiros/vou-ser-multado   # 404
```

## 5. Fonte fora do ar (SC-006, FR-011)

`scripts/medir_p95.py` faz esta conferência sozinho (etapa 2). À mão:

Aponte `NORMAS_TRANSITO_URL_BASE` para um endereço que não responde, reinicie o serviço e force a renovação com `NORMAS_TRANSITO_VALIDADE_H=0`. Esperado: as consultas respondem com a cópia em disco, `meta.desatualizado: true`, e `POST /v1/operacao/atualizar` responde `falhou_mantida_anterior`.

## 6. Verificação real (manual, com rede)

```bash
uv run python scripts/verificar_compilacao.py     # números da leitura da compilação inteira
uv run python scripts/medir_p95.py                # p95 das consultas (SC-006)
uv run python scripts/conferir_orientacoes.py     # trechos ainda presentes nas páginas (US4)
```

Os resultados e a tabela dos 30 dispositivos do SC-001 vão para `specs/012-normas-transito/verificacao-real-AAAA-MM-DD.md`. A conferência é feita à mão no Planalto, no navegador, e nas "vides" do Senado.
