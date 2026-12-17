# Contrato do E10

O contrato v1 fica em [`contracts/normas-transito/openapi.yaml`](../../../contracts/normas-transito/openapi.yaml), validado com `openapi-spec-validator` em 2026-12-16.

| Rota | História | O que responde |
|---|---|---|
| `GET /v1/normas/{norma}/dispositivo?artigo&paragrafo&inciso&alinea&item` | US2 | texto vigente, estado, vigência, alterações, citação; 404 "não encontrei" fora da cobertura |
| `GET /v1/roteiros/{tema}` | US3 | o roteiro `acidente-de-transito`; qualquer outro tema, 404 "não encontrei" |
| `GET /v1/roteiros/{tema}/orientacoes` | US4 | orientações de órgãos públicos, rotuladas e separadas do texto da lei |
| `POST /v1/operacao/atualizar` | US2 | força a renovação da cópia da compilação |
| `GET /health`, `GET /metrics` | todas | operação |

Decisões que o contrato fixa: entrada só por rótulos (sem texto livre, FR-013), `aviso` fixo em toda resposta com conteúdo (FR-010), `meta` com versão, `sha256` e licença (Constituição II), e `cobertura` no problema 404 (FR-007). Os motivos estão em [research.md](../research.md), R5 a R11.
