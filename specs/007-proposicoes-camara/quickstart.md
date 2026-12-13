# Quickstart: E3 — Proposições da Câmara dos Deputados

Guia de validação ponta a ponta. Rotas e formatos estão no [contrato](../../contracts/proposicoes-camara/openapi.yaml); as regras, no [modelo de dados](data-model.md).

## Pré-requisitos

- `uv` instalado (ele baixa o Python se for preciso).
- Rede só para a execução real (passo 3). Os testes não usam rede.

## 1. Testes (sem rede)

```bash
cd experiments/python/proposicoes-camara
uv sync
uv run pytest
```

Esperado: todos passam. O `conftest.py` recusa qualquer conexão fora do loopback, então um teste que tentasse falar com a Câmara falharia (SC-008, FR-035).

## 2. Subir o serviço

```bash
uv run proposicoes-camara          # escuta em http://127.0.0.1:8003
```

## 3. Execução real (com rede)

A pergunta-guia, em quatro pedidos (SC-001):

| Pedido | Esperado |
|---|---|
| `curl -s 'localhost:8003/v1/proposicoes?tipo=PL&numero=2630&ano=2020'` | uma candidata, `id` 2256735, com `paginacao.total = 1` |
| `curl -s localhost:8003/v1/proposicoes/2256735` | `situacao` com `descricao`, `orgao` (`PLEN`, "Plenário"), `ultimo_andamento` e `data_hora`; autor "Senado Federal - Alessandro Vieira"; `meta` com 3 `consultas` |
| `curl -s localhost:8003/v1/proposicoes/2256735/votacoes` | as votações em ordem cronológica, incluindo `2310837-8` com `objeto` "REQ 2721/2021" |
| `curl -s localhost:8003/v1/votacoes/2310837-8` | `nominal: true`, `total_votos` igual à soma do `resumo_por_partido`, `artigo_17` contado à parte, e `orientacoes` com partidos e blocos separados |

Outros casos:

| Pedido | Esperado |
|---|---|
| `curl -s 'localhost:8003/v1/proposicoes?tipo=PEC&numero=45&ano=2019'` | **duas** candidatas (2196833 e 2403910), sem escolha do serviço (R4) |
| `curl -s localhost:8003/v1/votacoes/2196833-373` | resumo de 491 votos; só `NOVO` e `PL` com `orientacao` própria |
| `curl -s localhost:8003/v1/votacoes/2196833-312` | `nominal: false`, `resumo_por_partido: null` |
| `curl -s localhost:8003/v1/votacoes/2196833-373/votos \| grep -c email` | `0` (FR-022) |
| `curl -s localhost:8003/v1/proposicoes/2256735/tramitacao` | 76 andamentos ou mais, em ordem; `/v1/proposicoes/2196833/tramitacao` traz 368, com 5 sequências repetidas pela fonte |
| `curl -s 'localhost:8003/v1/proposicoes?tipo=PL&ano=2020&itens=30&pagina=2'` | 30 itens, `paginacao.total` igual ao da página 1 |
| `curl -s 'localhost:8003/v1/proposicoes?tipo=PL&ano=2020&pagina=999'` | `dados: []`, com o `total` real, não 0 (R5) |
| `curl -s 'localhost:8003/v1/proposicoes?palavra_chave=not%C3%ADcia%20falsa'` | os mesmos resultados de `palavra_chave=noticia%20falsa` |
| `curl -s 'localhost:8003/v1/proposicoes?numero=2630'` | 400 `entrada-invalida` (só `numero`) |
| `curl -s 'localhost:8003/v1/proposicoes?tipo=XYZ'` | 400 `entrada-invalida`, sem consultar a fonte |
| `curl -s localhost:8003/v1/proposicoes/999999999` | 404 `nao-encontrado` |
| `curl -s localhost:8003/v1/votacoes/abc` | 400 `entrada-invalida` |
| `curl -si localhost:8003/health -H 'X-Correlation-Id: teste-1'` | 200, com `X-Correlation-Id: teste-1` de volta |
| `curl -s localhost:8003/metrics \| grep proposicoes_camara_` | contadores de pedidos e de cache por recurso, e os histogramas de duração e de consultas por pedido |

**Conferência (SC-002 e SC-003):** compare a situação, os andamentos e os resultados de pelo menos 3 proposições (PL 2630/2020, PEC 45/2019 e uma terceira) com a API da Câmara e com a página de cada proposição no portal. Para uma votação nominal, conte os votos de `/v1/votacoes/{id}/votos` por partido e compare com o `resumo_por_partido`. Os números devem ser idênticos.

## 4. Cópia guardada e falha da fonte

1. Repita `/v1/votacoes/2196833-373`: a segunda resposta tem o mesmo `coletado_em`, e `/metrics` mostra `resultado="acerto"` (SC-006).
2. Suba o serviço apontando para uma fonte inexistente, com validade curta:

   ```bash
   PROPOSICOES_CAMARA_URL=http://127.0.0.1:9 PROPOSICOES_CAMARA_VALIDADE_S=1 uv run proposicoes-camara
   ```

   Esperado: `/v1/proposicoes/2256735` responde 502 `fonte-indisponivel` em menos de 17 s (prazo de 15 s + 2 s), e o `detail` diz qual parte falhou (SC-007).

## 5. Do clone à primeira resposta (SC-009)

Medir com um clone limpo: `git clone`, `cd experiments/python/proposicoes-camara`, `uv sync`, `uv run proposicoes-camara` e o primeiro `curl` na busca do PL 2630/2020. A meta é menos de 5 minutos, e o resultado vai no `RESULTS.md`.
