# Contratos do E6

O contrato deste experimento fica na raiz do repositório, como no E1, no E2 e no E3 (Constituição VI):

- [contracts/portal-transparencia/openapi.yaml](../../../contracts/portal-transparencia/openapi.yaml): contrato HTTP v1 (OpenAPI 3.1).
- [contracts/portal-transparencia/README.md](../../../contracts/portal-transparencia/README.md): rotas, fila e tarefas, configuração (`TRANSPARENCIA_*`), condições de uso e aviso da Constituição VIII.
- `contracts/portal-transparencia/fixtures-transparencia/`: respostas reais do Portal, criadas na implementação a partir da [sondagem de 2026-12-13](../sondagem-2026-12-13/), sem a chave e sem dados de pessoas, mais casos sintéticos (429, 5xx, 401, tipo desconhecido, valor negativo).
